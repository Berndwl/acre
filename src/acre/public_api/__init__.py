"""Developer-facing ACRE decision API.

This package deliberately keeps the public product contract separate from
the DRIG evaluation harness and the richer internal epistemic vocabulary.
"""

from .client import ACREClient
from .engine import PUBLIC_DECISION_ENGINE, AcreDecisionEngine

__all__ = ["ACREClient", "AcreDecisionEngine", "PUBLIC_DECISION_ENGINE"]
