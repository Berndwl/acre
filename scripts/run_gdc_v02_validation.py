"""Run the isolated ACRE-GDC v0.2b dynamic frontier-repair benchmark."""

import os
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

os.environ.setdefault(
    "ACRE_GDC_RESULTS_DIR",
    str(ROOT / "results" / "benchmarks" / "acre_gdc_v02"),
)
os.environ.setdefault("ACRE_GDC_VERSION", "ACRE-GDC-v0.2b-dynamic-frontier-repair")
os.environ["ACRE_GDC_DYNAMIC_REPAIR"] = "1"

from scripts.run_gdc_validation import main


if __name__ == "__main__":
    main()
