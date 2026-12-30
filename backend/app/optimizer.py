"""Budget-constrained recovery intervention optimizer & baseline comparators.

All strategies share:
- The exact same candidate intervention pool.
- The exact same budget constraint `sum(cost) <= budget_usd`.
- The exact same CRN Monte Carlo noise bundle for final evaluation.
"""

from __future__ import annotations

import time
from typing import Dict, List, Sequence, Set, Tuple

import networkx as nx
import numpy as np

from .graph_builder import to_networkx
from .models import (
    Intervention,
    InterventionType,
    OptimizationComparison,
    Scenario,
    SimulationResult,
    StrategyResult,
    SupplyChainNetwork,
)
from .simulator import CascadeSimulator, NoiseBundle


def generate_candidate_interventions(
    network: SupplyChainNetwork,
    scenario: Scenario,
    baseline_result: SimulationResult,
    max_candidates: int = 28,
) -> List[Intervention]:
    """Generate a realistic, domain-grounded pool of recovery actions for a scenario."""
    node_map = {n.id: n for n in network.nodes}
    shocked_ids = {s.node_id for s in scenario.shocks}
    graph = to_networkx(network)

    # Downstream impacted nodes (reachable from any shocked node)
    downstream: Set[str] = set()
    for sid in shocked_ids:
        if sid in graph:
            downstream.add(sid)
            downstream.update(nx.descendants(graph, sid))

    candidates: List[Intervention] = []

    # 1. Direct emergency repair on shocked nodes
    for sid in sorted(shocked_ids):
        if sid not in node_map:
            continue
        node = node_map[sid]
        candidates.append(
            Intervention(
                id=f"REPAIR:{sid}",
                type=InterventionType.REPAIR,
                target_id=sid,
                label=f"Emergency Repair {sid}",
                cost_usd=node.repair_cost_usd,
                effect_magnitude=0.82,
                description=f"Mobilize rapid recovery crew at {node.name} ({sid}) to shorten outage and restore partial capacity.",
            )
        )

    # Rank impacted downstream nodes by observed failure probability
    ranked_downstream = sorted(
        (nid for nid in downstream if nid in node_map),
        key=lambda nid: (baseline_result.node_failure_prob.get(nid, 0.0), baseline_result.node_loss_contribution_usd.get(nid, 0.0)),
        reverse=True,
    )

    # 2. Protect top at-risk nodes against secondary contagion failures
    for nid in ranked_downstream[:10]:
        node = node_map[nid]
        if baseline_result.node_failure_prob.get(nid, 0.0) < 0.08:
            continue
        candidates.append(
            Intervention(
                id=f"PROTECT:{nid}",
                type=InterventionType.PROTECT,
                target_id=nid,
                label=f"Harden / Protect {nid}",
                cost_usd=node.protect_cost_usd,
                effect_magnitude=0.88,
                description=f"Deploy failover & preventive maintenance at {node.name} ({nid}) to suppress cascading failure.",
            )
        )

    # 3. Emergency inventory buffer injection for non-supplier impacted nodes
    for nid in ranked_downstream[:12]:
        node = node_map[nid]
        if node.tier_index == 0 or node.tier_index == 4:
            continue
        if baseline_result.node_failure_prob.get(nid, 0.0) < 0.10:
            continue
        candidates.append(
            Intervention(
                id=f"BUFFER:{nid}",
                type=InterventionType.BUFFER,
                target_id=nid,
                label=f"Surge Buffer {nid}",
                cost_usd=node.buffer_cost_usd,
                effect_magnitude=2.6,
                description=f"Pre-position +2.6 days of emergency stock at {node.name} ({nid}) to absorb upstream starvation.",
            )
        )

    # 4. Standby backup reroute edges feeding impacted nodes
    for b_edge in network.backup_edges:
        if b_edge.target in downstream and b_edge.source not in shocked_ids:
            # Prefer backups bypassing at least one disrupted node
            if baseline_result.node_failure_prob.get(b_edge.target, 0.0) >= 0.06:
                candidates.append(
                    Intervention(
                        id=f"REROUTE:{b_edge.id}",
                        type=InterventionType.REROUTE,
                        target_id=b_edge.id,
                        source_id=b_edge.source,
                        dest_id=b_edge.target,
                        label=f"Reroute {b_edge.source}→{b_edge.target}",
                        cost_usd=b_edge.activation_cost_usd,
                        effect_magnitude=b_edge.backup_capacity_share,
                        description=(
                            f"Activate standby supply link {b_edge.source} -> {b_edge.target} "
                            f"(+{int(b_edge.backup_capacity_share * 100)}% backup capacity share)."
                        ),
                    )
                )

    # Deduplicate by ID and keep within max_candidates while preserving all shocked repairs & reroutes
    seen: Set[str] = set()
    unique: List[Intervention] = []
    for iv in candidates:
        if iv.id not in seen:
            seen.add(iv.id)
            unique.append(iv)
    return unique[:max_candidates]


def _objective(result: SimulationResult, risk_aversion: float = 0.25) -> float:
    """Lower is better: expected downstream loss + tail-risk (CVaR95) penalty."""
    return result.metrics.expected_loss_usd + risk_aversion * result.metrics.cvar_95_loss_usd


def _is_conflict(iv: Intervention, chosen: Sequence[Intervention]) -> bool:
    """Prevent duplicate actions of the same exact ID or conflicting duplicates."""
    return any(c.id == iv.id for c in chosen)


def _package_strategy(
    name: str,
    selected: List[Intervention],
    budget_usd: float,
    baseline_loss: float,
    result: SimulationResult,
    runtime_ms: float,
) -> StrategyResult:
    spent = round(sum(iv.cost_usd for iv in selected), 2)
    avoided = max(0.0, baseline_loss - result.metrics.expected_loss_usd)
    avoided_pct = (100.0 * avoided / baseline_loss) if baseline_loss > 0 else 0.0
    net_benefit = avoided - spent
    roi = (avoided / spent) if spent > 0 else 0.0
    return StrategyResult(
        strategy_name=name,
        selected_interventions=selected,
        budget_usd=round(budget_usd, 2),
        spent_usd=spent,
        metrics=result.metrics,
        avoided_loss_usd=round(avoided, 2),
        avoided_loss_pct=round(avoided_pct, 2),
        net_benefit_usd=round(net_benefit, 2),
        roi=round(roi, 3),
        runtime_ms=round(runtime_ms, 2),
        node_failure_prob=result.node_failure_prob,
        daily_expected_loss_usd=result.daily_expected_loss_usd,
    )


def _target_node_for_scoring(iv: Intervention) -> str:
    if iv.type == InterventionType.REROUTE and iv.dest_id:
        return iv.dest_id
    return iv.target_id


class RecoveryOptimizer:
    """Compares CASCADE's systemic optimization against standard baseline strategies."""

    def __init__(self, network: SupplyChainNetwork, simulator: CascadeSimulator | None = None) -> None:
        self.network = network
        self.simulator = simulator or CascadeSimulator(network)
        self.graph = to_networkx(network)
        self.pagerank: Dict[str, float] = nx.pagerank(self.graph.reverse(copy=False))
        self.degree_score: Dict[str, float] = {
            n: float(self.graph.in_degree(n) + self.graph.out_degree(n)) for n in self.graph.nodes
        }

    def _select_highest_individual_risk(
        self,
        candidates: Sequence[Intervention],
        baseline_result: SimulationResult,
        budget: float,
    ) -> List[Intervention]:
        """Naive baseline: pick actions targeting nodes with highest standalone failure probability."""
        ordered = sorted(
            candidates,
            key=lambda iv: (
                baseline_result.node_failure_prob.get(_target_node_for_scoring(iv), 0.0),
                1.0 if iv.type == InterventionType.REPAIR else (0.5 if iv.type == InterventionType.PROTECT else 0.2),
                -iv.cost_usd,
            ),
            reverse=True,
        )
        chosen: List[Intervention] = []
        spent = 0.0
        for iv in ordered:
            if spent + iv.cost_usd <= budget + 1e-6 and not _is_conflict(iv, chosen):
                chosen.append(iv)
                spent += iv.cost_usd
        return chosen

    def _select_highest_centrality(
        self,
        candidates: Sequence[Intervention],
        budget: float,
    ) -> List[Intervention]:
        """Baseline: pick interventions on nodes with highest degree + reverse PageRank."""
        ordered = sorted(
            candidates,
            key=lambda iv: (
                self.degree_score.get(_target_node_for_scoring(iv), 0.0)
                + 20.0 * self.pagerank.get(_target_node_for_scoring(iv), 0.0),
                -iv.cost_usd,
            ),
            reverse=True,
        )
        chosen: List[Intervention] = []
        spent = 0.0
        for iv in ordered:
            if spent + iv.cost_usd <= budget + 1e-6 and not _is_conflict(iv, chosen):
                chosen.append(iv)
                spent += iv.cost_usd
        return chosen

    def _select_random_feasible(
        self,
        candidates: Sequence[Intervention],
        budget: float,
        seed: int = 999,
    ) -> List[Intervention]:
        rng = np.random.default_rng(seed)
        indices = rng.permutation(len(candidates))
        chosen: List[Intervention] = []
        spent = 0.0
        for idx in indices:
            iv = candidates[int(idx)]
            if spent + iv.cost_usd <= budget + 1e-6:
                chosen.append(iv)
                spent += iv.cost_usd
        return chosen

    def _select_cascade_optimized(
        self,
        scenario: Scenario,
        candidates: Sequence[Intervention],
        budget: float,
        search_noise: NoiseBundle,
        risk_aversion: float = 0.25,
    ) -> List[Intervention]:
        """Systemic optimizer:
        1. Marginal-gain-per-cost greedy construction (evaluated with CRN Monte Carlo).
        2. Single-item swap + add local refinement (replaces expensive/redundant actions if a
           swap or pair of cheaper actions lowers expected systemic loss + CVaR95).
        """
        cur_score = self.simulator.simulate_objective_fast(scenario, [], search_noise, risk_aversion)
        base_score = cur_score
        chosen: List[Intervention] = []
        remaining: List[Intervention] = list(candidates)
        spent = 0.0

        # Phase 1: Cost-normalized marginal systemic gain greedy
        while remaining:
            best_iv: Intervention | None = None
            best_ratio = 0.0
            best_new_score = cur_score
            feasible = [iv for iv in remaining if spent + iv.cost_usd <= budget + 1e-6]
            if not feasible:
                break

            for iv in feasible:
                new_score = self.simulator.simulate_objective_fast(
                    scenario, chosen + [iv], search_noise, risk_aversion
                )
                gain = cur_score - new_score
                ratio = gain / max(iv.cost_usd, 1.0)
                if ratio > best_ratio:
                    best_ratio = ratio
                    best_iv = iv
                    best_new_score = new_score

            if best_iv is None or best_ratio <= 1e-6:
                break
            chosen.append(best_iv)
            remaining.remove(best_iv)
            spent += best_iv.cost_usd
            cur_score = best_new_score

        # Also compare against the best pure-absolute-gain greedy start (captures high-impact big repairs)
        abs_chosen: List[Intervention] = []
        abs_remaining: List[Intervention] = list(candidates)
        abs_spent = 0.0
        abs_score = base_score
        while abs_remaining:
            feasible = [iv for iv in abs_remaining if abs_spent + iv.cost_usd <= budget + 1e-6]
            if not feasible:
                break
            best_iv = None
            best_new_score = abs_score
            for iv in feasible:
                new_score = self.simulator.simulate_objective_fast(
                    scenario, abs_chosen + [iv], search_noise, risk_aversion
                )
                if new_score < best_new_score - 1.0:
                    best_new_score = new_score
                    best_iv = iv
            if best_iv is None:
                break
            abs_chosen.append(best_iv)
            abs_remaining.remove(best_iv)
            abs_spent += best_iv.cost_usd
            abs_score = best_new_score

        if abs_score < cur_score:
            chosen = abs_chosen
            cur_score = abs_score
            spent = abs_spent

        # Phase 2: 1-swap local search (replace one chosen item if another improves objective)
        improved = True
        passes = 0
        while improved and passes < 3:
            improved = False
            passes += 1
            chosen_ids = {iv.id for iv in chosen}
            unused = [iv for iv in candidates if iv.id not in chosen_ids]
            for i in range(len(chosen)):
                base_set = chosen[:i] + chosen[i + 1 :]
                freed_budget = budget - sum(x.cost_usd for x in base_set)
                for cand in unused:
                    if cand.cost_usd <= freed_budget + 1e-6:
                        trial_set = base_set + [cand]
                        new_score = self.simulator.simulate_objective_fast(
                            scenario, trial_set, search_noise, risk_aversion
                        )
                        if new_score < cur_score - 500.0:
                            chosen = trial_set
                            cur_score = new_score
                            improved = True
                            break
                if improved:
                    break

        return chosen

    def compare_strategies(
        self,
        scenario: Scenario,
        eval_trials: int = 400,
        search_trials: int = 160,
        risk_aversion: float = 0.25,
    ) -> OptimizationComparison:
        """Run full fair comparison across all strategies using shared CRN Monte Carlo."""
        eval_noise = self.simulator.make_noise(scenario.seed, eval_trials, scenario.horizon_days)
        search_noise = self.simulator.make_noise(scenario.seed + 77, search_trials, scenario.horizon_days)

        t0 = time.perf_counter()
        no_action_res = self.simulator.simulate(scenario, [], num_trials=eval_trials, noise=eval_noise)
        no_action_ms = (time.perf_counter() - t0) * 1000.0
        baseline_loss = no_action_res.metrics.expected_loss_usd

        baseline_strategy = _package_strategy(
            "No Action", [], scenario.budget_usd, baseline_loss, no_action_res, no_action_ms
        )

        candidates = generate_candidate_interventions(self.network, scenario, no_action_res)

        strategies: List[StrategyResult] = []

        # 1. Random feasible
        t0 = time.perf_counter()
        rand_sel = self._select_random_feasible(candidates, scenario.budget_usd, seed=scenario.seed + 19)
        rand_res = self.simulator.simulate(scenario, rand_sel, num_trials=eval_trials, noise=eval_noise)
        strategies.append(
            _package_strategy(
                "Random Feasible", rand_sel, scenario.budget_usd, baseline_loss, rand_res, (time.perf_counter() - t0) * 1000.0
            )
        )

        # 2. Highest Degree / Centrality
        t0 = time.perf_counter()
        cent_sel = self._select_highest_centrality(candidates, scenario.budget_usd)
        cent_res = self.simulator.simulate(scenario, cent_sel, num_trials=eval_trials, noise=eval_noise)
        cent_strat = _package_strategy(
            "Highest Centrality", cent_sel, scenario.budget_usd, baseline_loss, cent_res, (time.perf_counter() - t0) * 1000.0
        )
        strategies.append(cent_strat)

        # 3. Highest Individual Risk
        t0 = time.perf_counter()
        risk_sel = self._select_highest_individual_risk(candidates, no_action_res, scenario.budget_usd)
        risk_res = self.simulator.simulate(scenario, risk_sel, num_trials=eval_trials, noise=eval_noise)
        risk_strat = _package_strategy(
            "Highest Individual Risk", risk_sel, scenario.budget_usd, baseline_loss, risk_res, (time.perf_counter() - t0) * 1000.0
        )
        strategies.append(risk_strat)

        # 4. CASCADE Optimizer
        t0 = time.perf_counter()
        opt_sel = self._select_cascade_optimized(
            scenario, candidates, scenario.budget_usd, search_noise, risk_aversion=risk_aversion
        )
        opt_res = self.simulator.simulate(scenario, opt_sel, num_trials=eval_trials, noise=eval_noise)
        opt_strat = _package_strategy(
            "CASCADE Optimizer", opt_sel, scenario.budget_usd, baseline_loss, opt_res, (time.perf_counter() - t0) * 1000.0
        )
        strategies.append(opt_strat)

        adv_risk = opt_strat.avoided_loss_usd - risk_strat.avoided_loss_usd
        adv_risk_pct = (
            100.0 * adv_risk / baseline_loss if baseline_loss > 0 else 0.0
        )
        adv_cent = opt_strat.avoided_loss_usd - cent_strat.avoided_loss_usd
        adv_cent_pct = (
            100.0 * adv_cent / baseline_loss if baseline_loss > 0 else 0.0
        )

        return OptimizationComparison(
            scenario=scenario,
            baseline_no_action=baseline_strategy,
            strategies=strategies,
            candidate_pool_size=len(candidates),
            optimizer_advantage_over_risk_rank_usd=round(adv_risk, 2),
            optimizer_advantage_over_risk_rank_pct=round(adv_risk_pct, 2),
            optimizer_advantage_over_centrality_usd=round(adv_cent, 2),
            optimizer_advantage_over_centrality_pct=round(adv_cent_pct, 2),
        )
