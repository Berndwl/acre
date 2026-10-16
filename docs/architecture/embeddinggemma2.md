# EmbeddingGemma 2 in ACRE

EmbeddingGemma 2 is an optional semantic provider. It is not an authority and does not change ACRE's trust boundary:

```text
workspace / group / operation / risk filters
  -> lexical + role-aware semantic retrieval
  -> optional bounded decision shadow
  -> optional bounded reranking
  -> ACRE selection and authorization
  -> execution
  -> independent observation and verification
```

## Semantic retrieval

Install the optional environment:

```powershell
& .\.venv\Scripts\python.exe -m pip install -r requirements-embeddinggemma2.txt
```

This upgrades the laptop profile's Transformers 4 pin to Transformers 5.19 or newer and installs Sentence Transformers 6.1 or newer, as required by the model metadata. Older versions do not provide the complete `embedding_gemma2` architecture and module layout. Reinstalling `requirements-laptop.txt` afterwards will downgrade Transformers again.

Configure before starting Uvicorn:

```powershell
$env:ACRE_EMBEDDINGS_PROVIDER = "EMBEDDINGGEMMA2"
$env:ACRE_EMBEDDINGS_MODEL = "google/embeddinggemma-2"
$env:ACRE_EMBEDDINGS_DIMENSIONS = "256"
$env:ACRE_EMBEDDINGS_DEVICE = "auto"
$env:ACRE_EMBEDDINGS_PRECISION = "auto"
```

The adapter uses the model's native `SearchQuery` role for requests and `Document` role for capability metadata. Vectors are truncated to the configured Matryoshka dimension and L2-normalized afterwards. Supported dimensions are 128, 256, 512 and 768. The default is 256.

`auto` precision resolves to BF16 on a compatible CUDA device and otherwise FP32. FP16 is rejected because it can produce non-finite or degraded EmbeddingGemma 2 vectors.

Model, revision, dimension, device and precision form the cache namespace. Changing any of these values cannot reuse vectors from the previous provider configuration.

If the model cannot load or inference fails, hybrid discovery retains its existing lexical fallback. No policy filter is relaxed.

## Bounded decisions in the Python service

The native Python provider reuses the same Hugging Face/Sentence Transformers
EmbeddingGemma 2 installation. It compares the evidence-bound question only
with the option descriptions supplied in the Run request:

```powershell
& .\.venv\Scripts\python.exe -m pip install -r requirements-decision-maker.txt
$env:ACRE_DECISION_PROVIDER = "EMBEDDINGGEMMA2"
$env:ACRE_DECISION_DIMENSIONS = "256"
$env:ACRE_DECISION_DEVICE = "auto"
$env:ACRE_DECISION_PRECISION = "auto"
```

The resulting `confidence` is labelled `NORMALIZED_SIMILARITY`. It is useful
for ranking and abstention, but it is not a calibrated probability. ACRE can
therefore return `AMBIGUOUS` when confidence is below the request threshold or
the best candidates are too close together.

When semantic capability retrieval uses the same EmbeddingGemma 2 provider,
the decision output reuses that provider instance instead of loading a second
copy into system memory or VRAM.

For capability experiments, enable observation-only evaluation:

```powershell
$env:ACRE_CAPABILITY_DECISION_SHADOW = "ON"
```

Shadow mode receives only capability IDs and public discovery metadata that already passed ACRE's hard filters. Its candidate order and scores are recorded under `retrieval.decision_shadow` and in `CAPABILITY_DECISION_SHADOW_COMPLETED` trace events. `affects_selection` is always `false`.

Provider failures produce `CAPABILITY_DECISION_SHADOW_FAILED` and do not affect retrieval or execution.

## Controlled activation

After a representative benchmark has passed, the same semantic provider can
be used as the existing bounded reranker:

```powershell
$env:ACRE_CAPABILITY_DECISION_SHADOW = "OFF"
$env:ACRE_CAPABILITY_RERANK_PROVIDER = "EMBEDDINGGEMMA2"
$env:ACRE_CAPABILITY_RERANK_MODE = "CONDITIONAL"
```

The existing reranker invariant remains enforced: output IDs must be unique and a subset of the already filtered input. Invalid IDs, timeouts and provider errors preserve the original bounded retrieval order.

## MediaPipe Decision Maker

Google currently distributes Decision Maker as the Web/TypeScript package
`@mediapipe/tasks-decision`. It is not present in MediaPipe's Python Tasks API.
ACRE therefore does not require `mediapipe` for server-side decisions and does
not download a `.litertlm` asset during Python startup.

A browser or sidecar integration can still implement ACRE's bounded provider
contract. Such an adapter must accept only the server-filtered candidate IDs,
must reject invented IDs, and remains non-authoritative: it cannot authorize
or execute actions. The experimental `MEDIAPIPE_DECISION` provider name is
reserved for environments that install such a compatible bridge explicitly.

Neither decision nor embedding dependencies are imported during ordinary
lexical discovery.

