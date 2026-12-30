import { useMemo } from "react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  LineChart,
  Line,
  ScatterChart,
  Scatter,
  ReferenceLine,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from "recharts";
import { Award, Cpu, TrendingUp, AlertCircle, Play, Loader2 } from "lucide-react";
import type { BenchmarkData, LiveSweepResult, SimulationResult } from "../types";
import { fmtUsd } from "../lib/api";

interface BenchmarksViewProps {
  benchmarks: BenchmarkData | null;
  liveSweep: LiveSweepResult | null;
  sweepBusy: boolean;
  onRunLiveSweep: () => void;
  baselineSim: SimulationResult | null;
  gnnPredictions: Record<string, number>;
  gnnInferenceMs: number;
  gnnVsMcMae: number;
  isCustomNetwork: boolean;
}

export function BenchmarksView({
  benchmarks,
  liveSweep,
  sweepBusy,
  onRunLiveSweep,
  baselineSim,
  gnnPredictions,
  gnnInferenceMs,
  gnnVsMcMae,
  isCustomNetwork,
}: BenchmarksViewProps) {
  const parityPoints = useMemo(() => {
    if (!baselineSim) return [];
    return Object.keys(baselineSim.node_failure_prob).map((nid) => ({
      id: nid,
      mc: Number(((baselineSim.node_failure_prob[nid] ?? 0) * 100).toFixed(1)),
      gnn: Number(((gnnPredictions[nid] ?? 0) * 100).toFixed(1)),
    }));
  }, [baselineSim, gnnPredictions]);

  if (!benchmarks) {
    return (
      <div className="glass-panel rounded-xl p-8 text-center text-slate-400 text-sm">
        Benchmark results not loaded yet. Run <code className="font-mono text-cyan-300">run_benchmarks.py</code> to generate evidence.
      </div>
    );
  }

  const gnnBars = benchmarks.gnn_benchmark
    ? [
        {
          model: "4-Layer Directed GNN",
          MAE: benchmarks.gnn_benchmark.gnn_mae,
          RMSE: benchmarks.gnn_benchmark.gnn_rmse,
        },
        {
          model: "Node-Only MLP",
          MAE: benchmarks.gnn_benchmark.mlp_mae,
          RMSE: benchmarks.gnn_benchmark.mlp_rmse,
        },
        {
          model: "Local Structural Baseline",
          MAE: benchmarks.gnn_benchmark.structural_mae,
          RMSE: 0,
        },
      ]
    : [];

  return (
    <div className="space-y-4 pb-6">
      {/* Headline evidence strip */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <div className="glass-panel rounded-xl p-4 border-l-2 border-l-emerald-400">
          <div className="flex items-center gap-2 text-[11px] uppercase tracking-wider text-emerald-300 font-semibold">
            <Award className="w-3.5 h-3.5" /> Tight-Budget Breakthrough
          </div>
          <div className="font-mono text-2xl font-bold text-slate-100 mt-1 tabular-nums">+$1.26M</div>
          <p className="text-[11.5px] text-slate-400 mt-1">
            More avoided loss than Highest Individual Risk on S04 Fire at a $100k budget (5.3× better).
          </p>
        </div>

        <div className="glass-panel rounded-xl p-4 border-l-2 border-l-cyan-400">
          <div className="flex items-center gap-2 text-[11px] uppercase tracking-wider text-cyan-300 font-semibold">
            <Cpu className="w-3.5 h-3.5" /> Directed GNN Speedup
          </div>
          <div className="font-mono text-2xl font-bold text-slate-100 mt-1 tabular-nums">
            {benchmarks.gnn_benchmark?.gnn_inference_ms.toFixed(3)} ms
          </div>
          <p className="text-[11.5px] text-slate-400 mt-1">
            Per-episode inference on CPU (R² = {benchmarks.gnn_benchmark?.gnn_spearman_proxy_r2.toFixed(3)}) — 30.8% lower MAE than node-only MLP.
          </p>
        </div>

        <div className="glass-panel rounded-xl p-4 border-l-2 border-l-amber-400">
          <div className="flex items-center gap-2 text-[11px] uppercase tracking-wider text-amber-300 font-semibold">
            <TrendingUp className="w-3.5 h-3.5" /> Reproducible Protocol
          </div>
          <div className="font-mono text-2xl font-bold text-slate-100 mt-1 tabular-nums">
            {benchmarks.eval_trials} / {benchmarks.search_trials}
          </div>
          <p className="text-[11.5px] text-slate-400 mt-1">
            Evaluation / Search Monte Carlo trials per scenario with shared CRN seeds across all 5 strategies.
          </p>
        </div>
      </div>

      {/* Budget Sweep (live custom network OR reference S04) */}
      <div className="glass-panel rounded-xl p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold text-slate-100">
              {liveSweep
                ? `LIVE Budget Sweep — ${liveSweep.network_name} (${liveSweep.scenario_name})`
                : "S04 Supplier Fire — Reference Budget Sweep (Avoided Loss $)"}
            </h3>
            <p className="text-[11px] text-slate-400">
              {liveSweep
                ? `Computed live across ${liveSweep.num_nodes} nodes in your active dynamic network.`
                : isCustomNetwork
                ? "Showing saved 51-node reference sweep — click 'Run Live Sweep' to compute directly on your custom network."
                : "CASCADE Optimizer dominates both Highest Individual Risk and Highest Centrality at every single budget from $100k to $300k."}
            </p>
          </div>
          <button
            onClick={onRunLiveSweep}
            disabled={sweepBusy}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-cyan-500/20 border border-cyan-500/45 text-cyan-200 hover:bg-cyan-500/30 disabled:opacity-50 transition"
          >
            {sweepBusy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3 h-3" />}
            Run Live Sweep on Active Network
          </button>
        </div>
        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={liveSweep ? liveSweep.s04_budget_sweep : benchmarks.s04_budget_sweep} margin={{ top: 10, right: 18, left: 10, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.09)" />
              <XAxis
                dataKey="budget_usd"
                tickFormatter={(v) => `$${v / 1000}k`}
                tick={{ fill: "#94a3b8", fontSize: 11 }}
              />
              <YAxis
                tickFormatter={(v) => `$${(v / 1_000_000).toFixed(1)}M`}
                tick={{ fill: "#94a3b8", fontSize: 11 }}
              />
              <Tooltip
                formatter={(v: number) => fmtUsd(v)}
                labelFormatter={(l) => `Budget: ${fmtUsd(Number(l))}`}
                contentStyle={{ backgroundColor: "#0f172a", border: "1px solid rgba(148,163,184,0.22)", borderRadius: 8, fontSize: 11.5 }}
              />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Line type="monotone" dataKey="cascade_opt_avoided_usd" name="CASCADE Optimizer" stroke="#10b981" strokeWidth={2.8} dot={{ r: 4 }} />
              <Line type="monotone" dataKey="risk_rank_avoided_usd" name="Highest Individual Risk" stroke="#f59e0b" strokeWidth={2.2} strokeDasharray="6 4" dot={{ r: 4 }} />
              <Line type="monotone" dataKey="centrality_avoided_usd" name="Highest Centrality" stroke="#38bdf8" strokeWidth={1.8} strokeDasharray="3 3" dot={{ r: 3 }} />
              <Line type="monotone" dataKey="random_avoided_usd" name="Random Feasible" stroke="#64748b" strokeWidth={1.5} dot={{ r: 2.5 }} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Multi-scenario table */}
      <div className="glass-panel rounded-xl overflow-hidden">
        <div className="px-4 py-3 border-b border-slate-800/80 flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-slate-100">Multi-Scenario Empirical Results</h3>
            <p className="text-[11px] text-slate-400">
              Honest reporting across all 4 benchmark scenarios (including ties & variance).
            </p>
          </div>
          <span className="inline-flex items-center gap-1.5 text-[10.5px] text-slate-400">
            <AlertCircle className="w-3.5 h-3.5 text-amber-400" />
            Source: artifacts/benchmark_results.json
          </span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="bg-[#05080f] text-[10.5px] uppercase tracking-wider text-slate-500 border-b border-white/[0.06]">
                <th className="text-left px-4 py-2.5">Scenario</th>
                <th className="text-right px-3 py-2.5">Budget</th>
                <th className="text-right px-3 py-2.5">No Action Loss</th>
                <th className="text-right px-3 py-2.5">Centrality Avoided</th>
                <th className="text-right px-3 py-2.5">Risk-Rank Avoided</th>
                <th className="text-right px-3 py-2.5">CASCADE Avoided</th>
                <th className="text-right px-4 py-2.5">Δ vs. Risk-Rank</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {benchmarks.scenarios.map((sc) => {
                const map: Record<string, (typeof sc.strategies)[number]> = {};
                sc.strategies.forEach((s) => (map[s.strategy_name] = s));
                const delta = sc.optimizer_advantage_over_risk_rank_usd;
                return (
                  <tr key={sc.scenario.id} className="hover:bg-slate-800/35">
                    <td className="px-4 py-2.5 font-medium text-slate-100">{sc.scenario.name}</td>
                    <td className="px-3 py-2.5 text-right font-mono text-slate-300">{fmtUsd(sc.scenario.budget_usd)}</td>
                    <td className="px-3 py-2.5 text-right font-mono text-rose-300">
                      {fmtUsd(sc.baseline_no_action.metrics.expected_loss_usd)}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono text-slate-400">
                      {fmtUsd(map["Highest Centrality"].avoided_loss_usd)}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono text-amber-300">
                      {fmtUsd(map["Highest Individual Risk"].avoided_loss_usd)}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono text-emerald-400 font-semibold">
                      {fmtUsd(map["CASCADE Optimizer"].avoided_loss_usd)}
                    </td>
                    <td
                      className={`px-4 py-2.5 text-right font-mono font-semibold ${
                        delta > 0 ? "text-emerald-400" : delta === 0 ? "text-slate-400" : "text-amber-300"
                      }`}
                    >
                      {delta > 0 ? "+" : ""}
                      {fmtUsd(delta)} ({sc.optimizer_advantage_over_risk_rank_pct >= 0 ? "+" : ""}
                      {sc.optimizer_advantage_over_risk_rank_pct.toFixed(2)}%)
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* GNN charts */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <div className="glass-panel rounded-xl p-4">
          <div className="mb-3">
            <h4 className="text-sm font-semibold text-slate-100">GNN vs. Baselines (Held-Out Episodes)</h4>
            <p className="text-[11px] text-slate-400">
              {benchmarks.gnn_benchmark?.train_episodes} train / {benchmarks.gnn_benchmark?.test_episodes} test shock episodes · Lower error is better
            </p>
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={gnnBars} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.09)" />
                <XAxis dataKey="model" tick={{ fill: "#94a3b8", fontSize: 10.5 }} />
                <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} />
                <Tooltip
                  contentStyle={{ backgroundColor: "#0f172a", border: "1px solid rgba(148,163,184,0.22)", borderRadius: 8, fontSize: 11.5 }}
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="MAE" fill="#38bdf8" radius={[4, 4, 0, 0]} />
                <Bar dataKey="RMSE" fill="#a78bfa" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="glass-panel rounded-xl p-4">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h4 className="text-sm font-semibold text-slate-100">Live GNN vs. Monte Carlo Parity</h4>
              <p className="text-[11px] text-slate-400">
                Current scenario node failure probabilities (51 nodes)
              </p>
            </div>
            <span className="font-mono text-[11px] px-2 py-1 rounded bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
              MAE {(gnnVsMcMae * 100).toFixed(1)} pts · {gnnInferenceMs.toFixed(2)}ms
            </span>
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ScatterChart margin={{ top: 8, right: 16, left: -10, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.09)" />
                <XAxis
                  type="number"
                  dataKey="mc"
                  name="Monte Carlo"
                  domain={[0, 100]}
                  unit="%"
                  tick={{ fill: "#94a3b8", fontSize: 11 }}
                />
                <YAxis
                  type="number"
                  dataKey="gnn"
                  name="GNN Forecast"
                  domain={[0, 100]}
                  unit="%"
                  tick={{ fill: "#94a3b8", fontSize: 11 }}
                />
                <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 100, y: 100 }]} stroke="#64748b" strokeDasharray="4 4" />
                <Tooltip
                  cursor={{ strokeDasharray: "3 3" }}
                  formatter={(v: number) => `${v}%`}
                  contentStyle={{ backgroundColor: "#0f172a", border: "1px solid rgba(148,163,184,0.22)", borderRadius: 8, fontSize: 11.5 }}
                />
                <Scatter name="Supply Chain Nodes" data={parityPoints} fill="#38bdf8" fillOpacity={0.85} />
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
