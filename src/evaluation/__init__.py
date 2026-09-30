"""
Evaluation package for Contrastive Lattice Deduction.
"""

from .metrics import compute_metrics, compute_ece
from .visualizer import format_trajectory_cli, render_ascii_bar, plot_comparison_chart

__all__ = [
    "compute_metrics",
    "compute_ece",
    "format_trajectory_cli",
    "render_ascii_bar",
    "plot_comparison_chart",
]
