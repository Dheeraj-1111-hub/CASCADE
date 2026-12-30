import { useEffect, useMemo, useState } from "react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from "recharts";
import {
  SlidersHorizontal,
  Sparkles,
  Wrench,
  Shield,
  PackagePlus,
  Route,
  CheckCircle2,
  Circle,
  Loader2,
  RotateCcw,
} from "lucide-react";
import type {
  HistogramBin,
  Intervention,
  InterventionType,
  OptimizationComparison,
  Scenario,
  SimulationResult,
} from "../types";
import { fmtUsd, fmtPct } from "../lib/api";

interface StrategyLabProps {
  scenario: Scenario;
  comparison: OptimizationComparison;
  candidateInterventions: Intervention[];
  lossHistogram: HistogramBin[];
  customSim: SimulationResult | null;
  customSelectedIds: Set<string> | null;
  isBusy: boolean;
  onReoptimize: (budget: number, riskAversion: number, stressAmp: number) => void;
  onToggleCustomIntervention: (iv: Intervention) => void;
  onResetCustom: () => void;
}

const TYPE_META: Record<
  InterventionType,
  { icon: typeof Wrench; color: string; bg: string; label: string }
> = {
  repair: { icon: Wrench, color: "text-cyan-300", bg: "bg-cyan-500/15 border-cyan-500/35", label: "Repair" },
  protect: { icon: Shield, color: "text-emerald-300", bg: "bg-emerald-500/15 border-emerald-500/35", label: "Protect" },
  buffer: { icon: PackagePlus, color: "text-amber-300", bg: "bg-amber-500/15 border-amber-500/35", label: "Buffer" },
  reroute: { icon: Route, color: "text-sky-300", bg: "bg-sky-500/15 border-sky-500/35", label: "Reroute" },
};

export function StrategyLab({
  scenario,
  comparison,
  candidateInterventions,
  lossHistogram,
  customSim,
  customSelectedIds,
  isBusy,
  onReoptimize,
  onToggleCustomIntervention,
  onResetCustom,
}: StrategyLabProps) {
  const [budget, setBudget] = useState(scenario.budget_usd);
  const [riskAversion, setRiskAversion] = useState(0.25);
  const [stressAmp, setStressAmp] = useState(scenario.stress_amplification);

  useEffect(() => {
    setBudget(scenario.budget_usd);
    setStressAmp(scenario.stress_amplification);
  }, [scenario.id, scenario.budget_usd, scenario.stress_amplification]);

  const byName = useMemo(() => {
    const m: Record<string, (typeof comparison.strategies)[number]> = {};
    for (const s of comparison.strategies) m[s.strategy_name] = s;
    return m;
  }, [comparison]);

  const optStrategy = byName["CASCADE Optimizer"];
  const riskStrategy = byName["Highest Individual Risk"];

  const activeSet = useMemo(() => {
    if (customSelectedIds) return customSelectedIds;
    return new Set(optStrategy?.selected_interventions.map((i) => i.id) ?? []);
  }, [customSelectedIds, optStrategy]);

  const customSpent = useMemo(
    () => candidateInterventions.filter((i) => activeSet.has(i.id)).reduce((a, b) => a + b.cost_usd, 0),
    [candidateInterventions, activeSet]
  );

  const dailyChart = useMemo(() => {
    const base = comparison.baseline_no_action.daily_expected_loss_usd;
    const risk = riskStrategy?.daily_expected_loss_usd ?? [];
    const opt = optStrategy?.daily_expected_loss_usd ?? [];
    const cust = customSim?.daily_expected_loss_usd ?? [];
    return base.map((val, d) => ({
      day: `D${d}`,
      noAction: Math.round(val),
      riskRank: Math.round(risk[d] ?? val),
      cascade: Math.round(opt[d] ?? val),
      ...(customSim ? { custom: Math.round(cust[d] ?? val) } : {}),
    }));
  }, [comparison, riskStrategy, optStrategy, customSim]);

  const allRows = [comparison.baseline_no_action, ...comparison.strategies];

  return (
    <div className="space-y-4 pb-6">
      {/* Control strip */}
      <div className="glass-panel rounded-xl p-4 flex flex-wrap items-end gap-5">
        <div className="flex items-center gap-2 text-xs font-semibold text-slate-200 min-w-[150px]">
          <SlidersHorizontal className="w-4 h-4 text-cyan-400" />
          What-If Controls
        </div>

        <label className="flex-1 min-w-[170px]">
          <div className="flex justify-between text-[11px] mb-1">
            <span className="text-slate-400">Recovery Budget</span>
            <span className="font-mono text-cyan-300 font-semibold">{fmtUsd(budget)}</span>
          </div>
          <input
            type="range"
            min={80000}
            max={340000}
            step={10000}
            value={budget}
            onChange={(e) => setBudget(Number(e.target.value))}
            className="w-full accent-cyan-400"
          />
        </label>

        <label className="flex-1 min-w-[150px]">
          <div className="flex justify-between text-[11px] mb-1">
            <span className="text-slate-400">CVaR95 Risk Aversion</span>
            <span className="font-mono text-emerald-300 font-semibold">{riskAversion.toFixed(2)}</span>
          </div>
          <input
            type="range"
            min={0}
            max={0.6}
            step={0.05}
            value={riskAversion}
            onChange={(e) => setRiskAversion(Number(e.target.value))}
            className="w-full accent-emerald-400"
          />
        </label>

        <label className="flex-1 min-w-[150px]">
          <div className="flex justify-between text-[11px] mb-1">
            <span className="text-slate-400">Contagion Stress</span>
            <span className="font-mono text-amber-300 font-semibold">{stressAmp.toFixed(2)}×</span>
          </div>
          <input
            type="range"
            min={0.6}
            max={2.2}
            step={0.05}
            value={stressAmp}
            onChange={(e) => setStressAmp(Number(e.target.value))}
            className="w-full accent-amber-400"
          />
        </label>

        <button
          disabled={isBusy}
          onClick={() => onReoptimize(budget, riskAversion, stressAmp)}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold bg-white text-slate-950 hover:bg-slate-200 disabled:opacity-50 transition"
        >
          {isBusy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
          Recalculate Plans
        </button>
      </div>

      {/* Strategy comparison table */}
      <div className="glass-panel rounded-xl overflow-hidden">
        <div className="px-4 py-3 border-b border-white/[0.06] flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-slate-100">Plan Comparison</h3>
            <p className="text-[11px] text-slate-500">
              Every approach tested fairly with the same {fmtUsd(comparison.scenario.budget_usd)} budget and identical random trials.
            </p>
          </div>
          <div className="text-right">
            <div className="text-[10px] uppercase tracking-wider text-slate-400">CASCADE vs. Risk-Rank</div>
            <div
              className={`font-mono text-sm font-bold ${
                comparison.optimizer_advantage_over_risk_rank_usd >= 0 ? "text-emerald-400" : "text-amber-300"
              }`}
            >
              {comparison.optimizer_advantage_over_risk_rank_usd >= 0 ? "+" : ""}
              {fmtUsd(comparison.optimizer_advantage_over_risk_rank_usd)} (
              {comparison.optimizer_advantage_over_risk_rank_pct >= 0 ? "+" : ""}
              {comparison.optimizer_advantage_over_risk_rank_pct.toFixed(2)}%)
            </div>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="bg-[#05080f] text-[10.5px] uppercase tracking-wider text-slate-500 border-b border-white/[0.06]">
                <th className="text-left px-4 py-2.5 font-medium">Strategy</th>
                <th className="text-right px-3 py-2.5 font-medium">Spent</th>
                <th className="text-right px-3 py-2.5 font-medium">Expected Loss</th>
                <th className="text-right px-3 py-2.5 font-medium">Tail CVaR95</th>
                <th className="text-right px-3 py-2.5 font-medium">Service</th>
                <th className="text-right px-3 py-2.5 font-medium">Avoided Loss</th>
                <th className="text-right px-3 py-2.5 font-medium">ROI</th>
                <th className="text-left px-4 py-2.5 font-medium">Selected Portfolio</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {allRows.map((row) => {
                const isOpt = row.strategy_name === "CASCADE Optimizer";
                const isBase = row.strategy_name === "No Action";
                return (
                  <tr
                    key={row.strategy_name}
                    className={
                      isOpt
                        ? "bg-emerald-500/8 hover:bg-emerald-500/12"
                        : isBase
                        ? "bg-rose-500/5 hover:bg-rose-500/8"
                        : "hover:bg-slate-800/35"
                    }
                  >
                    <td className="px-4 py-2.5 font-medium whitespace-nowrap">
                      <span className={isOpt ? "text-emerald-300 font-semibold" : isBase ? "text-rose-300" : "text-slate-200"}>
                        {row.strategy_name}
                      </span>
                      {isOpt && (
                        <span className="ml-2 text-[9.5px] px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 font-mono">
                          RECOMMENDED
                        </span>
                      )}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono tabular-nums text-slate-300">
                      {fmtUsd(row.spent_usd)}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono tabular-nums text-slate-100 font-medium">
                      {fmtUsd(row.metrics.expected_loss_usd)}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono tabular-nums text-slate-400">
                      {fmtUsd(row.metrics.cvar_95_loss_usd)}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono tabular-nums text-slate-200">
                      {fmtPct(row.metrics.service_level_pct, 2)}
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono tabular-nums">
                      <span className={row.avoided_loss_usd > 0 ? "text-emerald-400 font-semibold" : "text-slate-500"}>
                        {fmtUsd(row.avoided_loss_usd)} ({row.avoided_loss_pct.toFixed(1)}%)
                      </span>
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono tabular-nums text-cyan-300">
                      {row.spent_usd > 0 ? `${row.roi.toFixed(2)}x` : "—"}
                    </td>
                    <td className="px-4 py-2.5">
                      <div className="flex flex-wrap gap-1 max-w-md">
                        {row.selected_interventions.length === 0 ? (
                          <span className="text-slate-500">—</span>
                        ) : (
                          row.selected_interventions.map((iv) => {
                            const m = TYPE_META[iv.type];
                            return (
                              <span
                                key={iv.id}
                                className={`text-[10px] font-mono px-1.5 py-0.5 rounded border ${m.bg} ${m.color}`}
                              >
                                {iv.label}
                              </span>
                            );
                          })
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Charts row */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <div className="glass-panel rounded-xl p-4">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h4 className="text-sm font-semibold text-slate-100">Daily Expected Loss Trajectory</h4>
              <p className="text-[11px] text-slate-400">
                14-day cascade escalation: No Action vs. Risk-Rank vs. CASCADE Optimizer
              </p>
            </div>
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={dailyChart} margin={{ top: 8, right: 12, left: 6, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.09)" />
                <XAxis dataKey="day" tick={{ fill: "#94a3b8", fontSize: 11 }} />
                <YAxis
                  tick={{ fill: "#94a3b8", fontSize: 11 }}
                  tickFormatter={(v) => `$${Math.round(v / 1000)}k`}
                />
                <Tooltip
                  formatter={(v: number) => fmtUsd(v)}
                  contentStyle={{ backgroundColor: "#0f172a", border: "1px solid rgba(148,163,184,0.22)", borderRadius: 8, fontSize: 11.5 }}
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Area type="monotone" dataKey="noAction" name="No Action" stroke="#f43f5e" fill="#f43f5e" fillOpacity={0.14} strokeWidth={2} />
                <Area type="monotone" dataKey="riskRank" name="Highest Individual Risk" stroke="#f59e0b" fill="#f59e0b" fillOpacity={0.07} strokeWidth={1.8} strokeDasharray="5 4" />
                <Area type="monotone" dataKey="cascade" name="CASCADE Optimizer" stroke="#10b981" fill="#10b981" fillOpacity={0.16} strokeWidth={2.2} />
                {customSim && (
                  <Area type="monotone" dataKey="custom" name="Custom Portfolio" stroke="#38bdf8" fill="#38bdf8" fillOpacity={0.08} strokeWidth={2} />
                )}
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="glass-panel rounded-xl p-4">
          <div className="mb-3">
            <h4 className="text-sm font-semibold text-slate-100">Monte Carlo Loss Distribution</h4>
            <p className="text-[11px] text-slate-400">
              How CASCADE compresses both expected loss and extreme tail risk across trials
            </p>
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={lossHistogram} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.09)" />
                <XAxis dataKey="label" tick={{ fill: "#94a3b8", fontSize: 9.5 }} interval={2} />
                <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} />
                <Tooltip
                  contentStyle={{ backgroundColor: "#0f172a", border: "1px solid rgba(148,163,184,0.22)", borderRadius: 8, fontSize: 11.5 }}
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="no_action" name="No Action Trials" fill="#f43f5e" fillOpacity={0.68} radius={[3, 3, 0, 0]} />
                <Bar dataKey="cascade" name="CASCADE Trials" fill="#10b981" fillOpacity={0.82} radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Interactive candidate portfolio editor */}
      <div className="glass-panel rounded-xl p-4">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <div>
            <h4 className="text-sm font-semibold text-slate-100">Interactive Portfolio Sandbox</h4>
            <p className="text-[11px] text-slate-400">
              Toggle any intervention below to test custom counterfactual combinations against the simulator.
            </p>
          </div>
          <div className="flex items-center gap-3">
            <span className={`font-mono text-xs px-2.5 py-1 rounded-md border ${
              customSpent <= scenario.budget_usd
                ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                : "border-rose-500/40 bg-rose-500/15 text-rose-300"
            }`}>
              Portfolio Cost: {fmtUsd(customSpent)} / {fmtUsd(scenario.budget_usd)}
            </span>
            {customSelectedIds && (
              <button
                onClick={onResetCustom}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs border border-slate-700 text-slate-300 hover:bg-slate-800"
              >
                <RotateCcw className="w-3 h-3" /> Reset to Optimal
              </button>
            )}
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-2">
          {candidateInterventions.map((iv) => {
            const active = activeSet.has(iv.id);
            const meta = TYPE_META[iv.type];
            const Icon = meta.icon;
            return (
              <button
                key={iv.id}
                onClick={() => onToggleCustomIntervention(iv)}
                className={`text-left rounded-lg p-2.5 border transition-all flex items-start gap-2.5 ${
                  active
                    ? "bg-slate-800/85 border-cyan-500/45 shadow-sm"
                    : "bg-slate-900/50 border-slate-800/80 hover:border-slate-700"
                }`}
              >
                {active ? (
                  <CheckCircle2 className="w-4 h-4 text-cyan-400 shrink-0 mt-0.5" />
                ) : (
                  <Circle className="w-4 h-4 text-slate-600 shrink-0 mt-0.5" />
                )}
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-100 truncate">
                      <Icon className={`w-3.5 h-3.5 shrink-0 ${meta.color}`} />
                      {iv.label}
                    </span>
                    <span className="font-mono text-[11px] text-slate-300 shrink-0">
                      {fmtUsd(iv.cost_usd, true)}
                    </span>
                  </div>
                  <p className="text-[10.5px] text-slate-400 mt-0.5 line-clamp-2 leading-snug">
                    {iv.description}
                  </p>
                </div>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
