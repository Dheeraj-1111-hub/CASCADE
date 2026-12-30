import type {
  BenchmarkData,
  DynamicNetworkRequest,
  HistogramBin,
  Intervention,
  LiveSweepResult,
  NetworkSnapshot,
  OptimizePayload,
  RunSummary,
  Scenario,
  ShockEvent,
  SimulationResult,
  StructuredIncidentEvent,
  SupplyChainNetwork,
} from "../types";

const API_BASE = "/api";

async function apiJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text().catch(() => res.statusText);
    throw new Error(`API ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => apiJson<{ status: string; num_nodes: number; num_edges: number; gnn_checkpoint_loaded: boolean; saved_runs: number; is_custom_network: boolean }>("/health"),
  getNetwork: () => apiJson<NetworkSnapshot>("/network"),
  generateNetwork: (req: DynamicNetworkRequest) =>
    apiJson<NetworkSnapshot>("/network/generate", { method: "POST", body: JSON.stringify(req) }),
  generateFromText: (text: string) =>
    apiJson<NetworkSnapshot>("/network/from-text", { method: "POST", body: JSON.stringify({ text }) }),
  uploadJsonNetwork: (network: SupplyChainNetwork, domain = "custom") =>
    apiJson<NetworkSnapshot>("/network/upload-json", { method: "POST", body: JSON.stringify({ network, domain }) }),
  uploadCsvNetwork: (name: string, nodes_csv: string, edges_csv: string, domain = "custom") =>
    apiJson<NetworkSnapshot>("/network/upload-csv", {
      method: "POST",
      body: JSON.stringify({ name, nodes_csv, edges_csv, domain }),
    }),
  resetNetwork: () => apiJson<NetworkSnapshot>("/network/reset", { method: "POST" }),
  getTemplates: () => apiJson<{ network_json: SupplyChainNetwork; nodes_csv: string; edges_csv: string }>("/network/templates"),
  updateNode: (nodeId: string, patch: Partial<{ daily_demand_usd: number; outage_penalty_usd: number; buffer_days: number; repair_cost_usd: number; protect_cost_usd: number; buffer_cost_usd: number }>) =>
    apiJson<NetworkSnapshot>(`/network/node/${encodeURIComponent(nodeId)}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    }),
  runLiveSweep: (scenario: Scenario) =>
    apiJson<LiveSweepResult>("/network/benchmarks/run", {
      method: "POST",
      body: JSON.stringify({ scenario, eval_trials: 200, search_trials: 90 }),
    }),
  optimize: (scenario: Scenario, opts?: { eval_trials?: number; search_trials?: number; risk_aversion?: number; save_to_history?: boolean }) =>
    apiJson<OptimizePayload>("/optimize", {
      method: "POST",
      body: JSON.stringify({
        scenario,
        eval_trials: opts?.eval_trials ?? 320,
        search_trials: opts?.search_trials ?? 140,
        risk_aversion: opts?.risk_aversion ?? 0.25,
        save_to_history: opts?.save_to_history ?? true,
      }),
    }),
  simulate: (scenario: Scenario, interventions: Intervention[], num_trials = 320) =>
    apiJson<{ result: SimulationResult; candidate_interventions: Intervention[]; loss_histogram: HistogramBin[] }>("/simulate", {
      method: "POST",
      body: JSON.stringify({ scenario, interventions, num_trials }),
    }),
  parseIncident: (text: string) =>
    apiJson<{ event: StructuredIncidentEvent; shocks: ShockEvent[] }>("/incident/parse", {
      method: "POST",
      body: JSON.stringify({ text }),
    }),
  getBenchmarks: () => apiJson<BenchmarkData>("/benchmarks"),
  listRuns: () => apiJson<{ runs: RunSummary[] }>("/runs"),
  deleteRun: (id: number) => apiJson<{ deleted: boolean }>(`/runs/${id}`, { method: "DELETE" }),
};

export function fmtUsd(value: number, compact = false): string {
  const abs = Math.abs(value);
  const sign = value < 0 ? "-" : "";
  if (compact) {
    if (abs >= 1_000_000) return `${sign}$${(abs / 1_000_000).toFixed(2)}M`;
    if (abs >= 1_000) return `${sign}$${(abs / 1_000).toFixed(abs >= 100_000 ? 0 : 1)}k`;
  }
  return `${sign}$${Math.round(abs).toLocaleString("en-US")}`;
}

export function fmtPct(value: number, digits = 1): string {
  return `${value.toFixed(digits)}%`;
}

export function riskColor(prob: number): string {
  if (prob >= 0.72) return "#f43f5e"; // rose-500
  if (prob >= 0.45) return "#f97316"; // orange-500
  if (prob >= 0.22) return "#f59e0b"; // amber-500
  return "#10b981"; // emerald-500
}
