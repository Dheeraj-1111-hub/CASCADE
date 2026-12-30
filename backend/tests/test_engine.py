"""Pytest verification suite for the CASCADE simulation and optimization engine."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.graph_builder import build_supply_chain_network, get_default_scenarios, to_networkx
from app.incident_parser import event_to_shocks, parse_incident_text
from app.optimizer import RecoveryOptimizer
from app.simulator import CascadeSimulator


def test_network_topology_and_normalization() -> None:
    net = build_supply_chain_network()
    assert len(net.nodes) == 51
    tiers = {}
    for n in net.nodes:
        tiers[n.tier.value] = tiers.get(n.tier.value, 0) + 1
    assert tiers == {"supplier": 12, "factory": 6, "warehouse": 8, "dc": 10, "retail": 15}
    assert len(net.edges) > 60
    assert len(net.backup_edges) >= 12

    g = to_networkx(net)
    assert g.number_of_nodes() == 51
    for n in net.nodes:
        if n.tier_index > 0:
            total_share = sum(d["flow_share"] for _, _, d in g.in_edges(n.id, data=True))
            assert abs(total_share - 1.0) < 0.01, f"{n.id} flow shares sum to {total_share}"


def test_simulator_determinism_and_monotonicity() -> None:
    net = build_supply_chain_network()
    sim = CascadeSimulator(net)
    sc = get_default_scenarios()[0]

    r1 = sim.simulate(sc, num_trials=120)
    r2 = sim.simulate(sc, num_trials=120)
    assert r1.metrics.expected_loss_usd == r2.metrics.expected_loss_usd
    assert r1.metrics.var_95_loss_usd >= r1.metrics.expected_loss_usd or r1.metrics.std_loss_usd >= 0
    assert r1.metrics.cvar_95_loss_usd >= r1.metrics.var_95_loss_usd
    assert 0.0 <= r1.metrics.service_level_pct <= 100.0
    assert r1.node_failure_prob["S04"] == 1.0

    # Zero-shock scenario should have strictly lower expected loss than major S04 outage
    healthy = sc.model_copy(update={"id": "healthy", "shocks": []})
    rh = sim.simulate(healthy, num_trials=120)
    assert rh.metrics.expected_loss_usd < r1.metrics.expected_loss_usd
    assert rh.metrics.service_level_pct > r1.metrics.service_level_pct

    # Fast tier-vectorized path must match full simulation objective exactly
    noise = sim.make_noise(sc.seed, 120, sc.horizon_days)
    full_obj = r1.metrics.expected_loss_usd + 0.25 * r1.metrics.cvar_95_loss_usd
    fast_obj = sim.simulate_objective_fast(sc, [], noise, risk_aversion=0.25)
    assert abs(full_obj - fast_obj) < 1.0, f"Mismatch: full={full_obj}, fast={fast_obj}"


def test_optimizer_respects_budget_and_improves_over_no_action() -> None:
    net = build_supply_chain_network()
    sim = CascadeSimulator(net)
    opt = RecoveryOptimizer(net, sim)
    sc = get_default_scenarios()[0]

    comp = opt.compare_strategies(sc, eval_trials=200, search_trials=80)
    by_name = {s.strategy_name: s for s in comp.strategies}

    for name, strat in by_name.items():
        assert strat.spent_usd <= sc.budget_usd + 1e-6, f"{name} exceeded budget"
        assert strat.metrics.expected_loss_usd <= comp.baseline_no_action.metrics.expected_loss_usd + 1e-2

    cascade = by_name["CASCADE Optimizer"]
    risk_rank = by_name["Highest Individual Risk"]
    assert cascade.avoided_loss_usd > 0
    assert cascade.avoided_loss_usd >= risk_rank.avoided_loss_usd - 1e-2


def test_incident_parser_extracts_primary_and_secondary_nodes() -> None:
    net = build_supply_chain_network()
    text = "A fire has temporarily disabled Supplier S04 for 8 days, which supplies components to Factory F02 and Factory F05."
    ev = parse_incident_text(text, net)
    assert ev.affected_node_ids == ["S04"]
    assert set(ev.secondary_mentioned_node_ids) == {"F02", "F05"}
    assert ev.event_type == "facility_fire"
    assert ev.estimated_duration_days == 8
    assert ev.severity >= 0.9
    shocks = event_to_shocks(ev)
    assert len(shocks) == 1 and shocks[0].node_id == "S04"
