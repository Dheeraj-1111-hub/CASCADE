"""Reproducible benchmark harness producing audit-ready JSON & CSV evidence."""

from __future__ import annotations

import csv
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List

from .graph_builder import build_supply_chain_network, get_default_scenarios
from .optimizer import RecoveryOptimizer
from .risk_model import save_gnn_checkpoint, train_and_benchmark_gnn
from .simulator import CascadeSimulator


def run_full_benchmarks(
    output_dir: Path,
    eval_trials: int = 400,
    search_trials: int = 160,
    include_gnn: bool = True,
) -> Dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    network = build_supply_chain_network()
    simulator = CascadeSimulator(network)
    optimizer = RecoveryOptimizer(network, simulator)
    scenarios = get_default_scenarios()

    scenario_reports: List[Dict[str, Any]] = []
    csv_rows: List[Dict[str, Any]] = []

    for sc in scenarios:
        print(f"[benchmark] running scenario: {sc.id} ...", flush=True)
        comp = optimizer.compare_strategies(sc, eval_trials=eval_trials, search_trials=search_trials)
        scenario_reports.append(comp.model_dump())

        all_strats = [comp.baseline_no_action] + comp.strategies
        for st in all_strats:
            csv_rows.append(
                {
                    "scenario_id": sc.id,
                    "scenario_name": sc.name,
                    "budget_usd": sc.budget_usd,
                    "strategy": st.strategy_name,
                    "spent_usd": st.spent_usd,
                    "expected_loss_usd": st.metrics.expected_loss_usd,
                    "cvar_95_loss_usd": st.metrics.cvar_95_loss_usd,
                    "service_level_pct": st.metrics.service_level_pct,
                    "disrupted_nodes": st.metrics.expected_disrupted_nodes,
                    "avoided_loss_usd": st.avoided_loss_usd,
                    "avoided_loss_pct": st.avoided_loss_pct,
                    "net_benefit_usd": st.net_benefit_usd,
                    "roi": st.roi,
                    "runtime_ms": st.runtime_ms,
                    "interventions": "; ".join(iv.id for iv in st.selected_interventions),
                }
            )

    # Budget sweep on flagship S04 Fire Outage scenario
    s04 = scenarios[0]
    budget_sweep: List[Dict[str, Any]] = []
    for budget in (100_000.0, 140_000.0, 180_000.0, 240_000.0, 300_000.0):
        print(f"[benchmark] running budget sweep: ${budget:,.0f} ...", flush=True)
        sc_b = s04.model_copy(update={"id": f"s04_budget_{int(budget)}", "budget_usd": budget})
        comp_b = optimizer.compare_strategies(sc_b, eval_trials=300, search_trials=120)
        by_name = {s.strategy_name: s for s in comp_b.strategies}
        budget_sweep.append(
            {
                "budget_usd": budget,
                "no_action_loss_usd": comp_b.baseline_no_action.metrics.expected_loss_usd,
                "random_avoided_usd": by_name["Random Feasible"].avoided_loss_usd,
                "centrality_avoided_usd": by_name["Highest Centrality"].avoided_loss_usd,
                "risk_rank_avoided_usd": by_name["Highest Individual Risk"].avoided_loss_usd,
                "cascade_opt_avoided_usd": by_name["CASCADE Optimizer"].avoided_loss_usd,
                "advantage_over_risk_usd": comp_b.optimizer_advantage_over_risk_rank_usd,
            }
        )

    gnn_report: Dict[str, Any] | None = None
    if include_gnn:
        print("[benchmark] training & evaluating 4-layer GNN vs baselines ...", flush=True)
        gnn_model, bench = train_and_benchmark_gnn(network)
        save_gnn_checkpoint(gnn_model, output_dir / "cascade_gnn.pt")
        gnn_report = asdict(bench)

    summary = {
        "network": {
            "name": network.name,
            "num_nodes": len(network.nodes),
            "num_edges": len(network.edges),
            "num_backup_edges": len(network.backup_edges),
            "tier_counts": {
                "supplier": sum(1 for n in network.nodes if n.tier.value == "supplier"),
                "factory": sum(1 for n in network.nodes if n.tier.value == "factory"),
                "warehouse": sum(1 for n in network.nodes if n.tier.value == "warehouse"),
                "dc": sum(1 for n in network.nodes if n.tier.value == "dc"),
                "retail": sum(1 for n in network.nodes if n.tier.value == "retail"),
            },
        },
        "eval_trials": eval_trials,
        "search_trials": search_trials,
        "scenarios": scenario_reports,
        "s04_budget_sweep": budget_sweep,
        "gnn_benchmark": gnn_report,
    }

    (output_dir / "benchmark_results.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    csv_path = output_dir / "benchmark_summary.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(csv_rows[0].keys()))
        writer.writeheader()
        writer.writerows(csv_rows)

    return summary
