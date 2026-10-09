from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import fields
from pathlib import Path
from threading import RLock
from typing import Any, Dict, List, Optional

from src.acre.v2.contracts import Evidence, GoalRequirement, Hypothesis, PlanNode, TraceItem

from .contracts import Goal


def _construct(cls, value: Dict[str, Any]):
    allowed = {item.name for item in fields(cls)}
    return cls(**{key: item for key, item in value.items() if key in allowed})


class GoalStore:
    """Durable Goal snapshots and event history, separate from bounded Runs."""

    def __init__(self, path: Optional[str] = None):
        default = Path(__file__).resolve().parents[3] / "data" / "acre_goals.sqlite3"
        self.path = str(path or os.getenv("ACRE_GOALS_DB") or default)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = RLock()
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        with self.db:
            self.db.executescript("""
            CREATE TABLE IF NOT EXISTS goals (
              id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL, status TEXT NOT NULL,
              revision INTEGER NOT NULL, updated_at TEXT NOT NULL, payload TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_goals_workspace ON goals(workspace_id, status);
            CREATE TABLE IF NOT EXISTS goal_events (
              event_id TEXT NOT NULL, goal_id TEXT NOT NULL, workspace_id TEXT NOT NULL,
              type TEXT NOT NULL, timestamp TEXT NOT NULL, relevant INTEGER NOT NULL,
              payload TEXT NOT NULL, PRIMARY KEY(event_id, goal_id)
            );
            CREATE INDEX IF NOT EXISTS idx_goal_events_goal ON goal_events(goal_id, timestamp);
            """)

    def save(self, goal: Goal) -> None:
        payload = json.dumps(goal.to_dict(), default=str)
        with self._lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO goals VALUES(?,?,?,?,?,?)", (
                goal.id, goal.workspace_id, goal.status, goal.revision, goal.updated_at, payload))

    def load(self, goal_id: str) -> Optional[Goal]:
        row = self.db.execute("SELECT payload FROM goals WHERE id=?", (goal_id,)).fetchone()
        if not row: return None
        value = json.loads(row[0])
        value["requirements"] = [_construct(GoalRequirement, item) for item in value.get("requirements", [])]
        value["plan"] = [_construct(PlanNode, item) for item in value.get("plan", [])]
        value["evidence"] = [_construct(Evidence, item) for item in value.get("evidence", [])]
        value["hypotheses"] = [_construct(Hypothesis, item) for item in value.get("hypotheses", [])]
        value["trace"] = [_construct(TraceItem, item) for item in value.get("trace", [])]
        return _construct(Goal, value)

    def list(self, workspace_id: str = "local", status: Optional[str] = None) -> List[Goal]:
        query = "SELECT id FROM goals WHERE workspace_id=?"; args: List[Any] = [workspace_id]
        if status: query += " AND status=?"; args.append(status)
        rows = self.db.execute(query + " ORDER BY updated_at DESC", args).fetchall()
        return [item for item in (self.load(row[0]) for row in rows) if item]

    def add_event(self, goal_id: str, workspace_id: str, event: Dict[str, Any], relevant: bool) -> bool:
        try:
            with self._lock, self.db:
                self.db.execute("INSERT INTO goal_events VALUES(?,?,?,?,?,?,?)", (
                    event["event_id"], goal_id, workspace_id, event["type"], event["timestamp"],
                    int(relevant), json.dumps(event, default=str)))
            return True
        except sqlite3.IntegrityError:
            return False

    def events(self, goal_id: str) -> List[Dict[str, Any]]:
        rows = self.db.execute("SELECT payload,relevant FROM goal_events WHERE goal_id=? ORDER BY timestamp", (goal_id,)).fetchall()
        return [{**json.loads(row[0]), "relevant": bool(row[1])} for row in rows]
