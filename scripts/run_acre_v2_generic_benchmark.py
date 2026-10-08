from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.acre.v2.benchmark import run_generic_loop_benchmark


if __name__ == "__main__":
    output = Path("results/acre_v2/generic_run_loop_v01.json")
    result = run_generic_loop_benchmark(output)
    print(f"{result['benchmark']}: {result['passed']}/{result['scenario_count']} passed; "
          f"{result['four_plus_cycle_scenarios']} scenarios had 4+ cycles; artifact={output}")
