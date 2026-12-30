import { Handle, Position, type NodeProps, type Node } from "@xyflow/react";
import { Shield, Wrench, PackagePlus, Flame } from "lucide-react";
import type { NodeSpec, InterventionType } from "../types";
import { riskColor } from "../lib/api";

export interface SupplyNodeData extends Record<string, unknown> {
  spec: NodeSpec;
  failProb: number;
  baseFailProb: number;
  deltaProb: number;
  viewMode: "no_action" | "cascade" | "delta";
  isShocked: boolean;
  isSelected: boolean;
  actions: InterventionType[];
  gnnProb?: number;
}

export type SupplyFlowNode = Node<SupplyNodeData, "supplyNode">;

export function SupplyNode({ data }: NodeProps<SupplyFlowNode>) {
  const { spec, failProb, deltaProb, viewMode, isShocked, isSelected, actions } = data;
  const probPct = Math.round(failProb * 100);

  let accent = riskColor(failProb);
  let metricLabel = `${probPct}%`;
  let bg = "#0a0f18";
  let border = "rgba(255,255,255,0.09)";

  if (viewMode === "delta") {
    const dPct = Math.round(deltaProb * 100);
    if (dPct <= -15) {
      accent = "#10b981";
      bg = "rgba(6, 78, 59, 0.28)";
      border = "rgba(16, 185, 129, 0.48)";
    } else if (dPct <= -5) {
      accent = "#34d399";
      bg = "rgba(6, 78, 59, 0.14)";
      border = "rgba(52, 211, 153, 0.30)";
    } else if (dPct >= 5) {
      accent = "#f43f5e";
      bg = "rgba(136, 19, 55, 0.22)";
      border = "rgba(244, 63, 94, 0.40)";
    } else {
      accent = "#64748b";
      bg = "#080c14";
      border = "rgba(255,255,255,0.06)";
    }
    metricLabel = dPct === 0 ? "—" : `${dPct > 0 ? "+" : ""}${dPct}%`;
  } else if (isShocked) {
    bg = "rgba(136, 19, 55, 0.32)";
    border = "rgba(244, 63, 94, 0.72)";
  } else if (failProb >= 0.65) {
    bg = "rgba(127, 29, 29, 0.22)";
    border = "rgba(244, 63, 94, 0.42)";
  } else if (failProb >= 0.35) {
    bg = "rgba(120, 53, 15, 0.16)";
    border = "rgba(245, 158, 11, 0.32)";
  } else if (actions.length > 0) {
    bg = "rgba(6, 78, 59, 0.18)";
    border = "rgba(16, 185, 129, 0.42)";
  }

  if (isSelected) {
    border = "#f8fafc";
  }

  return (
    <div
      className={`relative rounded-xl px-3 py-2 w-[124px] transition-all duration-200 cursor-pointer select-none ${
        isShocked ? "shock-pulse" : ""
      }`}
      style={{
        background: bg,
        border: `1px solid ${border}`,
        boxShadow: isSelected
          ? "0 0 0 2px rgba(248, 250, 252, 0.22), 0 10px 28px rgba(0,0,0,0.65)"
          : "0 4px 16px rgba(0, 0, 0, 0.45)",
      }}
    >
      {spec.tier_index > 0 && (
        <Handle
          type="target"
          position={Position.Left}
          className="!w-1.5 !h-1.5 !bg-slate-600 !border-0"
        />
      )}

      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 min-w-0">
          {isShocked ? (
            <Flame className="w-3 h-3 text-rose-400 shrink-0" />
          ) : (
            <span
              className="w-2 h-2 rounded-full shrink-0"
              style={{ backgroundColor: accent }}
            />
          )}
          <span className="font-mono text-[11.5px] font-semibold text-slate-100 tracking-tight">
            {spec.id}
          </span>
        </div>
        <span
          className="font-mono text-[10.5px] font-medium tabular-nums"
          style={{ color: accent }}
        >
          {metricLabel}
        </span>
      </div>

      {/* Action badges — clean minimal dots */}
      {actions.length > 0 && (
        <div className="flex items-center gap-1 absolute -top-2 right-1.5">
          {actions.includes("repair") && (
            <span title="Repaired" className="w-4 h-4 rounded-full bg-sky-400 text-slate-950 flex items-center justify-center shadow">
              <Wrench className="w-2.5 h-2.5" />
            </span>
          )}
          {actions.includes("protect") && (
            <span title="Protected" className="w-4 h-4 rounded-full bg-emerald-400 text-slate-950 flex items-center justify-center shadow">
              <Shield className="w-2.5 h-2.5" />
            </span>
          )}
          {actions.includes("buffer") && (
            <span title="Extra Stock Added" className="w-4 h-4 rounded-full bg-amber-400 text-slate-950 flex items-center justify-center shadow">
              <PackagePlus className="w-2.5 h-2.5" />
            </span>
          )}
        </div>
      )}

      {spec.tier_index < 4 && (
        <Handle
          type="source"
          position={Position.Right}
          className="!w-1.5 !h-1.5 !bg-slate-600 !border-0"
        />
      )}
    </div>
  );
}
