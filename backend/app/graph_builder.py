"""Deterministic 51-node, 5-tier synthetic supply-chain network builder.

Structure:
- 12 Suppliers (S01..S12)
-  6 Factories (F01..F06)
-  8 Warehouses (W01..W08)
- 10 Distribution Centres (D01..D10)
- 15 Retail Destinations (R01..R15)
"""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List, Tuple

import networkx as nx
import numpy as np

from .models import EdgeSpec, NodeSpec, NodeTier, Scenario, ShockEvent, SupplyChainNetwork

REGIONS = ["North", "South", "East", "West"]

TIER_COUNTS = [
    (NodeTier.SUPPLIER, 0, "S", 12),
    (NodeTier.FACTORY, 1, "F", 6),
    (NodeTier.WAREHOUSE, 2, "W", 8),
    (NodeTier.DC, 3, "D", 10),
    (NodeTier.RETAIL, 4, "R", 15),
]

SUPPLIER_LABELS = [
    "Silicon Wafer Foundry",
    "Rare-Earth Refiner",
    "PCB Substrate Supplier",
    "Power IC Specialist",
    "Battery Cell Producer",
    "Precision Optics Vendor",
    "Display Glass Maker",
    "Chassis Metalworks",
    "Sensor Module Vendor",
    "Connector Systems",
    "Thermal Paste & Cooling",
    "Packaging Polymers",
]

FACTORY_LABELS = [
    "Alpha Assembly Plant",
    "Beta Compute Plant",
    "Gamma Power Plant",
    "Delta Mobility Line",
    "Epsilon Optics Fab",
    "Zeta Final Integration",
]

WAREHOUSE_LABELS = [
    "North Bulk Depot",
    "North Cold Reserve",
    "South Port Vault",
    "South Rail Hub",
    "East Coastal Depot",
    "East Inland Store",
    "West Freight Vault",
    "West Central Buffer",
]

DC_LABELS = [
    "Metro North DC",
    "Lakeside DC",
    "Harbor South DC",
    "Sunbelt DC",
    "Atlantic East DC",
    "Highland East DC",
    "Bay Area West DC",
    "Desert West DC",
    "Mid-Corridor DC",
    "Express Air DC",
]

RETAIL_LABELS = [
    "R-North Flagship",
    "R-North Suburban",
    "R-Lakeside Mall",
    "R-Capital Plaza",
    "R-South Harbor",
    "R-South Metro",
    "R-Sunbelt Hub",
    "R-Coast Central",
    "R-East Downtown",
    "R-East Tech Park",
    "R-Highland Outlet",
    "R-West Bay",
    "R-West Valley",
    "R-Desert Ridge",
    "R-Airport Retail",
]


def _layout_y(index: int, count: int) -> float:
    if count == 1:
        return 50.0
    return round(8.0 + (84.0 * index) / (count - 1), 2)


def build_supply_chain_network(seed: int = 2026) -> SupplyChainNetwork:
    """Build a realistic, deterministic 51-node supply chain with bottlenecks and backup routes."""
    rng = np.random.default_rng(seed)
    nodes: List[NodeSpec] = []

    tier_labels = {
        NodeTier.SUPPLIER: SUPPLIER_LABELS,
        NodeTier.FACTORY: FACTORY_LABELS,
        NodeTier.WAREHOUSE: WAREHOUSE_LABELS,
        NodeTier.DC: DC_LABELS,
        NodeTier.RETAIL: RETAIL_LABELS,
    }
    tier_x = {0: 8.0, 1: 28.0, 2: 48.0, 3: 69.0, 4: 90.0}

    for tier, tier_idx, prefix, count in TIER_COUNTS:
        labels = tier_labels[tier]
        for i in range(count):
            nid = f"{prefix}{i + 1:02d}"
            region = REGIONS[i % len(REGIONS)]
            tags: List[str] = []

            if tier == NodeTier.SUPPLIER:
                is_specialist = nid in {"S04", "S01", "S05"}
                base_fail = float(0.032 if is_specialist else rng.uniform(0.012, 0.026))
                buffer_days = float(0.8 if is_specialist else rng.uniform(1.0, 1.8))
                max_buf = 3.0
                min_op = 0.25
                daily_demand = 0.0
                outage_penalty = 8_000.0 if is_specialist else 4_000.0
                repair_cost = 115_000.0 if nid == "S04" else float(rng.integers(75, 110) * 1000)
                protect_cost = 52_000.0 if is_specialist else float(rng.integers(32, 48) * 1000)
                buffer_cost = 30_000.0
                if is_specialist:
                    tags.append("critical-specialist")
                if nid == "S04":
                    tags.append("single-source-bottleneck")
            elif tier == NodeTier.FACTORY:
                base_fail = float(rng.uniform(0.018, 0.030))
                buffer_days = float(rng.uniform(0.6, 1.1))
                max_buf = 3.5
                min_op = 0.32
                daily_demand = 0.0
                outage_penalty = 12_000.0
                repair_cost = float(rng.integers(95, 135) * 1000)
                protect_cost = float(rng.integers(45, 62) * 1000)
                buffer_cost = float(rng.integers(34, 46) * 1000)
                if nid in {"F02", "F05"}:
                    tags.append("high-throughput")
            elif tier == NodeTier.WAREHOUSE:
                base_fail = float(rng.uniform(0.010, 0.020))
                buffer_days = float(rng.uniform(1.3, 2.2))
                max_buf = 4.5
                min_op = 0.22
                daily_demand = 0.0
                outage_penalty = 5_000.0
                repair_cost = float(rng.integers(60, 88) * 1000)
                protect_cost = float(rng.integers(28, 42) * 1000)
                buffer_cost = float(rng.integers(26, 38) * 1000)
            elif tier == NodeTier.DC:
                base_fail = float(rng.uniform(0.012, 0.022))
                buffer_days = float(rng.uniform(0.7, 1.3))
                max_buf = 3.0
                min_op = 0.25
                daily_demand = 0.0
                outage_penalty = 6_000.0
                repair_cost = float(rng.integers(58, 82) * 1000)
                protect_cost = float(rng.integers(26, 40) * 1000)
                buffer_cost = float(rng.integers(24, 34) * 1000)
            else:  # RETAIL
                base_fail = float(rng.uniform(0.006, 0.012))
                buffer_days = float(rng.uniform(0.35, 0.75))
                max_buf = 2.0
                min_op = 0.15
                daily_demand = float(rng.integers(55, 110) * 1000)
                if nid in {"R01", "R05", "R09", "R12"}:
                    daily_demand = round(daily_demand * 1.45, -3)
                    tags.append("flagship-demand")
                outage_penalty = 0.0
                repair_cost = 40_000.0
                protect_cost = 24_000.0
                buffer_cost = 22_000.0

            nodes.append(
                NodeSpec(
                    id=nid,
                    name=labels[i],
                    tier=tier,
                    tier_index=tier_idx,
                    region=region,
                    x=tier_x[tier_idx],
                    y=_layout_y(i, count),
                    capacity=1.0,
                    base_failure_prob=round(base_fail, 4),
                    buffer_days=round(buffer_days, 2),
                    max_buffer_days=max_buf,
                    min_op_threshold=min_op,
                    daily_demand_usd=daily_demand,
                    outage_penalty_usd=outage_penalty,
                    repair_cost_usd=repair_cost,
                    protect_cost_usd=protect_cost,
                    buffer_cost_usd=buffer_cost,
                    tags=tags,
                )
            )

    # Carefully structured dependencies so critical hubs create genuine cascading risks
    # Supplier -> Factory (raw shares per factory; normalized to 1.0)
    sf_raw: Dict[str, List[Tuple[str, float]]] = {
        "F01": [("S01", 0.36), ("S02", 0.24), ("S03", 0.22), ("S08", 0.18)],
        "F02": [("S04", 0.48), ("S01", 0.22), ("S03", 0.16), ("S10", 0.14)],
        "F03": [("S04", 0.34), ("S05", 0.32), ("S11", 0.20), ("S12", 0.14)],
        "F04": [("S05", 0.38), ("S06", 0.26), ("S08", 0.20), ("S10", 0.16)],
        "F05": [("S04", 0.44), ("S06", 0.24), ("S07", 0.18), ("S09", 0.14)],
        "F06": [("S02", 0.20), ("S07", 0.28), ("S09", 0.26), ("S11", 0.14), ("S12", 0.12)],
    }

    # Factory -> Warehouse
    fw_raw: Dict[str, List[Tuple[str, float]]] = {
        "W01": [("F01", 0.55), ("F02", 0.45)],
        "W02": [("F02", 0.62), ("F03", 0.38)],
        "W03": [("F02", 0.48), ("F05", 0.52)],
        "W04": [("F03", 0.54), ("F04", 0.46)],
        "W05": [("F05", 0.58), ("F06", 0.42)],
        "W06": [("F01", 0.42), ("F04", 0.58)],
        "W07": [("F05", 0.46), ("F06", 0.54)],
        "W08": [("F03", 0.34), ("F04", 0.36), ("F06", 0.30)],
    }

    # Warehouse -> Distribution Centre
    wd_raw: Dict[str, List[Tuple[str, float]]] = {
        "D01": [("W01", 0.64), ("W02", 0.36)],
        "D02": [("W01", 0.45), ("W02", 0.55)],
        "D03": [("W02", 0.38), ("W03", 0.62)],
        "D04": [("W03", 0.50), ("W04", 0.50)],
        "D05": [("W03", 0.40), ("W05", 0.60)],
        "D06": [("W05", 0.48), ("W06", 0.52)],
        "D07": [("W05", 0.35), ("W07", 0.65)],
        "D08": [("W07", 0.58), ("W08", 0.42)],
        "D09": [("W04", 0.44), ("W06", 0.28), ("W08", 0.28)],
        "D10": [("W02", 0.34), ("W03", 0.36), ("W07", 0.30)],
    }

    # Distribution Centre -> Retail
    dr_raw: Dict[str, List[Tuple[str, float]]] = {
        "R01": [("D01", 0.68), ("D02", 0.32)],
        "R02": [("D01", 0.52), ("D09", 0.48)],
        "R03": [("D02", 0.64), ("D10", 0.36)],
        "R04": [("D02", 0.46), ("D03", 0.54)],
        "R05": [("D03", 0.72), ("D04", 0.28)],
        "R06": [("D03", 0.48), ("D04", 0.52)],
        "R07": [("D04", 0.62), ("D09", 0.38)],
        "R08": [("D04", 0.38), ("D05", 0.62)],
        "R09": [("D05", 0.66), ("D10", 0.34)],
        "R10": [("D05", 0.45), ("D06", 0.55)],
        "R11": [("D06", 0.70), ("D09", 0.30)],
        "R12": [("D07", 0.68), ("D10", 0.32)],
        "R13": [("D07", 0.54), ("D08", 0.46)],
        "R14": [("D08", 0.66), ("D09", 0.34)],
        "R15": [("D10", 0.64), ("D05", 0.36)],
    }

    edges: List[EdgeSpec] = []
    for mapping in (sf_raw, fw_raw, wd_raw, dr_raw):
        for target, sources in mapping.items():
            total = sum(w for _, w in sources)
            for source, raw_w in sources:
                share = raw_w / total
                rel = float(rng.uniform(0.955, 0.992))
                lead = 1 if source[0] in {"W", "D"} else int(rng.choice([1, 2]))
                edges.append(
                    EdgeSpec(
                        id=f"{source}->{target}",
                        source=source,
                        target=target,
                        flow_share=round(share, 4),
                        reliability=round(rel, 4),
                        lead_time_days=lead,
                        is_backup=False,
                        is_critical=share >= 0.42,
                    )
                )

    # Standby backup routes that can be activated by `reroute` interventions
    backup_defs = [
        ("S02", "F02", 0.42, 46_000.0),
        ("S08", "F02", 0.38, 42_000.0),
        ("S10", "F05", 0.42, 44_000.0),
        ("S01", "F05", 0.36, 48_000.0),
        ("S09", "F03", 0.34, 40_000.0),
        ("S03", "F03", 0.32, 38_000.0),
        ("F01", "W02", 0.46, 54_000.0),
        ("F04", "W03", 0.44, 52_000.0),
        ("F06", "W03", 0.40, 50_000.0),
        ("F04", "W05", 0.42, 48_000.0),
        ("W04", "D03", 0.46, 36_000.0),
        ("W06", "D05", 0.44, 36_000.0),
        ("W08", "D07", 0.42, 34_000.0),
        ("W01", "D10", 0.40, 38_000.0),
        ("D06", "R09", 0.42, 28_000.0),
        ("D09", "R05", 0.40, 28_000.0),
        ("D08", "R12", 0.40, 26_000.0),
        ("D01", "R04", 0.38, 26_000.0),
    ]
    backup_edges: List[EdgeSpec] = [
        EdgeSpec(
            id=f"BK:{src}->{dst}",
            source=src,
            target=dst,
            flow_share=0.0,
            reliability=0.985,
            lead_time_days=1,
            is_backup=True,
            is_critical=False,
            activation_cost_usd=cost,
            backup_capacity_share=cap_share,
        )
        for src, dst, cap_share, cost in backup_defs
    ]

    return SupplyChainNetwork(
        name="CASCADE Synthetic Electronics Supply Chain (51-Node)",
        nodes=nodes,
        edges=edges,
        backup_edges=backup_edges,
    )


def to_networkx(network: SupplyChainNetwork, include_backups: bool = False) -> nx.DiGraph:
    """Convert a SupplyChainNetwork into a NetworkX DiGraph with full attributes."""
    graph = nx.DiGraph(name=network.name)
    for node in network.nodes:
        graph.add_node(node.id, **node.model_dump())
    for edge in network.edges:
        graph.add_edge(edge.source, edge.target, **edge.model_dump())
    if include_backups:
        for edge in network.backup_edges:
            if not graph.has_edge(edge.source, edge.target):
                graph.add_edge(edge.source, edge.target, **edge.model_dump())
    return graph


def get_default_scenarios() -> List[Scenario]:
    """Curated, realistic disruption scenarios for demos and rigorous benchmarking."""
    return [
        Scenario(
            id="s04_supplier_fire",
            name="Supplier S04 Fire Outage",
            description=(
                "A fire disables Power IC Specialist S04 for 8 days, starving Factory F02, "
                "F03, and F05 and threatening cascading downstream outages across warehouses and retail."
            ),
            shocks=[ShockEvent(node_id="S04", severity=1.0, start_day=0, duration_days=8, reason="facility_fire")],
            horizon_days=14,
            budget_usd=180_000.0,
            stress_amplification=1.35,
            seed=42,
        ),
        Scenario(
            id="dual_upstream_shock",
            name="Dual Critical Supplier Shock (S01 + S05)",
            description=(
                "Simultaneous disruption at Silicon Wafer Foundry S01 and Battery Cell Producer S05 "
                "creates multi-path supply starvation across four manufacturing lines."
            ),
            shocks=[
                ShockEvent(node_id="S01", severity=0.9, start_day=0, duration_days=7, reason="export_halt"),
                ShockEvent(node_id="S05", severity=0.85, start_day=1, duration_days=6, reason="port_congestion"),
            ],
            horizon_days=14,
            budget_usd=220_000.0,
            stress_amplification=1.4,
            seed=108,
        ),
        Scenario(
            id="factory_f02_shutdown",
            name="Assembly Plant F02 Line Failure",
            description=(
                "Unplanned equipment failure drops Alpha-tier Factory F02 capacity by 95% for 7 days, "
                "impacting northern and southern warehouse reserves."
            ),
            shocks=[ShockEvent(node_id="F02", severity=0.95, start_day=0, duration_days=7, reason="equipment_failure")],
            horizon_days=14,
            budget_usd=160_000.0,
            stress_amplification=1.25,
            seed=256,
        ),
        Scenario(
            id="midstream_hub_disruption",
            name="Warehouse W03 + DC D05 Outage",
            description=(
                "Severe coastal weather disrupts South Port Vault W03 and Atlantic East DC D05, "
                "isolating major flagship retail destinations."
            ),
            shocks=[
                ShockEvent(node_id="W03", severity=0.9, start_day=0, duration_days=6, reason="storm_flood"),
                ShockEvent(node_id="D05", severity=0.85, start_day=1, duration_days=6, reason="power_grid_fault"),
            ],
            horizon_days=14,
            budget_usd=150_000.0,
            stress_amplification=1.3,
            seed=314,
        ),
    ]


def compute_node_index(network: SupplyChainNetwork) -> Tuple[Dict[str, int], List[str]]:
    """Stable topological-order mapping of node ID -> integer index."""
    ordered = sorted(network.nodes, key=lambda n: (n.tier_index, n.id))
    ids = [n.id for n in ordered]
    return {nid: idx for idx, nid in enumerate(ids)}, ids


def incoming_edges_by_target(network: SupplyChainNetwork) -> Dict[str, List[EdgeSpec]]:
    grouped: Dict[str, List[EdgeSpec]] = defaultdict(list)
    for edge in network.edges:
        grouped[edge.target].append(edge)
    return grouped
