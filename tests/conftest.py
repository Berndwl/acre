"""Test configuration and path bootstrapping for ACRE test suite."""

import sys
from pathlib import Path

# Ensure root repo and src directory are in sys.path
root_dir = Path(__file__).resolve().parents[1]
src_dir = root_dir / "src"

for d in [str(root_dir), str(src_dir)]:
    if d not in sys.path:
        sys.path.insert(0, d)
