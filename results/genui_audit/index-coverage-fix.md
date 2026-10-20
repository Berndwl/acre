# Index coverage fix — 2026-10-20

- Before: 60 of 106 registered components indexed, plus 5 domain extensions.
- After: 106 of 106 registered components indexed, plus all 5 extensions (111 × 256).
- The index includes a versioned manifest with document fingerprints and model ID.
- Runtime initialization rejects missing/duplicate/unknown IDs, stale documents, model/format mismatches and invalid vectors.
- Builder publishes the verified vectors and manifest atomically in one NPZ and uses a locally cached model.
- `python scripts/precompute_catalog_embeddings.py --check` validates without model inference.
- Tests: 11 passed; see index-coverage-tests.xml.
- Live probes: all 8 previously missing targets now appear; 7 return exactly the requested component. Stopwatch still also returns countdown_timer. See index-coverage-live-probes.json for before/after results.
- The state-diagram content parser and demo-data fallback are outside this change.

Validation command (workspace temporary directory used because the sandbox's default pytest temp directory was unavailable):

```powershell
.\.venv\Scripts\python.exe -u -m pytest tests/test_genui_catalog_index.py -q --tb=short --basetemp=C:/Users/bernd/source/repos/acre/tmp/pytest-genui-index-20261020-1 --junitxml=results/genui_audit/index-coverage-tests.xml
```
