import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  BarChart3,
  Download,
  FlaskConical,
  History,
  Loader2,
  Network,
  Play,
  Plus,
  RotateCcw,
  Shield,
  ShieldCheck,
  PackagePlus,
  Route,
  Wrench,
  X,
} from "lucide-react";
import { api, fmtPct, fmtUsd } from "./lib/api";
import type {
  BenchmarkData,
  Intervention,
  LiveSweepResult,
  NetworkMeta,
  NetworkSnapshot,
  OptimizePayload,
  RunSummary,
  Scenario,
  SimulationResult,
  StructuredIncidentEvent,
  SupplyChainNetwork,
} from "./types";
import { ResilienceGraph } from "./components/ResilienceGraph";
import { NodeInspector } from "./components/NodeInspector";
import { StrategyLab } from "./components/StrategyLab";
import { BenchmarksView } from "./components/BenchmarksView";
import { HistoryView } from "./components/HistoryView";
import { SituationBuilderModal } from "./components/SituationBuilderModal";

type TabId = "canvas" | "strategy" | "benchmarks" | "history";

export function App() {
  const [tab, setTab] = useState<TabId>("canvas");
  const [network, setNetwork] = useState<SupplyChainNetwork | null>(null);
  const [networkMeta, setNetworkMeta] = useState<NetworkMeta | null>(null);
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [activeScenario, setActiveScenario] = useState<Scenario | null>(null);
  const [payload, setPayload] = useState<OptimizePayload | null>(null);
  const [benchmarks, setBenchmarks] = useState<BenchmarkData | null>(null);
  const [liveSweep, setLiveSweep] = useState<LiveSweepResult | null>(null);
  const [sweepBusy, setSweepBusy] = useState(false);
  const [runs, setRuns] = useState<RunSummary[]>([]);

  const [builderOpen, setBuilderOpen] = useState(false);
  const [viewMode, setViewMode] = useState<"no_action" | "cascade" | "delta">("cascade");
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);

  const [incidentText, setIncidentText] = useState("");
  const [parsedEvent, setParsedEvent] = useState<StructuredIncidentEvent | null>(null);
  const [parsing, setParsing] = useState(false);

  const [customSelectedIds, setCustomSelectedIds] = useState<Set<string> | null>(null);
  const [customSim, setCustomSim] = useState<SimulationResult | null>(null);

  const [loadingInit, setLoadingInit] = useState(true);
  const [optimizing, setOptimizing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const runOptimization = useCallback(
    async (sc: Scenario, opts?: { riskAversion?: number; save?: boolean }) => {
      setOptimizing(true);
      setError(null);
      setCustomSelectedIds(null);
      setCustomSim(null);
      try {
        const res = await api.optimize(sc, {
          eval_trials: 320,
          search_trials: 140,
          risk_aversion: opts?.riskAversion ?? 0.25,
          save_to_history: opts?.save ?? true,
        });
        setPayload(res);
        setActiveScenario(res.comparison.scenario);
        const runRes = await api.listRuns();
        setRuns(runRes.runs);
      } catch (e) {
        setError(e instanceof Error ? e.message : "Could not run analysis");
      } finally {
        setOptimizing(false);
      }
    },
    []
  );

  const applySnapshot = useCallback(
    async (snap: NetworkSnapshot) => {
      setNetwork(snap.network);
      setNetworkMeta(snap.meta);
      setScenarios(snap.scenarios);
      setLiveSweep(null);
      setParsedEvent(null);
      const first = snap.scenarios[0];
      setActiveScenario(first);
      setSelectedNodeId(first?.shocks[0]?.node_id ?? null);
      if (first) await runOptimization(first, { save: true });
      setTab("canvas");
    },
    [runOptimization]
  );

  useEffect(() => {
    let alive = true;
    async function boot() {
      try {
        const [netData, benchData, runData] = await Promise.all([
          api.getNetwork(),
          api.getBenchmarks().catch(() => null),
          api.listRuns().catch(() => ({ runs: [] })),
        ]);
        if (!alive) return;
        setNetwork(netData.network);
        setNetworkMeta(netData.meta);
        setScenarios(netData.scenarios);
        setBenchmarks(benchData);
        setRuns(runData.runs);
        const first = netData.scenarios[0];
        setActiveScenario(first);
        await runOptimization(first, { save: true });
      } catch (e) {
        if (!alive) return;
        setError(e instanceof Error ? e.message : "Failed to connect to CASCADE backend");
      } finally {
        if (alive) setLoadingInit(false);
      }
    }
    boot();
    return () => {
      alive = false;
    };
  }, [runOptimization]);

  const optStrategy = useMemo(
    () => payload?.comparison.strategies.find((s) => s.strategy_name === "CASCADE Optimizer") ?? null,
    [payload]
  );

  const selectedNode = useMemo(() => {
    if (!network || !selectedNodeId) return null;
    return network.nodes.find((n) => n.id === selectedNodeId) ?? null;
  }, [network, selectedNodeId]);

  const handleSelectScenario = (sc: Scenario) => {
    setActiveScenario(sc);
    setSelectedNodeId(null);
    setParsedEvent(null);
    setLiveSweep(null);
    runOptimization(sc, { save: true });
  };

  const handleResetDefault = async () => {
    setOptimizing(true);
    try {
      const snap = await api.resetNetwork();
      await applySnapshot(snap);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to reset network");
      setOptimizing(false);
    }
  };

  const handleParseIncident = async () => {
    if (!incidentText.trim()) return;
    setParsing(true);
    setError(null);
    try {
      const res = await api.parseIncident(incidentText);
      setParsedEvent(res.event);
      if (res.shocks.length > 0 && activeScenario) {
        const customSc: Scenario = {
          ...activeScenario,
          id: `incident_${Date.now()}`,
          name: `${res.event.event_type.replace(/_/g, " ")} (${res.event.affected_node_ids.join(", ")})`,
          description: res.event.raw_text,
          shocks: res.shocks,
        };
        setActiveScenario(customSc);
        setSelectedNodeId(res.shocks[0].node_id);
        await runOptimization(customSc, { save: true });
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not understand that incident");
    } finally {
      setParsing(false);
    }
  };

  const handleToggleShock = async (nodeId: string, currentlyShocked: boolean) => {
    if (!activeScenario) return;
    const nextShocks = currentlyShocked
      ? activeScenario.shocks.filter((s) => s.node_id !== nodeId)
      : [
          ...activeScenario.shocks,
          { node_id: nodeId, severity: 0.95, start_day: 0, duration_days: 7, reason: "manual_trigger" },
        ];
    const nextSc: Scenario = {
      ...activeScenario,
      id: `custom_${Date.now()}`,
      name: nextShocks.length
        ? `Failure at ${nextShocks.map((s) => s.node_id).join(" + ")}`
        : "Normal Operations",
      shocks: nextShocks,
    };
    setActiveScenario(nextSc);
    await runOptimization(nextSc, { save: true });
  };

  const handleSaveNodePatch = async (
    nodeId: string,
    patch: Partial<{
      daily_demand_usd: number;
      outage_penalty_usd: number;
      buffer_days: number;
      repair_cost_usd: number;
      protect_cost_usd: number;
    }>
  ) => {
    if (!activeScenario) return;
    setOptimizing(true);
    setError(null);
    try {
      const snap = await api.updateNode(nodeId, patch);
      setNetwork(snap.network);
      setNetworkMeta(snap.meta);
      setLiveSweep(null);
      await runOptimization(activeScenario, { save: true });
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to save changes");
      setOptimizing(false);
    }
  };

  const handleReoptimize = async (budget: number, riskAversion: number, stressAmp: number) => {
    if (!activeScenario) return;
    const nextSc: Scenario = { ...activeScenario, budget_usd: budget, stress_amplification: stressAmp };
    setActiveScenario(nextSc);
    await runOptimization(nextSc, { riskAversion, save: true });
  };

  const handleRunLiveSweep = async () => {
    if (!activeScenario) return;
    setSweepBusy(true);
    setError(null);
    try {
      const res = await api.runLiveSweep(activeScenario);
      setLiveSweep(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Live budget test failed");
    } finally {
      setSweepBusy(false);
    }
  };

  const handleToggleCustomIntervention = async (iv: Intervention) => {
    if (!activeScenario || !payload || !optStrategy) return;
    const baseSet = customSelectedIds ?? new Set(optStrategy.selected_interventions.map((x) => x.id));
    const nextSet = new Set(baseSet);
    if (nextSet.has(iv.id)) nextSet.delete(iv.id);
    else nextSet.add(iv.id);
    setCustomSelectedIds(nextSet);

    const chosen = payload.candidate_interventions.filter((c) => nextSet.has(c.id));
    try {
      const sim = await api.simulate(activeScenario, chosen, 320);
      setCustomSim(sim.result);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Simulation failed");
    }
  };

  const handleDeleteRun = async (id: number) => {
    try {
      await api.deleteRun(id);
      setRuns((prev) => prev.filter((r) => r.id !== id));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to delete run");
    }
  };

  const handleExportReport = () => {
    if (!payload) return;
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `cascade-report-${payload.comparison.scenario.id}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const baseMetrics = payload?.baseline_simulation.metrics;
  const optMetrics = payload?.optimized_simulation.metrics;
  const advUsd = payload?.comparison.optimizer_advantage_over_risk_rank_usd ?? 0;

  return (
    <div className="h-screen w-screen flex flex-col overflow-hidden bg-[#03050a] command-grid text-slate-100">
      <SituationBuilderModal
        open={builderOpen}
        onClose={() => setBuilderOpen(false)}
        onApplyNetwork={applySnapshot}
      />

      {/* Minimal dark top bar */}
      <header className="h-14 shrink-0 px-5 border-b border-white/[0.06] bg-[#05080f] flex items-center justify-between gap-4 z-30">
        <div className="flex items-center gap-3 min-w-0">
          <div className="w-7 h-7 rounded-lg bg-white text-slate-950 flex items-center justify-center shrink-0">
            <Network className="w-4 h-4" strokeWidth={2.4} />
          </div>
          <div className="flex items-center gap-2.5 min-w-0">
            <span className="font-semibold text-sm tracking-wide text-white">CASCADE</span>
            {networkMeta?.is_custom && (
              <span className="text-[10px] font-medium px-2 py-0.5 rounded-full bg-sky-500/15 text-sky-300 border border-sky-500/25">
                Custom
              </span>
            )}
          </div>
        </div>

        {/* Plain-English navigation */}
        <nav className="flex items-center gap-1">
          {(
            [
              { id: "canvas", label: "Overview", icon: Network },
              { id: "strategy", label: "Compare Plans", icon: FlaskConical },
              { id: "benchmarks", label: "Proof & AI", icon: BarChart3 },
              { id: "history", label: "Saved Runs", icon: History },
            ] as const
          ).map((item) => {
            const Icon = item.icon;
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setTab(item.id)}
                className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-medium transition-all ${
                  active
                    ? "bg-white/[0.08] text-white"
                    : "text-slate-400 hover:text-slate-200 hover:bg-white/[0.04]"
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                <span className="hidden md:inline">{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="flex items-center gap-2">
          <button
            onClick={() => setBuilderOpen(true)}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-white text-slate-950 hover:bg-slate-200 transition"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>New Situation</span>
          </button>
          <button
            onClick={handleExportReport}
            disabled={!payload}
            className="p-2 rounded-lg text-slate-400 hover:text-white hover:bg-white/[0.06] disabled:opacity-30 transition"
            title="Download Report"
          >
            <Download className="w-4 h-4" />
          </button>
        </div>
      </header>

      {/* Error banner */}
      {error && (
        <div className="shrink-0 mx-5 mt-3 px-3.5 py-2.5 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-200 text-xs flex items-center justify-between gap-2">
          <span className="inline-flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0" />
            {error}
          </span>
          <button onClick={() => setError(null)} className="p-0.5 hover:bg-rose-500/20 rounded">
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      )}

      <div className="flex-1 min-h-0 flex overflow-hidden">
        {/* Calm, spacious sidebar */}
        <aside className="w-64 shrink-0 border-r border-white/[0.06] bg-[#05080f] p-4 flex flex-col gap-6 overflow-y-auto hidden lg:flex">
          {/* Scenarios */}
          <div>
            <div className="flex items-center justify-between mb-2.5">
              <span className="text-[11px] font-medium text-slate-500">Scenarios</span>
              {networkMeta?.is_custom && (
                <button
                  onClick={handleResetDefault}
                  className="inline-flex items-center gap-1 text-[10.5px] text-slate-400 hover:text-white"
                  title="Reset to reference network"
                >
                  <RotateCcw className="w-3 h-3" /> Reset
                </button>
              )}
            </div>
            <div className="space-y-1">
              {scenarios.map((sc) => {
                const isActive = activeScenario?.id === sc.id;
                return (
                  <button
                    key={sc.id}
                    disabled={optimizing}
                    onClick={() => handleSelectScenario(sc)}
                    className={`w-full text-left rounded-lg px-3 py-2 text-xs transition-all flex items-center gap-2.5 ${
                      isActive
                        ? "bg-white/[0.08] text-white font-medium"
                        : "text-slate-400 hover:text-slate-200 hover:bg-white/[0.03]"
                    }`}
                  >
                    <span
                      className={`w-1.5 h-1.5 rounded-full shrink-0 ${
                        isActive ? "bg-rose-400" : "bg-slate-600"
                      }`}
                    />
                    <span className="truncate">{sc.name}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Recommended Fix */}
          {optStrategy && (
            <div>
              <div className="flex items-center justify-between mb-2.5">
                <span className="text-[11px] font-medium text-slate-500">Recommended Fix</span>
                <span className="font-mono text-[11px] text-slate-400">
                  {fmtUsd(optStrategy.spent_usd, true)}
                </span>
              </div>
              <div className="space-y-1">
                {optStrategy.selected_interventions.map((iv) => (
                  <button
                    key={iv.id}
                    onClick={() => {
                      const target = iv.type === "reroute" ? iv.dest_id : iv.target_id;
                      if (target) setSelectedNodeId(target);
                      setTab("canvas");
                    }}
                    className="w-full text-left flex items-center justify-between gap-2 px-2.5 py-2 rounded-lg hover:bg-white/[0.05] transition text-xs"
                  >
                    <span className="inline-flex items-center gap-2 text-slate-200 truncate">
                      {iv.type === "repair" && <Wrench className="w-3.5 h-3.5 text-sky-400 shrink-0" />}
                      {iv.type === "protect" && <Shield className="w-3.5 h-3.5 text-emerald-400 shrink-0" />}
                      {iv.type === "buffer" && <PackagePlus className="w-3.5 h-3.5 text-amber-400 shrink-0" />}
                      {iv.type === "reroute" && <Route className="w-3.5 h-3.5 text-cyan-400 shrink-0" />}
                      <span className="truncate">{iv.label}</span>
                    </span>
                    <span className="font-mono text-[11px] text-slate-500 shrink-0">
                      {fmtUsd(iv.cost_usd, true)}
                    </span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Compact incident reporter anchored at bottom */}
          <div className="mt-auto pt-4 border-t border-white/[0.06] space-y-2">
            <label className="text-[11px] font-medium text-slate-500 block">
              Report an incident
            </label>
            <textarea
              rows={2}
              value={incidentText}
              onChange={(e) => setIncidentText(e.target.value)}
              placeholder="e.g. Fire hit S04 for 8 days"
              className="w-full rounded-xl bg-[#0a0f18] border border-white/[0.08] px-3 py-2 text-xs text-slate-200 placeholder-slate-600 focus:outline-none focus:border-white/[0.22] resize-none"
            />
            <button
              onClick={handleParseIncident}
              disabled={parsing || optimizing || !incidentText.trim()}
              className="w-full inline-flex items-center justify-center gap-1.5 py-2 rounded-xl text-xs font-medium bg-white/[0.07] text-slate-200 hover:bg-white/[0.12] disabled:opacity-40 transition"
            >
              {parsing ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3 h-3" />}
              Run Incident
            </button>
            {parsedEvent && (
              <div className="text-[10.5px] text-emerald-400/90 px-1">
                Updated: {parsedEvent.affected_node_ids.join(", ")} · {parsedEvent.estimated_duration_days}d
              </div>
            )}
          </div>
        </aside>

        {/* Main Workspace */}
        <main className="flex-1 min-w-0 flex flex-col overflow-hidden p-5 gap-4">
          {/* ONLY 3 calm, human-readable headline cards */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 shrink-0">
            <div className="glass-panel rounded-2xl px-5 py-3.5 flex items-center justify-between gap-3">
              <div>
                <div className="text-xs text-slate-400">Damage prevented</div>
                <div className="font-mono text-2xl font-semibold text-emerald-400 tabular-nums mt-0.5">
                  {optStrategy ? fmtUsd(optStrategy.avoided_loss_usd, true) : "—"}
                </div>
                <div className="text-[11px] text-slate-500 mt-0.5">
                  {optStrategy
                    ? `${Math.round(optStrategy.avoided_loss_pct)}% less loss than doing nothing`
                    : "Calculating…"}
                </div>
              </div>
              <ShieldCheck className="w-6 h-6 text-emerald-500/40 shrink-0" />
            </div>

            <div className="glass-panel rounded-2xl px-5 py-3.5 flex items-center justify-between gap-3">
              <div>
                <div className="text-xs text-slate-400">Customer orders met</div>
                <div className="font-mono text-2xl font-semibold text-white tabular-nums mt-0.5">
                  {optMetrics ? fmtPct(optMetrics.service_level_pct, 1) : "—"}
                </div>
                <div className="text-[11px] text-slate-500 mt-0.5">
                  {baseMetrics ? `Up from ${fmtPct(baseMetrics.service_level_pct, 1)} without fix` : "Over 14 days"}
                </div>
              </div>
              <Network className="w-6 h-6 text-slate-600 shrink-0" />
            </div>

            <div className="glass-panel rounded-2xl px-5 py-3.5 flex items-center justify-between gap-3">
              <div>
                <div className="text-xs text-slate-400">Better than simple fix</div>
                <div className="font-mono text-2xl font-semibold tabular-nums mt-0.5 text-sky-300">
                  {payload ? `${advUsd >= 0 ? "+" : ""}${fmtUsd(advUsd, true)}` : "—"}
                </div>
                <div className="text-[11px] text-slate-500 mt-0.5">
                  {activeScenario ? `Using the same ${fmtUsd(activeScenario.budget_usd, true)} budget` : "Same budget"}
                </div>
              </div>
              <BarChart3 className="w-6 h-6 text-sky-500/35 shrink-0" />
            </div>
          </div>

          {/* Content area */}
          <div className="flex-1 min-h-0 relative">
            {loadingInit || !network || !activeScenario || !payload ? (
              <div className="h-full w-full glass-panel rounded-2xl flex flex-col items-center justify-center gap-3">
                <Loader2 className="w-6 h-6 text-slate-300 animate-spin" />
                <div className="text-sm text-slate-300">Analyzing supply chain…</div>
              </div>
            ) : tab === "canvas" ? (
              <div className="h-full flex gap-4 relative">
                <div className="flex-1 min-w-0 relative h-full">
                  {optimizing && (
                    <div className="absolute inset-0 z-30 bg-[#03050a]/65 backdrop-blur-[2px] rounded-2xl flex items-center justify-center">
                      <div className="surface-elevated rounded-xl px-5 py-3 flex items-center gap-3 shadow-2xl">
                        <Loader2 className="w-4 h-4 text-slate-200 animate-spin" />
                        <span className="text-xs text-slate-200">Finding the best recovery plan…</span>
                      </div>
                    </div>
                  )}
                  <ResilienceGraph
                    network={network}
                    tierLabels={networkMeta?.tier_labels ?? ["Suppliers", "Factories", "Warehouses", "Dist. Centres", "Retail"]}
                    scenario={activeScenario}
                    baselineSim={payload.baseline_simulation}
                    optimizedSim={payload.optimized_simulation}
                    selectedInterventions={optStrategy?.selected_interventions ?? []}
                    gnnPredictions={payload.gnn_predictions}
                    viewMode={viewMode}
                    onChangeViewMode={setViewMode}
                    selectedNodeId={selectedNodeId}
                    onSelectNode={setSelectedNodeId}
                  />
                </div>
                {selectedNode && (
                  <NodeInspector
                    node={selectedNode}
                    scenario={activeScenario}
                    baselineSim={payload.baseline_simulation}
                    optimizedSim={payload.optimized_simulation}
                    selectedInterventions={optStrategy?.selected_interventions ?? []}
                    onClose={() => setSelectedNodeId(null)}
                    onToggleShock={handleToggleShock}
                    onSaveNodePatch={handleSaveNodePatch}
                  />
                )}
              </div>
            ) : tab === "strategy" ? (
              <div className="h-full overflow-y-auto pr-1">
                <StrategyLab
                  scenario={activeScenario}
                  comparison={payload.comparison}
                  candidateInterventions={payload.candidate_interventions}
                  lossHistogram={payload.loss_histogram}
                  customSim={customSim}
                  customSelectedIds={customSelectedIds}
                  isBusy={optimizing}
                  onReoptimize={handleReoptimize}
                  onToggleCustomIntervention={handleToggleCustomIntervention}
                  onResetCustom={() => {
                    setCustomSelectedIds(null);
                    setCustomSim(null);
                  }}
                />
              </div>
            ) : tab === "benchmarks" ? (
              <div className="h-full overflow-y-auto pr-1">
                <BenchmarksView
                  benchmarks={benchmarks}
                  liveSweep={liveSweep}
                  sweepBusy={sweepBusy}
                  onRunLiveSweep={handleRunLiveSweep}
                  baselineSim={payload.baseline_simulation}
                  gnnPredictions={payload.gnn_predictions}
                  gnnInferenceMs={payload.gnn_inference_ms}
                  gnnVsMcMae={payload.gnn_vs_mc_mae}
                  isCustomNetwork={Boolean(networkMeta?.is_custom)}
                />
              </div>
            ) : (
              <div className="h-full overflow-y-auto pr-1">
                <HistoryView
                  runs={runs}
                  onDeleteRun={handleDeleteRun}
                  onExportCurrent={handleExportReport}
                />
              </div>
            )}
          </div>
        </main>
      </div>
    </div>
  );
}
