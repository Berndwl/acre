"""
ACRE-RW: Experiment Execution Sandbox.
Safely executes diagnostic experiments and translates runtime telemetry into typed observations.
Enforces safety gates: blocks destructive operations and tracks reversible mutations.
"""

from __future__ import annotations
import os
import time
import subprocess
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field

from src.acre.realworld.observations import (
    SoftwareObservation,
    ObservationType,
    ReliabilityClass,
)
from src.acre.realworld.experiments.models import (
    DiagnosticExperiment,
    SafetyClass,
    ExperimentActionType,
)


class SandboxExecutionError(Exception):
    pass


class DangerousActionRejectedError(SandboxExecutionError):
    pass


class ExecutionSandbox:
    """
    Controlled sandbox environment executing diagnostic experiments on real software systems.
    """

    def __init__(
        self,
        repo_path: str,
        allow_destructive: bool = False,
        custom_executor: Optional[Callable[[DiagnosticExperiment], List[SoftwareObservation]]] = None,
    ):
        self.repo_path = repo_path
        self.allow_destructive = allow_destructive
        self.custom_executor = custom_executor
        self.active_config_overrides: Dict[str, Any] = {}
        self.rollback_stack: List[Callable[[], None]] = []

    def execute(self, experiment: DiagnosticExperiment, step: int = 0) -> List[SoftwareObservation]:
        """
        Executes a diagnostic experiment safely, returning typed software observations.
        """
        if not experiment.is_auto_executable() and not self.allow_destructive:
            raise DangerousActionRejectedError(
                f"Action {experiment.id} rejected: safety class {experiment.safety_class} "
                f"or risk {experiment.risk} exceeds safe execution threshold."
            )

        if self.custom_executor:
            return self.custom_executor(experiment)

        # Built-in handlers for standard actions
        if experiment.action_type == ExperimentActionType.RUN_TEST:
            return self._run_test(experiment, step)
        elif experiment.action_type == ExperimentActionType.RUN_TEST_WITH_INPUT:
            return self._run_test_with_input(experiment, step)
        elif experiment.action_type == ExperimentActionType.DISABLE_CACHE:
            return self._toggle_cache(experiment, step, enabled=False)
        elif experiment.action_type == ExperimentActionType.TOGGLE_FEATURE_FLAG:
            return self._toggle_flag(experiment, step)
        elif experiment.action_type == ExperimentActionType.INSPECT_LOGS:
            return self._inspect_logs(experiment, step)
        elif experiment.action_type == ExperimentActionType.COMPARE_REVISIONS:
            return self._compare_revisions(experiment, step)
        else:
            return self._generic_action(experiment, step)

    def _run_test(self, experiment: DiagnosticExperiment, step: int) -> List[SoftwareObservation]:
        test_target = experiment.target
        start_t = time.time()
        
        # Execute test via pytest if available, else simulate/call subprocess safely
        env = os.environ.copy()
        env["ACRE_SANDBOX"] = "1"
        for k, v in self.active_config_overrides.items():
            env[k] = str(v)

        cmd = [
            "pytest",
            "-q",
            test_target,
        ] if test_target else ["pytest", "-q"]

        # Run safely with timeout
        try:
            res = subprocess.run(
                cmd,
                cwd=self.repo_path,
                capture_output=True,
                text=True,
                timeout=30,
                env=env,
            )
            success = (res.returncode == 0)
            stdout = res.stdout + res.stderr
        except Exception as e:
            success = False
            stdout = f"Execution error: {str(e)}"

        obs_val = "PASS" if success else "FAIL"
        obs = SoftwareObservation(
            observation_type=ObservationType.TEST_RESULT,
            source="pytest_runner",
            subject=test_target,
            value=obs_val,
            reliability_class=ReliabilityClass.HIGH,
            investigation_step=step,
            details={
                "exit_code": 0 if success else 1,
                "output_snippet": stdout[:1000],
                "duration_s": round(time.time() - start_t, 3),
            },
        )
        return [obs]

    def _run_test_with_input(self, experiment: DiagnosticExperiment, step: int) -> List[SoftwareObservation]:
        # Temporarily apply input overrides
        inputs = experiment.parameters.get("inputs", {})
        for k, v in inputs.items():
            self.active_config_overrides[f"ACRE_INPUT_{k}"] = v

        try:
            return self._run_test(experiment, step)
        finally:
            for k in inputs.keys():
                self.active_config_overrides.pop(f"ACRE_INPUT_{k}", None)

    def _toggle_cache(self, experiment: DiagnosticExperiment, step: int, enabled: bool) -> List[SoftwareObservation]:
        flag = experiment.parameters.get("cache_flag", "ENABLE_CACHE")
        old_val = self.active_config_overrides.get(flag, "1")
        self.active_config_overrides[flag] = "1" if enabled else "0"
        
        # Register rollback
        self.rollback_stack.append(lambda: self.active_config_overrides.update({flag: old_val}))

        obs = SoftwareObservation(
            observation_type=ObservationType.CONFIG_VALUE,
            source="sandbox_config",
            subject=flag,
            value="ENABLED" if enabled else "DISABLED",
            reliability_class=ReliabilityClass.HIGH,
            investigation_step=step,
            details={"previous_value": old_val},
        )
        return [obs]

    def _toggle_flag(self, experiment: DiagnosticExperiment, step: int) -> List[SoftwareObservation]:
        flag = experiment.target or experiment.parameters.get("flag", "UNKNOWN_FLAG")
        new_val = experiment.parameters.get("value", "1")
        old_val = self.active_config_overrides.get(flag, None)
        self.active_config_overrides[flag] = str(new_val)

        # Register rollback
        def rollback():
            if old_val is None:
                self.active_config_overrides.pop(flag, None)
            else:
                self.active_config_overrides[flag] = old_val
        self.rollback_stack.append(rollback)

        return [
            SoftwareObservation(
                observation_type=ObservationType.CONFIG_VALUE,
                source="sandbox_config",
                subject=flag,
                value=str(new_val),
                reliability_class=ReliabilityClass.HIGH,
                investigation_step=step,
                details={"target": flag},
            )
        ]

    def _inspect_logs(self, experiment: DiagnosticExperiment, step: int) -> List[SoftwareObservation]:
        query = experiment.parameters.get("query", "")
        # Inspect log files in repository
        log_files = ["app.log", "test.log", "server.log"]
        found_lines = []
        for lf in log_files:
            p = os.path.join(self.repo_path, lf)
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        if query.lower() in line.lower():
                            found_lines.append(line.strip())

        return [
            SoftwareObservation(
                observation_type=ObservationType.LOG_EVENT,
                source="log_inspector",
                subject=query or "general_logs",
                value=found_lines[:20] if found_lines else "NO_MATCHING_LOGS",
                reliability_class=ReliabilityClass.MEDIUM,
                investigation_step=step,
                details={"match_count": len(found_lines)},
            )
        ]

    def _compare_revisions(self, experiment: DiagnosticExperiment, step: int) -> List[SoftwareObservation]:
        rev_a = experiment.parameters.get("rev_a", "HEAD~1")
        rev_b = experiment.parameters.get("rev_b", "HEAD")
        try:
            res = subprocess.run(
                ["git", "diff", "--name-only", rev_a, rev_b],
                cwd=self.repo_path,
                capture_output=True,
                text=True,
                timeout=10,
            )
            files = [line.strip() for line in res.stdout.splitlines() if line.strip()]
        except Exception:
            files = []

        return [
            SoftwareObservation(
                observation_type=ObservationType.GIT_CHANGE,
                source="git_diff",
                subject=f"{rev_a}..{rev_b}",
                value=files,
                reliability_class=ReliabilityClass.HIGH,
                investigation_step=step,
                details={"changed_files_count": len(files)},
            )
        ]

    def _generic_action(self, experiment: DiagnosticExperiment, step: int) -> List[SoftwareObservation]:
        return [
            SoftwareObservation(
                observation_type=ObservationType.PROCESS_STATE,
                source="sandbox_generic",
                subject=experiment.target or experiment.description,
                value="EXECUTED",
                reliability_class=ReliabilityClass.MEDIUM,
                investigation_step=step,
                details={"action_type": experiment.action_type.value},
            )
        ]

    def rollback(self):
        """Rollback all reversible mutations executed during investigation."""
        while self.rollback_stack:
            fn = self.rollback_stack.pop()
            try:
                fn()
            except Exception:
                pass
