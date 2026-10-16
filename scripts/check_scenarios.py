import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

from acre.reference_app.scenario_gallery import REFERENCE_SCENARIOS
from acre.reference_app.universal_grounder import UniversalSchemaGrounder

g = UniversalSchemaGrounder()

print("=" * 70)
print("ACRE SCENARIO GALLERY AUDIT (28 SCENARIOS)")
print("=" * 70)

mismatches = []
for i, s in enumerate(REFERENCE_SCENARIOS):
    res = g.process(s.prompt)
    pipe_res = g.pipeline.process(s.prompt)
    bound = sorted(list(set(res.bound_components)))
    expected = sorted(list(set(s.expected_components)))
    match = (bound == expected)
    
    status = "OK" if match else "MISMATCH"
    print(f"{i+1:2d}. [{status}] {s.id}: {s.title}")
    print(f"    Prompt:      \"{s.prompt}\"")
    print(f"    Expected:    {expected}")
    print(f"    Grounder:    {bound}")
    print(f"    Pipe Comps:  {sorted(list(set(pipe_res.components)))}")
    print(f"    Pipe Intents:{pipe_res.intents}")
    print(f"    Desc:        {s.description}")
    if not match:
        mismatches.append((i+1, s, expected, bound, pipe_res))
    print()

print("=" * 70)
print(f"Total Mismatches: {len(mismatches)} / 28")
print("=" * 70)
