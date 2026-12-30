"""FastAPI backend serving the dynamic CASCADE resilience intelligence engine & dashboard."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .database import RunStore
from .graph_builder import build_supply_chain_network, get_default_scenarios
from .incident_parser import event_to_shocks, parse_incident_text
from .models import Intervention, Scenario, ShockEvent, SimulationResult, StructuredIncidentEvent, SupplyChainNetwork
from .network_factory import (
    DOMAIN_PRESETS,
    DynamicNetworkRequest,
    build_csv_templates,
    build_dynamic_network,
    get_domain_meta,
    parse_csv_bundle,
    parse_situation_text,
    validate_and_normalize_network,
)
from .optimizer import RecoveryOptimizer, generate_candidate_interventions
from .risk_model import load_gnn_checkpoint, predict_scenario_risk_gnn, save_gnn_checkpoint, train_and_benchmark_gnn
from .simulator import CascadeSimulator

BASE_DIR = Path(__file__).resolve().parents[2]
ARTIFACTS_DIR = BASE_DIR / "artifacts"
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"
GNN_CKPT = ARTIFACTS_DIR / "cascade_gnn.pt"
BENCH_JSON = ARTIFACTS_DIR / "benchmark_results.json"
DB_PATH = ARTIFACTS_DIR / "cascade_runs.db"

app = FastAPI(
    title="CASCADE Resilience Intelligence Engine",
    version="2.0.0",
    description="Dynamic supply-chain cascading failure simulation, recovery optimization, and Graph ML risk API.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class EngineState:
    """Thread-safe container for the active dynamic supply-chain network."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.network: SupplyChainNetwork = build_supply_chain_network()
        self.simulator: CascadeSimulator = CascadeSimulator(self.network)
        self.optimizer: RecoveryOptimizer = RecoveryOptimizer(self.network, self.simulator)
        self.scenarios: List[Scenario] = get_default_scenarios()
        self.domain: str = "electronics"
        self.tier_labels: List[str] = get_domain_meta("electronics")["tier_labels"]
        self.is_custom: bool = False

    def swap(
        self,
        network: SupplyChainNetwork,
        scenarios: List[Scenario],
        domain: str = "custom",
        is_custom: bool = True,
    ) -> None:
        with self.lock:
            self.network = network
            self.simulator = CascadeSimulator(network)
            self.optimizer = RecoveryOptimizer(network, self.simulator)
            self.scenarios = scenarios
            self.domain = domain
            self.tier_labels = get_domain_meta(domain)["tier_labels"]
            self.is_custom = is_custom

    def snapshot(self) -> Dict[str, Any]:
        with self.lock:
            return {
                "network": self.network.model_dump(),
                "scenarios": [s.model_dump() for s in self.scenarios],
                "meta": {
                    "domain": self.domain,
                    "tier_labels": self.tier_labels,
                    "is_custom": self.is_custom,
                    "total_daily_demand_usd": sum(n.daily_demand_usd for n in self.network.nodes if n.tier_index == 4),
                    "num_nodes": len(self.network.nodes),
                    "num_edges": len(self.network.edges),
                    "num_backup_edges": len(self.network.backup_edges),
                },
            }


STATE = EngineState()
RUN_STORE = RunStore(DB_PATH)
GNN_MODEL = load_gnn_checkpoint(GNN_CKPT)
if GNN_MODEL is not None:
    predict_scenario_risk_gnn(GNN_MODEL, STATE.simulator, STATE.scenarios[0])


def _ensure_gnn_loaded():
    global GNN_MODEL
    if GNN_MODEL is None:
        GNN_MODEL, _ = train_and_benchmark_gnn(STATE.network, num_train=80, num_test=24, mc_trials_per_ep=60, epochs=90)
        save_gnn_checkpoint(GNN_MODEL, GNN_CKPT)
    return GNN_MODEL


class SimulateRequest(BaseModel):
    scenario: Scenario
    interventions: List[Intervention] = Field(default_factory=list)
    num_trials: int = Field(ge=40, le=1000, default=320)


class OptimizeRequest(BaseModel):
    scenario: Scenario
    eval_trials: int = Field(ge=80, le=800, default=320)
    search_trials: int = Field(ge=40, le=400, default=140)
    risk_aversion: float = Field(ge=0.0, le=1.0, default=0.25)
    save_to_history: bool = True


class IncidentParseRequest(BaseModel):
    text: str = Field(min_length=5, max_length=2000)


class SituationTextRequest(BaseModel):
    text: str = Field(min_length=8, max_length=3000)


class CsvUploadRequest(BaseModel):
    name: str = "Uploaded CSV Network"
    domain: str = "custom"
    nodes_csv: str = Field(min_length=10)
    edges_csv: str = Field(min_length=10)


class JsonUploadRequest(BaseModel):
    network: SupplyChainNetwork
    domain: str = "custom"


class NodeUpdateRequest(BaseModel):
    name: Optional[str] = None
    daily_demand_usd: Optional[float] = Field(default=None, ge=0.0)
    outage_penalty_usd: Optional[float] = Field(default=None, ge=0.0)
    buffer_days: Optional[float] = Field(default=None, ge=0.0, le=20.0)
    min_op_threshold: Optional[float] = Field(default=None, ge=0.0, le=0.95)
    base_failure_prob: Optional[float] = Field(default=None, ge=0.0, le=0.5)
    repair_cost_usd: Optional[float] = Field(default=None, ge=0.0)
    protect_cost_usd: Optional[float] = Field(default=None, ge=0.0)
    buffer_cost_usd: Optional[float] = Field(default=None, ge=0.0)


class LiveSweepRequest(BaseModel):
    scenario: Scenario
    eval_trials: int = Field(ge=80, le=400, default=200)
    search_trials: int = Field(ge=40, le=200, default=90)


class GnnPredictRequest(BaseModel):
    scenario: Scenario


def _build_histogram(baseline_losses: List[float], opt_losses: List[float], bins: int = 16) -> List[Dict[str, Any]]:
    if not baseline_losses:
        return []
    all_vals = baseline_losses + (opt_losses or [])
    lo = min(all_vals)
    hi = max(all_vals)
    if hi <= lo:
        hi = lo + 1.0
    width = (hi - lo) / bins
    out: List[Dict[str, Any]] = []
    for i in range(bins):
        b0 = lo + i * width
        b1 = b0 + width
        is_last = i == bins - 1
        bc = sum(1 for v in baseline_losses if (b0 <= v <= b1 if is_last else b0 <= v < b1))
        oc = sum(1 for v in opt_losses if (b0 <= v <= b1 if is_last else b0 <= v < b1))
        out.append(
            {
                "bin_start": round(b0, 0),
                "bin_end": round(b1, 0),
                "label": f"${b0 / 1e6:.2f}M" if b0 >= 1e6 else f"${b0 / 1e3:.0f}k",
                "no_action": bc,
                "cascade": oc,
            }
        )
    return out


def _gnn_mae_vs_mc(gnn_probs: Dict[str, float], mc_probs: Dict[str, float]) -> float:
    keys = [k for k in mc_probs if k in gnn_probs]
    if not keys:
        return 0.0
    return round(sum(abs(gnn_probs[k] - mc_probs[k]) for k in keys) / len(keys), 4)


@app.get("/api/health")
def health() -> Dict[str, Any]:
    with STATE.lock:
        return {
            "status": "ok",
            "service": "CASCADE Resilience Intelligence Engine",
            "num_nodes": len(STATE.network.nodes),
            "num_edges": len(STATE.network.edges),
            "num_backup_edges": len(STATE.network.backup_edges),
            "is_custom_network": STATE.is_custom,
            "domain": STATE.domain,
            "gnn_checkpoint_loaded": GNN_MODEL is not None,
            "benchmarks_available": BENCH_JSON.exists(),
            "saved_runs": len(RUN_STORE.list_runs(limit=100)),
        }


@app.get("/api/network")
def get_network() -> Dict[str, Any]:
    return STATE.snapshot()


@app.get("/api/network/domains")
def list_domains() -> Dict[str, Any]:
    return {
        "domains": [
            {"id": key, "label": val["label"], "tier_labels": val["tier_labels"], "default_demand": val["default_demand"]}
            for key, val in DOMAIN_PRESETS.items()
        ]
    }


@app.get("/api/network/templates")
def get_templates() -> Dict[str, Any]:
    with STATE.lock:
        net = STATE.network
    csvs = build_csv_templates(net)
    return {
        "network_json": net.model_dump(),
        "nodes_csv": csvs["nodes_csv"],
        "edges_csv": csvs["edges_csv"],
    }


@app.post("/api/network/generate")
def generate_network_endpoint(req: DynamicNetworkRequest) -> Dict[str, Any]:
    net, scenarios = build_dynamic_network(req)
    STATE.swap(net, scenarios, domain=req.domain, is_custom=True)
    return STATE.snapshot()


@app.post("/api/network/from-text")
def generate_from_text_endpoint(req: SituationTextRequest) -> Dict[str, Any]:
    dyn_req, summary = parse_situation_text(req.text)
    net, scenarios = build_dynamic_network(dyn_req)
    STATE.swap(net, scenarios, domain=dyn_req.domain, is_custom=True)
    snap = STATE.snapshot()
    snap["parsed_situation"] = summary
    snap["generated_request"] = dyn_req.model_dump()
    return snap


@app.post("/api/network/upload-json")
def upload_json_endpoint(req: JsonUploadRequest) -> Dict[str, Any]:
    try:
        net, scenarios = validate_and_normalize_network(req.network)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    STATE.swap(net, scenarios, domain=req.domain, is_custom=True)
    return STATE.snapshot()


@app.post("/api/network/upload-csv")
def upload_csv_endpoint(req: CsvUploadRequest) -> Dict[str, Any]:
    try:
        net, scenarios = parse_csv_bundle(req.nodes_csv, req.edges_csv, name=req.name)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid CSV format: {exc}") from exc
    STATE.swap(net, scenarios, domain=req.domain, is_custom=True)
    return STATE.snapshot()


@app.post("/api/network/reset")
def reset_network_endpoint() -> Dict[str, Any]:
    STATE.swap(build_supply_chain_network(), get_default_scenarios(), domain="electronics", is_custom=False)
    return STATE.snapshot()


@app.patch("/api/network/node/{node_id}")
def update_node_endpoint(node_id: str, req: NodeUpdateRequest) -> Dict[str, Any]:
    with STATE.lock:
        found = False
        new_nodes = []
        for n in STATE.network.nodes:
            if n.id == node_id:
                found = True
                updates = {k: v for k, v in req.model_dump().items() if v is not None}
                if "buffer_days" in updates and updates["buffer_days"] > n.max_buffer_days:
                    updates["max_buffer_days"] = updates["buffer_days"] + 1.0
                new_nodes.append(n.model_copy(update=updates))
            else:
                new_nodes.append(n)
        if not found:
            raise HTTPException(status_code=404, detail=f"Node '{node_id}' not found in active network.")
        new_net = STATE.network.model_copy(update={"nodes": new_nodes})
        STATE.network = new_net
        STATE.simulator = CascadeSimulator(new_net)
        STATE.optimizer = RecoveryOptimizer(new_net, STATE.simulator)
    return STATE.snapshot()


@app.post("/api/network/benchmarks/run")
def run_live_sweep_endpoint(req: LiveSweepRequest) -> Dict[str, Any]:
    """Compute a live budget sweep directly on the user's currently active dynamic network."""
    with STATE.lock:
        sim = STATE.simulator
        opt = STATE.optimizer
        net_name = STATE.network.name
        num_nodes = len(STATE.network.nodes)

    base_b = req.scenario.budget_usd
    budgets = sorted({round(max(20_000.0, base_b * mult), -3) for mult in (0.55, 0.8, 1.0, 1.35, 1.7)})
    rows: List[Dict[str, Any]] = []
    for b in budgets:
        sc_b = req.scenario.model_copy(update={"id": f"live_sweep_{int(b)}", "budget_usd": b})
        comp = opt.compare_strategies(sc_b, eval_trials=req.eval_trials, search_trials=req.search_trials)
        by_name = {s.strategy_name: s for s in comp.strategies}
        rows.append(
            {
                "budget_usd": b,
                "no_action_loss_usd": comp.baseline_no_action.metrics.expected_loss_usd,
                "random_avoided_usd": by_name["Random Feasible"].avoided_loss_usd,
                "centrality_avoided_usd": by_name["Highest Centrality"].avoided_loss_usd,
                "risk_rank_avoided_usd": by_name["Highest Individual Risk"].avoided_loss_usd,
                "cascade_opt_avoided_usd": by_name["CASCADE Optimizer"].avoided_loss_usd,
                "advantage_over_risk_usd": comp.optimizer_advantage_over_risk_rank_usd,
            }
        )
    return {
        "network_name": net_name,
        "num_nodes": num_nodes,
        "scenario_name": req.scenario.name,
        "s04_budget_sweep": rows,
    }


@app.post("/api/simulate")
def simulate_endpoint(req: SimulateRequest) -> Dict[str, Any]:
    with STATE.lock:
        net, sim = STATE.network, STATE.simulator
    noise = sim.make_noise(req.scenario.seed, req.num_trials, req.scenario.horizon_days)
    result = sim.simulate(
        req.scenario,
        req.interventions,
        num_trials=req.num_trials,
        noise=noise,
        include_sample_losses=True,
    )
    baseline_no_iv = (
        result
        if not req.interventions
        else sim.simulate(req.scenario, [], num_trials=req.num_trials, noise=noise, include_sample_losses=True)
    )
    candidates = generate_candidate_interventions(net, req.scenario, baseline_no_iv)
    return {
        "result": result.model_dump(),
        "candidate_interventions": [c.model_dump() for c in candidates],
        "loss_histogram": _build_histogram(baseline_no_iv.sample_trial_losses_usd, result.sample_trial_losses_usd),
    }


@app.post("/api/gnn-predict")
def gnn_predict_endpoint(req: GnnPredictRequest) -> Dict[str, Any]:
    model = _ensure_gnn_loaded()
    with STATE.lock:
        sim = STATE.simulator
        is_custom = STATE.is_custom
    preds, ms = predict_scenario_risk_gnn(model, sim, req.scenario)
    return {
        "node_failure_prob": preds,
        "inference_ms": ms,
        "zero_shot_custom_topology": is_custom,
        "model": "CascadeGNN (4-layer directed message passing, PyTorch)",
    }


@app.post("/api/optimize")
def optimize_endpoint(req: OptimizeRequest) -> Dict[str, Any]:
    with STATE.lock:
        net, sim, opt, is_custom = STATE.network, STATE.simulator, STATE.optimizer, STATE.is_custom

    eval_noise = sim.make_noise(req.scenario.seed, req.eval_trials, req.scenario.horizon_days)
    comp = opt.compare_strategies(
        req.scenario,
        eval_trials=req.eval_trials,
        search_trials=req.search_trials,
        risk_aversion=req.risk_aversion,
    )
    by_name = {s.strategy_name: s for s in comp.strategies}
    opt_strat = by_name["CASCADE Optimizer"]
    risk_strat = by_name["Highest Individual Risk"]

    baseline_sim: SimulationResult = sim.simulate(
        req.scenario, [], num_trials=req.eval_trials, noise=eval_noise, include_sample_losses=True
    )
    optimized_sim: SimulationResult = sim.simulate(
        req.scenario, opt_strat.selected_interventions, num_trials=req.eval_trials, noise=eval_noise, include_sample_losses=True
    )
    risk_sim: SimulationResult = sim.simulate(
        req.scenario, risk_strat.selected_interventions, num_trials=req.eval_trials, noise=eval_noise, include_sample_losses=False
    )
    candidates = generate_candidate_interventions(net, req.scenario, baseline_sim)

    gnn_probs: Dict[str, float] = {}
    gnn_ms = 0.0
    gnn_mae = 0.0
    if GNN_MODEL is not None:
        gnn_probs, gnn_ms = predict_scenario_risk_gnn(GNN_MODEL, sim, req.scenario)
        gnn_mae = _gnn_mae_vs_mc(gnn_probs, baseline_sim.node_failure_prob)

    payload = {
        "comparison": comp.model_dump(),
        "baseline_simulation": baseline_sim.model_dump(),
        "optimized_simulation": optimized_sim.model_dump(),
        "risk_rank_simulation": risk_sim.model_dump(),
        "candidate_interventions": [c.model_dump() for c in candidates],
        "loss_histogram": _build_histogram(baseline_sim.sample_trial_losses_usd, optimized_sim.sample_trial_losses_usd),
        "gnn_predictions": gnn_probs,
        "gnn_inference_ms": gnn_ms,
        "gnn_vs_mc_mae": gnn_mae,
        "gnn_zero_shot": is_custom,
    }

    run_id: Optional[int] = None
    if req.save_to_history:
        run_id = RUN_STORE.save_optimization(comp.model_dump())
    payload["run_id"] = run_id
    return payload


@app.post("/api/incident/parse")
def parse_incident_endpoint(req: IncidentParseRequest) -> Dict[str, Any]:
    with STATE.lock:
        net = STATE.network
    event: StructuredIncidentEvent = parse_incident_text(req.text, net)
    shocks: List[ShockEvent] = event_to_shocks(event)
    return {
        "event": event.model_dump(),
        "shocks": [s.model_dump() for s in shocks],
    }


@app.get("/api/benchmarks")
def get_benchmarks() -> Dict[str, Any]:
    if not BENCH_JSON.exists():
        raise HTTPException(status_code=404, detail="Benchmark artifact not found. Run run_benchmarks.py first.")
    return json.loads(BENCH_JSON.read_text(encoding="utf-8"))


@app.get("/api/runs")
def list_runs(limit: int = 25) -> Dict[str, Any]:
    return {"runs": RUN_STORE.list_runs(limit=min(100, max(1, limit)))}


@app.get("/api/runs/{run_id}")
def get_run(run_id: int) -> Dict[str, Any]:
    data = RUN_STORE.get_run(run_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
    return {"comparison": data}


@app.delete("/api/runs/{run_id}")
def delete_run(run_id: int) -> Dict[str, Any]:
    ok = RUN_STORE.delete_run(run_id)
    if not ok:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
    return {"deleted": True, "id": run_id}


if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str) -> FileResponse:
        candidate = (FRONTEND_DIST / full_path).resolve()
        if full_path and candidate.is_file() and str(candidate).startswith(str(FRONTEND_DIST.resolve())):
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
