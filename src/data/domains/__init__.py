"""
Benchmark domains package.
"""

from .base import BaseDomain
from .circuit import CircuitDomain
from .software import SoftwareDomain
from .science import ScienceDomain
from .pipeline import PipelineDomain

ALL_DOMAINS = {
    "circuit": CircuitDomain,
    "software": SoftwareDomain,
    "science": ScienceDomain,
    "pipeline": PipelineDomain,
}

__all__ = [
    "BaseDomain",
    "CircuitDomain",
    "SoftwareDomain",
    "ScienceDomain",
    "PipelineDomain",
    "ALL_DOMAINS",
]
