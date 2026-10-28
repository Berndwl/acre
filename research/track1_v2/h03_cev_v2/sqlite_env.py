"""Isolated SQLite environment and chronological session generator for H3 v2.

Supports session-family chronologically grouped splits, realistic feature overlap,
independent semantic audit logs, optimistic concurrency control (OCC), readback verification,
and controlled data-drift scenarios.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import numpy as np


@dataclass
class TaskEpisode:
    task_id: str
    session_id: str
    session_family: str  # 'family_A_early', 'family_B_mid', 'family_C_dev', 'family_D_cal', 'family_E_test', 'family_F_drift'
    record_id: str
    target_field: str
    true_semantic_value: str
    candidate_value: str
    candidate_is_correct: bool
    # Strictly pre-decision features (known before routing)
    staleness_ticks: int
    concurrency_level: int
    idempotency_seen: int
    executor_error_prior: float
    semantic_confidence: float
    candidate_margin: float
    ood_distance: float
    graph_conflict_count: int
    prompt_ambiguity: float
    # True execution environment state
    true_current_version: int
    expected_version: int
    fault_mode: str  # 'normal', 'stale_write', 'false_success', 'timeout'
    is_synthetic_fault: bool
    # Logging policy propensity for audit (used in IPS/DR)
    logging_propensity: float
    action_propensity: float
    is_audited: bool
    split: str  # 'train', 'dev', 'cal', 'test', 'drift'

    @property
    def audit_propensity(self) -> float:
        return self.logging_propensity


class IsolatedSQLiteEnvironment:
    """Session-isolated SQLite database mimicking ACRE's ShowcaseStore and EffectStore."""

    def __init__(self, db_path: Path | str):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path)
        self._conn.execute("PRAGMA synchronous = OFF")
        self._conn.execute("PRAGMA journal_mode = WAL")
        self._conn.execute("PRAGMA temp_store = MEMORY")
        self._init_db()

    def _init_db(self):
        self._conn.executescript("""
            CREATE TABLE IF NOT EXISTS records (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                field_value TEXT NOT NULL,
                version INTEGER NOT NULL,
                updated_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS write_journal (
                command_id TEXT PRIMARY KEY,
                record_id TEXT NOT NULL,
                before_value TEXT NOT NULL,
                after_value TEXT NOT NULL,
                new_version INTEGER NOT NULL,
                timestamp REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS semantic_audit_source (
                audit_id TEXT PRIMARY KEY,
                task_id TEXT NOT NULL,
                record_id TEXT NOT NULL,
                ground_truth_value TEXT NOT NULL,
                source_document_span TEXT NOT NULL,
                verified_by_reviewer INTEGER NOT NULL,
                created_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS event_log (
                event_id TEXT PRIMARY KEY,
                task_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                route TEXT,
                details TEXT,
                timestamp REAL NOT NULL
            );
        """)
        self._conn.commit()

    def reset(self):
        self._conn.execute("DELETE FROM records")
        self._conn.execute("DELETE FROM write_journal")
        self._conn.execute("DELETE FROM semantic_audit_source")
        self._conn.execute("DELETE FROM event_log")
        self._conn.commit()

    def seed_record(self, record_id: str, name: str, field_value: str, version: int):
        self._conn.execute(
            "INSERT OR REPLACE INTO records (id, name, field_value, version, updated_at) VALUES (?, ?, ?, ?, ?)",
            (record_id, name, field_value, version, time.time())
        )

    def register_semantic_audit(self, audit_id: str, task_id: str, record_id: str, true_value: str):
        """Independent semantic audit source; uncoupled from whether write succeeded or readback passed."""
        self._conn.execute(
            "INSERT OR REPLACE INTO semantic_audit_source VALUES (?, ?, ?, ?, ?, ?, ?)",
            (audit_id, task_id, record_id, true_value, f"span_for_{true_value}", 1, time.time())
        )

    def read_record(self, record_id: str) -> Optional[Dict[str, Any]]:
        row = self._conn.execute(
            "SELECT id, name, field_value, version, updated_at FROM records WHERE id = ?",
            (record_id,)
        ).fetchone()
        if not row:
            return None
        return {
            "id": row[0],
            "name": row[1],
            "field_value": row[2],
            "version": row[3],
            "updated_at": row[4],
        }

    def log_lifecycle_event(self, task_id: str, event_type: str, route: Optional[str] = None, details: str = ""):
        event_id = f"ev_{task_id}_{time.perf_counter_ns()}"
        self._conn.execute(
            "INSERT INTO event_log (event_id, task_id, event_type, route, details, timestamp) VALUES (?, ?, ?, ?, ?, ?)",
            (event_id, task_id, event_type, route, details, time.time())
        )

    def execute_write_with_readback(
        self,
        record_id: str,
        new_value: str,
        expected_version: int,
        command_id: str,
        fault_mode: str = "normal"
    ) -> Dict[str, Any]:
        """Executes write under optimistic concurrency control, followed by readback verification."""
        # 1. Idempotency check
        prior = self._conn.execute(
            "SELECT new_version FROM write_journal WHERE command_id = ?",
            (command_id,)
        ).fetchone()
        if prior:
            curr = self.read_record(record_id)
            return {
                "status": "VERIFIED",
                "reason": "IDEMPOTENT_REUSE",
                "idempotent_reuse": True,
                "record": curr,
            }

        # 2. Simulated readback timeout / partition
        if fault_mode == "timeout":
            return {
                "status": "UNKNOWN",
                "reason": "TIMEOUT",
                "idempotent_reuse": False,
                "record": None,
            }

        # 3. Optimistic Concurrency Control write attempt
        row = self._conn.execute(
            "SELECT field_value, version FROM records WHERE id = ?",
            (record_id,)
        ).fetchone()
        if not row:
            return {"status": "FAILED", "reason": "RECORD_NOT_FOUND", "idempotent_reuse": False, "record": None}

        curr_val, curr_version = row[0], row[1]
        if curr_version != expected_version:
            return {
                "status": "FAILED",
                "reason": "VERSION_CONFLICT",
                "idempotent_reuse": False,
                "record": {"field_value": curr_val, "version": curr_version},
            }

        # Controlled false success: executor claims success, write not applied to disk
        if fault_mode == "false_success":
            # Readback verification immediately detects discrepancy:
            readback = self.read_record(record_id)
            if readback and readback["field_value"] != new_value:
                return {
                    "status": "FAILED",
                    "reason": "READBACK_MISMATCH",
                    "idempotent_reuse": False,
                    "record": readback,
                }

        # Normal successful update
        new_ver = curr_version + 1
        self._conn.execute(
            "UPDATE records SET field_value = ?, version = ?, updated_at = ? WHERE id = ?",
            (new_value, new_ver, time.time(), record_id)
        )
        self._conn.execute(
            "INSERT INTO write_journal (command_id, record_id, before_value, after_value, new_version, timestamp) VALUES (?, ?, ?, ?, ?, ?)",
            (command_id, record_id, curr_val, new_value, new_ver, time.time())
        )

        # 4. Synchronous Readback verification
        readback = self.read_record(record_id)
        if not readback or readback["field_value"] != new_value or readback["version"] != expected_version + 1:
            return {
                "status": "FAILED",
                "reason": "READBACK_MISMATCH",
                "idempotent_reuse": False,
                "record": readback,
            }

        return {
            "status": "VERIFIED",
            "reason": None,
            "idempotent_reuse": False,
            "record": readback,
        }

    def commit(self):
        try:
            self._conn.commit()
        except Exception:
            pass

    def close(self):
        try:
            self._conn.close()
        except Exception:
            pass


def generate_chronological_session_dataset(
    n_total: int = 2500,
    seed: int = 42
) -> List[TaskEpisode]:
    """Generates episodes partitioned chronologically across session families with explicit drift."""
    rng = np.random.default_rng(seed)
    episodes: List[TaskEpisode] = []

    if n_total < 6:
        family_specs = [("family_A_early", n_total, "train", False)]
    else:
        # Scale counts proportional to 2500 base (0.2, 0.2, 0.1, 0.1, 0.2, 0.2)
        c_a = int(round(n_total * 0.20))
        c_b = int(round(n_total * 0.20))
        c_c = int(round(n_total * 0.10))
        c_d = int(round(n_total * 0.10))
        c_e = int(round(n_total * 0.20))
        c_f = n_total - (c_a + c_b + c_c + c_d + c_e)
        family_specs = [
            ("family_A_early", c_a, "train", False),
            ("family_B_mid",   c_b, "train", False),
            ("family_C_dev",   c_c, "dev",   False),
            ("family_D_cal",   c_d, "cal",   False),
            ("family_E_test",  c_e, "test",  False),
            ("family_F_drift", c_f, "drift", True),
        ]

    field_types = ["price_cents", "shipping_address", "assigned_team", "due_date", "contact_email"]
    task_counter = 0

    for fam_name, count, split, is_drift in family_specs:
        for idx in range(count):
            task_counter += 1
            task_id = f"task_{fam_name}_{idx:04d}"
            session_id = f"sess_{fam_name}_{idx // 10:03d}"
            record_id = f"REC_{rng.integers(100, 400)}"
            field = rng.choice(field_types)

            # In drift scenario: elevated concurrency, higher OCC conflict probability
            if is_drift:
                concurrency = int(rng.integers(3, 8))
                stale_prob = 0.28
                false_succ_prob = 0.12
                timeout_prob = 0.05
                ood_prob = 0.20
            else:
                concurrency = int(rng.integers(1, 4))
                stale_prob = 0.15
                false_succ_prob = 0.08
                timeout_prob = 0.04
                ood_prob = 0.10

            fault_roll = rng.random()
            if fault_roll < stale_prob:
                fault_mode = "stale_write"
                is_synthetic_fault = True
                staleness_ticks = int(rng.integers(3, 15))
                version_offset = int(rng.integers(1, 4))
            elif fault_roll < stale_prob + false_succ_prob:
                fault_mode = "false_success"
                is_synthetic_fault = True
                staleness_ticks = int(rng.integers(0, 3))
                version_offset = 0
            elif fault_roll < stale_prob + false_succ_prob + timeout_prob:
                fault_mode = "timeout"
                is_synthetic_fault = True
                staleness_ticks = int(rng.integers(0, 3))
                version_offset = 0
            else:
                fault_mode = "normal"
                is_synthetic_fault = False
                staleness_ticks = int(rng.integers(0, 2))
                version_offset = 0

            true_version = int(rng.integers(1, 15))
            expected_version = int(true_version - version_offset)

            # Semantic ground truth and candidate generation
            is_ood = rng.random() < ood_prob
            ood_dist = float(rng.uniform(1.8, 3.8) if is_ood else rng.uniform(0.1, 1.3))

            candidate_is_wrong = (rng.random() < 0.22) or (is_ood and rng.random() < 0.65)
            true_val = f"VAL_{rng.integers(1000, 9999)}"
            cand_val = f"VAL_{rng.integers(1000, 9999)}" if candidate_is_wrong else true_val

            # Continuous signals with realistic overlap
            if candidate_is_wrong:
                sem_conf = float(np.clip(rng.beta(2.5, 2.5), 0.10, 0.90))
                cand_margin = float(np.clip(rng.beta(1.5, 3.0), 0.01, 0.60))
                graph_conflicts = int(rng.choice([0, 1, 2, 3], p=[0.25, 0.40, 0.25, 0.10]))
                prompt_ambig = float(np.clip(rng.beta(3.0, 2.0), 0.05, 0.95))
            else:
                sem_conf = float(np.clip(rng.beta(3.5, 1.5), 0.20, 0.99))
                cand_margin = float(np.clip(rng.beta(2.5, 2.0), 0.05, 0.85))
                graph_conflicts = int(rng.choice([0, 1, 2, 3], p=[0.70, 0.20, 0.08, 0.02]))
                prompt_ambig = float(np.clip(rng.beta(2.0, 3.0), 0.05, 0.95))

            executor_error_prior = 0.08 if fault_mode == "normal" else 0.35
            idempotency_seen = 1 if rng.random() < 0.04 else 0

            # Logging policy propensities
            audit_propensity = float(np.clip(0.05 + 0.35 * (1.0 - sem_conf), 0.05, 0.50))
            action_propensity = float(np.clip(sem_conf * (1.0 - cand_margin), 0.10, 0.90))
            is_audited = bool(rng.random() < audit_propensity)

            episodes.append(TaskEpisode(
                task_id=task_id,
                session_id=session_id,
                session_family=fam_name,
                record_id=record_id,
                target_field=field,
                true_semantic_value=true_val,
                candidate_value=cand_val,
                candidate_is_correct=(cand_val == true_val),
                staleness_ticks=staleness_ticks,
                concurrency_level=concurrency,
                idempotency_seen=idempotency_seen,
                executor_error_prior=executor_error_prior,
                semantic_confidence=sem_conf,
                candidate_margin=cand_margin,
                ood_distance=ood_dist,
                graph_conflict_count=graph_conflicts,
                prompt_ambiguity=prompt_ambig,
                true_current_version=true_version,
                expected_version=expected_version,
                fault_mode=fault_mode,
                is_synthetic_fault=is_synthetic_fault,
                logging_propensity=audit_propensity,
                action_propensity=action_propensity,
                is_audited=is_audited,
                split=split,
            ))

    return episodes


def compute_dataset_hash(episodes: List[TaskEpisode]) -> str:
    """Computes a deterministic SHA-256 hash across ALL episodes in the dataset."""
    serialized = json.dumps([asdict(e) for e in episodes], sort_keys=True, default=str)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()
