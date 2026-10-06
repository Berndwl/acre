"""
ACRE-RW: Regression Hunt Benchmark.
Compares Version A (known good) against Version B (regressed).
Goal: Discover behavioral regression with minimum test executions.
"""

from __future__ import annotations
import time
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field

from src.acre.realworld.experiments.models import DiagnosticExperiment, ExperimentActionType
from src.acre.realworld.observations import SoftwareObservation, ObservationType
from src.acre.realworld.session import InvestigationSession


@dataclass
class RegressionHuntCase:
    case_id: str
    system_name: str
    rev_a: str
    rev_b: str
    candidate_tests: List[str]
    _hidden_regressed_test: str
    _hidden_root_cause_file: str
    _hidden_root_cause_symbol: str


def get_regression_hunt_cases() -> List[RegressionHuntCase]:
    cases = []
    cases.append(RegressionHuntCase(
        case_id="REG-01-pricing-rounding",
        system_name="billing_engine",
        rev_a="v1.0.0",
        rev_b="v1.1.0",
        candidate_tests=[
            "tests/test_tax.py::test_vat_calc",
            "tests/test_discount.py::test_coupon_apply",
            "tests/test_pricing.py::test_round_half_even",
            "tests/test_currency.py::test_fx_conversion",
            "tests/test_invoicing.py::test_pdf_render",
        ],
        _hidden_regressed_test="tests/test_pricing.py::test_round_half_even",
        _hidden_root_cause_file="src/billing/rounding.py",
        _hidden_root_cause_symbol="round_currency",
    ))
    cases.append(RegressionHuntCase(
        case_id="REG-02-auth-token-refresh",
        system_name="identity_service",
        rev_a="v2.3.0",
        rev_b="v2.4.0",
        candidate_tests=[
            "tests/test_login.py::test_password_hash",
            "tests/test_mfa.py::test_totp_verify",
            "tests/test_token.py::test_refresh_rotation",
            "tests/test_rbac.py::test_permission_scope",
            "tests/test_oauth.py::test_callback_validation",
        ],
        _hidden_regressed_test="tests/test_token.py::test_refresh_rotation",
        _hidden_root_cause_file="src/identity/tokens.py",
        _hidden_root_cause_symbol="rotate_refresh_token",
    ))
    cases.append(RegressionHuntCase(
        case_id="REG-03-search-stemming",
        system_name="search_indexer",
        rev_a="v0.9.0",
        rev_b="v0.10.0",
        candidate_tests=[
            "tests/test_tokenize.py::test_whitespace_split",
            "tests/test_filter.py::test_stopwords",
            "tests/test_stem.py::test_plural_stemming",
            "tests/test_rank.py::test_bm25_score",
            "tests/test_highlight.py::test_snippet_offsets",
        ],
        _hidden_regressed_test="tests/test_stem.py::test_plural_stemming",
        _hidden_root_cause_file="src/search/stemmer.py",
        _hidden_root_cause_symbol="porter_stem",
    ))
    return cases


class RegressionHuntEvaluator:
    """
    Evaluates test efficiency in isolating behavioral regressions across revisions.
    """

    @classmethod
    def evaluate_case(
        cls,
        case: RegressionHuntCase,
        session: InvestigationSession,
    ) -> Dict[str, Any]:
        tests_executed = [
            e.target for e in session.experiments_performed
            if e.action_type == ExperimentActionType.RUN_TEST
        ]

        # Tests to first detection
        tests_to_detection = 0
        detected = False
        for i, t in enumerate(tests_executed):
            if t == case._hidden_regressed_test:
                tests_to_detection = i + 1
                detected = True
                break
        if not detected:
            tests_to_detection = len(case.candidate_tests)

        # Root-cause localization accuracy
        report = session.final_report or session.generate_investigation_report()
        likely_files = report.get("LIKELY_FILES", [])
        likely_syms = report.get("LIKELY_SYMBOLS", [])
        localized = (case._hidden_root_cause_file in likely_files or case._hidden_root_cause_symbol in likely_syms)

        return {
            "case_id": case.case_id,
            "tests_executed": len(tests_executed),
            "tests_to_detection": tests_to_detection,
            "regression_detected": detected,
            "root_cause_localized": localized,
            "voi_efficiency": round(1.0 / max(1, tests_to_detection), 3),
            "llm_calls": session.llm_call_count,
        }
