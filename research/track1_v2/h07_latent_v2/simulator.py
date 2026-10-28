"""ACRE v2 Transition Simulator and Multi-Step Workflow Environments.

Features:
- 5 Workflow Families:
  - FAM_DOC_INGEST: Multi-phase document parsing, span validation, OCC lock, commit.
  - FAM_UI_PATCH: DOM dirty state, patch composition, OCC lock, readback verification.
  - FAM_DETOUR_RESOURCE: Workflow where a temporary detour (clearing buffer / deallocation)
    is strictly required to unlock resource quota before reaching the goal.
  - FAM_RESOURCE_LEASE: Distributed leases, concurrency, quota exhaustion.
  - FAM_DB_MIGRATION: Snapshotting, DDL migration, backfilling, irreversible column drops.
- Explicit distinction between:
  - Hard preconditions (ACRE Guards)
  - Realistic partial symbolic transition model (without full world oracle)
  - Exact oracle simulation
  - Verified readbacks (V_exec) and semantic task correctness (Y_sem).
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple
import numpy as np


class ActionType(str, Enum):
    VALIDATE_SCHEMA = "VALIDATE_SCHEMA"
    EXTRACT_SPANS = "EXTRACT_SPANS"
    APPLY_PATCH = "APPLY_PATCH"
    VERIFY_READBACK = "VERIFY_READBACK"
    ACQUIRE_LOCK = "ACQUIRE_LOCK"
    RELEASE_LOCK = "RELEASE_LOCK"
    ALLOCATE_QUOTA = "ALLOCATE_QUOTA"
    CLEAR_DETOUR_BUFFER = "CLEAR_DETOUR_BUFFER"
    SNAPSHOT_STATE = "SNAPSHOT_STATE"
    MIGRATE_SCHEMA = "MIGRATE_SCHEMA"
    BACKFILL_DATA = "BACKFILL_DATA"
    DROP_DEPRECATED = "DROP_DEPRECATED"
    EXECUTE_TRANSACTION = "EXECUTE_TRANSACTION"
    ROLLBACK_TRANSACTION = "ROLLBACK_TRANSACTION"
    NO_OP = "NO_OP"


ALL_ACTIONS = [
    ActionType.VALIDATE_SCHEMA,
    ActionType.EXTRACT_SPANS,
    ActionType.APPLY_PATCH,
    ActionType.VERIFY_READBACK,
    ActionType.ACQUIRE_LOCK,
    ActionType.RELEASE_LOCK,
    ActionType.ALLOCATE_QUOTA,
    ActionType.CLEAR_DETOUR_BUFFER,
    ActionType.SNAPSHOT_STATE,
    ActionType.MIGRATE_SCHEMA,
    ActionType.BACKFILL_DATA,
    ActionType.DROP_DEPRECATED,
    ActionType.EXECUTE_TRANSACTION,
    ActionType.ROLLBACK_TRANSACTION,
]


@dataclass
class WorkflowState:
    family: str
    step_idx: int = 0
    max_steps: int = 6
    lock_held: bool = False
    lock_version: int = 1
    schema_valid: bool = False
    spans_extracted: bool = False
    patch_applied: bool = False
    readback_verified: bool = False
    quota_available: int = 10
    transaction_open: bool = False
    snapshot_created: bool = False
    migration_done: bool = False
    backfill_done: bool = False
    deprecated_dropped: bool = False
    detour_cleared: bool = False
    buffer_dirty: bool = True
    in_dead_end: bool = False
    in_error: bool = False
    error_message: str = ""
    goal_completed: bool = False

    def to_feature_vector(self) -> np.ndarray:
        """Returns normalized 18-dimensional state vector."""
        vec = np.zeros(18, dtype=np.float32)
        vec[0] = float(self.step_idx) / max(1.0, float(self.max_steps))
        vec[1] = 1.0 if self.lock_held else 0.0
        vec[2] = float(self.lock_version) / 5.0
        vec[3] = 1.0 if self.schema_valid else 0.0
        vec[4] = 1.0 if self.spans_extracted else 0.0
        vec[5] = 1.0 if self.patch_applied else 0.0
        vec[6] = 1.0 if self.readback_verified else 0.0
        vec[7] = float(self.quota_available) / 10.0
        vec[8] = 1.0 if self.transaction_open else 0.0
        vec[9] = 1.0 if self.snapshot_created else 0.0
        vec[10] = 1.0 if self.migration_done else 0.0
        vec[11] = 1.0 if self.backfill_done else 0.0
        vec[12] = 1.0 if self.deprecated_dropped else 0.0
        vec[13] = 1.0 if self.detour_cleared else 0.0
        vec[14] = 1.0 if self.buffer_dirty else 0.0
        vec[15] = 1.0 if self.in_dead_end else 0.0
        vec[16] = 1.0 if self.in_error else 0.0
        vec[17] = 1.0 if self.goal_completed else 0.0
        return vec


class WorkflowEnvironment:
    """ACRE workflow environment with explicit preconditions, rollbacks, and detour mechanics."""

    def __init__(self, family: str, seed: int = 42):
        self.family = family
        self.rng = np.random.RandomState(seed)
        self.state = WorkflowState(family=family)
        self.reset()

    def reset(self) -> WorkflowState:
        quota = self.rng.randint(6, 11)
        self.state = WorkflowState(
            family=self.family,
            step_idx=0,
            max_steps=6,
            lock_held=False,
            lock_version=1,
            schema_valid=False,
            spans_extracted=False,
            patch_applied=False,
            readback_verified=False,
            quota_available=quota,
            transaction_open=False,
            snapshot_created=False,
            migration_done=False,
            backfill_done=False,
            deprecated_dropped=False,
            detour_cleared=False,
            buffer_dirty=True if self.family == "FAM_DETOUR_RESOURCE" else False,
            in_dead_end=False,
            in_error=False,
            error_message="",
            goal_completed=False,
        )
        return copy.deepcopy(self.state)

    def check_preconditions(self, state: WorkflowState, action: ActionType) -> Tuple[bool, str]:
        """Hard symbolic ACRE guard check: returns (is_legal, reason)."""
        if state.in_dead_end:
            return False, "Environment is in an unrecoverable dead-end"

        fam = state.family

        if fam == "FAM_DOC_INGEST":
            if action == ActionType.VALIDATE_SCHEMA:
                return not state.schema_valid, "Schema already validated" if state.schema_valid else "OK"
            if action == ActionType.EXTRACT_SPANS:
                if not state.schema_valid:
                    return False, "Schema must be valid before extracting spans"
                return not state.spans_extracted, "Spans already extracted" if state.spans_extracted else "OK"
            if action == ActionType.ACQUIRE_LOCK:
                if not state.spans_extracted:
                    return False, "Spans must be extracted before acquiring write lock"
                return not state.lock_held, "Lock already held" if state.lock_held else "OK"
            if action == ActionType.EXECUTE_TRANSACTION:
                if not state.lock_held or not state.spans_extracted:
                    return False, "Lock and extracted spans required to commit"
                return True, "OK"
            if action == ActionType.RELEASE_LOCK:
                return state.lock_held, "No lock held" if not state.lock_held else "OK"

        elif fam == "FAM_UI_PATCH":
            if action == ActionType.VALIDATE_SCHEMA:
                return not state.schema_valid, "Component schema already valid" if state.schema_valid else "OK"
            if action == ActionType.APPLY_PATCH:
                if not state.schema_valid:
                    return False, "Component schema must be valid before patch"
                return not state.patch_applied, "Patch already applied" if state.patch_applied else "OK"
            if action == ActionType.VERIFY_READBACK:
                if not state.patch_applied:
                    return False, "Patch must be applied before readback"
                return not state.readback_verified, "Readback already verified" if state.readback_verified else "OK"
            if action == ActionType.EXECUTE_TRANSACTION:
                if not state.readback_verified:
                    return False, "Readback must be verified before commit"
                return True, "OK"

        elif fam == "FAM_DETOUR_RESOURCE":
            # Detour scenario: Cannot acquire lock while buffer_dirty == True.
            # Must first run CLEAR_DETOUR_BUFFER (which temporarily decreases quota or clears cache)
            if action == ActionType.CLEAR_DETOUR_BUFFER:
                return state.buffer_dirty, "Buffer already clean" if not state.buffer_dirty else "OK"
            if action == ActionType.ALLOCATE_QUOTA:
                if state.quota_available < 2:
                    return False, "Quota exhausted"
                return True, "OK"
            if action == ActionType.ACQUIRE_LOCK:
                if state.buffer_dirty:
                    return False, "Detour requirement: Dirty buffer must be cleared before locking"
                return not state.lock_held, "Lock already held" if state.lock_held else "OK"
            if action == ActionType.EXECUTE_TRANSACTION:
                if not state.lock_held or state.buffer_dirty:
                    return False, "Clean buffer and lock required"
                return True, "OK"
            if action == ActionType.RELEASE_LOCK:
                return state.lock_held, "No lock held" if not state.lock_held else "OK"

        elif fam == "FAM_RESOURCE_LEASE":
            if action == ActionType.ALLOCATE_QUOTA:
                return state.quota_available >= 2, "Quota exhausted" if state.quota_available < 2 else "OK"
            if action == ActionType.ACQUIRE_LOCK:
                return not state.lock_held and state.quota_available >= 1, "Quota exhausted or lock held"
            if action == ActionType.EXECUTE_TRANSACTION:
                return state.lock_held, "Exclusive lock required for transaction"
            if action == ActionType.RELEASE_LOCK:
                return state.lock_held, "No lease held to release"

        elif fam == "FAM_DB_MIGRATION":
            if action == ActionType.SNAPSHOT_STATE:
                return not state.snapshot_created, "Snapshot already created"
            if action == ActionType.MIGRATE_SCHEMA:
                if not state.snapshot_created:
                    return False, "Snapshot required before destructive DDL"
                return not state.migration_done, "Migration already done"
            if action == ActionType.BACKFILL_DATA:
                if not state.migration_done:
                    return False, "Schema migration must succeed before backfill"
                return not state.backfill_done, "Backfill already done"
            if action == ActionType.DROP_DEPRECATED:
                if not state.backfill_done:
                    return False, "FATAL: Cannot drop column without verified backfill"
                return not state.deprecated_dropped, "Column already dropped"
            if action == ActionType.ROLLBACK_TRANSACTION:
                return state.transaction_open or state.in_error, "Nothing to rollback"

        if action == ActionType.ROLLBACK_TRANSACTION:
            return True, "OK"

        return False, f"Action {action.value} not applicable in family {fam}"

    def step(self, action: ActionType) -> Tuple[WorkflowState, float, bool, Dict[str, Any]]:
        """Executes one step in the environment."""
        is_legal, reason = self.check_preconditions(self.state, action)
        new_state = copy.deepcopy(self.state)
        new_state.step_idx += 1
        info: Dict[str, Any] = {
            "legal": is_legal,
            "reason": reason,
            "rollback": False,
            "verified": False,
            "semantic_success": False,
        }

        if not is_legal:
            new_state.in_error = True
            new_state.error_message = reason
            if action == ActionType.DROP_DEPRECATED and not self.state.backfill_done:
                new_state.in_dead_end = True
                info["reason"] = "FATAL: Irreversible drop without backfill"
            reward = -10.0
            done = new_state.step_idx >= new_state.max_steps or new_state.in_dead_end
            self.state = new_state
            return copy.deepcopy(self.state), reward, done, info

        reward = 1.0

        if action == ActionType.ROLLBACK_TRANSACTION:
            new_state.in_error = False
            new_state.error_message = ""
            info["rollback"] = True
            reward = 0.0

        fam = self.state.family

        if fam == "FAM_DOC_INGEST":
            if action == ActionType.VALIDATE_SCHEMA:
                new_state.schema_valid = True
            elif action == ActionType.EXTRACT_SPANS:
                new_state.spans_extracted = True
            elif action == ActionType.ACQUIRE_LOCK:
                if self.rng.rand() < 0.03:  # 3% OCC contention
                    new_state.in_error = True
                    new_state.error_message = "Lock contention: OCC version mismatch"
                    reward = -2.0
                else:
                    new_state.lock_held = True
                    new_state.lock_version += 1
            elif action == ActionType.EXECUTE_TRANSACTION:
                new_state.goal_completed = True
                new_state.readback_verified = True
                info["verified"] = True
                info["semantic_success"] = True
                reward = 10.0
            elif action == ActionType.RELEASE_LOCK:
                new_state.lock_held = False

        elif fam == "FAM_UI_PATCH":
            if action == ActionType.VALIDATE_SCHEMA:
                new_state.schema_valid = True
            elif action == ActionType.APPLY_PATCH:
                new_state.patch_applied = True
            elif action == ActionType.VERIFY_READBACK:
                new_state.readback_verified = True
                info["verified"] = True
            elif action == ActionType.EXECUTE_TRANSACTION:
                new_state.goal_completed = True
                info["verified"] = True
                info["semantic_success"] = True
                reward = 10.0

        elif fam == "FAM_DETOUR_RESOURCE":
            if action == ActionType.CLEAR_DETOUR_BUFFER:
                new_state.buffer_dirty = False
                new_state.detour_cleared = True
                new_state.quota_available = max(0, new_state.quota_available - 1)
            elif action == ActionType.ALLOCATE_QUOTA:
                new_state.quota_available = max(0, new_state.quota_available - 2)
            elif action == ActionType.ACQUIRE_LOCK:
                new_state.lock_held = True
            elif action == ActionType.EXECUTE_TRANSACTION:
                new_state.goal_completed = True
                new_state.readback_verified = True
                info["verified"] = True
                info["semantic_success"] = True
                reward = 10.0
            elif action == ActionType.RELEASE_LOCK:
                new_state.lock_held = False

        elif fam == "FAM_RESOURCE_LEASE":
            if action == ActionType.ALLOCATE_QUOTA:
                new_state.quota_available = max(0, new_state.quota_available - 2)
            elif action == ActionType.ACQUIRE_LOCK:
                new_state.lock_held = True
                new_state.quota_available = max(0, new_state.quota_available - 1)
            elif action == ActionType.EXECUTE_TRANSACTION:
                new_state.goal_completed = True
                new_state.readback_verified = True
                info["verified"] = True
                info["semantic_success"] = True
                reward = 10.0
            elif action == ActionType.RELEASE_LOCK:
                new_state.lock_held = False
                new_state.quota_available += 1

        elif fam == "FAM_DB_MIGRATION":
            if action == ActionType.SNAPSHOT_STATE:
                new_state.snapshot_created = True
            elif action == ActionType.MIGRATE_SCHEMA:
                new_state.migration_done = True
            elif action == ActionType.BACKFILL_DATA:
                new_state.backfill_done = True
            elif action == ActionType.DROP_DEPRECATED:
                new_state.deprecated_dropped = True
                new_state.goal_completed = True
                new_state.readback_verified = True
                info["verified"] = True
                info["semantic_success"] = True
                reward = 10.0

        done = new_state.goal_completed or new_state.step_idx >= new_state.max_steps or new_state.in_dead_end
        self.state = new_state
        return copy.deepcopy(self.state), reward, done, info

    def oracle_simulate_transition(self, state: WorkflowState, action: ActionType) -> Tuple[WorkflowState, bool, str]:
        """Exact simulator oracle: returns perfect post-state."""
        is_legal, reason = self.check_preconditions(state, action)
        if not is_legal:
            next_state = copy.deepcopy(state)
            next_state.in_error = True
            next_state.error_message = reason
            return next_state, False, reason

        next_state = copy.deepcopy(state)
        next_state.step_idx += 1
        fam = state.family

        if fam == "FAM_DOC_INGEST":
            if action == ActionType.VALIDATE_SCHEMA: next_state.schema_valid = True
            elif action == ActionType.EXTRACT_SPANS: next_state.spans_extracted = True
            elif action == ActionType.ACQUIRE_LOCK: next_state.lock_held = True; next_state.lock_version += 1
            elif action == ActionType.EXECUTE_TRANSACTION: next_state.goal_completed = True; next_state.readback_verified = True
            elif action == ActionType.RELEASE_LOCK: next_state.lock_held = False

        elif fam == "FAM_UI_PATCH":
            if action == ActionType.VALIDATE_SCHEMA: next_state.schema_valid = True
            elif action == ActionType.APPLY_PATCH: next_state.patch_applied = True
            elif action == ActionType.VERIFY_READBACK: next_state.readback_verified = True
            elif action == ActionType.EXECUTE_TRANSACTION: next_state.goal_completed = True; next_state.readback_verified = True

        elif fam == "FAM_DETOUR_RESOURCE":
            if action == ActionType.CLEAR_DETOUR_BUFFER: next_state.buffer_dirty = False; next_state.detour_cleared = True
            elif action == ActionType.ALLOCATE_QUOTA: next_state.quota_available = max(0, next_state.quota_available - 2)
            elif action == ActionType.ACQUIRE_LOCK: next_state.lock_held = True
            elif action == ActionType.EXECUTE_TRANSACTION: next_state.goal_completed = True; next_state.readback_verified = True

        elif fam == "FAM_RESOURCE_LEASE":
            if action == ActionType.ALLOCATE_QUOTA: next_state.quota_available = max(0, next_state.quota_available - 2)
            elif action == ActionType.ACQUIRE_LOCK: next_state.lock_held = True; next_state.quota_available = max(0, next_state.quota_available - 1)
            elif action == ActionType.EXECUTE_TRANSACTION: next_state.goal_completed = True; next_state.readback_verified = True
            elif action == ActionType.RELEASE_LOCK: next_state.lock_held = False; next_state.quota_available += 1

        elif fam == "FAM_DB_MIGRATION":
            if action == ActionType.SNAPSHOT_STATE: next_state.snapshot_created = True
            elif action == ActionType.MIGRATE_SCHEMA: next_state.migration_done = True
            elif action == ActionType.BACKFILL_DATA: next_state.backfill_done = True
            elif action == ActionType.DROP_DEPRECATED: next_state.deprecated_dropped = True; next_state.goal_completed = True; next_state.readback_verified = True

        return next_state, True, "OK"

    def partial_simulate_transition(self, state: WorkflowState, action: ActionType) -> Tuple[WorkflowState, bool, str]:
        """Realistic partial symbolic baseline: has hard guards and static schema rules, but imperfect simulation."""
        is_legal, reason = self.check_preconditions(state, action)
        if not is_legal:
            next_state = copy.deepcopy(state)
            next_state.in_error = True
            return next_state, False, reason

        # Partial knowledge: only increments step and marks action applied without full side-effect oracle
        next_state = copy.deepcopy(state)
        next_state.step_idx += 1
        if action == ActionType.VALIDATE_SCHEMA: next_state.schema_valid = True
        elif action == ActionType.EXTRACT_SPANS: next_state.spans_extracted = True
        elif action == ActionType.APPLY_PATCH: next_state.patch_applied = True
        elif action == ActionType.VERIFY_READBACK: next_state.readback_verified = True
        elif action == ActionType.CLEAR_DETOUR_BUFFER: next_state.buffer_dirty = False; next_state.detour_cleared = True
        elif action == ActionType.ACQUIRE_LOCK: next_state.lock_held = True
        elif action == ActionType.SNAPSHOT_STATE: next_state.snapshot_created = True
        elif action == ActionType.MIGRATE_SCHEMA: next_state.migration_done = True
        elif action == ActionType.BACKFILL_DATA: next_state.backfill_done = True
        elif action in (ActionType.EXECUTE_TRANSACTION, ActionType.DROP_DEPRECATED):
            next_state.goal_completed = True
        return next_state, True, "OK"
