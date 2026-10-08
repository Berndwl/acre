from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import fields
from pathlib import Path
from threading import RLock
from typing import Any, Dict, List, Optional

from .contracts import (
    AttentionEvent, Evidence, GoalRequirement, Hypothesis, PlanNode, Skill,
    TraceItem, V2Action, V2Run, WorldKnowledge,
)


def _construct(cls, value: Dict[str, Any]):
    allowed = {f.name for f in fields(cls)}
    return cls(**{k: v for k, v in value.items() if k in allowed})


class V2Store:
    """Durable v2 store. Knowledge, skills and events are separate from run snapshots."""

    def __init__(self, path: Optional[str] = None):
        default = Path(__file__).resolve().parents[3] / "data" / "acre_v2.sqlite3"
        self.path = str(path or os.getenv("ACRE_V2_DB") or default)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = RLock()
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self._init()

    def _init(self):
        with self.db:
            self.db.executescript("""
            CREATE TABLE IF NOT EXISTS v2_runs (
              id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL, status TEXT NOT NULL,
              goal TEXT NOT NULL, updated_at TEXT NOT NULL, payload TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_v2_runs_workspace ON v2_runs(workspace_id, status);
            CREATE TABLE IF NOT EXISTS v2_knowledge (
              id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL, environment TEXT NOT NULL,
              subject TEXT NOT NULL, relation TEXT NOT NULL, status TEXT NOT NULL,
              payload TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_v2_knowledge_query ON v2_knowledge(workspace_id, environment, subject, relation);
            CREATE TABLE IF NOT EXISTS v2_skills (
              id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL, status TEXT NOT NULL,
              goal_pattern TEXT NOT NULL, payload TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_v2_skills_workspace ON v2_skills(workspace_id, status);
            CREATE TABLE IF NOT EXISTS v2_attention_events (
              id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL, type TEXT NOT NULL,
              timestamp TEXT NOT NULL, payload TEXT NOT NULL
            );
            """)

    def save_run(self, run: V2Run):
        payload = run.__dict__.copy()
        for name in ("requirements", "plan", "evidence", "hypotheses", "actions", "trace"):
            payload[name] = [x.to_dict() for x in getattr(run, name)]
        with self._lock, self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO v2_runs VALUES(?,?,?,?,?,?)",
                (run.id, run.workspace_id, run.status, run.goal, run.updated_at, json.dumps(payload, default=str)),
            )

    def load_run(self, run_id: str) -> Optional[V2Run]:
        row = self.db.execute("SELECT payload FROM v2_runs WHERE id=?", (run_id,)).fetchone()
        if not row: return None
        value = json.loads(row[0])
        value["requirements"] = [_construct(GoalRequirement, x) for x in value.get("requirements", [])]
        value["plan"] = [_construct(PlanNode, x) for x in value.get("plan", [])]
        value["evidence"] = [_construct(Evidence, x) for x in value.get("evidence", [])]
        value["hypotheses"] = [_construct(Hypothesis, x) for x in value.get("hypotheses", [])]
        value["actions"] = [_construct(V2Action, x) for x in value.get("actions", [])]
        value["trace"] = [_construct(TraceItem, x) for x in value.get("trace", [])]
        return _construct(V2Run, value)

    def list_runs(self, workspace_id: str = "local") -> List[V2Run]:
        ids = [r[0] for r in self.db.execute("SELECT id FROM v2_runs WHERE workspace_id=?", (workspace_id,))]
        return [r for r in (self.load_run(x) for x in ids) if r]

    def save_knowledge(self, item: WorldKnowledge):
        with self._lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO v2_knowledge VALUES(?,?,?,?,?,?,?)", (
                item.id, item.workspace_id, item.environment, item.subject, item.relation,
                item.status, json.dumps(item.to_dict(), default=str)))

    def get_knowledge(self, item_id: str) -> Optional[WorldKnowledge]:
        row = self.db.execute("SELECT payload FROM v2_knowledge WHERE id=?", (item_id,)).fetchone()
        return _construct(WorldKnowledge, json.loads(row[0])) if row else None

    def query_knowledge(self, workspace_id="local", environment=None, subject=None, relation=None, include_stale=False):
        rows = self.db.execute("SELECT payload FROM v2_knowledge WHERE workspace_id=?", (workspace_id,)).fetchall()
        items = [_construct(WorldKnowledge, json.loads(r[0])) for r in rows]
        return [x for x in items if (not environment or x.environment == environment)
                and (not subject or x.subject == subject) and (not relation or x.relation == relation)
                and (include_stale or x.status != "STALE")]

    def save_skill(self, item: Skill):
        with self._lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO v2_skills VALUES(?,?,?,?,?)", (
                item.id, item.workspace_id, item.status, item.goal_pattern, json.dumps(item.to_dict(), default=str)))

    def get_skill(self, item_id: str) -> Optional[Skill]:
        row = self.db.execute("SELECT payload FROM v2_skills WHERE id=?", (item_id,)).fetchone()
        return _construct(Skill, json.loads(row[0])) if row else None

    def list_skills(self, workspace_id="local") -> List[Skill]:
        rows = self.db.execute("SELECT payload FROM v2_skills WHERE workspace_id=?", (workspace_id,)).fetchall()
        return [_construct(Skill, json.loads(r[0])) for r in rows]

    def delete_skill(self, item_id: str) -> bool:
        with self._lock, self.db:
            cur = self.db.execute("DELETE FROM v2_skills WHERE id=?", (item_id,))
        return bool(cur.rowcount)

    def save_event(self, item: AttentionEvent) -> bool:
        try:
            with self._lock, self.db:
                self.db.execute("INSERT INTO v2_attention_events VALUES(?,?,?,?,?)", (
                    item.id, item.workspace_id, item.type, item.timestamp, json.dumps(item.to_dict(), default=str)))
            return True
        except sqlite3.IntegrityError:
            return False
