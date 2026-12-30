"""Dynamic supply-chain network generator, validator, CSV/JSON importer, and NL situation parser.

Allows users to define ANY custom supply-chain situation at runtime (zero hardcoded topology required):
1. From interactive parameters (tier counts, industry domain, daily demand, redundancy, seed).
2. From plain-English situation descriptions (extracts topology + domain + demand + budget + incident).
3. From uploaded CSV (nodes.csv + edges.csv) or JSON files, validated and normalized.
"""

from __future__ import annotations

import csv
import io
import re
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

import networkx as nx
import numpy as np
from pydantic import BaseModel, Field

from .models import EdgeSpec, NodeSpec, NodeTier, Scenario, ShockEvent, SupplyChainNetwork

REGIONS = ["North", "South", "East", "West", "Central"]

DOMAIN_PRESETS: Dict[str, Dict[str, Any]] = {
    "electronics": {
        "label": "Electronics Manufacturing",
        "prefixes": ["S", "F", "W", "D", "R"],
        "tier_labels": ["Suppliers", "Factories", "Warehouses", "Dist. Centres", "Retail Stores"],
        "node_words": ["Component Vendor", "Assembly Plant", "Storage Depot", "Regional Hub", "Retail Store"],
        "default_demand": 90_000.0,
    },
    "pharma": {
        "label": "Pharma Cold-Chain",
        "prefixes": ["S", "F", "W", "D", "R"],
        "tier_labels": ["API Labs", "Bio Plants", "Cold Vaults", "Med Distributors", "Hospitals"],
        "node_words": ["API Supplier", "Formulation Plant", "Cold Storage", "Med Distributor", "Hospital Hub"],
        "default_demand": 110_000.0,
    },
    "automotive": {
        "label": "Automotive Supply Chain",
        "prefixes": ["S", "F", "W", "D", "R"],
        "tier_labels": ["Tier-2 Parts", "Assembly Lines", "Parts Depots", "Logistics Hubs", "Dealerships"],
        "node_words": ["Parts Supplier", "Assembly Line", "Parts Depot", "Freight Hub", "Auto Dealer"],
        "default_demand": 140_000.0,
    },
    "food": {
        "label": "Food & Grocery Logistics",
        "prefixes": ["S", "F", "W", "D", "R"],
        "tier_labels": ["Farms / Mills", "Processing", "Cold Hubs", "Regional DCs", "Supermarkets"],
        "node_words": ["Farm Producer", "Food Processor", "Cold Depot", "Grocery DC", "Supermarket"],
        "default_demand": 65_000.0,
    },
    "cloud": {
        "label": "Cloud / SaaS Infrastructure",
        "prefixes": ["S", "F", "W", "D", "R"],
        "tier_labels": ["Data Stores", "Core Services", "Queues / Cache", "API Gateways", "Client Regions"],
        "node_words": ["Database Node", "Core Service", "Message Queue", "API Gateway", "Edge Region"],
        "default_demand": 85_000.0,
    },
    "custom": {
        "label": "Custom Network",
        "prefixes": ["S", "F", "W", "D", "R"],
        "tier_labels": ["Suppliers", "Factories", "Warehouses", "Dist. Centres", "Retail"],
        "node_words": ["Source Node", "Process Node", "Buffer Node", "Hub Node", "Demand Node"],
        "default_demand": 80_000.0,
    },
}

TIER_ENUM_ORDER = [
    NodeTier.SUPPLIER,
    NodeTier.FACTORY,
    NodeTier.WAREHOUSE,
    NodeTier.DC,
    NodeTier.RETAIL,
]


class DynamicNetworkRequest(BaseModel):
    name: str = "Custom Supply Chain"
    domain: str = "electronics"
    supplier_count: int = Field(ge=2, le=18, default=8)
    factory_count: int = Field(ge=2, le=12, default=4)
    warehouse_count: int = Field(ge=2, le=14, default=5)
    dc_count: int = Field(ge=2, le=14, default=6)
    retail_count: int = Field(ge=2, le=20, default=10)
    avg_daily_demand_usd: float = Field(ge=5_000.0, le=2_000_000.0, default=85_000.0)
    budget_usd: float = Field(ge=10_000.0, le=5_000_000.0, default=150_000.0)
    redundancy: float = Field(ge=0.2, le=1.0, default=0.55, description="Higher = more upstream links per node")
    bottleneck_strength: float = Field(ge=0.1, le=0.9, default=0.55, description="Concentration on critical upstream nodes")
    horizon_days: int = Field(ge=5, le=30, default=14)
    stress_amplification: float = Field(ge=0.2, le=2.5, default=1.35)
    seed: int = 42
    shock_node_id: Optional[str] = None
    shock_severity: float = Field(ge=0.1, le=1.0, default=0.95)
    shock_duration_days: int = Field(ge=1, le=21, default=7)


def _layout_y(index: int, count: int) -> float:
    if count <= 1:
        return 50.0
    return round(8.0 + (84.0 * index) / (count - 1), 2)


def get_domain_meta(domain: str) -> Dict[str, Any]:
    return DOMAIN_PRESETS.get(domain.lower(), DOMAIN_PRESETS["custom"])


def build_dynamic_network(req: DynamicNetworkRequest) -> Tuple[SupplyChainNetwork, List[Scenario]]:
    """Build a valid, normalized, connected 5-tier network of ANY size and domain."""
    rng = np.random.default_rng(req.seed)
    meta = get_domain_meta(req.domain)
    counts = [
        req.supplier_count,
        req.factory_count,
        req.warehouse_count,
        req.dc_count,
        req.retail_count,
    ]
    tier_x = [8.0, 28.0, 48.0, 69.0, 90.0]

    # Scale intervention costs realistically to total daily retail flow so budgets remain meaningful
    total_daily_flow = req.retail_count * req.avg_daily_demand_usd
    cost_scale = float(np.clip(total_daily_flow / 1_300_000.0, 0.35, 3.5))

    nodes: List[NodeSpec] = []
    tier_ids: List[List[str]] = []

    for tier_idx, count in enumerate(counts):
        tier_enum = TIER_ENUM_ORDER[tier_idx]
        prefix = meta["prefixes"][tier_idx]
        word = meta["node_words"][tier_idx]
        ids_this_tier: List[str] = []

        for i in range(count):
            nid = f"{prefix}{i + 1:02d}"
            ids_this_tier.append(nid)
            region = REGIONS[i % len(REGIONS)]
            tags: List[str] = [req.domain]

            if tier_idx == 0:
                is_hot = i == min(1, count - 1)
                base_fail = float(0.030 if is_hot else rng.uniform(0.012, 0.025))
                buf = float(0.7 if is_hot else rng.uniform(1.0, 1.8))
                max_buf = 3.0
                min_op = 0.25
                daily_demand = 0.0
                outage_pen = round(6_500.0 * cost_scale, -2)
                repair_cost = round(float(rng.integers(75, 115) * 1000) * cost_scale, -3)
                protect_cost = round(float(rng.integers(32, 52) * 1000) * cost_scale, -3)
                buffer_cost = round(28_000.0 * cost_scale, -3)
                if is_hot:
                    tags.append("critical-bottleneck")
            elif tier_idx == 1:
                base_fail = float(rng.uniform(0.016, 0.028))
                buf = float(rng.uniform(0.6, 1.2))
                max_buf = 3.5
                min_op = 0.32
                daily_demand = 0.0
                outage_pen = round(10_500.0 * cost_scale, -2)
                repair_cost = round(float(rng.integers(90, 130) * 1000) * cost_scale, -3)
                protect_cost = round(float(rng.integers(42, 60) * 1000) * cost_scale, -3)
                buffer_cost = round(float(rng.integers(32, 44) * 1000) * cost_scale, -3)
            elif tier_idx == 2:
                base_fail = float(rng.uniform(0.010, 0.020))
                buf = float(rng.uniform(1.2, 2.2))
                max_buf = 4.5
                min_op = 0.22
                daily_demand = 0.0
                outage_pen = round(4_800.0 * cost_scale, -2)
                repair_cost = round(float(rng.integers(58, 86) * 1000) * cost_scale, -3)
                protect_cost = round(float(rng.integers(26, 40) * 1000) * cost_scale, -3)
                buffer_cost = round(float(rng.integers(24, 36) * 1000) * cost_scale, -3)
            elif tier_idx == 3:
                base_fail = float(rng.uniform(0.011, 0.022))
                buf = float(rng.uniform(0.7, 1.3))
                max_buf = 3.0
                min_op = 0.25
                daily_demand = 0.0
                outage_pen = round(5_500.0 * cost_scale, -2)
                repair_cost = round(float(rng.integers(54, 80) * 1000) * cost_scale, -3)
                protect_cost = round(float(rng.integers(24, 38) * 1000) * cost_scale, -3)
                buffer_cost = round(float(rng.integers(22, 34) * 1000) * cost_scale, -3)
            else:
                base_fail = float(rng.uniform(0.006, 0.013))
                buf = float(rng.uniform(0.35, 0.75))
                max_buf = 2.0
                min_op = 0.15
                daily_demand = round(float(req.avg_daily_demand_usd * rng.uniform(0.7, 1.35)), -2)
                if i % max(1, count // 3) == 0:
                    daily_demand = round(daily_demand * 1.3, -2)
                    tags.append("flagship-demand")
                outage_pen = 0.0
                repair_cost = round(38_000.0 * cost_scale, -3)
                protect_cost = round(22_000.0 * cost_scale, -3)
                buffer_cost = round(20_000.0 * cost_scale, -3)

            nodes.append(
                NodeSpec(
                    id=nid,
                    name=f"{region} {word} {i + 1}",
                    tier=tier_enum,
                    tier_index=tier_idx,
                    region=region,
                    x=tier_x[tier_idx],
                    y=_layout_y(i, count),
                    capacity=1.0,
                    base_failure_prob=round(base_fail, 4),
                    buffer_days=round(buf, 2),
                    max_buffer_days=max_buf,
                    min_op_threshold=min_op,
                    daily_demand_usd=daily_demand,
                    outage_penalty_usd=max(0.0, outage_pen),
                    repair_cost_usd=max(5_000.0, repair_cost),
                    protect_cost_usd=max(4_000.0, protect_cost),
                    buffer_cost_usd=max(3_000.0, buffer_cost),
                    tags=tags,
                )
            )
        tier_ids.append(ids_this_tier)

    # Generate normalized directed edges tier -> tier+1 with configurable bottleneck & redundancy
    edges: List[EdgeSpec] = []
    backup_edges: List[EdgeSpec] = []
    existing_pairs = set()

    # Track outgoing count so we pick a compelling default bottleneck supplier
    for t in range(4):
        srcs = tier_ids[t]
        dsts = tier_ids[t + 1]
        max_k = len(srcs)
        base_k = max(2, min(max_k, int(round(1.5 + req.redundancy * min(3.0, max_k - 1)))))
        anchor_idx = min(1, len(srcs) - 1) if t == 0 else min(0, len(srcs) - 1)
        anchor_id = srcs[anchor_idx]

        for d_i, dst in enumerate(dsts):
            chosen: List[str] = []
            # Concentrate flow on anchor node in tier 0/1 to model realistic single-source bottlenecks
            if (t == 0 or t == 1) and rng.random() < (0.35 + 0.55 * req.bottleneck_strength):
                chosen.append(anchor_id)

            # Regional affinity + randomness for remaining suppliers
            candidates = [s for s in srcs if s not in chosen]
            rng.shuffle(candidates)
            while len(chosen) < base_k and candidates:
                chosen.append(candidates.pop())

            raw_weights = []
            for s in chosen:
                if s == anchor_id and (t == 0 or t == 1):
                    raw_weights.append(float(rng.uniform(1.4, 1.4 + 1.8 * req.bottleneck_strength)))
                else:
                    raw_weights.append(float(rng.uniform(0.5, 1.15)))
            total_w = sum(raw_weights)

            for s, rw in zip(chosen, raw_weights):
                share = rw / total_w
                rel = float(rng.uniform(0.955, 0.992))
                lead = 1 if t >= 2 else int(rng.choice([1, 2]))
                edges.append(
                    EdgeSpec(
                        id=f"{s}->{dst}",
                        source=s,
                        target=dst,
                        flow_share=round(share, 4),
                        reliability=round(rel, 4),
                        lead_time_days=lead,
                        is_backup=False,
                        is_critical=share >= 0.42,
                    )
                )
                existing_pairs.add((s, dst))

            # Add 1 standby backup reroute edge per target if an alternate healthy upstream exists
            alternates = [s for s in srcs if (s, dst) not in existing_pairs]
            if alternates and (d_i % 2 == 0 or len(backup_edges) < 16):
                alt = str(rng.choice(alternates))
                existing_pairs.add((alt, dst))
                bk_share = round(float(rng.uniform(0.34, 0.46)), 2)
                bk_cost = round(float(rng.integers(26, 52) * 1000) * cost_scale, -3)
                backup_edges.append(
                    EdgeSpec(
                        id=f"BK:{alt}->{dst}",
                        source=alt,
                        target=dst,
                        flow_share=0.0,
                        reliability=0.985,
                        lead_time_days=1,
                        is_backup=True,
                        is_critical=False,
                        activation_cost_usd=max(4_000.0, bk_cost),
                        backup_capacity_share=bk_share,
                    )
                )

    network = SupplyChainNetwork(
        name=req.name,
        nodes=nodes,
        edges=edges,
        backup_edges=backup_edges[:24],
    )

    # Identify top bottlenecks dynamically from actual edge shares/out-degree
    out_weight = defaultdict(float)
    for e in edges:
        out_weight[e.source] += e.flow_share
    top_suppliers = sorted(tier_ids[0], key=lambda nid: out_weight[nid], reverse=True)
    top_factories = sorted(tier_ids[1], key=lambda nid: out_weight[nid], reverse=True)
    top_hubs = sorted(tier_ids[2] + tier_ids[3], key=lambda nid: out_weight[nid], reverse=True)

    primary_target = (
        req.shock_node_id
        if req.shock_node_id and any(n.id == req.shock_node_id for n in nodes)
        else top_suppliers[0]
    )
    second_sup = top_suppliers[1] if len(top_suppliers) > 1 else top_suppliers[0]

    scenarios = [
        Scenario(
            id=f"primary_{primary_target.lower()}",
            name=f"Critical Disruption: {primary_target}",
            description=(
                f"Major outage hits highest-impact upstream node {primary_target} ({meta['node_words'][0]}) "
                f"at {int(req.shock_severity * 100)}% severity for {req.shock_duration_days} days."
            ),
            shocks=[
                ShockEvent(
                    node_id=primary_target,
                    severity=req.shock_severity,
                    start_day=0,
                    duration_days=req.shock_duration_days,
                    reason="primary_disruption",
                )
            ],
            horizon_days=req.horizon_days,
            budget_usd=req.budget_usd,
            stress_amplification=req.stress_amplification,
            seed=req.seed,
        ),
        Scenario(
            id="dual_upstream",
            name=f"Dual Shock ({top_suppliers[0]} + {second_sup})",
            description=f"Simultaneous upstream failure at {top_suppliers[0]} and {second_sup}.",
            shocks=[
                ShockEvent(node_id=top_suppliers[0], severity=0.9, start_day=0, duration_days=7, reason="supply_halt"),
                ShockEvent(node_id=second_sup, severity=0.85, start_day=1, duration_days=6, reason="logistics_delay"),
            ],
            horizon_days=req.horizon_days,
            budget_usd=round(req.budget_usd * 1.2, -3),
            stress_amplification=req.stress_amplification,
            seed=req.seed + 17,
        ),
        Scenario(
            id=f"midstream_{top_factories[0].lower()}",
            name=f"{meta['node_words'][1]} {top_factories[0]} Outage",
            description=f"Equipment breakdown drops {top_factories[0]} capacity by 95% for 7 days.",
            shocks=[
                ShockEvent(node_id=top_factories[0], severity=0.95, start_day=0, duration_days=7, reason="equipment_failure")
            ],
            horizon_days=req.horizon_days,
            budget_usd=round(req.budget_usd * 0.9, -3),
            stress_amplification=req.stress_amplification,
            seed=req.seed + 31,
        ),
        Scenario(
            id="hub_outage",
            name=f"Midstream Hub ({top_hubs[0]}) Disruption",
            description=f"Regional hub {top_hubs[0]} goes offline, threatening downstream delivery.",
            shocks=[
                ShockEvent(node_id=top_hubs[0], severity=0.9, start_day=0, duration_days=6, reason="hub_disruption")
            ],
            horizon_days=req.horizon_days,
            budget_usd=round(req.budget_usd * 0.85, -3),
            stress_amplification=req.stress_amplification,
            seed=req.seed + 53,
        ),
    ]
    return network, scenarios


def _parse_money(raw: str, mult: str) -> float:
    val = float(raw.replace(",", ""))
    m = (mult or "").lower()
    if m in ("m", "million"):
        return val * 1_000_000.0
    if m in ("k", "thousand"):
        return val * 1_000.0
    return val


def parse_situation_text(text: str) -> Tuple[DynamicNetworkRequest, Dict[str, Any]]:
    """Extract a complete dynamic network specification + shock scenario from plain English."""
    lower = text.lower()

    # Detect domain
    domain = "custom"
    if any(w in lower for w in ("pharma", "vaccine", "medicine", "hospital", "cold-chain", "cold chain", "bio", "api lab")):
        domain = "pharma"
    elif any(w in lower for w in ("auto", "car", "vehicle", "dealer", "ev ", "battery", "chassis")):
        domain = "automotive"
    elif any(w in lower for w in ("food", "grocery", "farm", "supermarket", "produce", "dairy", "beverage")):
        domain = "food"
    elif any(w in lower for w in ("cloud", "saas", "server", "database", "microservice", "api gateway", "data center", "datacenter")):
        domain = "cloud"
    elif any(w in lower for w in ("electronic", "chip", "semiconductor", "wafer", "pcb", "laptop", "phone")):
        domain = "electronics"

    meta = get_domain_meta(domain)

    def _find_count(patterns: List[str], default: int, lo: int = 2, hi: int = 18) -> int:
        for pat in patterns:
            m = re.search(pat, lower)
            if m:
                return max(lo, min(hi, int(m.group(1))))
        return default

    adj = r"(?:[a-z0-9-]+\s+){0,2}"
    sup_c = _find_count([rf"(\d+)\s+{adj}(?:supplier|vendor|lab|farm|producer|database|data\s*store|db)s?"], 8, 2, 18)
    fac_c = _find_count([rf"(\d+)\s+{adj}(?:factor(?:y|ies)|plant|assembly|processor|service|cluster|line)s?"], 4, 2, 12)
    war_c = _find_count([rf"(\d+)\s+{adj}(?:warehouse|depot|vault|cold\s*storage|queue|cache)s?"], 5, 2, 14)
    dc_c = _find_count([rf"(\d+)\s+{adj}(?:distribution\s*cent(?:er|re)|dc|distributor|hub|gateway)s?"], 6, 2, 14)
    ret_c = _find_count([rf"(\d+)\s+{adj}(?:retail|store|hospital|pharmac(?:y|ies)|dealer|dealership|supermarket|region|customer|outlet)s?"], 10, 2, 20)

    # Demand extraction (supports "$120k daily demand" and "demand of $120k")
    demand = float(meta["default_demand"])
    dm = re.search(r"(?:demand|sales|revenue)\s*(?:of|is|around|~|:)?\s*\$?\s*([\d,]+(?:\.\d+)?)\s*(k|m|thousand|million)?", lower)
    if not dm:
        dm = re.search(r"\$?\s*([\d,]+(?:\.\d+)?)\s*(k|m|thousand|million)?\s*(?:average\s+)?(?:per\s*day|/day|daily)", lower)
    if dm:
        parsed_d = _parse_money(dm.group(1), dm.group(2) or "")
        if 5_000.0 <= parsed_d <= 2_000_000.0:
            demand = parsed_d

    # Budget extraction (supports "budget of $160k" and "$160k budget")
    budget = 150_000.0
    bm = re.search(r"budget\s*(?:of|is|:|around)?\s*\$?\s*([\d,]+(?:\.\d+)?)\s*(k|m|thousand|million)?", lower)
    if not bm:
        bm = re.search(r"\$?\s*([\d,]+(?:\.\d+)?)\s*(k|m|thousand|million)?\s*(?:recovery\s+|emergency\s+)?budget", lower)
    if bm:
        parsed_b = _parse_money(bm.group(1), bm.group(2) or "")
        if 10_000.0 <= parsed_b <= 5_000_000.0:
            budget = parsed_b

    # Duration extraction
    dur_m = re.search(r"(?:for\s+)?(\d+)\s*(?:day|days|d)\b", lower)
    duration = max(1, min(21, int(dur_m.group(1)))) if dur_m else 7

    # Severity extraction
    pct_m = re.search(r"(\d{1,3})\s*%", lower)
    if pct_m:
        severity = max(0.15, min(1.0, int(pct_m.group(1)) / 100.0))
    elif any(w in lower for w in ("total", "fire", "offline", "disabled", "down", "shutdown", "flood", "outage")):
        severity = 0.95
    else:
        severity = 0.80

    # Target node extraction (e.g. S02, S2, F01, etc.)
    shock_node: Optional[str] = None
    nm = re.search(r"\b([SFWDR])(\d{1,2})\b", text, re.IGNORECASE)
    if nm:
        shock_node = f"{nm.group(1).upper()}{int(nm.group(2)):02d}"

    req = DynamicNetworkRequest(
        name=f"Live {meta['label']} ({sup_c + fac_c + war_c + dc_c + ret_c}-Node)",
        domain=domain,
        supplier_count=sup_c,
        factory_count=fac_c,
        warehouse_count=war_c,
        dc_count=dc_c,
        retail_count=ret_c,
        avg_daily_demand_usd=demand,
        budget_usd=budget,
        shock_node_id=shock_node,
        shock_severity=severity,
        shock_duration_days=duration,
        seed=abs(hash(text.strip())) % 9000 + 100,
    )

    summary = {
        "detected_domain": meta["label"],
        "tier_counts": {
            meta["tier_labels"][0]: sup_c,
            meta["tier_labels"][1]: fac_c,
            meta["tier_labels"][2]: war_c,
            meta["tier_labels"][3]: dc_c,
            meta["tier_labels"][4]: ret_c,
        },
        "avg_daily_demand_usd": demand,
        "budget_usd": budget,
        "shock_node_id": shock_node or "auto (top bottleneck)",
        "shock_severity_pct": int(round(severity * 100)),
        "shock_duration_days": duration,
    }
    return req, summary


def validate_and_normalize_network(network: SupplyChainNetwork) -> Tuple[SupplyChainNetwork, List[Scenario]]:
    """Validate uploaded JSON/CSV network, normalize incoming flow shares, and auto-create scenarios."""
    if len(network.nodes) < 3:
        raise ValueError("Network must contain at least 3 nodes.")
    node_ids = [n.id for n in network.nodes]
    if len(set(node_ids)) != len(node_ids):
        raise ValueError("Duplicate node IDs found. Every node must have a unique ID.")
    id_set = set(node_ids)

    valid_edges: List[EdgeSpec] = []
    for e in network.edges:
        if e.source not in id_set or e.target not in id_set:
            raise ValueError(f"Edge '{e.id}' references unknown node ({e.source} -> {e.target}).")
        if e.source == e.target:
            raise ValueError(f"Self-loop edge not allowed on node '{e.source}'.")
        valid_edges.append(e)

    if not valid_edges:
        raise ValueError("Network must contain at least 1 directed edge.")

    # Normalize flow shares per target node so inputs sum to 1.0
    by_target: Dict[str, List[EdgeSpec]] = defaultdict(list)
    for e in valid_edges:
        by_target[e.target].append(e)

    normalized_edges: List[EdgeSpec] = []
    for dst, elist in by_target.items():
        total = sum(max(0.0, e.flow_share) for e in elist)
        for e in elist:
            share = (max(0.0, e.flow_share) / total) if total > 0 else (1.0 / len(elist))
            normalized_edges.append(e.model_copy(update={"flow_share": round(share, 4), "is_critical": share >= 0.42}))

    # Validate backup edges
    valid_backups = [
        b for b in network.backup_edges if b.source in id_set and b.target in id_set and b.source != b.target
    ]

    # Ensure DAG (no cycles)
    g = nx.DiGraph()
    g.add_nodes_from(node_ids)
    g.add_edges_from((e.source, e.target) for e in normalized_edges)
    if not nx.is_directed_acyclic_graph(g):
        raise ValueError("Uploaded network contains a cycle. Supply-chain graph must be a directed acyclic graph (DAG).")

    # Auto-assign coordinates by tier_index for clean rendering
    by_tier: Dict[int, List[NodeSpec]] = defaultdict(list)
    for n in network.nodes:
        by_tier[n.tier_index].append(n)
    tier_x = {0: 8.0, 1: 28.0, 2: 48.0, 3: 69.0, 4: 90.0}
    positioned_nodes: List[NodeSpec] = []
    for t_idx, nlist in by_tier.items():
        for i, n in enumerate(sorted(nlist, key=lambda x: x.id)):
            positioned_nodes.append(
                n.model_copy(update={"x": tier_x.get(t_idx, 50.0), "y": _layout_y(i, len(nlist))})
            )

    clean_net = SupplyChainNetwork(
        name=network.name or "Uploaded Custom Network",
        nodes=positioned_nodes,
        edges=normalized_edges,
        backup_edges=valid_backups,
    )

    # Auto-build initial scenario targeting highest-impact source node
    out_w = defaultdict(float)
    for e in normalized_edges:
        out_w[e.source] += e.flow_share
    sources = sorted([n.id for n in positioned_nodes if n.tier_index == 0] or node_ids, key=lambda x: out_w[x], reverse=True)
    total_retail = sum(n.daily_demand_usd for n in positioned_nodes if n.tier_index == 4)
    auto_budget = round(max(40_000.0, min(500_000.0, total_retail * 0.14)), -3)

    scenarios = [
        Scenario(
            id=f"uploaded_{sources[0].lower()}",
            name=f"Critical Disruption: {sources[0]}",
            description=f"Auto-generated shock targeting highest-dependency node {sources[0]}.",
            shocks=[ShockEvent(node_id=sources[0], severity=0.95, start_day=0, duration_days=7, reason="disruption")],
            horizon_days=14,
            budget_usd=auto_budget,
            stress_amplification=1.35,
            seed=42,
        )
    ]
    if len(sources) > 1:
        scenarios.append(
            Scenario(
                id="uploaded_dual",
                name=f"Dual Shock ({sources[0]} + {sources[1]})",
                description=f"Simultaneous disruption at {sources[0]} and {sources[1]}.",
                shocks=[
                    ShockEvent(node_id=sources[0], severity=0.9, start_day=0, duration_days=7, reason="disruption"),
                    ShockEvent(node_id=sources[1], severity=0.85, start_day=1, duration_days=6, reason="disruption"),
                ],
                horizon_days=14,
                budget_usd=round(auto_budget * 1.2, -3),
                stress_amplification=1.35,
                seed=99,
            )
        )
    return clean_net, scenarios


def parse_csv_bundle(nodes_csv: str, edges_csv: str, name: str = "CSV Uploaded Network") -> Tuple[SupplyChainNetwork, List[Scenario]]:
    """Build a SupplyChainNetwork directly from user-uploaded nodes.csv and edges.csv."""
    tier_map = {
        "supplier": (NodeTier.SUPPLIER, 0),
        "factory": (NodeTier.FACTORY, 1),
        "warehouse": (NodeTier.WAREHOUSE, 2),
        "dc": (NodeTier.DC, 3),
        "retail": (NodeTier.RETAIL, 4),
    }

    nodes: List[NodeSpec] = []
    reader = csv.DictReader(io.StringIO(nodes_csv.strip()))
    for row in reader:
        norm = {k.strip().lower(): (v.strip() if v is not None else "") for k, v in row.items() if k}
        nid = norm.get("id")
        if not nid:
            continue
        raw_tier = norm.get("tier", "supplier").lower()
        tier_enum, t_idx = tier_map.get(raw_tier, (NodeTier.SUPPLIER, 0))
        buf = float(norm.get("buffer_days") or 1.0)
        nodes.append(
            NodeSpec(
                id=nid,
                name=norm.get("name") or nid,
                tier=tier_enum,
                tier_index=t_idx,
                region=norm.get("region") or "Central",
                x=0.0,
                y=0.0,
                base_failure_prob=float(norm.get("base_failure_prob") or 0.018),
                buffer_days=buf,
                max_buffer_days=max(buf + 1.5, float(norm.get("max_buffer_days") or 3.5)),
                min_op_threshold=float(norm.get("min_op_threshold") or (0.25 if t_idx > 0 else 0.1)),
                daily_demand_usd=float(norm.get("daily_demand_usd") or (80_000.0 if t_idx == 4 else 0.0)),
                outage_penalty_usd=float(norm.get("outage_penalty_usd") or (0.0 if t_idx == 4 else 6_000.0)),
                repair_cost_usd=float(norm.get("repair_cost_usd") or 80_000.0),
                protect_cost_usd=float(norm.get("protect_cost_usd") or 38_000.0),
                buffer_cost_usd=float(norm.get("buffer_cost_usd") or 30_000.0),
            )
        )

    edges: List[EdgeSpec] = []
    backups: List[EdgeSpec] = []
    ereader = csv.DictReader(io.StringIO(edges_csv.strip()))
    for row in ereader:
        norm = {k.strip().lower(): (v.strip() if v is not None else "") for k, v in row.items() if k}
        src = norm.get("source")
        dst = norm.get("target")
        if not src or not dst:
            continue
        is_bk = norm.get("is_backup", "false").lower() in ("true", "1", "yes")
        if is_bk:
            backups.append(
                EdgeSpec(
                    id=f"BK:{src}->{dst}",
                    source=src,
                    target=dst,
                    flow_share=0.0,
                    reliability=float(norm.get("reliability") or 0.985),
                    lead_time_days=int(norm.get("lead_time_days") or 1),
                    is_backup=True,
                    activation_cost_usd=float(norm.get("activation_cost_usd") or 36_000.0),
                    backup_capacity_share=float(norm.get("backup_capacity_share") or 0.40),
                )
            )
        else:
            edges.append(
                EdgeSpec(
                    id=f"{src}->{dst}",
                    source=src,
                    target=dst,
                    flow_share=float(norm.get("flow_share") or 1.0),
                    reliability=float(norm.get("reliability") or 0.975),
                    lead_time_days=int(norm.get("lead_time_days") or 1),
                    is_backup=False,
                )
            )

    net = SupplyChainNetwork(name=name, nodes=nodes, edges=edges, backup_edges=backups)
    return validate_and_normalize_network(net)


def build_csv_templates(network: SupplyChainNetwork) -> Dict[str, str]:
    """Export the active network as editable CSV templates (nodes.csv & edges.csv)."""
    n_buf = io.StringIO()
    n_fields = [
        "id", "name", "tier", "region", "daily_demand_usd", "outage_penalty_usd",
        "buffer_days", "min_op_threshold", "base_failure_prob",
        "repair_cost_usd", "protect_cost_usd", "buffer_cost_usd",
    ]
    nw = csv.DictWriter(n_buf, fieldnames=n_fields)
    nw.writeheader()
    for n in network.nodes:
        nw.writerow({k: (n.tier.value if k == "tier" else getattr(n, k)) for k in n_fields})

    e_buf = io.StringIO()
    e_fields = [
        "source", "target", "flow_share", "reliability", "lead_time_days",
        "is_backup", "activation_cost_usd", "backup_capacity_share",
    ]
    ew = csv.DictWriter(e_buf, fieldnames=e_fields)
    ew.writeheader()
    for e in network.edges + network.backup_edges:
        ew.writerow({k: getattr(e, k) for k in e_fields})

    return {"nodes_csv": n_buf.getvalue(), "edges_csv": e_buf.getvalue()}
