import { useState } from "react";
import {
  X,
  Sparkles,
  SlidersHorizontal,
  Upload,
  Loader2,
  Download,
  AlertTriangle,
  Wand2,
} from "lucide-react";
import { api, fmtUsd } from "../lib/api";
import type { DynamicNetworkRequest, NetworkSnapshot, SupplyChainNetwork } from "../types";

interface SituationBuilderModalProps {
  open: boolean;
  onClose: () => void;
  onApplyNetwork: (snapshot: NetworkSnapshot) => void;
}

const EXAMPLE_PROMPTS = [
  {
    label: "Pharma Cold-Chain",
    text: "I run a pharma cold-chain network with 6 API labs, 3 bio plants, 4 cold storage warehouses, 5 distributors, and 8 hospitals with $120k daily demand and a $160k budget. A cooling outage disables S02 for 6 days.",
  },
  {
    label: "Automotive EV",
    text: "Automotive EV supply chain with 8 suppliers, 4 assembly lines, 5 depots, 6 logistics hubs, and 10 dealerships. Daily demand is $140k with a $210k budget. A factory strike knocks out S02 for 8 days at 95%.",
  },
  {
    label: "Food & Grocery",
    text: "Food and grocery logistics with 7 farms, 3 processors, 4 cold depots, 5 regional DCs, and 12 supermarkets. Daily sales $65k and budget $110k. Storm flooding disables S01 for 5 days.",
  },
  {
    label: "SaaS Cloud Outage",
    text: "Cloud SaaS platform with 5 databases, 4 core services, 4 queues, 6 API gateways, and 9 customer regions. Daily revenue $90k, budget $130k. A regional outage takes S02 offline for 4 days.",
  },
];

const DOMAINS = [
  { id: "electronics", label: "Electronics" },
  { id: "pharma", label: "Pharma Cold-Chain" },
  { id: "automotive", label: "Automotive" },
  { id: "food", label: "Food & Grocery" },
  { id: "cloud", label: "Cloud / SaaS" },
  { id: "custom", label: "Custom" },
];

export function SituationBuilderModal({
  open,
  onClose,
  onApplyNetwork,
}: SituationBuilderModalProps) {
  const [mode, setMode] = useState<"text" | "sliders" | "upload">("text");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  // Mode 1: Plain English
  const [text, setText] = useState(EXAMPLE_PROMPTS[0].text);

  // Mode 2: Sliders
  const [cfg, setCfg] = useState<DynamicNetworkRequest>({
    name: "Custom Pharma Network",
    domain: "pharma",
    supplier_count: 6,
    factory_count: 3,
    warehouse_count: 4,
    dc_count: 5,
    retail_count: 8,
    avg_daily_demand_usd: 110_000,
    budget_usd: 150_000,
    redundancy: 0.55,
    bottleneck_strength: 0.6,
    horizon_days: 14,
    stress_amplification: 1.35,
    seed: 77,
    shock_severity: 0.95,
    shock_duration_days: 7,
  });

  // Mode 3: Upload CSV / JSON
  const [nodesCsv, setNodesCsv] = useState("");
  const [edgesCsv, setEdgesCsv] = useState("");
  const [uploadName, setUploadName] = useState("My Custom CSV Network");

  if (!open) return null;

  const totalNodes =
    cfg.supplier_count + cfg.factory_count + cfg.warehouse_count + cfg.dc_count + cfg.retail_count;

  const handleBuildFromText = async () => {
    setBusy(true);
    setErr(null);
    try {
      const snap = await api.generateFromText(text);
      onApplyNetwork(snap);
      onClose();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Failed to build network from text");
    } finally {
      setBusy(false);
    }
  };

  const handleGenerateSliders = async () => {
    setBusy(true);
    setErr(null);
    try {
      const snap = await api.generateNetwork(cfg);
      onApplyNetwork(snap);
      onClose();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Failed to generate custom network");
    } finally {
      setBusy(false);
    }
  };

  const handleDownloadTemplates = async (kind: "json" | "csv") => {
    setErr(null);
    try {
      const tpl = await api.getTemplates();
      const save = (content: string, filename: string, mime: string) => {
        const blob = new Blob([content], { type: mime });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = filename;
        a.click();
        URL.revokeObjectURL(url);
      };
      if (kind === "json") {
        save(JSON.stringify(tpl.network_json, null, 2), "cascade-network-template.json", "application/json");
      } else {
        save(tpl.nodes_csv, "cascade-nodes-template.csv", "text/csv");
        save(tpl.edges_csv, "cascade-edges-template.csv", "text/csv");
      }
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Could not download template");
    }
  };

  const handleJsonFile = async (file: File) => {
    setBusy(true);
    setErr(null);
    try {
      const raw = await file.text();
      const parsed = JSON.parse(raw) as SupplyChainNetwork;
      const snap = await api.uploadJsonNetwork(parsed, "custom");
      onApplyNetwork(snap);
      onClose();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Invalid network JSON file");
    } finally {
      setBusy(false);
    }
  };

  const handleUploadCsv = async () => {
    if (!nodesCsv.trim() || !edgesCsv.trim()) {
      setErr("Please paste or load both nodes.csv and edges.csv.");
      return;
    }
    setBusy(true);
    setErr(null);
    try {
      const snap = await api.uploadCsvNetwork(uploadName, nodesCsv, edgesCsv, "custom");
      onApplyNetwork(snap);
      onClose();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Invalid CSV data");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
      <div className="bg-[#080c14] rounded-2xl w-full max-w-2xl max-h-[90vh] flex flex-col overflow-hidden border border-white/[0.1] shadow-2xl">
        {/* Header */}
        <div className="px-5 py-4 border-b border-slate-800 flex items-center justify-between">
          <div>
            <div className="flex items-center gap-2 text-cyan-300 font-semibold text-sm">
              <Wand2 className="w-4 h-4" /> Build Your Own Live Situation
            </div>
            <p className="text-[11.5px] text-slate-400 mt-0.5">
              Zero hardcoded data — describe any company, configure counts, or upload your own CSV/JSON network.
            </p>
          </div>
          <button onClick={onClose} className="p-1.5 rounded-lg text-slate-400 hover:bg-slate-800 hover:text-slate-100">
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Mode Tabs */}
        <div className="px-5 pt-3 flex items-center gap-1.5 border-b border-slate-800/80 pb-3">
          {(
            [
              { id: "text", label: "Describe in English", icon: Sparkles },
              { id: "sliders", label: "Custom Parameters", icon: SlidersHorizontal },
              { id: "upload", label: "Upload CSV / JSON", icon: Upload },
            ] as const
          ).map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                onClick={() => {
                  setMode(t.id);
                  setErr(null);
                }}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
                  mode === t.id
                    ? "bg-cyan-500/18 border-cyan-500/45 text-cyan-200"
                    : "bg-slate-900/60 border-slate-800 text-slate-400 hover:text-slate-200"
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                {t.label}
              </button>
            );
          })}
        </div>

        {/* Body */}
        <div className="p-5 overflow-y-auto space-y-4 flex-1">
          {err && (
            <div className="rounded-lg bg-rose-500/15 border border-rose-500/40 px-3 py-2 text-xs text-rose-200 flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0" />
              {err}
            </div>
          )}

          {mode === "text" && (
            <div className="space-y-3">
              <div className="flex flex-wrap gap-1.5">
                {EXAMPLE_PROMPTS.map((ex) => (
                  <button
                    key={ex.label}
                    onClick={() => setText(ex.text)}
                    className="text-[11px] px-2.5 py-1 rounded-full bg-slate-800/80 border border-slate-700 text-slate-300 hover:border-cyan-500/45 hover:text-cyan-200 transition"
                  >
                    {ex.label}
                  </button>
                ))}
              </div>
              <textarea
                rows={4}
                value={text}
                onChange={(e) => setText(e.target.value)}
                placeholder="Example: 6 suppliers, 3 factories, 4 warehouses, 5 hubs, 8 hospitals with $100k daily demand and $150k budget. A fire disables S02 for 6 days."
                className="w-full rounded-xl bg-[#070b14] border border-slate-700 px-3.5 py-2.5 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-cyan-400 leading-relaxed"
              />
              <div className="rounded-lg bg-slate-900/70 border border-slate-800 p-3 text-[11.5px] text-slate-400 leading-relaxed">
                CASCADE automatically extracts your <span className="text-slate-200 font-medium">industry domain</span>,{" "}
                <span className="text-slate-200 font-medium">number of locations in all 5 tiers</span>,{" "}
                <span className="text-slate-200 font-medium">daily demand</span>,{" "}
                <span className="text-slate-200 font-medium">budget</span>, and{" "}
                <span className="text-slate-200 font-medium">disaster event</span> — generates the live normalized graph, runs Monte Carlo + GNN, and finds the optimal recovery plan.
              </div>
              <button
                onClick={handleBuildFromText}
                disabled={busy || text.trim().length < 8}
                className="w-full inline-flex items-center justify-center gap-2 py-2.5 rounded-xl text-sm font-semibold bg-white text-slate-950 hover:bg-slate-200 disabled:opacity-50 transition"
              >
                {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
                Build Graph &amp; Run Live Analysis
              </button>
            </div>
          )}

          {mode === "sliders" && (
            <div className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <label className="text-xs">
                  <span className="text-slate-400 block mb-1">Network Name</span>
                  <input
                    value={cfg.name}
                    onChange={(e) => setCfg({ ...cfg, name: e.target.value })}
                    className="w-full rounded-lg bg-[#070b14] border border-slate-700 px-3 py-1.5 text-slate-100 focus:outline-none focus:border-cyan-400"
                  />
                </label>
                <label className="text-xs">
                  <span className="text-slate-400 block mb-1">Industry Domain</span>
                  <select
                    value={cfg.domain}
                    onChange={(e) => setCfg({ ...cfg, domain: e.target.value })}
                    className="w-full rounded-lg bg-[#070b14] border border-slate-700 px-3 py-1.5 text-slate-100 focus:outline-none focus:border-cyan-400"
                  >
                    {DOMAINS.map((d) => (
                      <option key={d.id} value={d.id}>{d.label}</option>
                    ))}
                  </select>
                </label>
              </div>

              <div className="rounded-xl bg-slate-900/60 border border-slate-800 p-3.5 space-y-2.5">
                <div className="flex justify-between text-[11px] font-mono text-slate-400">
                  <span>TIER COUNTS</span>
                  <span className="text-cyan-300 font-semibold">{totalNodes} Total Nodes</span>
                </div>
                {(
                  [
                    ["supplier_count", "Tier 1 · Suppliers", 2, 16],
                    ["factory_count", "Tier 2 · Factories", 2, 10],
                    ["warehouse_count", "Tier 3 · Warehouses", 2, 12],
                    ["dc_count", "Tier 4 · Dist. Centres", 2, 12],
                    ["retail_count", "Tier 5 · Retail / End Nodes", 2, 18],
                  ] as const
                ).map(([key, label, min, max]) => (
                  <label key={key} className="grid grid-cols-12 items-center gap-2 text-xs">
                    <span className="col-span-5 text-slate-300">{label}</span>
                    <input
                      type="range"
                      min={min}
                      max={max}
                      value={cfg[key]}
                      onChange={(e) => setCfg({ ...cfg, [key]: Number(e.target.value) })}
                      className="col-span-6 accent-cyan-400"
                    />
                    <span className="col-span-1 text-right font-mono text-cyan-300 font-semibold">{cfg[key]}</span>
                  </label>
                ))}
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                <label>
                  <div className="flex justify-between mb-1">
                    <span className="text-slate-400">Avg Daily Demand / Store</span>
                    <span className="font-mono text-amber-300">{fmtUsd(cfg.avg_daily_demand_usd)}</span>
                  </div>
                  <input
                    type="range"
                    min={20000}
                    max={300000}
                    step={5000}
                    value={cfg.avg_daily_demand_usd}
                    onChange={(e) => setCfg({ ...cfg, avg_daily_demand_usd: Number(e.target.value) })}
                    className="w-full accent-amber-400"
                  />
                </label>
                <label>
                  <div className="flex justify-between mb-1">
                    <span className="text-slate-400">Recovery Budget</span>
                    <span className="font-mono text-emerald-300">{fmtUsd(cfg.budget_usd)}</span>
                  </div>
                  <input
                    type="range"
                    min={40000}
                    max={450000}
                    step={10000}
                    value={cfg.budget_usd}
                    onChange={(e) => setCfg({ ...cfg, budget_usd: Number(e.target.value) })}
                    className="w-full accent-emerald-400"
                  />
                </label>
                <label>
                  <div className="flex justify-between mb-1">
                    <span className="text-slate-400">Redundancy (Backup Links)</span>
                    <span className="font-mono text-sky-300">{Math.round(cfg.redundancy * 100)}%</span>
                  </div>
                  <input
                    type="range"
                    min={0.2}
                    max={1}
                    step={0.05}
                    value={cfg.redundancy}
                    onChange={(e) => setCfg({ ...cfg, redundancy: Number(e.target.value) })}
                    className="w-full accent-sky-400"
                  />
                </label>
                <label>
                  <div className="flex justify-between mb-1">
                    <span className="text-slate-400">Bottleneck Concentration</span>
                    <span className="font-mono text-rose-300">{Math.round(cfg.bottleneck_strength * 100)}%</span>
                  </div>
                  <input
                    type="range"
                    min={0.15}
                    max={0.9}
                    step={0.05}
                    value={cfg.bottleneck_strength}
                    onChange={(e) => setCfg({ ...cfg, bottleneck_strength: Number(e.target.value) })}
                    className="w-full accent-rose-400"
                  />
                </label>
              </div>

              <button
                onClick={handleGenerateSliders}
                disabled={busy}
                className="w-full inline-flex items-center justify-center gap-2 py-2.5 rounded-xl text-sm font-semibold bg-white text-slate-950 hover:bg-slate-200 disabled:opacity-50 transition"
              >
                {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Wand2 className="w-4 h-4" />}
                Generate {totalNodes}-Node Network &amp; Optimize
              </button>
            </div>
          )}

          {mode === "upload" && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center gap-2">
                <button
                  onClick={() => handleDownloadTemplates("csv")}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs border border-slate-700 bg-slate-900 text-slate-200 hover:border-cyan-500/45"
                >
                  <Download className="w-3.5 h-3.5 text-cyan-400" /> Download CSV Templates
                </button>
                <button
                  onClick={() => handleDownloadTemplates("json")}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs border border-slate-700 bg-slate-900 text-slate-200 hover:border-cyan-500/45"
                >
                  <Download className="w-3.5 h-3.5 text-emerald-400" /> Download JSON Template
                </button>
              </div>

              <div className="rounded-xl bg-slate-900/60 border border-dashed border-slate-700 p-3.5">
                <div className="text-xs font-medium text-slate-200 mb-1">Option A: Upload Network JSON</div>
                <input
                  type="file"
                  accept=".json,application/json"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) handleJsonFile(f);
                  }}
                  className="text-xs text-slate-400 file:mr-3 file:px-3 file:py-1.5 file:rounded-lg file:border-0 file:bg-cyan-500/20 file:text-cyan-200 file:font-medium hover:file:bg-cyan-500/30"
                />
              </div>

              <div className="rounded-xl bg-slate-900/60 border border-slate-800 p-3.5 space-y-2.5">
                <div className="text-xs font-medium text-slate-200">Option B: Paste or Upload CSV (`nodes.csv` + `edges.csv`)</div>
                <input
                  value={uploadName}
                  onChange={(e) => setUploadName(e.target.value)}
                  className="w-full rounded-lg bg-[#070b14] border border-slate-700 px-2.5 py-1 text-xs text-slate-100"
                  placeholder="Network name"
                />
                <textarea
                  rows={3}
                  value={nodesCsv}
                  onChange={(e) => setNodesCsv(e.target.value)}
                  placeholder="id,name,tier,daily_demand_usd,buffer_days,repair_cost_usd"
                  className="w-full rounded-lg bg-[#070b14] border border-slate-700 px-2.5 py-1.5 font-mono text-[11px] text-slate-200"
                />
                <textarea
                  rows={3}
                  value={edgesCsv}
                  onChange={(e) => setEdgesCsv(e.target.value)}
                  placeholder="source,target,flow_share,is_backup"
                  className="w-full rounded-lg bg-[#070b14] border border-slate-700 px-2.5 py-1.5 font-mono text-[11px] text-slate-200"
                />
                <button
                  onClick={handleUploadCsv}
                  disabled={busy}
                  className="w-full inline-flex items-center justify-center gap-2 py-2 rounded-lg text-xs font-semibold bg-cyan-500/25 border border-cyan-500/45 text-cyan-200 hover:bg-cyan-500/35 disabled:opacity-50"
                >
                  {busy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Upload className="w-3.5 h-3.5" />}
                  Validate &amp; Load CSV Network
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
