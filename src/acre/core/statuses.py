"""
ACRE Core: Generic Epistemic Statuses & Proposal Priorities.
Strictly separates proposal priority from epistemic status and truth values.
"""

from enum import Enum


class EpistemicStatus(str, Enum):
    """
    Generic epistemic statuses supported across all ACRE environments.
    """
    OBSERVED = "OBSERVED"                           # Directly witnessed through telemetry or action feedback
    HYPOTHESIZED = "HYPOTHESIZED"                   # Proposed as a plausible candidate explanation
    EMPIRICALLY_SUPPORTED = "EMPIRICALLY_SUPPORTED" # Validated across empirical observation history
    CAUSALLY_SUPPORTED = "CAUSALLY_SUPPORTED"       # Confirmed via active interventional perturbation
    LOGICALLY_PROVEN = "LOGICALLY_PROVEN"           # Derived via sound Belnap deductive forward-chaining
    CONTRADICTED = "CONTRADICTED"                   # In direct contradiction with an active observation
    REJECTED = "REJECTED"                           # Definitively falsified / screened off
    UNRESOLVED = "UNRESOLVED"                       # Evidence remains ambiguous or incomplete
    CONFLICT = "CONFLICT"                           # Contradictory evidence (Belnap Lattice Top)
    UNIDENTIFIABLE = "UNIDENTIFIABLE"               # Structurally indistinguishable from observational data alone


class ProposalPriority(str, Enum):
    """
    Categorical proposal priority.
    Explicitly NOT a probability of truth; represents heuristic search priority.
    """
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class ProvenanceType(str, Enum):
    """Provenance origins for beliefs and evidence."""
    DIRECT_OBSERVATION = "DIRECT_OBSERVATION"
    INTERVENTION_OUTCOME = "INTERVENTION_OUTCOME"
    LOGICAL_DEDUCTION = "LOGICAL_DEDUCTION"
    TESTIMONY = "TESTIMONY"
    RUMOUR = "RUMOUR"
    SYSTEM_LOG = "SYSTEM_LOG"
    NEURAL_PROPOSAL = "NEURAL_PROPOSAL"


class FailureClass(str, Enum):
    """Classification of action execution and epistemic failures."""
    ACTION_EXECUTION_FAILURE = "ACTION_EXECUTION_FAILURE"
    EXPECTED_EFFECT_MISMATCH = "EXPECTED_EFFECT_MISMATCH"
    MISSING_PRECONDITION = "MISSING_PRECONDITION"
    REPEATED_UNINFORMATIVE_FAILURE = "REPEATED_UNINFORMATIVE_FAILURE"
    NONE = "NONE"

