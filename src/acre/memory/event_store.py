"""
ACRE Memory Layer: Persistent Event Store.
Append-only SQLite-backed storage for authoritative environment observations and interaction records.
"""

from __future__ import annotations
import json
import sqlite3
import time
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict


@dataclass
class EventRecord:
    event_id: str
    episode_id: str
    step: int
    state_before: Dict[str, Any]
    action: Dict[str, Any]
    state_after: Dict[str, Any]
    observations: List[Dict[str, Any]]
    timestamp: float
    provenance: str = "ENVIRONMENT"
    archived: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "episode_id": self.episode_id,
            "step": self.step,
            "state_before": self.state_before,
            "action": self.action,
            "state_after": self.state_after,
            "observations": self.observations,
            "timestamp": self.timestamp,
            "provenance": self.provenance,
            "archived": self.archived,
        }


class EventStore:
    """
    Append-only persistent event memory.
    Environment observations are authoritative; LLM interpretation is not.
    """

    def __init__(self, db_path: str = ":memory:"):
        self.db_path = db_path
        self.conn = sqlite3.connect(self.db_path)
        self._init_db()

    def _init_db(self):
        cursor = self.conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS events (
                event_id TEXT PRIMARY KEY,
                episode_id TEXT,
                step INTEGER,
                state_before TEXT,
                action TEXT,
                state_after TEXT,
                observations TEXT,
                timestamp REAL,
                provenance TEXT,
                archived INTEGER DEFAULT 0
            )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_episode ON events(episode_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_step ON events(step)")
        self.conn.commit()

    def record_event(
        self,
        event_id: str,
        episode_id: str,
        step: int,
        state_before: Dict[str, Any],
        action: Dict[str, Any],
        state_after: Dict[str, Any],
        observations: List[Dict[str, Any]],
        provenance: str = "ENVIRONMENT",
    ) -> EventRecord:
        now = time.time()
        record = EventRecord(
            event_id=event_id,
            episode_id=episode_id,
            step=step,
            state_before=state_before,
            action=action,
            state_after=state_after,
            observations=observations,
            timestamp=now,
            provenance=provenance,
            archived=False,
        )
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO events (
                event_id, episode_id, step, state_before, action,
                state_after, observations, timestamp, provenance, archived
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            record.event_id,
            record.episode_id,
            record.step,
            json.dumps(record.state_before),
            json.dumps(record.action),
            json.dumps(record.state_after),
            json.dumps(record.observations),
            record.timestamp,
            record.provenance,
            0,
        ))
        self.conn.commit()
        return record

    def get_event(self, event_id: str) -> Optional[EventRecord]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM events WHERE event_id = ?", (event_id,))
        row = cursor.fetchone()
        if not row:
            return None
        return self._row_to_record(row)

    def query_events(
        self,
        episode_id: Optional[str] = None,
        include_archived: bool = False,
        limit: int = 100,
    ) -> List[EventRecord]:
        query = "SELECT * FROM events WHERE 1=1"
        params: List[Any] = []
        if episode_id:
            query += " AND episode_id = ?"
            params.append(episode_id)
        if not include_archived:
            query += " AND archived = 0"
        query += " ORDER BY timestamp ASC LIMIT ?"
        params.append(limit)

        cursor = self.conn.cursor()
        cursor.execute(query, tuple(params))
        rows = cursor.fetchall()
        return [self._row_to_record(r) for r in rows]

    def count_events(self, episode_id: Optional[str] = None) -> int:
        query = "SELECT COUNT(*) FROM events"
        params: List[Any] = []
        if episode_id:
            query += " WHERE episode_id = ?"
            params.append(episode_id)
        cursor = self.conn.cursor()
        cursor.execute(query, tuple(params))
        return cursor.fetchone()[0]

    def archive_old_events(self, older_than_timestamp: float) -> int:
        cursor = self.conn.cursor()
        cursor.execute("UPDATE events SET archived = 1 WHERE timestamp < ? AND archived = 0", (older_than_timestamp,))
        self.conn.commit()
        return cursor.rowcount

    def clear(self):
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM events")
        self.conn.commit()


    def _row_to_record(self, row: tuple) -> EventRecord:
        return EventRecord(
            event_id=row[0],
            episode_id=row[1],
            step=row[2],
            state_before=json.loads(row[3]),
            action=json.loads(row[4]),
            state_after=json.loads(row[5]),
            observations=json.loads(row[6]),
            timestamp=row[7],
            provenance=row[8],
            archived=bool(row[9]),
        )
