"""Lightweight SQLite persistence for CASCADE simulation & optimization runs."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


class RunStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    scenario_id TEXT NOT NULL,
                    scenario_name TEXT NOT NULL,
                    budget_usd REAL NOT NULL,
                    baseline_loss_usd REAL NOT NULL,
                    cascade_loss_usd REAL NOT NULL,
                    avoided_loss_usd REAL NOT NULL,
                    avoided_loss_pct REAL NOT NULL,
                    risk_rank_advantage_usd REAL NOT NULL,
                    service_level_pct REAL NOT NULL,
                    roi REAL NOT NULL,
                    selected_actions_json TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def save_optimization(self, comparison_dict: Dict[str, Any]) -> int:
        sc = comparison_dict["scenario"]
        base = comparison_dict["baseline_no_action"]
        by_name = {s["strategy_name"]: s for s in comparison_dict["strategies"]}
        opt = by_name["CASCADE Optimizer"]
        now = datetime.now(timezone.utc).isoformat()
        actions = [iv["id"] for iv in opt["selected_interventions"]]

        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO runs (
                    created_at, scenario_id, scenario_name, budget_usd,
                    baseline_loss_usd, cascade_loss_usd, avoided_loss_usd,
                    avoided_loss_pct, risk_rank_advantage_usd, service_level_pct,
                    roi, selected_actions_json, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    now,
                    sc["id"],
                    sc["name"],
                    float(sc["budget_usd"]),
                    float(base["metrics"]["expected_loss_usd"]),
                    float(opt["metrics"]["expected_loss_usd"]),
                    float(opt["avoided_loss_usd"]),
                    float(opt["avoided_loss_pct"]),
                    float(comparison_dict["optimizer_advantage_over_risk_rank_usd"]),
                    float(opt["metrics"]["service_level_pct"]),
                    float(opt["roi"]),
                    json.dumps(actions),
                    json.dumps(comparison_dict),
                ),
            )
            conn.commit()
            return int(cur.lastrowid)

    def list_runs(self, limit: int = 25) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, created_at, scenario_id, scenario_name, budget_usd,
                       baseline_loss_usd, cascade_loss_usd, avoided_loss_usd,
                       avoided_loss_pct, risk_rank_advantage_usd, service_level_pct,
                       roi, selected_actions_json
                FROM runs
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "created_at": r["created_at"],
                "scenario_id": r["scenario_id"],
                "scenario_name": r["scenario_name"],
                "budget_usd": r["budget_usd"],
                "baseline_loss_usd": r["baseline_loss_usd"],
                "cascade_loss_usd": r["cascade_loss_usd"],
                "avoided_loss_usd": r["avoided_loss_usd"],
                "avoided_loss_pct": r["avoided_loss_pct"],
                "risk_rank_advantage_usd": r["risk_rank_advantage_usd"],
                "service_level_pct": r["service_level_pct"],
                "roi": r["roi"],
                "selected_actions": json.loads(r["selected_actions_json"]),
            }
            for r in rows
        ]

    def get_run(self, run_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute("SELECT payload_json FROM runs WHERE id = ?", (run_id,)).fetchone()
        if row is None:
            return None
        return json.loads(row["payload_json"])

    def delete_run(self, run_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM runs WHERE id = ?", (run_id,))
            conn.commit()
            return cur.rowcount > 0
