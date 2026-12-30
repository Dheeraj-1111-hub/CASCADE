import { Database, Trash2, ArrowRight, Cpu, Layers, ShieldCheck, Network, FileText } from "lucide-react";
import type { RunSummary } from "../types";
import { fmtUsd } from "../lib/api";

interface HistoryViewProps {
  runs: RunSummary[];
  onDeleteRun: (id: number) => void;
  onExportCurrent: () => void;
}

const ARCH_STEPS = [
  {
    icon: FileText,
    title: "Incident Intake",
    sub: "Structured Parser / Adaption Labs Adapter",
    color: "text-amber-300 border-amber-500/30 bg-amber-500/10",
  },
  {
    icon: Network,
    title: "Dependency Graph",
    sub: "NetworkX · 51 Nodes · 94 Primary + 18 Backups",
    color: "text-sky-300 border-sky-500/30 bg-sky-500/10",
  },
  {
    icon: Cpu,
    title: "Directed GNN Risk",
    sub: "PyTorch 4-Layer Message Passing · 0.21ms",
    color: "text-purple-300 border-purple-500/30 bg-purple-500/10",
  },
  {
    icon: Layers,
    title: "Monte Carlo Engine",
    sub: "Vectorized NumPy · Buffers · Contagion · CRN",
    color: "text-rose-300 border-rose-500/30 bg-rose-500/10",
  },
  {
    icon: ShieldCheck,
    title: "Recovery Optimizer",
    sub: "Marginal-Gain Greedy + 1-Swap · CVaR95",
    color: "text-emerald-300 border-emerald-500/30 bg-emerald-500/10",
  },
];

export function HistoryView({ runs, onDeleteRun, onExportCurrent }: HistoryViewProps) {
  return (
    <div className="space-y-4 pb-6">
      {/* Architecture pipeline card */}
      <div className="glass-panel rounded-xl p-4">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
          <div>
            <h3 className="text-sm font-semibold text-slate-100">CASCADE System Architecture</h3>
            <p className="text-[11px] text-slate-400">
              End-to-end deterministic simulation & optimization pipeline (LLM translates text; mathematical engine computes every decision).
            </p>
          </div>
          <button
            onClick={onExportCurrent}
            className="px-3 py-1.5 rounded-lg text-xs font-medium border border-cyan-500/35 bg-cyan-500/10 text-cyan-300 hover:bg-cyan-500/20 transition"
          >
            Export Active Report (JSON)
          </button>
        </div>

        <div className="flex flex-col lg:flex-row items-stretch lg:items-center gap-2">
          {ARCH_STEPS.map((step, idx) => {
            const Icon = step.icon;
            return (
              <div key={step.title} className="flex items-center flex-1 gap-2">
                <div className={`flex-1 rounded-lg p-3 border ${step.color}`}>
                  <div className="flex items-center gap-2 text-xs font-semibold">
                    <Icon className="w-4 h-4 shrink-0" />
                    {step.title}
                  </div>
                  <div className="text-[10.5px] text-slate-300/85 mt-1 leading-snug">{step.sub}</div>
                </div>
                {idx < ARCH_STEPS.length - 1 && (
                  <ArrowRight className="w-4 h-4 text-slate-600 hidden lg:block shrink-0" />
                )}
              </div>
            );
          })}
        </div>

        <div className="mt-3 rounded-lg bg-slate-900/70 border border-slate-800 px-3 py-2 text-[11px] text-slate-400">
          <span className="font-semibold text-cyan-300">Adaption Labs Readiness:</span>{" "}
          The <code className="font-mono text-slate-300">incident_parser.py</code> adapter exposes a clean hook for{" "}
          <code className="font-mono text-slate-300">ADAPTION_API_KEY</code> &amp;{" "}
          <code className="font-mono text-slate-300">ADAPTION_ENDPOINT</code>. Credits are preserved while the deterministic extractor handles structured parsing locally.
        </div>
      </div>

      {/* SQLite Run History */}
      <div className="glass-panel rounded-xl overflow-hidden">
        <div className="px-4 py-3 border-b border-slate-800/80 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Database className="w-4 h-4 text-cyan-400" />
            <div>
              <h3 className="text-sm font-semibold text-slate-100">Persisted Optimization Runs (SQLite)</h3>
              <p className="text-[11px] text-slate-400">{runs.length} recorded run(s) stored in cascade_runs.db</p>
            </div>
          </div>
        </div>

        {runs.length === 0 ? (
          <div className="p-8 text-center text-xs text-slate-500">
            No runs saved yet. Optimize a scenario to record it here.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="bg-[#05080f] text-[10.5px] uppercase tracking-wider text-slate-500 border-b border-white/[0.06]">
                  <th className="text-left px-4 py-2.5">#</th>
                  <th className="text-left px-3 py-2.5">Scenario</th>
                  <th className="text-right px-3 py-2.5">Budget</th>
                  <th className="text-right px-3 py-2.5">Avoided Loss</th>
                  <th className="text-right px-3 py-2.5">Δ vs. Risk-Rank</th>
                  <th className="text-right px-3 py-2.5">Service</th>
                  <th className="text-right px-3 py-2.5">ROI</th>
                  <th className="text-left px-3 py-2.5">Timestamp (UTC)</th>
                  <th className="px-3 py-2.5"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {runs.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-800/35">
                    <td className="px-4 py-2.5 font-mono text-slate-500">#{r.id}</td>
                    <td className="px-3 py-2.5 font-medium text-slate-100">{r.scenario_name}</td>
                    <td className="px-3 py-2.5 text-right font-mono text-slate-300">{fmtUsd(r.budget_usd)}</td>
                    <td className="px-3 py-2.5 text-right font-mono text-emerald-400 font-semibold">
                      {fmtUsd(r.avoided_loss_usd)} ({r.avoided_loss_pct.toFixed(1)}%)
                    </td>
                    <td className={`px-3 py-2.5 text-right font-mono ${r.risk_rank_advantage_usd >= 0 ? "text-emerald-300" : "text-amber-300"}`}>
                      {r.risk_rank_advantage_usd >= 0 ? "+" : ""}
                      {fmtUsd(r.risk_rank_advantage_usd)}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono text-slate-200">{r.service_level_pct.toFixed(1)}%</td>
                    <td className="px-3 py-2.5 text-right font-mono text-cyan-300">{r.roi.toFixed(2)}x</td>
                    <td className="px-3 py-2.5 font-mono text-[10.5px] text-slate-500">
                      {new Date(r.created_at).toLocaleString("en-GB", { hour12: false })}
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      <button
                        onClick={() => onDeleteRun(r.id)}
                        className="p-1 rounded text-slate-500 hover:text-rose-400 hover:bg-rose-500/10 transition"
                        title="Delete run"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
