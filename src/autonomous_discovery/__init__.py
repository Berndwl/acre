"""
Autonomous Discovery Package for CR-LDT V9.
"""

from .hidden_world import HiddenWorld, SCMNode, EVALUATION_AUDIT_TOKEN, OracleLeakageError
from .world_generator import generate_world_by_spec
from .discovery_agent import DiscoveryAgent, PlannedAction
from .evaluation_harness import evaluate_closed_loop_trial

__all__ = [
    "HiddenWorld",
    "SCMNode",
    "EVALUATION_AUDIT_TOKEN",
    "OracleLeakageError",
    "generate_world_by_spec",
    "DiscoveryAgent",
    "PlannedAction",
    "evaluate_closed_loop_trial",
]
