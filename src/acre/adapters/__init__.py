"""ACRE Adapters Package.

Adapters connect external sensory, UI, and visual modalities
to the ACRE reasoning and decision governance engine.
"""

from src.acre.adapters import visual
from src.acre.adapters import memory
from src.acre.adapters import matryoshka
from src.acre.adapters import reconciliation
from src.acre.adapters import reconciliation as belnap
from src.acre.adapters import clarification
from src.acre.adapters import drift
from src.acre.adapters import zerodecode
from src.acre.adapters import zerodecode as ast

__all__ = [
    "visual",
    "memory",
    "matryoshka",
    "reconciliation",
    "belnap",
    "clarification",
    "drift",
    "zerodecode",
    "ast",
]
