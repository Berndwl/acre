"""Targeted counterexamples; no model loading or benchmark re-training."""
from dataclasses import replace
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from research.track1.h08_audio.contracts import AudioUtterance, AcousticCondition, Language
from research.track1.h08_audio.models import DirectAudioRouter
from research.track1.h11_distill.dataset import generate_synthetic_benchmark
from research.track1.h11_distill.gates import DualVerificationGate, GateMode
from research.track1.h01_cns.dataset import generate_benchmark_dataset, create_splits


def main():
    utterance = AudioUtterance('audit_case', 'dezelfde opname', Language.NL, 'speaker',
                               AcousticCondition.CLEAN, False, False, 'inventory.inspect_item', 'PASS')
    router = DirectAudioRouter()
    silence = np.zeros(16000, dtype=np.float32)
    noise = np.random.RandomState(42).normal(size=16000).astype(np.float32)
    a = router._embed_audio(silence, utterance)
    b = router._embed_audio(noise, utterance)
    c = router._embed_audio(silence, replace(utterance, target_enum='NEEDS_REPAIR'))
    _, stream, _ = generate_synthetic_benchmark()
    sem = [x.id for x in stream if DualVerificationGate(GateMode.SEMANTIC_ONLY).evaluate(x).accepted]
    dual = [x.id for x in stream if DualVerificationGate(GateMode.DUAL_GATE).evaluate(x).accepted]
    examples, _ = generate_benchmark_dataset()
    splits = create_splits(examples)
    train_queries = {x.query for x in splits['train']}
    duplicates = [x.example_id for x in splits['test'] if x.query in train_queries]
    result = {
        'h08_audio': {'different_waveforms_identical_embedding': bool(np.array_equal(a, b)),
                      'same_waveform_changed_gold_changes_embedding': bool(not np.array_equal(a, c)),
                      'declared_target_keys': len(router._target_keys),
                      'actual_target_vectors': len(router._target_vectors)},
        'h11_distill': {'semantic_and_dual_identical_accepted_ids': sem == dual,
                        'accepted_count_each': len(sem)},
        'h01_cns': {'test_count': len(splits['test']),
                    'test_queries_also_in_train': len(duplicates), 'example_ids': duplicates},
    }
    path = ROOT / '.cache/research-track1/integration/probes.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
