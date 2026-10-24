"""Isolated SQLite environment and dataset generator for H3 CEV-Router research.

Simulates optimistic concurrency control (OCC), readback verification,
controlled false successes, idempotency checks, and audit logging.
"""
from __future__ import annotations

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
    record_id: str
    target_field: str
    true_semantic_value: str
    candidate_value: str
    candidate_is_correct: bool
    # Pre-decision features
    staleness_ticks: int
    concurrency_level: int
    idempotency_seen: int
    executor_error_prior: float
    semantic_confidence: float
    candidate_margin: float
    ood_distance: float
    graph_conflict_count: int
    prompt_ambiguity: float
    # Ground-truth execution environment state
    true_current_version: int
    expected_version: int
    fault_mode: str  # 'normal', 'stale_write', 'false_success', 'timeout'
    is_synthetic_fault: bool
    # Logging policy propensity for audit (used in IPS/DR)
    logging_propensity: float
    split: str  # 'train', 'dev', 'cal', 'test'


class IsolatedSQLiteEnvironment:
    """Session-isolated SQLite database mimicking ACRE's ShowcaseStore and EffectStore."""

    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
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
                CREATE TABLE IF NOT EXISTS audit_trace (
                    trace_id TEXT PRIMARY KEY,
                    task_id TEXT NOT NULL,
                    route TEXT NOT NULL,
                    v_exec TEXT NOT NULL,
                    y_sem INTEGER,
                    propensity REAL NOT NULL,
                    audited INTEGER NOT NULL,
                    timestamp REAL NOT NULL
                );
            """)

    def reset(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DELETE FROM records")
            conn.execute("DELETE FROM write_journal")
            conn.execute("DELETE FROM audit_trace")

    def seed_record(self, record_id: str, name: str, field_value: str, version: int):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO records (id, name, field_value, version, updated_at) VALUES (?, ?, ?, ?, ?)",
                (record_id, name, field_value, version, time.time())
            )

    def read_record(self, record_id: str) -> Optional[Dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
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

    def execute_write_with_readback(
        self,
        record_id: str,
        new_value: str,
        expected_version: int,
        command_id: str,
        fault_mode: str = "normal"
    ) -> Dict[str, Any]:
        """Executes write under optimistic concurrency control, followed by readback verification.
        
        Returns dict with:
          - 'status': 'VERIFIED' | 'FAILED' | 'UNKNOWN'
          - 'reason': None | 'VERSION_CONFLICT' | 'IDEMPOTENT_REUSE' | 'READBACK_MISMATCH' | 'TIMEOUT'
          - 'idempotent_reuse': bool
          - 'record': current record state
        """
        # 1. Idempotency check
        with sqlite3.connect(self.db_path) as conn:
            prior = conn.execute(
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
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT field_value, version FROM records WHERE id = ?",
                (record_id,)
            ).fetchone()
            if not row:
                conn.rollback()
                return {"status": "FAILED", "reason": "RECORD_NOT_FOUND", "idempotent_reuse": False, "record": None}

            curr_val, curr_version = row[0], row[1]
            if curr_version != expected_version:
                conn.rollback()
                return {
                    "status": "FAILED",
                    "reason": "VERSION_CONFLICT",
                    "idempotent_reuse": False,
                    "record": {"field_value": curr_val, "version": curr_version},
                }

            # If controlled false success, simulate executor claiming success without committing write
            if fault_mode == "false_success":
                conn.rollback()
                # Executor reported accepted=True, but state was NOT updated.
                # Now perform readback verification:
                readback = self.read_record(record_id)
                if readback and readback["field_value"] != new_value:
                    # Caught by readback verification!
                    return {
                        "status": "FAILED",
                        "reason": "READBACK_MISMATCH",
                        "idempotent_reuse": False,
                        "record": readback,
                    }

            # Normal successful update
            new_ver = curr_version + 1
            conn.execute(
                "UPDATE records SET field_value = ?, version = ?, updated_at = ? WHERE id = ?",
                (new_value, new_ver, time.time(), record_id)
            )
            conn.execute(
                "INSERT INTO write_journal (command_id, record_id, before_value, after_value, new_version, timestamp) VALUES (?, ?, ?, ?, ?, ?)",
                (command_id, record_id, curr_val, new_value, new_ver, time.time())
            )
            conn.commit()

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

    def log_audit(
        self,
        trace_id: str,
        task_id: str,
        route: str,
        v_exec: str,
        y_sem: Optional[int],
        propensity: float,
        audited: bool
    ):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO audit_trace (trace_id, task_id, route, v_exec, y_sem, propensity, audited, timestamp) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (trace_id, task_id, route, v_exec, y_sem, propensity, 1 if audited else 0, time.time())
            )


def generate_synthetic_dataset(n: int = 2000, seed: int = 42) -> List[TaskEpisode]:
    """Generates realistic episodes with strict train/dev/cal/test splits and separated fault types."""
    rng = np.random.default_rng(seed)
    episodes: List[TaskEpisode] = []

    # Target splits: 50% train, 15% dev, 15% cal, 20% test
    n_train = int(0.50 * n)
    n_dev = int(0.15 * n)
    n_cal = int(0.15 * n)
    n_test = n - n_train - n_dev - n_cal

    splits = ["train"] * n_train + ["dev"] * n_dev + ["cal"] * n_cal + ["test"] * n_test
    rng.shuffle(splits)

    field_types = ["price_cents", "shipping_address", "assigned_team", "due_date", "contact_email"]

    for i in range(n):
        task_id = f"task_{i:05d}"
        record_id = f"REC_{rng.integers(100, 300)}"
        field = rng.choice(field_types)

        # Base technical factors
        # 15% chance stale write (version conflict)
        # 10% chance controlled false success
        # 5% chance timeout
        # 70% normal execution environment
        fault_roll = rng.random()
        if fault_roll < 0.15:
            fault_mode = "stale_write"
            is_synthetic_fault = True
            staleness_ticks = int(rng.integers(3, 15))
            concurrency_level = int(rng.integers(2, 6))
            version_offset = rng.integers(1, 4)
        elif fault_roll < 0.25:
            fault_mode = "false_success"
            is_synthetic_fault = True
            staleness_ticks = int(rng.integers(0, 3))
            concurrency_level = int(rng.integers(1, 3))
            version_offset = 0
        elif fault_roll < 0.30:
            fault_mode = "timeout"
            is_synthetic_fault = True
            staleness_ticks = int(rng.integers(0, 4))
            concurrency_level = int(rng.integers(1, 4))
            version_offset = 0
        else:
            fault_mode = "normal"
            is_synthetic_fault = False
            staleness_ticks = int(rng.integers(0, 2))
            concurrency_level = int(rng.integers(1, 2))
            version_offset = 0

        true_version = int(rng.integers(1, 10))
        expected_version = int(true_version - version_offset)

        # Semantic factors (independent of technical factors)
        # 25% chance candidate is semantically wrong
        # 10% chance high OOD
        is_ood = rng.random() < 0.10
        ood_dist = float(rng.uniform(1.8, 3.5) if is_ood else rng.uniform(0.1, 1.4))

        candidate_is_wrong = (rng.random() < 0.25) or (is_ood and rng.random() < 0.70)
        true_val = f"VAL_{rng.integers(1000, 9999)}"
        cand_val = f"VAL_{rng.integers(1000, 9999)}" if candidate_is_wrong else true_val

        # Pre-decision signals reflecting uncertainty with realistic distributional overlap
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
        idempotency_seen = 1 if rng.random() < 0.05 else 0

        # Propensity for audit under baseline logging policy:
        # High confidence gets lower audit probability (epsilon = 0.05), lower confidence gets higher
        audit_propensity = float(np.clip(0.05 + 0.35 * (1.0 - sem_conf), 0.05, 0.50))

        episodes.append(TaskEpisode(
            task_id=task_id,
            record_id=record_id,
            target_field=field,
            true_semantic_value=true_val,
            candidate_value=cand_val,
            candidate_is_correct=(cand_val == true_val),
            staleness_ticks=staleness_ticks,
            concurrency_level=concurrency_level,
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
            split=splits[i],
        ))

    return episodes


def compute_dataset_hash(episodes: List[TaskEpisode]) -> str:
    """Computes a deterministic SHA-256 hash across ALL episodes in the dataset."""
    import hashlib
    serialized = json.dumps([asdict(e) for e in episodes], sort_keys=True, default=str)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

