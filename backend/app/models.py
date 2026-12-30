"""Pydantic data models for the CASCADE supply-chain resilience engine."""

from __future__ import annotations

from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class NodeTier(str, Enum):
    SUPPLIER = "supplier"
    FACTORY = "factory"
    WAREHOUSE = "warehouse"
    DC = "dc"
    RETAIL = "retail"


class InterventionType(str, Enum):
    REPAIR = "repair"
    PROTECT = "protect"
    BUFFER = "buffer"
    REROUTE = "reroute"


class NodeSpec(BaseModel):
    id: str
    name: str
    tier: NodeTier
    tier_index: int
    region: str
    x: float
    y: float
    capacity: float = 1.0
    base_failure_prob: float = Field(ge=0.0, le=1.0)
    buffer_days: float = Field(ge=0.0)
    max_buffer_days: float = Field(ge=0.0)
    min_op_threshold: float = Field(ge=0.0, le=1.0)
    daily_demand_usd: float = 0.0
    outage_penalty_usd: float = 0.0
    repair_cost_usd: float = 0.0
    protect_cost_usd: float = 0.0
    buffer_cost_usd: float = 0.0
    tags: List[str] = Field(default_factory=list)


class EdgeSpec(BaseModel):
    id: str
    source: str
    target: str
    flow_share: float = Field(ge=0.0, le=1.0)
    reliability: float = Field(ge=0.0, le=1.0)
    lead_time_days: int = Field(ge=0, default=1)
    is_backup: bool = False
    is_critical: bool = False
    activation_cost_usd: float = 0.0
    backup_capacity_share: float = 0.0


class SupplyChainNetwork(BaseModel):
    name: str
    nodes: List[NodeSpec]
    edges: List[EdgeSpec]
    backup_edges: List[EdgeSpec]


class ShockEvent(BaseModel):
    node_id: str
    severity: float = Field(ge=0.0, le=1.0, description="Fraction of capacity lost (1.0 = total outage)")
    start_day: int = Field(ge=0, default=0)
    duration_days: int = Field(ge=1, default=6)
    reason: str = "disruption"


class Scenario(BaseModel):
    id: str
    name: str
    description: str
    shocks: List[ShockEvent]
    horizon_days: int = Field(ge=1, le=60, default=14)
    budget_usd: float = Field(gt=0.0, default=220_000.0)
    stress_amplification: float = Field(ge=0.0, default=1.0)
    seed: int = 42


class Intervention(BaseModel):
    id: str
    type: InterventionType
    target_id: str = Field(description="Node ID for repair/protect/buffer, or backup edge ID for reroute")
    source_id: Optional[str] = None
    dest_id: Optional[str] = None
    label: str
    cost_usd: float = Field(ge=0.0)
    effect_magnitude: float = Field(ge=0.0, description="Domain effect strength")
    description: str


class SimulationMetrics(BaseModel):
    num_trials: int
    horizon_days: int
    expected_loss_usd: float
    std_loss_usd: float
    var_95_loss_usd: float
    cvar_95_loss_usd: float
    expected_disrupted_nodes: float
    expected_secondary_failures: float
    service_level_pct: float
    intervention_cost_usd: float = 0.0
    total_cost_usd: float = 0.0


class SimulationResult(BaseModel):
    scenario_id: str
    metrics: SimulationMetrics
    applied_interventions: List[str] = Field(default_factory=list)
    node_failure_prob: Dict[str, float]
    node_mean_min_capacity: Dict[str, float]
    node_mean_capacity_timeline: Dict[str, List[float]]
    node_loss_contribution_usd: Dict[str, float]
    edge_stress: Dict[str, float]
    daily_expected_loss_usd: List[float]
    loss_quantiles_usd: Dict[str, float]
    sample_trial_losses_usd: List[float] = Field(default_factory=list)


class StrategyResult(BaseModel):
    strategy_name: str
    selected_interventions: List[Intervention]
    budget_usd: float
    spent_usd: float
    metrics: SimulationMetrics
    avoided_loss_usd: float
    avoided_loss_pct: float
    net_benefit_usd: float
    roi: float
    runtime_ms: float
    node_failure_prob: Dict[str, float]
    daily_expected_loss_usd: List[float]


class OptimizationComparison(BaseModel):
    scenario: Scenario
    baseline_no_action: StrategyResult
    strategies: List[StrategyResult]
    candidate_pool_size: int
    optimizer_advantage_over_risk_rank_usd: float
    optimizer_advantage_over_risk_rank_pct: float
    optimizer_advantage_over_centrality_usd: float
    optimizer_advantage_over_centrality_pct: float


class StructuredIncidentEvent(BaseModel):
    """Schema for converting unstructured incident text into CASCADE shocks."""

    raw_text: str
    affected_node_ids: List[str]
    secondary_mentioned_node_ids: List[str] = Field(default_factory=list)
    severity: float = Field(ge=0.0, le=1.0)
    estimated_duration_days: int = Field(ge=1)
    event_type: str
    confidence: float = Field(ge=0.0, le=1.0)
    parser_backend: str
    notes: str = ""
