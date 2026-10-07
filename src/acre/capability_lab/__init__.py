"""Cross-domain capability decomposition research surface."""

from .contracts import Capability, ControlMode, DecompositionTask, ModelCapabilityProfile
from .registry import CAPABILITY_REGISTRY, CapabilityRegistry

__all__=["Capability","ControlMode","DecompositionTask","ModelCapabilityProfile","CAPABILITY_REGISTRY","CapabilityRegistry"]
