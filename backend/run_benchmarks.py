"""CLI runner for CASCADE supply-chain benchmarks."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.benchmarks import run_full_benchmarks


def main() -> None:
    out_dir = ROOT.parent / "artifacts"
    summary = run_full_benchmarks(out_dir, eval_trials=400, search_trials=160, include_gnn=True)

    print("=" * 88)
    print(f"CASCADE BENCHMARK SUITE  |  {summary['network']['num_nodes']} nodes, {summary['network']['num_edges']} edges, {summary['network']['num_backup_edges']} standby backups")
    print("=" * 88)

    for sc in summary["scenarios"]:
        print(f"\nScenario: {sc['scenario']['name']} (Budget: ${sc['scenario']['budget_usd']:,.0f})")
        print(f"  No Action Expected Loss: ${sc['baseline_no_action']['metrics']['expected_loss_usd']:,.0f} | CVaR95: ${sc['baseline_no_action']['metrics']['cvar_95_loss_usd']:,.0f} | Service: {sc['baseline_no_action']['metrics']['service_level_pct']:.2f}%")
        print(f"  {'Strategy':<25} {'Spent':>10} {'Loss':>12} {'Avoided':>12} {'Avoid%':>8} {'ROI':>6}  Actions")
        print("  " + "-" * 84)
        for st in sc["strategies"]:
            acts = ", ".join(iv["id"] for iv in st["selected_interventions"]) or "none"
            print(
                f"  {st['strategy_name']:<25} ${st['spent_usd']:>9,.0f} ${st['metrics']['expected_loss_usd']:>11,.0f} "
                f"${st['avoided_loss_usd']:>11,.0f} {st['avoided_loss_pct']:>7.1f}% {st['roi']:>5.2f}x  {acts}"
            )
        print(
            f"  --> CASCADE vs Highest Individual Risk: +${sc['optimizer_advantage_over_risk_rank_usd']:,.0f} "
            f"({sc['optimizer_advantage_over_risk_rank_pct']:+.2f}% of baseline loss)"
        )

    print("\n" + "=" * 88)
    print("S04 BUDGET SWEEP (Avoided Loss $)")
    print("-" * 88)
    for row in summary["s04_budget_sweep"]:
        print(
            f"  Budget ${row['budget_usd']:>7,.0f} | Risk-Rank: ${row['risk_rank_avoided_usd']:>10,.0f} | "
            f"Centrality: ${row['centrality_avoided_usd']:>10,.0f} | CASCADE: ${row['cascade_opt_avoided_usd']:>10,.0f} | "
            f"Delta: +${row['advantage_over_risk_usd']:,.0f}"
        )

    if summary["gnn_benchmark"]:
        g = summary["gnn_benchmark"]
        print("\n" + "=" * 88)
        print("GRAPH ML (4-Layer Directed Message-Passing GNN) vs BASELINES (Held-out Episodes)")
        print("-" * 88)
        print(f"  Train/Test Episodes: {g['train_episodes']} / {g['test_episodes']} | Avg GNN Inference: {g['gnn_inference_ms']:.3f} ms/episode")
        print(f"  GNN        MAE: {g['gnn_mae']:.4f} | RMSE: {g['gnn_rmse']:.4f} | R^2: {g['gnn_spearman_proxy_r2']:.4f}")
        print(f"  Node MLP   MAE: {g['mlp_mae']:.4f} | RMSE: {g['mlp_rmse']:.4f}")
        print(f"  Structural MAE: {g['structural_mae']:.4f}")

    print(f"\nSaved full JSON/CSV results to: {out_dir}")


if __name__ == "__main__":
    main()
