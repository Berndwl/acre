"""Warm/persist the independent shadcn index using the existing Gemma provider."""
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parents[1])]

from acre.reference_app.edge.engine import ENGINE

if __name__ == "__main__":
    ENGINE.prepare(persist=True)
    print(f"Edge catalog ready: {ENGINE.index_path}")
