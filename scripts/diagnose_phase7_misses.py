import sys
sys.stdout.reconfigure(encoding='utf-8')
from acre.final_validation.blind_benchmark_dataset import FROZEN_BLIND_BENCHMARK
from acre.structured_semantics.pipeline_v6 import StructuredSemanticsPipelineV6

p = StructuredSemanticsPipelineV6()
misses = []
for i, item in enumerate(FROZEN_BLIND_BENCHMARK):
    res = p.process(item.query, language=item.language)
    ok = any(gi in res.intents for gi in item.gold_intents)
    if not ok:
        misses.append((i, item, res))
        print(f"{i:3d}: query=\"{item.query}\", gold={item.gold_intents}, got={res.intents}")

print(f"\nTotal misses: {len(misses)} / {len(FROZEN_BLIND_BENCHMARK)}")
