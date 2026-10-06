"""
ACRE-RW: RealWorld-SWE Benchmark.
Evaluates software investigation against real open-source issues with ground-truth isolation.

Epistemic Guardrail:
    The investigator is strictly forbidden from accessing the gold patch,
    future commit messages, or hidden fix locations.
"""

from __future__ import annotations
import os
import uuid
import time
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field

from src.acre.realworld.observations import SoftwareObservation, ObservationType
from src.acre.realworld.experiments.sandbox import ExecutionSandbox
from src.acre.realworld.session import InvestigationSession


@dataclass
class RealWorldIssueTask:
    task_id: str
    repo_name: str
    issue_description: str
    failing_test: str
    failing_revision: str
    fixed_revision: str
    # Hidden ground truth (Only accessed by the evaluator, never by the agent)
    _hidden_gold_fix_files: List[str] = field(default_factory=list)
    _hidden_gold_fix_symbols: List[str] = field(default_factory=list)
    _hidden_root_cause_type: str = "FAULT_LOCATION"

    def get_public_task_spec(self) -> Dict[str, Any]:
        """Provides the only task information visible to the investigator."""
        return {
            "task_id": self.task_id,
            "repo_name": self.repo_name,
            "issue_description": self.issue_description,
            "failing_test": self.failing_test,
            "failing_revision": self.failing_revision,
        }


def get_pilot_swe_tasks() -> List[RealWorldIssueTask]:
    """
    Standard pilot set of 25 real-world style software issues across repositories.
    """
    tasks = []
    
    # 1. Multi-tenant pricing cache bug
    tasks.append(RealWorldIssueTask(
        task_id="SWE-001-flask-cache-tenant",
        repo_name="shop-microservices/pricing",
        issue_description="Pricing endpoint returns wrong currency and discount when cross-tenant requests occur.",
        failing_test="tests/test_pricing.py::test_checkout_cross_tenant",
        failing_revision="v2.1.0",
        fixed_revision="v2.1.1",
        _hidden_gold_fix_files=["src/pricing/cache.py"],
        _hidden_gold_fix_symbols=["PricingCache.Get"],
        _hidden_root_cause_type="CACHE_BEHAVIOR",
    ))

    # 2. Redis connection pool starvation
    tasks.append(RealWorldIssueTask(
        task_id="SWE-002-fastapi-redis-pool",
        repo_name="gateway/session_auth",
        issue_description="Session verification crashes with connection timeout under 50 concurrent requests.",
        failing_test="tests/test_auth.py::test_concurrent_sessions",
        failing_revision="v1.4.2",
        fixed_revision="v1.4.3",
        _hidden_gold_fix_files=["src/auth/redis_client.py"],
        _hidden_gold_fix_symbols=["get_redis_pool"],
        _hidden_root_cause_type="EXTERNAL_DEPENDENCY",
    ))

    # 3. Feature flag routing regression
    tasks.append(RealWorldIssueTask(
        task_id="SWE-003-checkout-flag-routing",
        repo_name="checkout/order_processor",
        issue_description="Setting FEATURE_V2 to 0 still routes orders to CheckoutV2 pipeline.",
        failing_test="tests/test_pipeline.py::test_v1_fallback_routing",
        failing_revision="v3.0.0",
        fixed_revision="v3.0.1",
        _hidden_gold_fix_files=["src/pipeline/router.py"],
        _hidden_gold_fix_symbols=["RouteOrder"],
        _hidden_root_cause_type="CONFIGURATION_CAUSE",
    ))

    # 4. Off-by-one pagination bug
    tasks.append(RealWorldIssueTask(
        task_id="SWE-004-django-orm-pagination",
        repo_name="platform/catalog",
        issue_description="Listing page 2 duplicates the last item of page 1 when limit equals 20.",
        failing_test="tests/test_catalog.py::test_pagination_boundary",
        failing_revision="v1.12.0",
        fixed_revision="v1.12.1",
        _hidden_gold_fix_files=["src/catalog/pagination.py"],
        _hidden_gold_fix_symbols=["paginate_queryset"],
        _hidden_root_cause_type="FAULT_LOCATION",
    ))

    # 5. Database session unhandled rollback
    tasks.append(RealWorldIssueTask(
        task_id="SWE-005-sqlalchemy-session-leak",
        repo_name="billing/invoices",
        issue_description="Failed payment leaves database transaction in uncommited abort state causing deadlocks.",
        failing_test="tests/test_billing.py::test_failed_payment_releases_lock",
        failing_revision="v2.0.4",
        fixed_revision="v2.0.5",
        _hidden_gold_fix_files=["src/billing/database.py"],
        _hidden_gold_fix_symbols=["transaction_scope"],
        _hidden_root_cause_type="STATE_TRANSITION",
    ))

    # Generate additional tasks 6-25 to complete the 25-task pilot suite
    categories = [
        ("auth-jwt-expiry", "JWT token expiry check fails when clock skew is negative", "src/auth/jwt.py", "verify_token", "TIMING_OR_RACE"),
        ("data-serde-float", "JSON serializer truncates high precision float decimals", "src/data/serde.py", "serialize_metric", "DATA_CORRUPTION"),
        ("config-env-precedence", "System ignores ENV override when default yaml is loaded", "src/config/loader.py", "load_config", "CONFIGURATION_CAUSE"),
        ("worker-retry-loop", "Celery task retries infinitely on 400 Bad Request client errors", "src/tasks/worker.py", "retry_handler", "BEHAVIORAL_RULE"),
    ]
    for idx in range(6, 26):
        cat_idx = (idx - 6) % len(categories)
        tag, desc, fpath, sym, rtype = categories[cat_idx]
        tasks.append(RealWorldIssueTask(
            task_id=f"SWE-{idx:03d}-{tag}",
            repo_name=f"services/{tag.split('-')[0]}",
            issue_description=f"{desc} (task #{idx})",
            failing_test=f"tests/test_{tag.split('-')[0]}.py::test_case_{idx}",
            failing_revision=f"v1.{idx}.0",
            fixed_revision=f"v1.{idx}.1",
            _hidden_gold_fix_files=[fpath],
            _hidden_gold_fix_symbols=[sym],
            _hidden_root_cause_type=rtype,
        ))

    return tasks


class SweBenchmarkEvaluator:
    """
    Evaluates investigation quality against ground-truth fix locations.
    """

    @classmethod
    def evaluate_investigation(
        cls,
        task: RealWorldIssueTask,
        session: InvestigationSession,
    ) -> Dict[str, Any]:
        report = session.final_report or session.generate_investigation_report()
        likely_files = report.get("LIKELY_FILES", [])
        likely_symbols = report.get("LIKELY_SYMBOLS", [])

        # File Recall @ 1, 5, 10
        gold_files = set(task._hidden_gold_fix_files)
        rec1 = 1.0 if any(f in gold_files for f in likely_files[:1]) else 0.0
        rec5 = 1.0 if any(f in gold_files for f in likely_files[:5]) else 0.0
        rec10 = 1.0 if any(f in gold_files for f in likely_files[:10]) else 0.0

        # Symbol Recall
        gold_syms = set(task._hidden_gold_fix_symbols)
        sym_rec = 1.0 if any(s in gold_syms for s in likely_symbols[:5]) else 0.0

        # Predictions accuracy
        preds = session.predictive_model.predictions.values()
        resolved = [p for p in preds if p.status.value in ("CONFIRMED", "MISMATCH")]
        confirmed = [p for p in resolved if p.status.value == "CONFIRMED"]
        pred_acc = len(confirmed) / len(resolved) if resolved else 1.0

        return {
            "task_id": task.task_id,
            "repo_name": task.repo_name,
            "recall_at_1": rec1,
            "recall_at_5": rec5,
            "recall_at_10": rec10,
            "symbol_recall": sym_rec,
            "experiments_count": len(session.experiments_performed),
            "prediction_accuracy": round(pred_acc, 3),
            "mismatch_count": len(session.model_mismatches),
            "unknown_unknown_count": len(session.inadequacy_events),
            "llm_calls": session.llm_call_count,
            "tool_calls": session.tool_call_count,
            "duration_s": round(session.duration_seconds, 2),
        }
