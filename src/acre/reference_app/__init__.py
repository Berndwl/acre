"""ACRE Generative UI Full Reference Application & Universal Component Library (v7.0-GA).

A comprehensive reference implementation demonstrating end-to-end Generative UI:
- 60 Universal Declarative Components across 6 families
- Zero-parser schema-conditioned semantic grounding
- Hierarchical multi-component composition & DAG validation
- Reactive state management & standard interaction event dispatching
- Non-destructive conversational updates via IncrementalGraphPatcher
- Real-time developer pipeline inspector & scenario gallery
- Production REST API & Interactive Single-Page Application
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure 'src' directory is in sys.path so 'acre.*' imports resolve cleanly
_src_dir = str(Path(__file__).resolve().parents[2])
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

__version__ = "7.0.0-ga"
