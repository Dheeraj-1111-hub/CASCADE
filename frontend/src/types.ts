export type NodeTier = "supplier" | "factory" | "warehouse" | "dc" | "retail";
export type InterventionType = "repair" | "protect" | "buffer" | "reroute";

export interface NodeSpec {
  id: string;
  name: string;
  tier: NodeTier;
  tier_index: number;
  region: string;
  x: number;
  y: number;
  capacity: number;
  base_failure_prob: number;
  buffer_days: number;
  max_buffer_days: number;
  min_op_threshold: number;
  daily_demand_usd: number;
  outage_penalty_usd: number;
  repair_cost_usd: number;
  protect_cost_usd: number;
  buffer_cost_usd: number;
  tags: string[];
}

export interface EdgeSpec {
  id: string;
  source: string;
  target: string;
  flow_share: number;
  reliability: number;
  lead_time_days: number;
  is_backup: boolean;
  is_critical: boolean;
  activation_cost_usd: number;
  backup_capacity_share: number;
}

export interface SupplyChainNetwork {
  name: string;
  nodes: NodeSpec[];
  edges: EdgeSpec[];
  backup_edges: EdgeSpec[];
}

export interface ShockEvent {
  node_id: string;
  severity: number;
  start_day: number;
  duration_days: number;
  reason: string;
}

export interface Scenario {
  id: string;
  name: string;
  description: string;
  shocks: ShockEvent[];
  horizon_days: number;
  budget_usd: number;
  stress_amplification: number;
  seed: number;
}

export interface Intervention {
  id: string;
  type: InterventionType;
  target_id: string;
  source_id?: string | null;
  dest_id?: string | null;
  label: string;
  cost_usd: number;
  effect_magnitude: number;
  description: string;
}

export interface SimulationMetrics {
  num_trials: number;
  horizon_days: number;
  expected_loss_usd: number;
  std_loss_usd: number;
  var_95_loss_usd: number;
  cvar_95_loss_usd: number;
  expected_disrupted_nodes: number;
  expected_secondary_failures: number;
  service_level_pct: number;
  intervention_cost_usd: number;
  total_cost_usd: number;
}

export interface SimulationResult {
  scenario_id: string;
  metrics: SimulationMetrics;
  applied_interventions: string[];
  node_failure_prob: Record<string, number>;
  node_mean_min_capacity: Record<string, number>;
  node_mean_capacity_timeline: Record<string, number[]>;
  node_loss_contribution_usd: Record<string, number>;
  edge_stress: Record<string, number>;
  daily_expected_loss_usd: number[];
  loss_quantiles_usd: Record<string, number>;
  sample_trial_losses_usd: number[];
}

export interface StrategyResult {
  strategy_name: string;
  selected_interventions: Intervention[];
  budget_usd: number;
  spent_usd: number;
  metrics: SimulationMetrics;
  avoided_loss_usd: number;
  avoided_loss_pct: number;
  net_benefit_usd: number;
  roi: number;
  runtime_ms: number;
  node_failure_prob: Record<string, number>;
  daily_expected_loss_usd: number[];
}

export interface OptimizationComparison {
  scenario: Scenario;
  baseline_no_action: StrategyResult;
  strategies: StrategyResult[];
  candidate_pool_size: number;
  optimizer_advantage_over_risk_rank_usd: number;
  optimizer_advantage_over_risk_rank_pct: number;
  optimizer_advantage_over_centrality_usd: number;
  optimizer_advantage_over_centrality_pct: number;
}

export interface HistogramBin {
  bin_start: number;
  bin_end: number;
  label: string;
  no_action: number;
  cascade: number;
}

export interface OptimizePayload {
  comparison: OptimizationComparison;
  baseline_simulation: SimulationResult;
  optimized_simulation: SimulationResult;
  risk_rank_simulation: SimulationResult;
  candidate_interventions: Intervention[];
  loss_histogram: HistogramBin[];
  gnn_predictions: Record<string, number>;
  gnn_inference_ms: number;
  gnn_vs_mc_mae: number;
  run_id: number | null;
}

export interface StructuredIncidentEvent {
  raw_text: string;
  affected_node_ids: string[];
  secondary_mentioned_node_ids: string[];
  severity: number;
  estimated_duration_days: number;
  event_type: string;
  confidence: number;
  parser_backend: string;
  notes: string;
}

export interface BenchmarkData {
  network: {
    name: string;
    num_nodes: number;
    num_edges: number;
    num_backup_edges: number;
    tier_counts: Record<string, number>;
  };
  eval_trials: number;
  search_trials: number;
  scenarios: OptimizationComparison[];
  s04_budget_sweep: {
    budget_usd: number;
    no_action_loss_usd: number;
    random_avoided_usd: number;
    centrality_avoided_usd: number;
    risk_rank_avoided_usd: number;
    cascade_opt_avoided_usd: number;
    advantage_over_risk_usd: number;
  }[];
  gnn_benchmark: {
    train_episodes: number;
    test_episodes: number;
    gnn_mae: number;
    gnn_rmse: number;
    gnn_spearman_proxy_r2: number;
    mlp_mae: number;
    mlp_rmse: number;
    structural_mae: number;
    gnn_inference_ms: number;
  } | null;
}

export interface RunSummary {
  id: number;
  created_at: string;
  scenario_id: string;
  scenario_name: string;
  budget_usd: number;
  baseline_loss_usd: number;
  cascade_loss_usd: number;
  avoided_loss_usd: number;
  avoided_loss_pct: number;
  risk_rank_advantage_usd: number;
  service_level_pct: number;
  roi: number;
  selected_actions: string[];
}

export interface NetworkMeta {
  domain: string;
  tier_labels: string[];
  is_custom: boolean;
  total_daily_demand_usd: number;
  num_nodes: number;
  num_edges: number;
  num_backup_edges: number;
}

export interface NetworkSnapshot {
  network: SupplyChainNetwork;
  scenarios: Scenario[];
  meta: NetworkMeta;
  parsed_situation?: Record<string, unknown>;
}

export interface DynamicNetworkRequest {
  name: string;
  domain: string;
  supplier_count: number;
  factory_count: number;
  warehouse_count: number;
  dc_count: number;
  retail_count: number;
  avg_daily_demand_usd: number;
  budget_usd: number;
  redundancy: number;
  bottleneck_strength: number;
  horizon_days: number;
  stress_amplification: number;
  seed: number;
  shock_severity: number;
  shock_duration_days: number;
}

export interface LiveSweepResult {
  network_name: string;
  num_nodes: number;
  scenario_name: string;
  s04_budget_sweep: BenchmarkData["s04_budget_sweep"];
}
