# ACRE × ShapeShift comparison demo

Open `http://127.0.0.1:8000/demos/shapeshift` after starting the local ACRE
service. The page sends the same input through three lanes:

1. **Direct LLM:** Gemma selects one known ShapeShift card ID. There is no
   capability execution, observed evidence or ACRE trace.
2. **ACRE + LLM + EmbeddingGemma 2:** A read-only capability observes the
   input, ACRE records evidence, the LLM performs bounded fact selection, and
   EmbeddingGemma ranks only the declared ShapeShift card IDs. ACRE can abstain
   and never executes the selected card.
3. **ACRE + EmbeddingGemma 2 only:** The same capability and evidence path is
   used, but answer generation is disabled with `semantic_policy=NO_MODEL`.
   EmbeddingGemma performs only the bounded decision, so no generative model is
   called.

Both lanes use the same deterministic parser after classification. Arithmetic,
bill splitting, list parsing and other card values are therefore computed by
code rather than authored by either model.

## Configuration

Install the optional model environment and configure both providers before
starting Uvicorn:

```powershell
& .\.venv\Scripts\python.exe -m pip install -r requirements-embeddinggemma2.txt
$env:ACRE_LOCAL_MODEL = "google/gemma-4-12b"
$env:ACRE_DECISION_PROVIDER = "EMBEDDINGGEMMA2"
$env:ACRE_DECISION_LOCAL_FILES_ONLY = "1" # after the first model download
$env:ACRE_DECISION_DIMENSIONS = "256"
& .\.venv\Scripts\python.exe -m uvicorn src.acre.developer_platform.app:app --host 127.0.0.1 --port 8000
```

The first ACRE comparison loads EmbeddingGemma 2. Candidate card vectors are
cached in memory after that first request, so subsequent requests embed only
the new input. The demo reports `NORMALIZED_SIMILARITY`, not a calibrated
probability. An `AMBIGUOUS` result is rendered as a non-committed proposal.
Candidate descriptions are positive prototypes. In particular, the generic
`note` fallback does not enumerate the other card types, because that would
make its embedding spuriously similar to nearly every structured input.

The UI pattern is inspired by [anishfn/shapeshift](https://github.com/anishfn/shapeshift).
See the [third-party attribution](../third-party/shapeshift-demo.md).

