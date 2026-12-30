"""Graph ML cascade risk predictor (PyTorch message-passing GNN vs tabular baseline).

Predicts each node's Monte Carlo probability of dropping below 50% capacity
given an initial disruption vector and node/edge structural attributes.
Evaluated honestly on held-out random shock episodes.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import torch
import torch.nn as nn

from .models import Scenario, ShockEvent, SupplyChainNetwork
from .simulator import CascadeSimulator


class CascadeGNN(nn.Module):
    """Lightweight 4-layer directed message-passing GNN matching supply-chain depth."""

    def __init__(self, in_dim: int, hidden_dim: int = 32, num_layers: int = 4) -> None:
        super().__init__()
        self.enc = nn.Sequential(nn.Linear(in_dim, hidden_dim), nn.ReLU())
        self.msg_layers = nn.ModuleList([nn.Linear(hidden_dim, hidden_dim) for _ in range(num_layers)])
        self.upd_layers = nn.ModuleList([nn.Linear(hidden_dim * 2, hidden_dim) for _ in range(num_layers)])
        self.head = nn.Linear(hidden_dim, 1)

    def forward(self, x: torch.Tensor, adj_norm: torch.Tensor) -> torch.Tensor:
        # adj_norm[target, source] carries normalized flow share from upstream -> downstream
        h = self.enc(x)
        for msg, upd in zip(self.msg_layers, self.upd_layers):
            incoming = torch.matmul(adj_norm, msg(h))
            h = torch.relu(upd(torch.cat([h, incoming], dim=-1)))
        return torch.sigmoid(self.head(h)).squeeze(-1)


@dataclass
class RiskModelBenchmark:
    train_episodes: int
    test_episodes: int
    gnn_mae: float
    gnn_rmse: float
    gnn_spearman_proxy_r2: float
    mlp_mae: float
    mlp_rmse: float
    structural_mae: float
    gnn_inference_ms: float
    sample_node_predictions: Dict[str, float]


def _build_node_features(sim: CascadeSimulator, shock_vec: np.ndarray, dur_vec: np.ndarray) -> np.ndarray:
    tier_oh = np.eye(5, dtype=np.float32)[sim.tier_indices]
    base_p = sim.base_fail_prob.astype(np.float32)[:, None] * 10.0
    buf = (sim.init_buffer / np.maximum(sim.max_buffer, 1.0)).astype(np.float32)[:, None]
    min_op = sim.min_op.astype(np.float32)[:, None]
    demand = (sim.daily_demand / max(sim.daily_demand.max(), 1.0)).astype(np.float32)[:, None]
    return np.concatenate(
        [tier_oh, base_p, buf, min_op, demand, shock_vec.astype(np.float32)[:, None], dur_vec.astype(np.float32)[:, None]],
        axis=1,
    )


def _build_adj(sim: CascadeSimulator) -> np.ndarray:
    M = sim.num_nodes
    adj = np.zeros((M, M), dtype=np.float32)
    for src_i, dst_i, share in zip(sim.edge_src, sim.edge_dst, sim.edge_share):
        adj[int(dst_i), int(src_i)] = float(share)
    return adj


def train_and_benchmark_gnn(
    network: SupplyChainNetwork,
    num_train: int = 80,
    num_test: int = 24,
    mc_trials_per_ep: int = 60,
    epochs: int = 90,
    seed: int = 2026,
) -> Tuple[CascadeGNN, RiskModelBenchmark]:
    """Generate synthetic shock episodes via CascadeSimulator, train GNN vs MLP vs local baseline."""
    import time

    torch.manual_seed(seed)
    np.random.seed(seed)
    rng = np.random.default_rng(seed)
    sim = CascadeSimulator(network)
    adj_np = _build_adj(sim)
    adj_t = torch.tensor(adj_np, dtype=torch.float32)

    # Candidate shockable nodes (tiers 0..3)
    shockable = [nid for nid in sim.node_ids if sim.node_map[nid].tier_index <= 3]

    total = num_train + num_test
    xs: List[np.ndarray] = []
    ys: List[np.ndarray] = []
    for ep in range(total):
        k = int(rng.choice([1, 1, 2]))
        chosen = rng.choice(shockable, size=k, replace=False)
        shocks: List[ShockEvent] = []
        shock_vec = np.zeros(sim.num_nodes, dtype=np.float32)
        dur_vec = np.zeros(sim.num_nodes, dtype=np.float32)
        for nid in chosen:
            sev = float(rng.uniform(0.55, 1.0))
            dur = int(rng.integers(3, 10))
            shocks.append(ShockEvent(node_id=str(nid), severity=sev, start_day=0, duration_days=dur))
            idx = sim.node_idx[str(nid)]
            shock_vec[idx] = sev
            dur_vec[idx] = dur / 14.0
        sc = Scenario(
            id=f"ep_{ep}",
            name=f"Episode {ep}",
            description="Synthetic training episode",
            shocks=shocks,
            horizon_days=14,
            stress_amplification=1.3,
            seed=seed + ep * 13,
        )
        probs = sim.simulate_node_probs_fast(sc, num_trials=mc_trials_per_ep)
        xs.append(_build_node_features(sim, shock_vec, dur_vec))
        ys.append(probs)

    x_train = torch.tensor(np.stack(xs[:num_train]), dtype=torch.float32)
    y_train = torch.tensor(np.stack(ys[:num_train]), dtype=torch.float32)
    x_test = torch.tensor(np.stack(xs[num_train:]), dtype=torch.float32)
    y_test = torch.tensor(np.stack(ys[num_train:]), dtype=torch.float32)

    in_dim = x_train.shape[-1]

    # 1. Message-passing GNN (batched across all episodes simultaneously)
    gnn = CascadeGNN(in_dim=in_dim, hidden_dim=32, num_layers=4)
    opt_gnn = torch.optim.Adam(gnn.parameters(), lr=8e-3, weight_decay=1e-4)
    loss_fn = nn.MSELoss()
    gnn.train()
    for _ in range(epochs):
        opt_gnn.zero_grad()
        preds = gnn(x_train, adj_t)
        loss = loss_fn(preds, y_train)
        loss.backward()
        opt_gnn.step()

    # 2. Node-only MLP baseline (no graph message passing)
    mlp = nn.Sequential(
        nn.Linear(in_dim, 32),
        nn.ReLU(),
        nn.Linear(32, 32),
        nn.ReLU(),
        nn.Linear(32, 1),
        nn.Sigmoid(),
    )
    opt_mlp = torch.optim.Adam(mlp.parameters(), lr=8e-3, weight_decay=1e-4)
    mlp.train()
    for _ in range(epochs):
        opt_mlp.zero_grad()
        preds = mlp(x_train).squeeze(-1)
        loss = loss_fn(preds, y_train)
        loss.backward()
        opt_mlp.step()

    # Evaluate on held-out episodes
    gnn.eval()
    mlp.eval()
    with torch.no_grad():
        t0 = time.perf_counter()
        gnn_preds = gnn(x_test, adj_t).numpy()
        gnn_ms = ((time.perf_counter() - t0) * 1000.0) / num_test
        mlp_preds = mlp(x_test).squeeze(-1).numpy()
    y_true = y_test.numpy()

    # 3. Structural baseline: simple local shock flag + scaled base failure prob (no propagation)
    struct_preds = np.clip(x_test[:, :, 9].numpy() * 0.9 + x_test[:, :, 5].numpy() * 0.6, 0.0, 1.0)

    gnn_mae = float(np.mean(np.abs(gnn_preds - y_true)))
    gnn_rmse = float(np.sqrt(np.mean((gnn_preds - y_true) ** 2)))
    mlp_mae = float(np.mean(np.abs(mlp_preds - y_true)))
    mlp_rmse = float(np.sqrt(np.mean((mlp_preds - y_true) ** 2)))
    struct_mae = float(np.mean(np.abs(struct_preds - y_true)))

    ss_res = float(np.sum((y_true - gnn_preds) ** 2))
    ss_tot = float(np.sum((y_true - np.mean(y_true)) ** 2))
    r2 = 1.0 - ss_res / max(ss_tot, 1e-8)

    sample_map = {nid: round(float(gnn_preds[0, i]), 4) for i, nid in enumerate(sim.node_ids)}
    return gnn, RiskModelBenchmark(
        train_episodes=num_train,
        test_episodes=num_test,
        gnn_mae=round(gnn_mae, 4),
        gnn_rmse=round(gnn_rmse, 4),
        gnn_spearman_proxy_r2=round(r2, 4),
        mlp_mae=round(mlp_mae, 4),
        mlp_rmse=round(mlp_rmse, 4),
        structural_mae=round(struct_mae, 4),
        gnn_inference_ms=round(gnn_ms, 3),
        sample_node_predictions=sample_map,
    )


def save_gnn_checkpoint(model: CascadeGNN, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "state_dict": model.state_dict(),
            "in_dim": model.enc[0].in_features,
            "hidden_dim": model.enc[0].out_features,
            "num_layers": len(model.msg_layers),
        },
        str(path),
    )


def load_gnn_checkpoint(path: Path) -> CascadeGNN | None:
    if not path.exists():
        return None
    ckpt = torch.load(str(path), map_location="cpu", weights_only=True)
    model = CascadeGNN(
        in_dim=int(ckpt["in_dim"]),
        hidden_dim=int(ckpt["hidden_dim"]),
        num_layers=int(ckpt["num_layers"]),
    )
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    return model


def predict_scenario_risk_gnn(
    model: CascadeGNN, sim: CascadeSimulator, scenario: Scenario
) -> Tuple[Dict[str, float], float]:
    """Run live sub-millisecond GNN risk prediction for any scenario."""
    import time

    shock_vec = np.zeros(sim.num_nodes, dtype=np.float32)
    dur_vec = np.zeros(sim.num_nodes, dtype=np.float32)
    for s in scenario.shocks:
        if s.node_id in sim.node_idx:
            idx = sim.node_idx[s.node_id]
            shock_vec[idx] = max(shock_vec[idx], float(s.severity))
            dur_vec[idx] = max(dur_vec[idx], float(s.duration_days) / 14.0)

    x_np = _build_node_features(sim, shock_vec, dur_vec)
    adj_t = torch.tensor(_build_adj(sim), dtype=torch.float32)
    x_t = torch.tensor(x_np, dtype=torch.float32)
    model.eval()
    with torch.no_grad():
        t0 = time.perf_counter()
        preds = model(x_t, adj_t).numpy()
        ms = (time.perf_counter() - t0) * 1000.0
    return {nid: round(float(preds[i]), 4) for i, nid in enumerate(sim.node_ids)}, round(ms, 3)
