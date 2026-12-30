import { useMemo } from "react";
import {
  ReactFlow,
  Background,
  Controls,
  type Edge,
  BackgroundVariant,
  MarkerType,
} from "@xyflow/react";
import { ShieldCheck, Flame, ArrowDownRight } from "lucide-react";
import type {
  Intervention,
  InterventionType,
  Scenario,
  SimulationResult,
  SupplyChainNetwork,
} from "../types";
import { SupplyNode, type SupplyFlowNode } from "./SupplyNode";

const nodeTypes = { supplyNode: SupplyNode };

const TIER_X = [0, 260, 520, 780, 1040];

interface ResilienceGraphProps {
  network: SupplyChainNetwork;
  tierLabels: string[];
  scenario: Scenario;
  baselineSim: SimulationResult;
  optimizedSim: SimulationResult;
  selectedInterventions: Intervention[];
  gnnPredictions: Record<string, number>;
  viewMode: "no_action" | "cascade" | "delta";
  onChangeViewMode: (mode: "no_action" | "cascade" | "delta") => void;
  selectedNodeId: string | null;
  onSelectNode: (id: string) => void;
}

export function ResilienceGraph({
  network,
  tierLabels,
  scenario,
  baselineSim,
  optimizedSim,
  selectedInterventions,
  gnnPredictions,
  viewMode,
  onChangeViewMode,
  selectedNodeId,
  onSelectNode,
}: ResilienceGraphProps) {
  const tierColumns = useMemo(() => {
    const counts = [0, 0, 0, 0, 0];
    for (const n of network.nodes) counts[n.tier_index] = (counts[n.tier_index] || 0) + 1;
    return [0, 1, 2, 3, 4].map((i) => ({
      label: tierLabels[i] || `Tier ${i + 1}`,
      count: counts[i],
      x: TIER_X[i],
    }));
  }, [network.nodes, tierLabels]);

  const shockedSet = useMemo(() => new Set(scenario.shocks.map((s) => s.node_id)), [scenario.shocks]);

  const actionsByNode = useMemo(() => {
    const map: Record<string, InterventionType[]> = {};
    for (const iv of selectedInterventions) {
      if (iv.type === "reroute") continue;
      if (!map[iv.target_id]) map[iv.target_id] = [];
      map[iv.target_id].push(iv.type);
    }
    return map;
  }, [selectedInterventions]);

  const activeBackupIds = useMemo(
    () => new Set(selectedInterventions.filter((i) => i.type === "reroute").map((i) => i.target_id)),
    [selectedInterventions]
  );

  const flowNodes: SupplyFlowNode[] = useMemo(() => {
    const byTier: Record<number, typeof network.nodes> = { 0: [], 1: [], 2: [], 3: [], 4: [] };
    for (const n of network.nodes) byTier[n.tier_index].push(n);

    const out: SupplyFlowNode[] = [];
    const totalHeight = 920;
    for (let t = 0; t < 5; t++) {
      const list = byTier[t].slice().sort((a, b) => a.id.localeCompare(b.id));
      const x = tierColumns[t].x;
      const step = list.length > 1 ? totalHeight / (list.length - 1) : 0;
      const startY = list.length > 1 ? 0 : totalHeight / 2;

      list.forEach((spec, idx) => {
        const y = startY + idx * step;
        const baseP = baselineSim.node_failure_prob[spec.id] ?? 0;
        const optP = optimizedSim.node_failure_prob[spec.id] ?? 0;
        const shownP = viewMode === "no_action" ? baseP : optP;

        out.push({
          id: spec.id,
          type: "supplyNode",
          position: { x, y },
          data: {
            spec,
            failProb: shownP,
            baseFailProb: baseP,
            deltaProb: optP - baseP,
            viewMode,
            isShocked: shockedSet.has(spec.id),
            isSelected: selectedNodeId === spec.id,
            actions: viewMode === "no_action" ? [] : actionsByNode[spec.id] ?? [],
            gnnProb: gnnPredictions[spec.id],
          },
        });
      });
    }
    return out;
  }, [network.nodes, tierColumns, baselineSim, optimizedSim, viewMode, shockedSet, selectedNodeId, actionsByNode, gnnPredictions]);

  const flowEdges: Edge[] = useMemo(() => {
    const sim = viewMode === "no_action" ? baselineSim : optimizedSim;
    const edges: Edge[] = network.edges.map((e) => {
      const stress = sim.edge_stress[e.id] ?? 0;
      const isCritical = stress >= 0.38;
      const isElevated = stress >= 0.18;
      const touched = selectedNodeId && (e.source === selectedNodeId || e.target === selectedNodeId);

      return {
        id: e.id,
        source: e.source,
        target: e.target,
        type: "default",
        animated: viewMode !== "delta" && isCritical,
        style: {
          stroke: touched
            ? "#e2e8f0"
            : isCritical
            ? "#f43f5e"
            : isElevated
            ? "#f59e0b"
            : "rgba(148,163,184,0.16)",
          strokeWidth: touched ? 2 : isCritical ? 1.9 : isElevated ? 1.3 : 0.9,
          opacity: touched ? 0.95 : isCritical ? 0.8 : isElevated ? 0.52 : viewMode === "delta" ? 0.14 : 0.25,
        },
      };
    });

    if (viewMode !== "no_action") {
      for (const b of network.backup_edges) {
        if (activeBackupIds.has(b.id)) {
          edges.push({
            id: b.id,
            source: b.source,
            target: b.target,
            type: "default",
            animated: true,
            className: "backup-edge-animated",
            markerEnd: { type: MarkerType.ArrowClosed, color: "#38bdf8", width: 12, height: 12 },
            style: {
              stroke: "#38bdf8",
              strokeWidth: 2.3,
              strokeDasharray: "6 5",
              opacity: 0.95,
            },
          });
        }
      }
    }
    return edges;
  }, [network.edges, network.backup_edges, baselineSim, optimizedSim, viewMode, activeBackupIds, selectedNodeId]);

  return (
    <div className="relative h-full w-full rounded-2xl overflow-hidden border border-white/[0.07] bg-[#04070d]">
      {/* Clean top toggle bar */}
      <div className="absolute top-3.5 left-3.5 right-3.5 z-20 flex flex-wrap items-center justify-between gap-2 pointer-events-none">
        <div className="pointer-events-auto inline-flex items-center gap-0.5 p-1 rounded-xl bg-[#0a0f18]/95 border border-white/[0.09] shadow-2xl">
          <button
            onClick={() => onChangeViewMode("no_action")}
            className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-medium transition-all ${
              viewMode === "no_action"
                ? "bg-rose-500/20 text-rose-300"
                : "text-slate-400 hover:text-slate-100"
            }`}
          >
            <Flame className="w-3.5 h-3.5" />
            Without Fix
          </button>
          <button
            onClick={() => onChangeViewMode("cascade")}
            className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-medium transition-all ${
              viewMode === "cascade"
                ? "bg-emerald-500/20 text-emerald-300"
                : "text-slate-400 hover:text-slate-100"
            }`}
          >
            <ShieldCheck className="w-3.5 h-3.5" />
            With CASCADE
          </button>
          <button
            onClick={() => onChangeViewMode("delta")}
            className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-medium transition-all ${
              viewMode === "delta"
                ? "bg-white/10 text-slate-100"
                : "text-slate-400 hover:text-slate-100"
            }`}
          >
            <ArrowDownRight className="w-3.5 h-3.5" />
            Risk Reduced
          </button>
        </div>

        {/* Calm tier strip */}
        <div className="pointer-events-auto hidden xl:flex items-center gap-3 px-3.5 py-1.5 rounded-xl bg-[#0a0f18]/90 border border-white/[0.07] text-[11px] text-slate-400">
          {tierColumns.map((c, idx) => (
            <span key={c.label} className="inline-flex items-center gap-1">
              <span className="text-slate-200 font-medium">{c.label}</span>
              <span className="text-slate-500">({c.count})</span>
              {idx < tierColumns.length - 1 && <span className="text-slate-700 ml-2">→</span>}
            </span>
          ))}
        </div>
      </div>

      {/* Minimal bottom legend */}
      <div className="absolute bottom-3.5 left-3.5 z-20 flex items-center gap-4 px-3.5 py-1.5 rounded-xl bg-[#0a0f18]/90 border border-white/[0.07] text-[11px] text-slate-400 pointer-events-auto">
        <span className="inline-flex items-center gap-1.5">
          <span className="w-2 h-2 rounded-full bg-emerald-500" /> Safe
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-2 h-2 rounded-full bg-amber-500" /> At risk
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-2 h-2 rounded-full bg-rose-500" /> Likely outage
        </span>
        <span className="inline-flex items-center gap-1.5 text-sky-300">
          <span className="w-3.5 border-t-2 border-dashed border-sky-400" /> Backup route
        </span>
        <span className="text-slate-500 hidden sm:inline">Click any location to inspect</span>
      </div>

      <ReactFlow
        nodes={flowNodes}
        edges={flowEdges}
        nodeTypes={nodeTypes}
        onNodeClick={(_, node) => onSelectNode(node.id)}
        fitView
        fitViewOptions={{ padding: 0.16 }}
        minZoom={0.35}
        maxZoom={1.7}
        proOptions={{ hideAttribution: true }}
        nodesDraggable={false}
        nodesConnectable={false}
      >
        <Background variant={BackgroundVariant.Dots} gap={28} size={0.8} color="rgba(255,255,255,0.06)" />
        <Controls position="bottom-right" showInteractive={false} />
      </ReactFlow>
    </div>
  );
}
