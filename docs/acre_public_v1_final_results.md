# ACRE Public API v1 final results

## Final verdict

`ACRE_PUBLIC_V1_RELEASE_CANDIDATE_SUPPORTED`

Public API v1 is coherent and contract-frozen at 29 operations. Managed Browser independently reaches `MANAGED_BROWSER_BETA_SUPPORTED`, while its perception, navigation, and entity-resolution subcomponents remain honestly classified as partially supported and multi-hop remains unsupported on the tested single case.

## Required answers

1. **Is Public API v1 stable and coherent?** Yes. The additive Investigation routes and existing run/action/capability/executor surfaces share one public contract and error model.
2. **How many public operations exist?** 29.
3. **Did the count change in this milestone?** No.
4. **Are research routes absent from public OpenAPI?** Yes.
5. **Do Swagger and ReDoc show only the public product?** Yes; both use the public-only schema.
6. **Does Managed Execution work?** Yes; local/HTTP/browser managed paths and regressions pass.
7. **Does BYO work?** Yes; end-to-end execute, verify, partial, repair, and result submission regressions pass.
8. **Does verification work?** Yes; execution remains distinct from verified effect.
9. **Does repair work?** Yes; targeted repair regressions remain green.
10. **Does false-success prevention remain intact?** Yes; final external false successes: 0.
11. **Does Investigation State work?** Yes.
12. **Does Evidence Frontier work?** Yes, including live 0/4 → 4/4 progression.
13. **Does resume work after real restart?** Yes; post-hardening 2/4 → restart → 4/4, with idempotent replay.
14. **Does Trace work?** Yes, including new structured perception/navigation events.
15. **Does SSE work?** Yes; live events were previously validated on all three domains and contract regressions remain green.
16. **Does TypeScript SDK pass?** Yes, 5/5.
17. **Exact .NET status?** `EXPERIMENTAL_UNCOMPILED`; API methods exist, but no `dotnet` runtime/compiler was available.
18. **What caused the original nine browser failures?** Primarily bounded-content/candidate loss, generic search-control incompatibility, semantic misbinding/extraction, weak transition verification, one over-decomposed URL requirement, and one Windows persistence replace error. Full matrix: `docs/browser_failure_forensics_v01.md`.
19. **How many were perception failures?** 4/9 in direct-page task-group diagnostics; 3 had main-content isolation as an overlapping taxonomy label.
20. **Candidate discovery failures?** 6/9 original failures.
21. **Semantic selection failures?** 2/9.
22. **Executor-binding failures?** 0 observed; final measured integrity 100%.
23. **Navigation-transition failures?** 3/9 originally.
24. **Extraction failures?** 3/9 original tasks; direct baseline missed 4/17 requirements.
25. **Did MDN improve?** Yes, 0/4 → 3/4.
26. **Did Wikipedia improve?** Yes, 3/8 → 7/8.
27. **Did Python Docs regress?** Yes, 4/4 → 2/4. Two correct target pages failed safely when Gemma/provider output was not valid JSON.
28. **Final 16-task success rate?** 12/16, 75%.
29. **False successes?** 0.
30. **Direct-page success?** 15/17 requirements (88.2%) and 7/9 complete task groups (77.8%).
31. **Target Recall@5/@10/@20?** 88.9% / 88.9% / 88.9%.
32. **Semantic candidate-selection accuracy?** 100% when the target appeared in the candidate set.
33. **Candidate-to-executor binding accuracy?** 100% on applicable diagnostics.
34. **Model calls?** 86 total; median 4/task.
35. **No-progress model calls?** 3.
36. **Page revisits?** 0.
37. **Any task-specific hacks?** No. Site drift is evaluator-only and stored separately; the actor did not receive it.
38. **Was ACRE core modified?** No; its SHA-256 remained `EAF811BB0E5846E53082675598A3B695A6327CBE32E1D0324D6D7140C00E2F3D`.
39. **Did Investigation State require changes?** Yes, one generic Windows persistence hardening: unique temp files plus bounded replace retry. No epistemic/state model redesign.
40. **Managed Browser readiness?** `BETA` under the controlled, allowlisted, read-only profile.
41. **Is the Developer Platform ready to freeze as Public v1?** Yes: `ACRE_PUBLIC_V1_RELEASE_CANDIDATE_SUPPORTED`.
42. **What remains out of scope?** Arbitrary-web autonomy, perfect extraction, general native computer use, unrestricted high-impact actions, learned/self-modifying routing, universal credential infrastructure, and guaranteed multi-hop resolution.

## Validation record

- Relevant Public v1/browser/control regression selection: 94 passed.
- TypeScript SDK: 5 passed.
- Full repository collection: not validated because unrelated optional dependencies (`transformers`, `httpx2`) are absent and historical pytest temp directories are inaccessible.
- Public operation count: 29.
- Final external suite: 12 success, 4 safe failure, 0 false success.
- Successful-result provenance: 12/12 complete.
- Navigation transitions: 56/56 confirmed; no wrong/no-transition failure.
- Resume: real API restart, 2/4 → 4/4.
- Process and secret hygiene: ports 8899/1234 had zero listeners, LM Studio was off with the benchmark model unloaded, zero harness-owned Edge processes remained, zero external runs were nonterminal, and no credential values were detected. The only password matches were quoted public MDN documentation text.

The final claim is intentionally bounded: ACRE Public v1 is a stable verified-control developer contract, and its controlled read-only Managed Browser qualifies for beta on the tested domains. It is not a claim of general autonomous web competence.
