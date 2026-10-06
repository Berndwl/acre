"""
ACRE Memory Layer: Persistent World Model.
Maintains learned environment mechanics separately from raw events.
Survives episode resets, process restarts, and level re-generations.
Implements mismatch detection, hypothesis reopening, and graceful revision.
"""

from __future__ import annotations
import json
import sqlite3
import time
from typing import Dict, List, Any, Optional, Set
from dataclasses import dataclass, field, asdict

from src.acre.core.statuses import EpistemicStatus


@dataclass
class LearnedMechanic:
    mechanic_id: str
    when: Dict[str, Any]                   # Preconditions and action trigger
    effect: Dict[str, Any]                 # Expected state changes, output, or item drops
    status: EpistemicStatus = EpistemicStatus.HYPOTHESIZED
    evidence: List[str] = field(default_factory=list)        # Event IDs supporting this
    contradictions: List[str] = field(default_factory=list)  # Event IDs contradicting this
    successful_predictions: int = 0
    failed_predictions: int = 0
    consecutive_failures: int = 0
    last_verified_timestamp: float = field(default_factory=time.time)
    provenance: str = "DISCOVERY"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "mechanic_id": self.mechanic_id,
            "when": self.when,
            "effect": self.effect,
            "status": self.status.value if hasattr(self.status, "value") else str(self.status),
            "evidence": self.evidence,
            "contradictions": self.contradictions,
            "successful_predictions": self.successful_predictions,
            "failed_predictions": self.failed_predictions,
            "consecutive_failures": self.consecutive_failures,
            "last_verified_timestamp": self.last_verified_timestamp,
            "provenance": self.provenance,
        }


class PersistentWorldModel:
    """
    Long-term persistent memory for learned environment mechanics.
    Survives episode resets and handles world change / model revision.
    """

    def __init__(self, db_path: str = ":memory:"):
        self.db_path = db_path
        self.mechanics: Dict[str, LearnedMechanic] = {}
        self.mismatch_count = 0
        self.conn = sqlite3.connect(self.db_path)
        self._init_db()
        self.load_from_db()

    def _init_db(self):
        cursor = self.conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS world_mechanics (
                mechanic_id TEXT PRIMARY KEY,
                when_data TEXT,
                effect_data TEXT,
                status TEXT,
                evidence TEXT,
                contradictions TEXT,
                successful_predictions INTEGER,
                failed_predictions INTEGER,
                consecutive_failures INTEGER,
                last_verified REAL,
                provenance TEXT
            )
        """)
        self.conn.commit()

    def load_from_db(self):
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM world_mechanics")
        rows = cursor.fetchall()
        for r in rows:
            m = LearnedMechanic(
                mechanic_id=r[0],
                when=json.loads(r[1]),
                effect=json.loads(r[2]),
                status=EpistemicStatus(r[3]),
                evidence=json.loads(r[4]),
                contradictions=json.loads(r[5]),
                successful_predictions=r[6],
                failed_predictions=r[7],
                consecutive_failures=r[8],
                last_verified_timestamp=r[9],
                provenance=r[10],
            )
            self.mechanics[m.mechanic_id] = m

    def sync_to_db(self, mechanic: LearnedMechanic):
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO world_mechanics (
                mechanic_id, when_data, effect_data, status, evidence,
                contradictions, successful_predictions, failed_predictions,
                consecutive_failures, last_verified, provenance
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            mechanic.mechanic_id,
            json.dumps(mechanic.when),
            json.dumps(mechanic.effect),
            mechanic.status.value,
            json.dumps(mechanic.evidence),
            json.dumps(mechanic.contradictions),
            mechanic.successful_predictions,
            mechanic.failed_predictions,
            mechanic.consecutive_failures,
            mechanic.last_verified_timestamp,
            mechanic.provenance,
        ))
        self.conn.commit()

    def register_mechanic(
        self,
        mechanic_id: str,
        when: Dict[str, Any],
        effect: Dict[str, Any],
        status: EpistemicStatus = EpistemicStatus.HYPOTHESIZED,
        evidence_event_id: Optional[str] = None,
        provenance: str = "DISCOVERY",
    ) -> LearnedMechanic:
        ev = [evidence_event_id] if evidence_event_id else []
        m = LearnedMechanic(
            mechanic_id=mechanic_id,
            when=when,
            effect=effect,
            status=status,
            evidence=ev,
            provenance=provenance,
        )
        self.mechanics[mechanic_id] = m
        self.sync_to_db(m)
        return m

    def predict_outcome(self, state: Dict[str, Any], action: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Uses active verified mechanics to predict outcome of an action in current state.
        Returns predicted effect dict if matching mechanic is found.
        """
        act_type = action.get("action_type") or action.get("name") or action.get("type")
        act_target = action.get("target")

        for m in self.mechanics.values():
            if m.status not in (EpistemicStatus.EMPIRICALLY_SUPPORTED, EpistemicStatus.CAUSALLY_SUPPORTED):
                continue
            m_when = m.when
            if m_when.get("action") == act_type and m_when.get("target") == act_target:
                # Check preconditions if specified
                preconds = m_when.get("preconditions", {})
                match = True
                for k, v in preconds.items():
                    if state.get(k) != v:
                        match = False
                        break
                if match:
                    return dict(m.effect)
        return None

    def record_feedback(
        self,
        state_before: Dict[str, Any],
        action: Dict[str, Any],
        actual_observations: List[Dict[str, Any]],
        event_id: str,
    ) -> Dict[str, Any]:
        """
        Verifies predicted effects against actual observations.
        If behavior deviates, detects MODEL_MISMATCH, updates counters, and invalidates stale mechanics.
        """
        feedback = {"matched_mechanics": [], "mismatches": [], "invalidations": []}
        act_type = action.get("action_type") or action.get("name") or action.get("type")
        act_target = action.get("target")

        # Map actual observations to variable-value dict
        obs_map = {o.get("variable"): o.get("value") for o in actual_observations}

        for m in self.mechanics.values():
            m_when = m.when
            if m_when.get("action") == act_type and m_when.get("target") == act_target:
                # Check expected effect
                expected = m.effect
                effect_satisfied = True
                for exp_var, exp_val in expected.items():
                    actual_val = obs_map.get(exp_var)
                    if actual_val is None or actual_val != exp_val:
                        effect_satisfied = False
                        break

                if effect_satisfied:
                    m.successful_predictions += 1
                    m.consecutive_failures = 0
                    m.last_verified_timestamp = time.time()
                    if event_id not in m.evidence:
                        m.evidence.append(event_id)
                    if m.status == EpistemicStatus.HYPOTHESIZED and m.successful_predictions >= 2:
                        m.status = EpistemicStatus.EMPIRICALLY_SUPPORTED
                    feedback["matched_mechanics"].append(m.mechanic_id)
                else:
                    m.failed_predictions += 1
                    m.consecutive_failures += 1
                    if event_id not in m.contradictions:
                        m.contradictions.append(event_id)
                    self.mismatch_count += 1
                    feedback["mismatches"].append({
                        "mechanic_id": m.mechanic_id,
                        "expected": expected,
                        "actual": obs_map,
                    })

                    # World Change / Catastrophic revision test:
                    # Invalidate if 2 consecutive failures or failure dominates
                    if m.consecutive_failures >= 2 or (m.failed_predictions > m.successful_predictions and m.failed_predictions >= 3):
                        m.status = EpistemicStatus.CONTRADICTED
                        feedback["invalidations"].append(m.mechanic_id)

                self.sync_to_db(m)

        return feedback

    def get_supported_mechanics(self) -> List[LearnedMechanic]:
        return [
            m for m in self.mechanics.values()
            if m.status in (EpistemicStatus.EMPIRICALLY_SUPPORTED, EpistemicStatus.CAUSALLY_SUPPORTED)
        ]

    def get_contradicted_mechanics(self) -> List[LearnedMechanic]:
        return [
            m for m in self.mechanics.values()
            if m.status in (EpistemicStatus.CONTRADICTED, EpistemicStatus.REJECTED)
        ]

    def get_all_mechanics(self) -> List[LearnedMechanic]:
        return list(self.mechanics.values())

    def clear(self):
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM world_mechanics")
        self.conn.commit()
        self.mechanics.clear()
        self.mismatch_count = 0

