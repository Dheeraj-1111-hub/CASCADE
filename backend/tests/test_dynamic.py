"""Integration tests for CASCADE's dynamic situation builder, CSV/JSON upload, live edits, and zero-shot GNN."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_dynamic_network_from_text_and_zero_shot_gnn() -> None:
    try:
        res = client.post(
            "/api/network/from-text",
            json={
                "text": (
                    "I run a pharma cold-chain network with 6 API labs, 3 bio plants, 4 cold storage warehouses, "
                    "5 distributors, and 8 hospitals with $120k daily demand and a $160k budget. "
                    "A cooling outage disables S02 for 6 days."
                )
            },
        )
        assert res.status_code == 200
        snap = res.json()
        assert snap["meta"]["domain"] == "pharma"
        assert snap["meta"]["is_custom"] is True
        assert snap["meta"]["num_nodes"] == 26  # 6+3+4+5+8
        assert snap["scenarios"][0]["shocks"][0]["node_id"] == "S02"
        assert snap["scenarios"][0]["budget_usd"] == 160_000.0

        # Zero-shot GNN inference on the 26-node custom graph (trained on 51 nodes!)
        gnn_res = client.post("/api/gnn-predict", json={"scenario": snap["scenarios"][0]})
        assert gnn_res.status_code == 200
        assert len(gnn_res.json()["node_failure_prob"]) == 26
        assert gnn_res.json()["zero_shot_custom_topology"] is True

        # Live node edit
        patch_res = client.patch(
            "/api/network/node/R01",
            json={"daily_demand_usd": 200_000.0, "buffer_days": 1.5},
        )
        assert patch_res.status_code == 200
        r01 = next(n for n in patch_res.json()["network"]["nodes"] if n["id"] == "R01")
        assert r01["daily_demand_usd"] == 200_000.0
        assert r01["buffer_days"] == 1.5

        # Live budget sweep on custom network
        sw = client.post(
            "/api/network/benchmarks/run",
            json={"scenario": snap["scenarios"][0], "eval_trials": 80, "search_trials": 40},
        )
        assert sw.status_code == 200
        assert len(sw.json()["s04_budget_sweep"]) >= 3
        assert sw.json()["num_nodes"] == 26
    finally:
        client.post("/api/network/reset")


def test_csv_template_roundtrip_and_cycle_rejection() -> None:
    try:
        tpl = client.get("/api/network/templates").json()
        up = client.post(
            "/api/network/upload-csv",
            json={
                "name": "Roundtrip CSV Network",
                "domain": "custom",
                "nodes_csv": tpl["nodes_csv"],
                "edges_csv": tpl["edges_csv"],
            },
        )
        assert up.status_code == 200
        assert up.json()["network"]["name"] == "Roundtrip CSV Network"
        assert up.json()["meta"]["num_nodes"] == 51

        # Reject malformed cyclic JSON network
        bad_net = {
            "name": "Cyclic",
            "nodes": [
                {"id": "A", "name": "A", "tier": "supplier", "tier_index": 0, "region": "N", "x": 0, "y": 0, "base_failure_prob": 0.01, "buffer_days": 1, "max_buffer_days": 2, "min_op_threshold": 0.2},
                {"id": "B", "name": "B", "tier": "factory", "tier_index": 1, "region": "N", "x": 0, "y": 0, "base_failure_prob": 0.01, "buffer_days": 1, "max_buffer_days": 2, "min_op_threshold": 0.2},
                {"id": "C", "name": "C", "tier": "retail", "tier_index": 4, "region": "N", "x": 0, "y": 0, "base_failure_prob": 0.01, "buffer_days": 1, "max_buffer_days": 2, "min_op_threshold": 0.2, "daily_demand_usd": 50000},
            ],
            "edges": [
                {"id": "A->B", "source": "A", "target": "B", "flow_share": 1.0, "reliability": 0.99},
                {"id": "B->A", "source": "B", "target": "A", "flow_share": 1.0, "reliability": 0.99},
            ],
            "backup_edges": [],
        }
        bad = client.post("/api/network/upload-json", json={"network": bad_net})
        assert bad.status_code == 400
        assert "cycle" in bad.json()["detail"].lower()
    finally:
        reset = client.post("/api/network/reset")
        assert reset.status_code == 200
        assert reset.json()["meta"]["is_custom"] is False
