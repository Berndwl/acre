"""External benchmark and heterogeneous-intelligence research layer."""

from .contracts import ExternalSourceType, ExternalBenchmarkAdapter, ModelConfig, CanonicalEpisodeTrace
from .lab import EXTERNAL_RESEARCH_LAB

__all__ = ["ExternalSourceType", "ExternalBenchmarkAdapter", "ModelConfig", "CanonicalEpisodeTrace", "EXTERNAL_RESEARCH_LAB"]
