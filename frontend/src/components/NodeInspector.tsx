import { useEffect, useState } from "react";
import { X, Flame, RotateCcw, Shield, Wrench, PackagePlus, Save, ChevronDown, ChevronUp } from "lucide-react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
import type { Intervention, NodeSpec, Scenario, SimulationResult } from "../types";
import { fmtUsd, riskColor } from "../lib/api";

interface NodeInspectorProps {
  node: NodeSpec;
  scenario: Scenario;
  baselineSim: SimulationResult;
  optimizedSim: SimulationResult;
  selectedInterventions: Intervention[];
  gnnProb?: number;
  onClose: () => void;
  onToggleShock: (nodeId: string, currentlyShocked: boolean) => void;
  onSaveNodePatch: (
    nodeId: string,
    patch: Partial<{ daily_demand_usd: number; outage_penalty_usd: number; buffer_days: number; repair_cost_usd: number; protect_cost_usd: number }>
  ) => void;
}

export function NodeInspector({
  node,
  scenario,
  baselineSim,
  optimizedSim,
  selectedInterventions,
  onClose,
  onToggleShock,
  onSaveNodePatch,
}: NodeInspectorProps) {
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [bufVal, setBufVal] = useState(String(node.buffer_days));
  const [demVal, setDemVal] = useState(String(node.tier_index === 4 ? node.daily_demand_usd : node.outage_penalty_usd));
  const [repVal, setRepVal] = useState(String(node.repair_cost_usd));
  const [protVal, setProtVal] = useState(String(node.protect_cost_usd));

  useEffect(() => {
    setBufVal(String(node.buffer_days));
    setDemVal(String(node.tier_index === 4 ? node.daily_demand_usd : node.outage_penalty_usd));
    setRepVal(String(node.repair_cost_usd));
    setProtVal(String(node.protect_cost_usd));
    setShowAdvanced(false);
  }, [node.id, node.buffer_days, node.daily_demand_usd, node.outage_penalty_usd, node.repair_cost_usd, node.protect_cost_usd, node.tier_index]);

  const isShocked = scenario.shocks.some((s) => s.node_id === node.id);
  const baseP = baselineSim.node_failure_prob[node.id] ?? 0;
  const optP = optimizedSim.node_failure_prob[node.id] ?? 0;

  const baseTimeline = baselineSim.node_mean_capacity_timeline[node.id] ?? [];
  const optTimeline = optimizedSim.node_mean_capacity_timeline[node.id] ?? [];
  const chartData = baseTimeline.map((val, day) => ({
    day: `Day ${day + 1}`,
    withoutFix: Math.round(val * 100),
    withCascade: Math.round((optTimeline[day] ?? val) * 100),
  }));

  const nodeActions = selectedInterventions.filter(
    (iv) => iv.target_id === node.id || iv.source_id === node.id || iv.dest_id === node.id
  );

  return (
    <aside className="w-[310px] shrink-0 bg-[#080c14] rounded-2xl p-5 flex flex-col gap-4 overflow-y-auto h-full border border-white/[0.08]">
      {/* Header */}
      <div className="flex items-start justify-between gap-2">
        <div>
          <span className="font-mono text-xs text-slate-400">{node.id} · {node.region}</span>
          <h3 className="text-base font-semibold text-slate-50 mt-0.5 leading-snug">{node.name}</h3>
        </div>
        <button
          onClick={onClose}
          className="p-1.5 rounded-lg text-slate-500 hover:text-slate-100 hover:bg-white/[0.06] transition"
          aria-label="Close inspector"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Plain-English status comparison */}
      <div className="rounded-xl bg-[#04070d] border border-white/[0.06] p-3.5 space-y-2.5">
        <div className="text-xs text-slate-400">Chance of dropping below half capacity</div>
        <div className="flex items-baseline justify-between">
          <div>
            <div className="text-[11px] text-slate-500">Without fix</div>
            <div className="font-mono text-2xl font-semibold tabular-nums" style={{ color: riskColor(baseP) }}>
              {Math.round(baseP * 100)}%
            </div>
          </div>
          <span className="text-slate-600 text-lg">→</span>
          <div className="text-right">
            <div className="text-[11px] text-slate-500">With CASCADE</div>
            <div className="font-mono text-2xl font-semibold tabular-nums" style={{ color: riskColor(optP) }}>
              {Math.round(optP * 100)}%
            </div>
          </div>
        </div>
      </div>

      {/* Simple Break / Restore CTA */}
      <button
        onClick={() => onToggleShock(node.id, isShocked)}
        className={`w-full inline-flex items-center justify-center gap-2 py-2.5 px-3 rounded-xl text-xs font-medium transition border ${
          isShocked
            ? "bg-white/[0.05] border-white/[0.12] text-slate-200 hover:bg-white/[0.09]"
            : "bg-rose-500/12 border-rose-500/30 text-rose-300 hover:bg-rose-500/20"
        }`}
      >
        {isShocked ? (
          <>
            <RotateCcw className="w-3.5 h-3.5" /> Restore this location
          </>
        ) : (
          <>
            <Flame className="w-3.5 h-3.5" /> Simulate failure here
          </>
        )}
      </button>

      {/* Active plan on this location */}
      {nodeActions.length > 0 && (
        <div className="space-y-2">
          <div className="text-[11px] font-medium text-slate-400">Planned actions here</div>
          {nodeActions.map((iv) => (
            <div key={iv.id} className="rounded-xl bg-emerald-500/[0.07] border border-emerald-500/20 p-3 text-xs">
              <div className="flex items-center justify-between font-medium text-emerald-200">
                <span className="inline-flex items-center gap-1.5">
                  {iv.type === "repair" && <Wrench className="w-3.5 h-3.5 text-sky-400" />}
                  {iv.type === "protect" && <Shield className="w-3.5 h-3.5 text-emerald-400" />}
                  {iv.type === "buffer" && <PackagePlus className="w-3.5 h-3.5 text-amber-400" />}
                  {iv.label}
                </span>
                <span className="font-mono text-slate-300">{fmtUsd(iv.cost_usd, true)}</span>
              </div>
              <p className="text-[11px] text-slate-400 mt-1 leading-relaxed">{iv.description}</p>
            </div>
          ))}
        </div>
      )}

      {/* Clean recovery curve */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-medium text-slate-400">14-day output recovery</span>
          <div className="flex items-center gap-2.5 text-[10px]">
            <span className="text-rose-400">Without</span>
            <span className="text-emerald-400">CASCADE</span>
          </div>
        </div>
        <div className="h-36 w-full rounded-xl bg-[#04070d] border border-white/[0.05] p-2">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={chartData} margin={{ top: 4, right: 4, left: -26, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
              <XAxis dataKey="day" hide />
              <YAxis domain={[0, 100]} tick={{ fill: "#64748b", fontSize: 10 }} axisLine={false} tickLine={false} />
              <Tooltip
                formatter={(v: number) => `${v}%`}
                contentStyle={{
                  backgroundColor: "#0a0f18",
                  border: "1px solid rgba(255,255,255,0.12)",
                  borderRadius: 10,
                  fontSize: 11,
                }}
              />
              <Area type="monotone" dataKey="withoutFix" name="Without fix" stroke="#f43f5e" fill="#f43f5e" fillOpacity={0.12} strokeWidth={1.8} />
              <Area type="monotone" dataKey="withCascade" name="With CASCADE" stroke="#10b981" fill="#10b981" fillOpacity={0.14} strokeWidth={2} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Collapsible advanced edit section */}
      <div className="border-t border-white/[0.06] pt-3 mt-auto">
        <button
          onClick={() => setShowAdvanced((v) => !v)}
          className="w-full flex items-center justify-between text-xs text-slate-400 hover:text-slate-100 py-1 transition"
        >
          <span>Adjust settings &amp; costs</span>
          {showAdvanced ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
        </button>

        {showAdvanced && (
          <div className="mt-3 space-y-2.5 text-xs">
            <label className="block">
              <span className="text-slate-500">Backup stock (days)</span>
              <input
                type="number"
                step="0.1"
                value={bufVal}
                onChange={(e) => setBufVal(e.target.value)}
                className="w-full mt-1 rounded-lg bg-[#04070d] border border-white/[0.1] px-2.5 py-1.5 font-mono text-slate-100"
              />
            </label>
            <label className="block">
              <span className="text-slate-500">
                {node.tier_index === 4 ? "Daily sales ($)" : "Daily downtime cost ($)"}
              </span>
              <input
                type="number"
                step="1000"
                value={demVal}
                onChange={(e) => setDemVal(e.target.value)}
                className="w-full mt-1 rounded-lg bg-[#04070d] border border-white/[0.1] px-2.5 py-1.5 font-mono text-slate-100"
              />
            </label>
            <div className="grid grid-cols-2 gap-2">
              <label className="block">
                <span className="text-slate-500">Repair ($)</span>
                <input
                  type="number"
                  step="5000"
                  value={repVal}
                  onChange={(e) => setRepVal(e.target.value)}
                  className="w-full mt-1 rounded-lg bg-[#04070d] border border-white/[0.1] px-2.5 py-1.5 font-mono text-slate-100"
                />
              </label>
              <label className="block">
                <span className="text-slate-500">Protect ($)</span>
                <input
                  type="number"
                  step="2000"
                  value={protVal}
                  onChange={(e) => setProtVal(e.target.value)}
                  className="w-full mt-1 rounded-lg bg-[#04070d] border border-white/[0.1] px-2.5 py-1.5 font-mono text-slate-100"
                />
              </label>
            </div>
            <button
              onClick={() => {
                const patch =
                  node.tier_index === 4
                    ? {
                        buffer_days: Number(bufVal),
                        daily_demand_usd: Number(demVal),
                        repair_cost_usd: Number(repVal),
                        protect_cost_usd: Number(protVal),
                      }
                    : {
                        buffer_days: Number(bufVal),
                        outage_penalty_usd: Number(demVal),
                        repair_cost_usd: Number(repVal),
                        protect_cost_usd: Number(protVal),
                      };
                onSaveNodePatch(node.id, patch);
                setShowAdvanced(false);
              }}
              className="w-full inline-flex items-center justify-center gap-1.5 py-2 rounded-lg bg-white text-slate-950 font-semibold hover:bg-slate-200 transition"
            >
              <Save className="w-3.5 h-3.5" /> Save &amp; Recalculate
            </button>
          </div>
        )}
      </div>
    </aside>
  );
}
