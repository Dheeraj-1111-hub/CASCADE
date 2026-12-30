"""FastAPI endpoint integration tests for CASCADE."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_and_network_endpoints() -> None:
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["num_nodes"] == 51
    assert body["gnn_checkpoint_loaded"] is True

    rn = client.get("/api/network")
    assert rn.status_code == 200
    net = rn.json()
    assert len(net["network"]["nodes"]) == 51
    assert len(net["scenarios"]) == 4


def test_incident_parser_and_gnn_predict() -> None:
    rp = client.post(
        "/api/incident/parse",
        json={"text": "A fire disabled S04 for 8 days affecting F02 and F05."},
    )
    assert rp.status_code == 200
    assert rp.json()["event"]["affected_node_ids"] == ["S04"]
    assert len(rp.json()["shocks"]) == 1

    sc = client.get("/api/network").json()["scenarios"][0]
    rg = client.post("/api/gnn-predict", json={"scenario": sc})
    assert rg.status_code == 200
    data = rg.json()
    assert len(data["node_failure_prob"]) == 51
    assert data["inference_ms"] < 50.0


def test_optimize_and_benchmarks_and_history() -> None:
    sc = client.get("/api/network").json()["scenarios"][0]
    ro = client.post(
        "/api/optimize",
        json={
            "scenario": sc,
            "eval_trials": 120,
            "search_trials": 60,
            "risk_aversion": 0.25,
            "save_to_history": True,
        },
    )
    assert ro.status_code == 200
    out = ro.json()
    assert out["run_id"] is not None
    assert len(out["loss_histogram"]) == 16
    assert out["comparison"]["baseline_no_action"]["metrics"]["expected_loss_usd"] > 0
    assert len(out["gnn_predictions"]) == 51

    # Verify history recorded & clean up test run
    rh = client.get("/api/runs")
    assert rh.status_code == 200
    assert any(item["id"] == out["run_id"] for item in rh.json()["runs"])
    rd = client.delete(f"/api/runs/{out['run_id']}")
    assert rd.status_code == 200

    # Benchmarks endpoint
    rb = client.get("/api/benchmarks")
    assert rb.status_code == 200
    assert len(rb.json()["s04_budget_sweep"]) == 5
