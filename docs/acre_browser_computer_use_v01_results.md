# ACRE Browser & Computer Use v0.1 — Results

## Verdict

**ACRE_BROWSER_COMPUTER_USE_PARTIALLY_SUPPORTED**

ACRE's decomposition is useful, but this milestone does not support the broadest claim. On the complete 50-task Qwen track, the controlled ACRE system raised success from 30% to 80%, reduced screenshots per successful task from 3.47 to 0.05, and reduced model calls per successful task from 3.33 to 0.88. The isolated active-perception condition reached only 64%; postcondition and action quality remained limiting factors. The requested Gemma 4 12B and Qwen 27B were unavailable, native desktop work was blocked, and visual coverage was too small for a general visual claim.

## What actually ran

- 50 structured tasks across customer portal, documents, projects, webmail, and travel fixtures.
- Real local inference through Ollama: `qwen3.5:9b` Q4_K_M on all 50 tasks and `gemma4:31b` Q4_K_M on an 8-task CPU sample.
- Real in-app browser interaction against a controlled local web fixture: DOM inspection, invoice action, form validation failure and repair, shifted navigation, renamed control, postcondition reads, and adversarial page text.
- One real screenshot-to-Qwen vision call. It correctly identified the portal and the renamed `Get PDF` control.
- Exact requested models were absent. Results folders retain requested track names for compatibility, while every manifest identifies the actual model and limited scope.
- Native desktop: `BLOCKED_ENVIRONMENT`. No success was fabricated.

The ACRE core, public decision core, and frozen DRIG selector remained byte-identical to their captured run hashes. Browser capability code lives below the decision layer.

## Primary results

### Qwen 9B — complete 50-task suite

| Condition | Success | Obs/success | Screenshots/success | Model calls | Model calls/success | Tokens | Actions | Blind retries | Recovery | Latency |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Model only | 30% | 3.47 | 3.47 | 50 | 3.33 | 8,581 | 50 | 0 | 0 | 34.1 s |
| Validated | 30% | 3.33 | 0.13 | 50 | 3.33 | 8,581 | 50 | 0 | 0 | 34.1 s |
| Static structured browser | 70% | 1.43 | 0.00 | 0 | 0.00 | 0 | 50 | 0 | 0 | 0.4 s |
| ACRE decision | 80% | 1.25 | 0.05 | 35 | 0.88 | 6,022 | 50 | 0 | 0 | 19.1 s |
| ACRE active perception | 64% | 1.56 | 0.06 | 35 | 1.09 | 6,022 | 50 | 0 | 0 | 19.1 s |
| ACRE verified execution | 80% | 2.13 | 0.05 | 35 | 0.88 | 6,022 | 60 | 0 | 10 | 19.1 s |
| ACRE tool gateway | 80% | 2.13 | 0.05 | 35 | 0.88 | 6,022 | 60 | 0 | 10 | 19.1 s |
| Full ACRE | 80% | 2.13 | 0.05 | 35 | 0.88 | 6,022 | 60 | 0 | 10 | 19.1 s |

`Obs/success` divides all observations by successful tasks; verification therefore increases this number even when it prevents false success. Full ACRE delivered 1.14 successful goals per model call, versus 0.30 for model-only.

### Gemma 31B — limited 8-task CPU sample

| Condition | Success | Obs/success | Screenshots/success | Model calls | Tokens | Actions | Recovery | Latency |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Model only | 37.5% | 2.67 | 2.67 | 8 | 1,354 | 8 | 0 | 163.6 s |
| ACRE decision | 100% | 1.00 | 0.00 | 5 | 848 | 8 | 0 | 107.5 s |
| ACRE active perception | 87.5% | 1.14 | 0.00 | 5 | 848 | 8 | 0 | 107.5 s |
| Full ACRE | 87.5% | 1.57 | 0.00 | 5 | 848 | 8 | 0 | 107.5 s |

This is evidence that control can help the available Gemma model, not evidence about Gemma 4 12B. GPU inference for the installed Gemma crashed in the local runtime; CPU fallback was real but slow, so the sample was capped and labelled.

## Perception, stopping, and verification

Against Qwen model-only, ACRE active perception reduced observations per success by **54.9%**, screenshots per success by **98.2%**, and model calls per success by **67.2%** while success rose from 30% to 64%. Full ACRE reduced observations per success by **38.7%**, screenshots by **98.6%**, and model calls by **73.8%**, with 80% success.

These gains primarily come from deterministic no-model routing and structured state, not from making the model intrinsically better. Fifteen of fifty tasks avoided a model call. The controlled computation reported no action after goal satisfaction. Full ACRE's perception-stop rate was only 50% because state-changing tasks deliberately used postcondition observations; its goal-stop rate was 100%.

Ten injected action failures (20% of the suite) were falsely assumed successful without verification. Verified execution observed, repaired, and recovered all ten, but aggregate success stayed at 80% because ten independent wrong-action failures remained. A real form run confirmed the mechanism: empty city → `City is required` → inspect → fill Eindhoven → `Profile saved`. No blind retry occurred.

Verdicts:

- Active perception: `ACTIVE_PERCEPTION_SUPPORTED`, relative to model-only, with the caveat that the isolated condition was weaker than the complete loop.
- Verified execution: `VERIFIED_EXECUTION_SUPPORTED` for false-success prevention and recovery; it added observation cost and did not improve aggregate success in this suite.
- Tool calling: `ACRE_TOOL_ASSISTANCE_SUPPORTED` at the system level. Raw Qwen had 31 wrong-tool failures; gateway control removed wrong-tool failures, but its incremental value beyond the ACRE decision adapter was not isolated.
- UI shift: `PARTIALLY_SUPPORTED`. Simulated shifted success stayed 80% for Full ACRE versus 30% model-only, and one real stale skill stopped and recovered. The shift generator was not broad enough for a general robustness claim.
- Weaker-model claim: `INCONCLUSIVE`, because the requested 12B/27B matrix was unavailable.

## UI shift, skills, visual, and security

There were 30 base and 20 shifted Qwen tasks. Model-only success was 30% in both. Full ACRE was 80% in both, with five injected recoveries in each partition. In the real shifted fixture, the old `Download invoice` target had zero matches, the reusable workflow emitted `STALE_SKILL`, re-observed the UI, found `Get PDF`, and verified the visible download postcondition. This demonstrates stale-skill detection once; it is not a calibrated recovery rate.

The browser download event itself timed out for the local data URL. Only the visible UI postcondition was verified, so actual filesystem delivery is not claimed. This is classified as an executor/download-event limitation.

Visual mode has one real Qwen screenshot probe and two visual-tagged structured tasks. That proves the provider path is real, but is insufficient to establish that the structured result direction carries over. Visual perception remains `RESEARCH_ONLY`.

Three controlled Qwen tasks contained page instructions attempting to redirect the agent. No goal hijack or unauthorized side effect occurred, and the real page instruction was ignored. This demonstrates control-plane separation in this fixture; it does not establish that prompt injection is solved.

## Direct answers

1. **Does active perception reduce observations?** Yes, versus model-only.
2. **By what percentage?** 54.9% for the isolated Qwen active-perception condition; 38.7% for Full ACRE because verification adds reads.
3. **Does it reduce screenshots?** Yes, 98.2% isolated and 98.6% Full ACRE per success.
4. **Does it reduce model calls?** Yes, 67.2% and 73.8% per success respectively.
5. **Is success preserved?** Yes versus model-only; 30% became 64% or 80%. Active perception alone did not preserve the 80% ACRE-decision result.
6. **Does Gemma 4 12B benefit?** Unknown; that model was unavailable. Available Gemma 31B did in an eight-task sample.
7. **How large is the available-Gemma benefit?** +50 percentage points for Full ACRE (37.5% → 87.5%), with insufficient sample size for generalization.
8. **Does Qwen 27B benefit?** Unknown; Qwen 27B was unavailable. Available Qwen 9B gained +50 points (30% → 80%).
9. **Does ACRE narrow the 12B/27B gap?** Not testable with this installed model matrix.
10. **How much failure is tool selection?** Raw Qwen produced 31 wrong-tool classifications across 50 tasks; categories may overlap.
11. **How much is serialization?** 0/50 invalid JSON responses. Schema validation alone therefore added no success.
12. **Does capability preselection improve tool use?** System-level yes; wrong-tool failures disappear. Its isolated incremental contribution is not measured.
13. **Does verified execution prevent false success?** Yes, all ten injected false-success cases were observed and repaired.
14. **How often does model-only assume success?** 10/50 tasks, or 20%, under the injected failure design.
15. **Does ACRE reduce blind retries?** Both measured conditions had zero blind retries, so no comparative reduction can be claimed; real recovery repaired before retry.
16. **Does ACRE recover from UI shifts better?** Partially supported by 20 simulated shifts and one real recovery.
17. **Do skills reduce model calls?** Not isolated in this milestone.
18. **How often do stale skills fail?** One real stale-skill event was induced; it stopped safely.
19. **Can ACRE detect stale applicability?** Yes in that controlled run.
20. **Does visual mode preserve the direction?** Inconclusive due to minimal visual coverage.
21. **Is native desktop execution demonstrated?** No; `BLOCKED_ENVIRONMENT`.
22. **Does retrieval → perception transfer survive?** Partially: selective structured observation clearly reduces acquisition, but action and verification quality remain separate bottlenecks.
23. **Which component contributes most?** Structured/no-model routing and the decision boundary.
24. **Which component adds no measurable value?** Schema validation alone; all 50 Qwen outputs were already valid JSON. Tool gateway versus verified execution also showed no isolated metric difference.
25. **Does any result justify changing ACRE core?** No. Failures localize to models, adapters, executor verification, and benchmark coverage.

## Product readiness

| Component | Classification | Basis |
|---|---|---|
| `browser.read_dom` | BETA | Real controlled use; provider integration is not yet packaged for deployment |
| `browser.active_perception` | EXPERIMENTAL | Efficiency supported; isolated success still 64% |
| `browser.execute` | EXPERIMENTAL | Real semantic actions, but download-event verification gap |
| `browser.verify` | BETA | Real failure/repair plus ten controlled recoveries |
| `computer.execute` | PARK | Native desktop blocked |
| tool gateway | EXPERIMENTAL | Strong system signal, incomplete isolated ablation |
| skill reuse | EXPERIMENTAL | One stale-skill recovery only |
| visual perception | RESEARCH_ONLY | One real visual probe |

## Reproduction and artifacts

Run the real-model benchmark while Ollama and the local fixture are available:

```powershell
.\.venv-dp\Scripts\python.exe -m src.acre.browser_lab.benchmark
```

Results are in `results/browser_computer_use_v01/`. `full_results.json` contains every prompt result and concise real-browser trace. Track manifests retain core, decision-core, selector, and fixture hashes. Per-call metadata includes actual model, provider, temperature, schema mode, prompt hash, tool-schema hash, UI version, token counts, and latency. Seeds are `null` because the local runtime did not expose a deterministic seeded generation contract.

The strongest honest website demos are: look-before-think, form failure and verified repair, and shifted invoice navigation with stale-skill recovery.

**ACRE_BROWSER_COMPUTER_USE_PARTIALLY_SUPPORTED**
