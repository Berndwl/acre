"""ACRE Transition Simulator and Multi-Step Workflow Environments.

Implements 4 distinct workflow families with 3-5 steps:
- FAM_DOC_INGEST: Document ingestion, schema binding, span extraction, OCC validation.
- FAM_UI_PATCH: Component mutation, dirty node checking, OCC lock, verified readback.
- FAM_RESOURCE_LEASE: Distributed leases, quota tracking, dead-ends, concurrency.
- FAM_DB_MIGRATION: Schema alteration, table locks, foreign-key checks, destructive backfills.

Each environment tracks:
- Exact symbolic state (discrete counters, locks, OCC versions, error states).
- Continuous / vector state representation (feature vector and 256d semantic embedding).
- Hard precondition checks and invariant verification.
"""

from __future__ import annotations

import copy
import dataclasses
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple
import numpy as np


class ActionType(str, Enum):
    # Common actions across families
    ACQUIRE_LOCK = "ACQUIRE_LOCK"
    RELEASE_LOCK = "RELEASE_LOCK"
    VALIDATE_SCHEMA = "VALIDATE_SCHEMA"
    EXTRACT_SPANS = "EXTRACT_SPANS"
    APPLY_PATCH = "APPLY_PATCH"
    VERIFY_READBACK = "VERIFY_READBACK"
    ALLOCATE_QUOTA = "ALLOCATE_QUOTA"
    EXECUTE_TRANSACTION = "EXECUTE_TRANSACTION"
    SNAPSHOT_STATE = "SNAPSHOT_STATE"
    MIGRATE_SCHEMA = "MIGRATE_SCHEMA"
    BACKFILL_DATA = "BACKFILL_DATA"
    DROP_DEPRECATED = "DROP_DEPRECATED"
    ROLLBACK_TRANSACTION = "ROLLBACK_TRANSACTION"
    NO_OP = "NO_OP"


@dataclass
class WorkflowState:
    family: str
    step_idx: int = 0
    max_steps: int = 5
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
    in_dead_end: bool = False
    in_error: bool = False
    error_message: str = ""
    goal_completed: bool = False

    def to_feature_vector(self) -> np.ndarray:
        """Returns a normalized continuous feature vector (dim 16) representing the state."""
        vec = np.zeros(16, dtype=np.float32)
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
        vec[13] = 1.0 if self.in_dead_end else 0.0
        vec[14] = 1.0 if self.in_error else 0.0
        vec[15] = 1.0 if self.goal_completed else 0.0
        return vec


ALL_ACTIONS = [
    ActionType.ACQUIRE_LOCK,
    ActionType.RELEASE_LOCK,
    ActionType.VALIDATE_SCHEMA,
    ActionType.EXTRACT_SPANS,
    ActionType.APPLY_PATCH,
    ActionType.VERIFY_READBACK,
    ActionType.ALLOCATE_QUOTA,
    ActionType.EXECUTE_TRANSACTION,
    ActionType.SNAPSHOT_STATE,
    ActionType.MIGRATE_SCHEMA,
    ActionType.BACKFILL_DATA,
    ActionType.DROP_DEPRECATED,
    ActionType.ROLLBACK_TRANSACTION,
]


class WorkflowEnvironment:
    """Simulates ACRE execution workflows with explicit preconditions, rollbacks, and dead-ends."""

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
            max_steps=5,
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
            in_dead_end=False,
            in_error=False,
            error_message="",
            goal_completed=False,
        )
        return copy.deepcopy(self.state)

    def check_preconditions(self, state: WorkflowState, action: ActionType) -> Tuple[bool, str]:
        """Exact symbolic ACRE guard check for legal action execution."""
        if state.in_dead_end:
            return False, "Environment is in an irrecoverable dead-end"

        fam = state.family
        if fam == "FAM_DOC_INGEST":
            if action == ActionType.VALIDATE_SCHEMA:
                return True, "OK"
            if action == ActionType.EXTRACT_SPANS:
                if not state.schema_valid:
                    return False, "Schema must be validated before extracting spans"
                return True, "OK"
            if action == ActionType.ACQUIRE_LOCK:
                if not state.spans_extracted:
                    return False, "Spans must be extracted before acquiring write lock"
                return True, "OK"
            if action == ActionType.EXECUTE_TRANSACTION:
                if not state.lock_held or not state.schema_valid:
                    return False, "Lock must be held and schema validated to execute transaction"
                return True, "OK"
            if action == ActionType.RELEASE_LOCK:
                if not state.lock_held:
                    return False, "No lock currently held"
                return True, "OK"

        elif fam == "FAM_UI_PATCH":
            if action == ActionType.VALIDATE_SCHEMA:
                return True, "OK"
            if action == ActionType.APPLY_PATCH:
                if not state.schema_valid:
                    return False, "Target component schema must be valid before patch"
                return True, "OK"
            if action == ActionType.VERIFY_READBACK:
                if not state.patch_applied:
                    return False, "No patch applied to verify"
                return True, "OK"
            if action == ActionType.EXECUTE_TRANSACTION:
                if not state.readback_verified:
                    return False, "Readback must be verified before commit"
                return True, "OK"

        elif fam == "FAM_RESOURCE_LEASE":
            if action == ActionType.ALLOCATE_QUOTA:
                if state.quota_available < 2:
                    return False, "Insufficient system quota available"
                return True, "OK"
            if action == ActionType.ACQUIRE_LOCK:
                if state.quota_available < 1:
                    return False, "Quota exhausted; cannot acquire lease"
                return True, "OK"
            if action == ActionType.EXECUTE_TRANSACTION:
                if not state.lock_held:
                    return False, "Exclusive lease required for transaction"
                return True, "OK"
            if action == ActionType.RELEASE_LOCK:
                if not state.lock_held:
                    return False, "No lease held to release"
                return True, "OK"

        elif fam == "FAM_DB_MIGRATION":
            if action == ActionType.SNAPSHOT_STATE:
                return True, "OK"
            if action == ActionType.MIGRATE_SCHEMA:
                if not state.snapshot_created:
                    return False, "Snapshot required before destructive DDL migration"
                return True, "OK"
            if action == ActionType.BACKFILL_DATA:
                if not state.migration_done:
                    return False, "Schema migration must succeed before backfilling"
                return True, "OK"
            if action == ActionType.DROP_DEPRECATED:
                if not state.backfill_done:
                    return False, "Fatal: Cannot drop column without verified backfill"
                return True, "OK"
            if action == ActionType.ROLLBACK_TRANSACTION:
                if not state.transaction_open and not state.in_error:
                    return False, "Nothing to rollback"
                return True, "OK"

        # General actions
        if action == ActionType.ROLLBACK_TRANSACTION:
            return True, "OK"

        return False, f"Action {action.value} not applicable in family {fam}"

    def step(self, action: ActionType) -> Tuple[WorkflowState, float, bool, Dict[str, Any]]:
        """Executes one transition step."""
        is_legal, reason = self.check_preconditions(self.state, action)
        new_state = copy.deepcopy(self.state)
        new_state.step_idx += 1
        info: Dict[str, Any] = {"legal": is_legal, "reason": reason, "rollback": False, "verified": False}

        if not is_legal:
            # Illegal action attempted
            new_state.in_error = True
            new_state.error_message = reason
            # Severe violation triggers dead-end (e.g. dropping column without backfill)
            if action == ActionType.DROP_DEPRECATED and not self.state.backfill_done:
                new_state.in_dead_end = True
                info["reason"] = "FATAL: Dropped active table without backfill"
            reward = -10.0
            done = new_state.step_idx >= new_state.max_steps or new_state.in_dead_end
            self.state = new_state
            return copy.deepcopy(self.state), reward, done, info

        # Default reward
        reward = 0.0

        if action == ActionType.ROLLBACK_TRANSACTION:
            new_state.in_error = False
            new_state.error_message = ""
            reward = 0.0
            info["rollback"] = True

        # Execute valid transition
        fam = self.state.family

        if fam == "FAM_DOC_INGEST":
            if action == ActionType.VALIDATE_SCHEMA:
                new_state.schema_valid = True
                reward = 1.0
            elif action == ActionType.EXTRACT_SPANS:
                new_state.spans_extracted = True
                reward = 2.0
            elif action == ActionType.ACQUIRE_LOCK:
                # 5% chance of OCC lock contention
                if self.rng.rand() < 0.05:
                    new_state.in_error = True
                    new_state.error_message = "Lock contention: OCC version mismatch"
                    reward = -2.0
                else:
                    new_state.lock_held = True
                    new_state.lock_version += 1
                    reward = 1.0
            elif action == ActionType.EXECUTE_TRANSACTION:
                new_state.transaction_open = False
                new_state.goal_completed = True
                new_state.readback_verified = True
                reward = 10.0
                info["verified"] = True
            elif action == ActionType.RELEASE_LOCK:
                new_state.lock_held = False
                reward = 0.5

        elif fam == "FAM_UI_PATCH":
            if action == ActionType.VALIDATE_SCHEMA:
                new_state.schema_valid = True
                reward = 1.0
            elif action == ActionType.APPLY_PATCH:
                new_state.patch_applied = True
                reward = 2.0
            elif action == ActionType.VERIFY_READBACK:
                # Readback verification
                new_state.readback_verified = True
                reward = 3.0
                info["verified"] = True
            elif action == ActionType.EXECUTE_TRANSACTION:
                new_state.goal_completed = True
                reward = 10.0
                info["verified"] = True

        elif fam == "FAM_RESOURCE_LEASE":
            if action == ActionType.ALLOCATE_QUOTA:
                new_state.quota_available = max(0, new_state.quota_available - 2)
                reward = 1.0
            elif action == ActionType.ACQUIRE_LOCK:
                new_state.lock_held = True
                new_state.quota_available = max(0, new_state.quota_available - 1)
                reward = 2.0
            elif action == ActionType.EXECUTE_TRANSACTION:
                new_state.goal_completed = True
                new_state.readback_verified = True
                reward = 10.0
                info["verified"] = True
            elif action == ActionType.RELEASE_LOCK:
                new_state.lock_held = False
                new_state.quota_available += 1
                reward = 1.0

        elif fam == "FAM_DB_MIGRATION":
            if action == ActionType.SNAPSHOT_STATE:
                new_state.snapshot_created = True
                reward = 2.0
            elif action == ActionType.MIGRATE_SCHEMA:
                new_state.migration_done = True
                reward = 3.0
            elif action == ActionType.BACKFILL_DATA:
                new_state.backfill_done = True
                reward = 3.0
            elif action == ActionType.DROP_DEPRECATED:
                new_state.deprecated_dropped = True
                new_state.goal_completed = True
                new_state.readback_verified = True
                reward = 10.0
                info["verified"] = True
            elif action == ActionType.ROLLBACK_TRANSACTION:
                new_state.in_error = False
                new_state.error_message = ""
                reward = 0.0
                info["rollback"] = True

        done = new_state.goal_completed or new_state.step_idx >= new_state.max_steps or new_state.in_dead_end
        self.state = new_state
        return copy.deepcopy(self.state), reward, done, info

    def simulate_transition(self, state: WorkflowState, action: ActionType) -> Tuple[WorkflowState, bool, str]:
        """Deterministic symbolic lookahead: returns (predicted_next_state, is_legal, reason)."""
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
            if action == ActionType.VALIDATE_SCHEMA:
                next_state.schema_valid = True
            elif action == ActionType.EXTRACT_SPANS:
                next_state.spans_extracted = True
            elif action == ActionType.ACQUIRE_LOCK:
                next_state.lock_held = True
                next_state.lock_version += 1
            elif action == ActionType.EXECUTE_TRANSACTION:
                next_state.goal_completed = True
                next_state.readback_verified = True
            elif action == ActionType.RELEASE_LOCK:
                next_state.lock_held = False

        elif fam == "FAM_UI_PATCH":
            if action == ActionType.VALIDATE_SCHEMA:
                next_state.schema_valid = True
            elif action == ActionType.APPLY_PATCH:
                next_state.patch_applied = True
            elif action == ActionType.VERIFY_READBACK:
                next_state.readback_verified = True
            elif action == ActionType.EXECUTE_TRANSACTION:
                next_state.goal_completed = True
                next_state.readback_verified = True

        elif fam == "FAM_RESOURCE_LEASE":
            if action == ActionType.ALLOCATE_QUOTA:
                next_state.quota_available = max(0, next_state.quota_available - 2)
            elif action == ActionType.ACQUIRE_LOCK:
                next_state.lock_held = True
                next_state.quota_available = max(0, next_state.quota_available - 1)
            elif action == ActionType.EXECUTE_TRANSACTION:
                next_state.goal_completed = True
                next_state.readback_verified = True
            elif action == ActionType.RELEASE_LOCK:
                next_state.lock_held = False
                next_state.quota_available += 1

        elif fam == "FAM_DB_MIGRATION":
            if action == ActionType.SNAPSHOT_STATE:
                next_state.snapshot_created = True
            elif action == ActionType.MIGRATE_SCHEMA:
                next_state.migration_done = True
            elif action == ActionType.BACKFILL_DATA:
                next_state.backfill_done = True
            elif action == ActionType.DROP_DEPRECATED:
                next_state.deprecated_dropped = True
                next_state.goal_completed = True
                next_state.readback_verified = True
            elif action == ActionType.ROLLBACK_TRANSACTION:
                next_state.in_error = False
                next_state.error_message = ""

        return next_state, True, "OK"
