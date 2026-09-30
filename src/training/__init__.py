"""
Training package for Contrastive Lattice Deduction.
"""

from .losses import DeductionLoss
from .trainer import Trainer

__all__ = ["DeductionLoss", "Trainer"]
