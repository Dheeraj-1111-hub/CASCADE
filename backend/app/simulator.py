"""Vectorized probabilistic Monte Carlo cascade propagation engine.

Key physical mechanisms:
1. Multi-tier directed dependency propagation with normalized flow shares.
2. Inventory buffer absorption & gradual replenishment when supply is healthy.
3. Nonlinear starvation cliff: facilities running below `min_op_threshold` drop sharply.
4. Stochastic edge outages and stress-induced secondary node failures (contagion).
5. Typed recovery interventions: repair, protect, buffer, reroute (standby backup edges).
6. Common Random Numbers (CRN) noise caches so intervention comparisons are fair and low-variance.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from .graph_builder import compute_node_index
from .models import (
    EdgeSpec,
    Intervention,
    InterventionType,
    NodeSpec,
    Scenario,
    SimulationMetrics,
    SimulationResult,
    SupplyChainNetwork,
)


@dataclass
class NoiseBundle:
    """Pre-sampled CRN random numbers for low-variance counterfactual evaluation."""

    num_trials: int
    horizon_days: int
    edge_noise: np.ndarray        # (N, T, E)
    backup_noise: np.ndarray      # (N, T, B)
    node_fail_noise: np.ndarray   # (N, T, M)
    fail_duration: np.ndarray     # (N, T, M) integer outage durations in [2, 4]


class CascadeSimulator:
    """Fast vectorized Monte Carlo simulator for supply-chain cascading failures."""

    def __init__(self, network: SupplyChainNetwork) -> None:
        self.network = network
        self.node_idx, self.node_ids = compute_node_index(network)
        self.node_map: Dict[str, NodeSpec] = {n.id: n for n in network.nodes}
        self.backup_map: Dict[str, EdgeSpec] = {e.id: e for e in network.backup_edges}
        self.num_nodes = len(self.node_ids)
        self.num_edges = len(network.edges)
        self.num_backups = len(network.backup_edges)

        # Precompute node arrays
        self.base_fail_prob = np.array([self.node_map[nid].base_failure_prob for nid in self.node_ids], dtype=np.float64)
        self.init_buffer = np.array([self.node_map[nid].buffer_days for nid in self.node_ids], dtype=np.float64)
        self.max_buffer = np.array([self.node_map[nid].max_buffer_days for nid in self.node_ids], dtype=np.float64)
        self.min_op = np.array([self.node_map[nid].min_op_threshold for nid in self.node_ids], dtype=np.float64)
        self.daily_demand = np.array([self.node_map[nid].daily_demand_usd for nid in self.node_ids], dtype=np.float64)
        self.outage_penalty = np.array([self.node_map[nid].outage_penalty_usd for nid in self.node_ids], dtype=np.float64)
        self.tier_indices = np.array([self.node_map[nid].tier_index for nid in self.node_ids], dtype=np.int32)
        self.total_daily_retail_demand = float(self.daily_demand.sum())

        # Precompute edge arrays
        self.edge_src = np.array([self.node_idx[e.source] for e in network.edges], dtype=np.int32)
        self.edge_dst = np.array([self.node_idx[e.target] for e in network.edges], dtype=np.int32)
        self.edge_share = np.array([e.flow_share for e in network.edges], dtype=np.float64)
        self.edge_rel = np.array([e.reliability for e in network.edges], dtype=np.float64)

        self.backup_idx_map: Dict[str, int] = {e.id: i for i, e in enumerate(network.backup_edges)}
        self.backup_src = np.array([self.node_idx[e.source] for e in network.backup_edges], dtype=np.int32)
        self.backup_dst = np.array([self.node_idx[e.target] for e in network.backup_edges], dtype=np.int32)
        self.backup_share = np.array([e.backup_capacity_share for e in network.backup_edges], dtype=np.float64)
        self.backup_rel = np.array([e.reliability for e in network.backup_edges], dtype=np.float64)

        # Tier buckets for exact topological propagation
        self.tiers: List[np.ndarray] = [
            np.where(self.tier_indices == t)[0] for t in range(5)
        ]
        # Primary incoming edges grouped by target node index
        self.incoming_edges: List[List[int]] = [[] for _ in range(self.num_nodes)]
        for e_i, dst_i in enumerate(self.edge_dst):
            self.incoming_edges[int(dst_i)].append(e_i)
        # Backup incoming edges grouped by target node index
        self.incoming_backups: List[List[int]] = [[] for _ in range(self.num_nodes)]
        for b_i, dst_i in enumerate(self.backup_dst):
            self.incoming_backups[int(dst_i)].append(b_i)

        # Tier-indexed edge masks for fast matrix-style propagation
        self.tier_edges: List[np.ndarray] = [
            np.where(self.tier_indices[self.edge_dst] == t)[0] for t in range(5)
        ]
        self.tier_backups: List[np.ndarray] = [
            np.where(self.tier_indices[self.backup_dst] == t)[0] for t in range(5)
        ]
        self.tier_pos_in_bucket: np.ndarray = np.zeros(self.num_nodes, dtype=np.int32)
        for t, bucket in enumerate(self.tiers):
            for pos, node_i in enumerate(bucket):
                self.tier_pos_in_bucket[int(node_i)] = pos

    def _decode_interventions(
        self, interventions: Optional[Sequence[Intervention]]
    ) -> Tuple[List[str], np.ndarray, np.ndarray, np.ndarray, np.ndarray, float]:
        applied_ids: List[str] = []
        repair_strength = np.zeros(self.num_nodes, dtype=np.float64)
        protect_strength = np.zeros(self.num_nodes, dtype=np.float64)
        extra_buffer = np.zeros(self.num_nodes, dtype=np.float64)
        active_backups = np.zeros(self.num_backups, dtype=bool)
        intervention_cost = 0.0

        for iv in (interventions or []):
            applied_ids.append(iv.id)
            intervention_cost += iv.cost_usd
            if iv.type == InterventionType.REPAIR and iv.target_id in self.node_idx:
                idx = self.node_idx[iv.target_id]
                repair_strength[idx] = max(repair_strength[idx], min(0.95, iv.effect_magnitude))
            elif iv.type == InterventionType.PROTECT and iv.target_id in self.node_idx:
                idx = self.node_idx[iv.target_id]
                protect_strength[idx] = max(protect_strength[idx], min(0.95, iv.effect_magnitude))
            elif iv.type == InterventionType.BUFFER and iv.target_id in self.node_idx:
                idx = self.node_idx[iv.target_id]
                extra_buffer[idx] += iv.effect_magnitude
            elif iv.type == InterventionType.REROUTE and iv.target_id in self.backup_idx_map:
                active_backups[self.backup_idx_map[iv.target_id]] = True

        return applied_ids, repair_strength, protect_strength, extra_buffer, active_backups, intervention_cost

    def _precompute_shocks(self, scenario: Scenario, repair_strength: np.ndarray) -> np.ndarray:
        T = scenario.horizon_days
        shock_cap = np.ones((T, self.num_nodes), dtype=np.float64)
        for shock in scenario.shocks:
            if shock.node_id not in self.node_idx:
                continue
            idx = self.node_idx[shock.node_id]
            rep = repair_strength[idx]
            eff_severity = shock.severity * (1.0 - 0.62 * rep)
            eff_duration = max(1, int(round(shock.duration_days * (1.0 - 0.45 * rep))))
            end_day = min(T, shock.start_day + eff_duration)
            for d in range(max(0, shock.start_day), end_day):
                shock_cap[d, idx] = min(shock_cap[d, idx], max(0.0, 1.0 - eff_severity))
        return shock_cap

    def make_noise(self, seed: int, num_trials: int, horizon_days: int) -> NoiseBundle:
        rng = np.random.default_rng(seed)
        return NoiseBundle(
            num_trials=num_trials,
            horizon_days=horizon_days,
            edge_noise=rng.random((num_trials, horizon_days, self.num_edges)),
            backup_noise=rng.random((num_trials, horizon_days, self.num_backups)),
            node_fail_noise=rng.random((num_trials, horizon_days, self.num_nodes)),
            fail_duration=rng.integers(2, 5, size=(num_trials, horizon_days, self.num_nodes)),
        )

    def simulate_objective_fast(
        self,
        scenario: Scenario,
        interventions: Optional[Sequence[Intervention]],
        noise: NoiseBundle,
        risk_aversion: float = 0.25,
    ) -> float:
        """Ultra-fast tier-vectorized Monte Carlo evaluation for optimization search."""
        T = scenario.horizon_days
        N = noise.num_trials
        M = self.num_nodes

        _, repair_strength, protect_strength, extra_buffer, active_backups, _ = self._decode_interventions(interventions)
        shock_cap = self._precompute_shocks(scenario, repair_strength)

        max_buf = self.max_buffer + extra_buffer
        buffer = np.broadcast_to(np.minimum(max_buf, self.init_buffer + extra_buffer), (N, M)).copy()
        sec_timer = np.zeros((N, M), dtype=np.int32)
        trial_losses = np.zeros(N, dtype=np.float64)

        overload_row = np.zeros(M, dtype=np.float64)
        active_backup_indices = np.where(active_backups)[0]
        for b_i in active_backup_indices:
            overload_row[int(self.backup_src[b_i])] += 0.28 * self.backup_share[b_i]

        protect_mult = 1.0 - 0.78 * protect_strength
        eff_min_op = self.min_op * (1.0 - 0.35 * protect_strength)
        sec_floor = 0.18 + 0.30 * repair_strength
        amp = scenario.stress_amplification

        for t in range(T):
            cap = np.ones((N, M), dtype=np.float64)
            edge_ok = noise.edge_noise[:, t, :] < self.edge_rel
            sec_timer[sec_timer > 0] -= 1

            for tier_idx, tier_nodes in enumerate(self.tiers):
                K = tier_nodes.size
                if tier_idx == 0:
                    served = np.ones((N, K), dtype=np.float64)
                else:
                    e_idx = self.tier_edges[tier_idx]
                    src_i = self.edge_src[e_idx]
                    dst_pos = self.tier_pos_in_bucket[self.edge_dst[e_idx]]
                    flows = cap[:, src_i] * edge_ok[:, e_idx] * self.edge_share[e_idx]
                    eff_in = np.zeros((N, K), dtype=np.float64)
                    np.add.at(eff_in, (slice(None), dst_pos), flows)

                    if active_backup_indices.size > 0:
                        b_tier = self.tier_backups[tier_idx]
                        b_act = b_tier[active_backups[b_tier]]
                        if b_act.size > 0:
                            b_ok = noise.backup_noise[:, t, b_act] < self.backup_rel[b_act]
                            b_flows = cap[:, self.backup_src[b_act]] * b_ok * self.backup_share[b_act]
                            b_pos = self.tier_pos_in_bucket[self.backup_dst[b_act]]
                            np.add.at(eff_in, (slice(None), b_pos), b_flows)

                    eff_in = np.minimum(1.0, eff_in)
                    deficit = 1.0 - eff_in
                    tbuf = buffer[:, tier_nodes]
                    drawn = np.minimum(tbuf, deficit)
                    tbuf -= drawn
                    healthy = deficit < 1e-6
                    if np.any(healthy):
                        tbuf[healthy] = np.minimum(
                            np.broadcast_to(max_buf[tier_nodes], (N, K))[healthy],
                            tbuf[healthy] + 0.08,
                        )
                    buffer[:, tier_nodes] = tbuf
                    served = eff_in + drawn

                if tier_idx > 0:
                    cliff = served < eff_min_op[tier_nodes]
                    node_cap = np.where(cliff, served * 0.25, served)
                else:
                    node_cap = served

                sc_t = shock_cap[t, tier_nodes]
                if np.any(sc_t < 1.0):
                    node_cap = np.minimum(node_cap, sc_t)

                stress = (1.0 - node_cap) + overload_row[tier_nodes]
                fail_prob = self.base_fail_prob[tier_nodes] * (1.0 + amp * (4.2 * stress + 3.0 * stress * stress))
                fail_prob *= protect_mult[tier_nodes]
                hard = sc_t <= 0.15
                if np.any(hard):
                    fail_prob[:, hard] *= 0.2
                np.clip(fail_prob, 0.0, 0.65, out=fail_prob)

                t_timer = sec_timer[:, tier_nodes]
                newly = (t_timer == 0) & (noise.node_fail_noise[:, t, tier_nodes] < fail_prob)
                if np.any(newly):
                    durs = noise.fail_duration[:, t, tier_nodes]
                    rep_t = repair_strength[tier_nodes]
                    if np.any(rep_t > 0):
                        durs = np.maximum(1, np.round(durs * (1.0 - 0.5 * rep_t)).astype(np.int32))
                    t_timer[newly] = durs[newly]
                    sec_timer[:, tier_nodes] = t_timer

                in_sec = t_timer > 0
                if np.any(in_sec):
                    floors = np.broadcast_to(sec_floor[tier_nodes], (N, K))
                    node_cap[in_sec] = np.minimum(node_cap[in_sec], floors[in_sec])

                np.clip(node_cap, 0.0, 1.0, out=node_cap)
                cap[:, tier_nodes] = node_cap

                if tier_idx < 4:
                    pen_w = self.outage_penalty[tier_nodes]
                    trial_losses += (1.0 - node_cap) @ pen_w
                else:
                    dem_w = self.daily_demand[tier_nodes]
                    trial_losses += (1.0 - node_cap) @ dem_w

        expected_loss = float(np.mean(trial_losses))
        var_95 = float(np.percentile(trial_losses, 95))
        tail = trial_losses[trial_losses >= var_95]
        cvar_95 = float(np.mean(tail)) if tail.size > 0 else var_95
        return expected_loss + risk_aversion * cvar_95

    def simulate_node_probs_fast(self, scenario: Scenario, num_trials: int = 60) -> np.ndarray:
        """Fast tier-vectorized Monte Carlo returning per-node P(min_capacity < 0.5)."""
        T = scenario.horizon_days
        noise = self.make_noise(scenario.seed, num_trials, T)
        N, M = num_trials, self.num_nodes

        repair_strength = np.zeros(M, dtype=np.float64)
        shock_cap = self._precompute_shocks(scenario, repair_strength)
        buffer = np.broadcast_to(self.init_buffer, (N, M)).copy()
        sec_timer = np.zeros((N, M), dtype=np.int32)
        node_min_cap = np.ones((N, M), dtype=np.float64)
        amp = scenario.stress_amplification

        for t in range(T):
            cap = np.ones((N, M), dtype=np.float64)
            edge_ok = noise.edge_noise[:, t, :] < self.edge_rel
            sec_timer[sec_timer > 0] -= 1

            for tier_idx, tier_nodes in enumerate(self.tiers):
                K = tier_nodes.size
                if tier_idx == 0:
                    node_cap = np.ones((N, K), dtype=np.float64)
                else:
                    e_idx = self.tier_edges[tier_idx]
                    flows = cap[:, self.edge_src[e_idx]] * edge_ok[:, e_idx] * self.edge_share[e_idx]
                    eff_in = np.zeros((N, K), dtype=np.float64)
                    np.add.at(eff_in, (slice(None), self.tier_pos_in_bucket[self.edge_dst[e_idx]]), flows)
                    np.minimum(eff_in, 1.0, out=eff_in)
                    deficit = 1.0 - eff_in
                    tbuf = buffer[:, tier_nodes]
                    drawn = np.minimum(tbuf, deficit)
                    tbuf -= drawn
                    healthy = deficit < 1e-6
                    if np.any(healthy):
                        tbuf[healthy] = np.minimum(
                            np.broadcast_to(self.max_buffer[tier_nodes], (N, K))[healthy],
                            tbuf[healthy] + 0.08,
                        )
                    buffer[:, tier_nodes] = tbuf
                    served = eff_in + drawn
                    node_cap = np.where(served < self.min_op[tier_nodes], served * 0.25, served)

                sc_t = shock_cap[t, tier_nodes]
                if np.any(sc_t < 1.0):
                    node_cap = np.minimum(node_cap, sc_t)

                stress = 1.0 - node_cap
                fail_prob = self.base_fail_prob[tier_nodes] * (1.0 + amp * (4.2 * stress + 3.0 * stress * stress))
                hard = sc_t <= 0.15
                if np.any(hard):
                    fail_prob[:, hard] *= 0.2
                np.clip(fail_prob, 0.0, 0.65, out=fail_prob)

                t_timer = sec_timer[:, tier_nodes]
                newly = (t_timer == 0) & (noise.node_fail_noise[:, t, tier_nodes] < fail_prob)
                if np.any(newly):
                    t_timer[newly] = noise.fail_duration[:, t, tier_nodes][newly]
                    sec_timer[:, tier_nodes] = t_timer

                in_sec = t_timer > 0
                if np.any(in_sec):
                    node_cap[in_sec] = np.minimum(node_cap[in_sec], 0.18)

                np.clip(node_cap, 0.0, 1.0, out=node_cap)
                cap[:, tier_nodes] = node_cap
                node_min_cap[:, tier_nodes] = np.minimum(node_min_cap[:, tier_nodes], node_cap)

        return np.mean(node_min_cap < 0.5, axis=0).astype(np.float32)

    def simulate(
        self,
        scenario: Scenario,
        interventions: Optional[Sequence[Intervention]] = None,
        num_trials: int = 400,
        noise: Optional[NoiseBundle] = None,
        include_sample_losses: bool = False,
    ) -> SimulationResult:
        """Run vectorized Monte Carlo simulation and return rich metrics & per-node traces."""
        T = scenario.horizon_days
        if noise is None or noise.num_trials != num_trials or noise.horizon_days != T:
            noise = self.make_noise(scenario.seed, num_trials, T)
        N = noise.num_trials
        M = self.num_nodes

        # Decode interventions
        applied_ids, repair_strength, protect_strength, extra_buffer, active_backups, intervention_cost = (
            self._decode_interventions(interventions)
        )
        shock_cap = self._precompute_shocks(scenario, repair_strength)

        max_buf = self.max_buffer + extra_buffer
        buffer = np.broadcast_to(np.minimum(max_buf, self.init_buffer + extra_buffer), (N, M)).copy()
        sec_timer = np.zeros((N, M), dtype=np.int32)
        ever_secondary = np.zeros((N, M), dtype=bool)

        overload_row = np.zeros(M, dtype=np.float64)
        active_backup_indices = np.where(active_backups)[0]
        for b_i in active_backup_indices:
            overload_row[int(self.backup_src[b_i])] += 0.28 * self.backup_share[b_i]

        protect_mult = 1.0 - 0.78 * protect_strength
        eff_min_op = self.min_op * (1.0 - 0.35 * protect_strength)
        sec_floor = 0.18 + 0.30 * repair_strength
        amp = scenario.stress_amplification

        # Trackers
        trial_losses = np.zeros(N, dtype=np.float64)
        daily_loss_sum = np.zeros(T, dtype=np.float64)
        node_cap_sum = np.zeros((T, M), dtype=np.float64)
        node_min_cap = np.ones((N, M), dtype=np.float64)
        node_loss_sum = np.zeros(M, dtype=np.float64)
        edge_stress_sum = np.zeros(self.num_edges, dtype=np.float64)
        total_demand_fulfilled = np.zeros(N, dtype=np.float64)

        for t in range(T):
            cap = np.ones((N, M), dtype=np.float64)
            edge_ok = noise.edge_noise[:, t, :] < self.edge_rel
            sec_timer[sec_timer > 0] -= 1

            for tier_idx, tier_nodes in enumerate(self.tiers):
                K = tier_nodes.size
                if tier_idx == 0:
                    node_cap = np.ones((N, K), dtype=np.float64)
                else:
                    e_idx = self.tier_edges[tier_idx]
                    src_i = self.edge_src[e_idx]
                    src_avail = cap[:, src_i] * edge_ok[:, e_idx]
                    edge_stress_sum[e_idx] += 1.0 - np.mean(src_avail, axis=0)
                    flows = src_avail * self.edge_share[e_idx]
                    eff_in = np.zeros((N, K), dtype=np.float64)
                    np.add.at(eff_in, (slice(None), self.tier_pos_in_bucket[self.edge_dst[e_idx]]), flows)

                    if active_backup_indices.size > 0:
                        b_tier = self.tier_backups[tier_idx]
                        b_act = b_tier[active_backups[b_tier]]
                        if b_act.size > 0:
                            b_ok = noise.backup_noise[:, t, b_act] < self.backup_rel[b_act]
                            b_flows = cap[:, self.backup_src[b_act]] * b_ok * self.backup_share[b_act]
                            np.add.at(eff_in, (slice(None), self.tier_pos_in_bucket[self.backup_dst[b_act]]), b_flows)

                    np.minimum(eff_in, 1.0, out=eff_in)
                    deficit = 1.0 - eff_in
                    tbuf = buffer[:, tier_nodes]
                    drawn = np.minimum(tbuf, deficit)
                    tbuf -= drawn
                    healthy = deficit < 1e-6
                    if np.any(healthy):
                        tbuf[healthy] = np.minimum(
                            np.broadcast_to(max_buf[tier_nodes], (N, K))[healthy],
                            tbuf[healthy] + 0.08,
                        )
                    buffer[:, tier_nodes] = tbuf
                    served = eff_in + drawn
                    node_cap = np.where(served < eff_min_op[tier_nodes], served * 0.25, served)

                sc_t = shock_cap[t, tier_nodes]
                if np.any(sc_t < 1.0):
                    node_cap = np.minimum(node_cap, sc_t)

                stress = (1.0 - node_cap) + overload_row[tier_nodes]
                fail_prob = self.base_fail_prob[tier_nodes] * (1.0 + amp * (4.2 * stress + 3.0 * stress * stress))
                fail_prob *= protect_mult[tier_nodes]
                hard = sc_t <= 0.15
                if np.any(hard):
                    fail_prob[:, hard] *= 0.2
                np.clip(fail_prob, 0.0, 0.65, out=fail_prob)

                t_timer = sec_timer[:, tier_nodes]
                newly = (t_timer == 0) & (noise.node_fail_noise[:, t, tier_nodes] < fail_prob)
                if np.any(newly):
                    durs = noise.fail_duration[:, t, tier_nodes]
                    rep_t = repair_strength[tier_nodes]
                    if np.any(rep_t > 0):
                        durs = np.maximum(1, np.round(durs * (1.0 - 0.5 * rep_t)).astype(np.int32))
                    t_timer[newly] = durs[newly]
                    sec_timer[:, tier_nodes] = t_timer
                    ever_secondary[:, tier_nodes] |= newly

                in_sec = t_timer > 0
                if np.any(in_sec):
                    floors = np.broadcast_to(sec_floor[tier_nodes], (N, K))
                    node_cap[in_sec] = np.minimum(node_cap[in_sec], floors[in_sec])

                np.clip(node_cap, 0.0, 1.0, out=node_cap)
                cap[:, tier_nodes] = node_cap
                node_cap_sum[t, tier_nodes] = np.mean(node_cap, axis=0)
                node_min_cap[:, tier_nodes] = np.minimum(node_min_cap[:, tier_nodes], node_cap)

                if tier_idx < 4:
                    pen_w = self.outage_penalty[tier_nodes]
                    unavail = 1.0 - node_cap
                    trial_losses += unavail @ pen_w
                    mean_pen = np.mean(unavail, axis=0) * pen_w
                    node_loss_sum[tier_nodes] += mean_pen
                    daily_loss_sum[t] += float(np.sum(mean_pen))
                else:
                    dem_w = self.daily_demand[tier_nodes]
                    unmet = 1.0 - node_cap
                    total_demand_fulfilled += node_cap @ dem_w
                    trial_losses += unmet @ dem_w
                    mean_unmet = np.mean(unmet, axis=0) * dem_w
                    node_loss_sum[tier_nodes] += mean_unmet
                    daily_loss_sum[t] += float(np.sum(mean_unmet))

        # Aggregate metrics
        expected_loss = float(np.mean(trial_losses))
        std_loss = float(np.std(trial_losses))
        var_95 = float(np.percentile(trial_losses, 95))
        tail = trial_losses[trial_losses >= var_95]
        cvar_95 = float(np.mean(tail)) if tail.size > 0 else var_95
        disrupted_counts = np.sum(node_min_cap < 0.5, axis=1)
        expected_disrupted = float(np.mean(disrupted_counts))
        expected_sec = float(np.mean(np.sum(ever_secondary, axis=1)))
        total_demand_horizon = self.total_daily_retail_demand * T
        service_level = float(100.0 * np.mean(total_demand_fulfilled) / max(total_demand_horizon, 1.0))

        metrics = SimulationMetrics(
            num_trials=N,
            horizon_days=T,
            expected_loss_usd=round(expected_loss, 2),
            std_loss_usd=round(std_loss, 2),
            var_95_loss_usd=round(var_95, 2),
            cvar_95_loss_usd=round(cvar_95, 2),
            expected_disrupted_nodes=round(expected_disrupted, 2),
            expected_secondary_failures=round(expected_sec, 2),
            service_level_pct=round(service_level, 2),
            intervention_cost_usd=round(intervention_cost, 2),
            total_cost_usd=round(expected_loss + intervention_cost, 2),
        )

        # Per-node probability of dropping below 50% capacity during horizon
        node_fail_prob = {
            nid: round(float(np.mean(node_min_cap[:, idx] < 0.5)), 4)
            for idx, nid in enumerate(self.node_ids)
        }
        node_mean_min = {
            nid: round(float(np.mean(node_min_cap[:, idx])), 4)
            for idx, nid in enumerate(self.node_ids)
        }
        node_timeline = {
            nid: [round(float(node_cap_sum[t, idx]), 4) for t in range(T)]
            for idx, nid in enumerate(self.node_ids)
        }
        node_loss_map = {
            nid: round(float(node_loss_sum[idx]), 2)
            for idx, nid in enumerate(self.node_ids)
        }
        edge_stress = {
            edge.id: round(float(edge_stress_sum[i] / T), 4)
            for i, edge in enumerate(self.network.edges)
        }
        quantiles = {
            "p10": round(float(np.percentile(trial_losses, 10)), 2),
            "p25": round(float(np.percentile(trial_losses, 25)), 2),
            "p50": round(float(np.percentile(trial_losses, 50)), 2),
            "p75": round(float(np.percentile(trial_losses, 75)), 2),
            "p90": round(float(np.percentile(trial_losses, 90)), 2),
            "p95": round(var_95, 2),
        }

        sample_losses: List[float] = []
        if include_sample_losses:
            sample_losses = [round(float(x), 2) for x in trial_losses[: min(200, N)]]

        return SimulationResult(
            scenario_id=scenario.id,
            metrics=metrics,
            applied_interventions=applied_ids,
            node_failure_prob=node_fail_prob,
            node_mean_min_capacity=node_mean_min,
            node_mean_capacity_timeline=node_timeline,
            node_loss_contribution_usd=node_loss_map,
            edge_stress=edge_stress,
            daily_expected_loss_usd=[round(float(x), 2) for x in daily_loss_sum],
            loss_quantiles_usd=quantiles,
            sample_trial_losses_usd=sample_losses,
        )
