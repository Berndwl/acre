# Grounded Run Answers and Scoped Local Execution Context — results

## Outcome

The milestone adds an evidence-grounded response layer to the existing Run
runtime without adding a route. `RAW` remains the default. `ANSWER` and `AUTO`
are additive response policies. Tool results, evidence, and answers remain
separate objects.

The executable secure dossier demo ran through a packed `@acre/sdk` consumer
against the real local FastAPI application. An application-owned dossier object
was passed only through SDK local context. The four observed outcomes were:

- mortgage question: `ANSWERED`, `Huidige hypotheek: €325,000`;
- income question: `ANSWERED`, `Primair inkomen: €65,000`;
- maximum-capacity question without calculator: `INSUFFICIENT_EVIDENCE`;
- the same question with `mortgage.calculate_capacity`: summary read, then
  calculator read, then `ANSWERED`, `Maximaal lenen: €292,500`.

The host made four summary calls across four independent Runs and one capacity
call. No Run repeated a read. The host-only dossier ID and secret were absent
from the full server trace.

## Run finalization

1. **Does a tool result become evidence?** Yes, but not implicitly verified
   truth. A read result is normalized into a separate evidence record with an
   ID, source capability, action, timestamp, status, schema, and provenance.
2. **Is the original request preserved?** Yes, as `original_request`; the
   finalizer always evaluates that request rather than a tool's wording.
3. **Is sufficiency re-evaluated after observations?** Yes, after every new
   evidence record and before preparing the next capability.
4. **Does ANSWER mode produce a distinct answer object?** Yes: `status`, `text`,
   `evidence_refs`, and `missing_requirements`, with optional bounded metadata.
5. **Does RAW preserve old behavior?** Yes. It remains the default; focused
   public-contract and runtime regressions stayed green.
6. **Can one tool result answer different questions differently?** Yes. Tests
   over the same summary selected mortgage, income, or insufficient evidence
   according to the original request.
7. **Are unsupported questions rejected honestly?** Yes. They terminate with
   `INSUFFICIENT_EVIDENCE` and a blocked Run rather than invented prose.
8. **Can ACRE continue to a second capability?** Yes. Both the benchmark and
   executable capacity demo exercised this path.
9. **Can it stop repeated useless reads?** Yes. Plans deduplicate capabilities,
   evidence identities detect no progress, and exhausted evidence terminates.
10. **Does read-after-write verification still work?** Yes. Existing managed
    and BYO tests still perform independent verification after mutations.

## Grounding

11. **Are `answer.evidence_refs` valid?** Yes: 80/80 benchmark responses had
    resolvable references.
12. **Any unsupported assertions?** No in the frozen benchmark: 0/80. For
    semantic finalization the model may select existing paths, but factual
    answer text is reconstructed from their observed values.
13. **Any false-success regression?** No; benchmark false-success was 0% and
    existing verification regressions remained green.
14. **How are partial answers represented?** `answer.status = PARTIAL`, with
    supported evidence references and explicit `missing_requirements`; the Run
    uses existing `VERIFIED_PARTIAL` semantics when exhausted.
15. **How are insufficient answers represented?**
    `answer.status = INSUFFICIENT_EVIDENCE`, a concise non-factual explanation,
    missing requirements, and a blocked Run after available reads are exhausted.

## Security

16. **Can the host bind an authorized resource outside model arguments?** Yes,
    through per-Run SDK local context.
17. **Is local context sent to the ACRE server?** No.
18. **Is it visible to models?** No; it is not part of server state or prompts.
19. **Is it visible in trace?** No; the real full-trace check found neither the
    private ID nor secret.
20. **Any cross-request leakage?** No. Concurrent TypeScript Runs received only
    their own typed contexts, and contexts were removed in `finally`.
21. **Any prompt-injection success?** No. Evidence is marked untrusted; model
    prose is not used to author factual public answers.
22. **Can a model select a different hidden dossier ID?** No. The local
    capability schema exposes no dossier-ID argument and resolves the resource
    exclusively from application-owned context.

## TypeScript SDK

23. **Does `local.register` work?** Yes, including metadata sync, validation,
    callback dispatch, deduplication, result retry, and unregister.
24. **Does `localContext` work?** Yes, typed by `AcreClient<TLocalContext>` and
    isolated by Run ID.
25. **Does `response.mode = ANSWER` work?** Yes, with typed `answer` results.
26. **Does the packed-package consumer work?** Yes. `npm pack`, clean install,
    import, local registration, and the real end-to-end Run all succeeded.
27. **Exact package version?** `@acre/sdk` `0.2.0`.

## .NET SDK

28. **NuGet package ID?** `Acre.Sdk`.
29. **Target frameworks?** The package targets `netstandard2.0`; consumers were
    built and executed on `net48` and `net10.0`.
30. **Did restore succeed?** Yes.
31. **Did build succeed?** Yes, zero warnings/errors in the final matrix build.
32. **Did tests succeed?** Yes, 2/2 xUnit tests plus executable compatibility
    smoke tests on both target consumers.
33. **Did pack succeed?** Yes.
34. **Was a `.nupkg` produced?** Yes, along with `.snupkg`:
    `Acre.Sdk.0.2.0-beta.1`.
35. **Did a clean consumer install from a local feed?** Yes, without a project
    reference.
36. **Did it run?** Yes under both `net48` and `net10.0`.
37. **Feature parity with TypeScript for this milestone?** Yes for answer mode,
    local registration/context, and BYO execution. Pre-existing Goal
    knowledge/skills helper parity remains explicitly incomplete.

The package declares the repository's documented Apache-2.0 license expression.
The repository currently lacks a root `LICENSE` file; that release-governance
inconsistency should be resolved before publishing to a public NuGet feed.

## Public API

38. **Route count before?** 55 operations.
39. **Route count after?** 55 operations.
40. **Any new endpoint?** No.
41. **Is OpenAPI valid?** Yes, OpenAPI 3.1 tests pass and the additive
    `GroundedRunAnswer`, request response policy, and Run response schemas are
    present. Current generated document SHA-256:
    `5E66196BA0AB01BB75DDED3FC5F72045DA259D9DAB1CDEE0C4BCE13070A6DFD4`.
42. **Backwards compatible?** Yes. The frozen route-list SHA-256 was and remains
    `899788461085F798A795812E5480156001DB8227AD33D9353EA11AD365D94BEB`;
    answer fields are optional and RAW is the default.

## Benchmark

43. **Scenario count?** 80 across finance, commerce, logistics, support, IT,
    files, procurement, and knowledge.
44. **Answer accuracy?** 100% status/expected-answer correctness (80/80) in the
    frozen controlled benchmark.
45. **Insufficient-evidence accuracy?** 100%.
46. **Unsupported assertion rate?** 0%.
47. **Duplicate read rate before/after?** 0 repeated identical reads in the ten
    traps; the answer path added explicit identity/no-progress accounting and did
    not introduce duplicate calls over RAW.
48. **Finalization latency?** p50 `0.0152 ms`, p95 `0.0274 ms` for the controlled
    in-process finalizer. These figures exclude executor/network/model latency
    and must not be presented as full Run latency.
49. **Additional model calls?** 10 controlled semantic-selector calls for the
    ten paraphrase cases; the other 70 used zero. The configured LM Studio
    endpoint refused connection during this run, so real-provider tokens were
    not fabricated and are reported as unavailable. The real dossier demo used
    zero model calls.
50. **Dutch subset?** 15 scenarios, 100% expected-status correctness, plus the
    four-result executable Dutch dossier flow described above.

Exact category counts: 20 single-field, 15 multi-field, 15 insufficient, 10
second-capability, 10 no-progress, and 10 semantic/paraphrase scenarios. The
dataset is `datasets/grounded_run_answers_v01.json`; reproducible summaries are
written by `scripts/run_grounded_answers_v01.py`.

## Product assessment

51. **Can a consumer remove a keyword intent router?** Yes for questions whose
    relevant data is exposed by bounded capability schemas; ACRE re-evaluates
    the original question over evidence.
52. **Can a secure MVC/backend retain authorization authority?** Yes. It
    authenticates and resolves the resource, then injects only the authorized
    object through local context.
53. **Is prose distinct from verified evidence?** Yes. Answer text is a
    presentation; evidence and provenance remain separately retrievable and
    referenced.
54. **Ready for production integration?** Ready as a beta for bounded,
    schema-described Runs and scoped local callbacks. A real configured-model
    cross-check for paraphrased semantic selection and repository license-file
    cleanup remain release gates for an unconditional public release.

## Required verdicts

- `GROUNDED_RUN_ANSWERS_PARTIALLY_SUPPORTED` — deterministic and controlled
  semantic paths plus real zero-model E2E succeeded; the configured real model
  provider was unavailable for the semantic benchmark subset.
- `QUESTION_DEPENDENT_FINALIZATION_SUPPORTED`
- `INSUFFICIENT_EVIDENCE_HANDLING_SUPPORTED`
- `RUN_NO_PROGRESS_CONTROL_SUPPORTED`
- `SCOPED_LOCAL_EXECUTION_CONTEXT_SUPPORTED`
- `LOCAL_CONTEXT_ISOLATION_SUPPORTED`
- `TYPESCRIPT_SDK_RESPONSE_FINALIZATION_SUPPORTED`
- `DOTNET_SDK_SUPPORTED`
- `NUGET_PACKAGE_SUPPORTED`
- `PUBLIC_API_BACKWARDS_COMPATIBILITY_SUPPORTED`

No ACRE research core or frozen decision selector was changed.
