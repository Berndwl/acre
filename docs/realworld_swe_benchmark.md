# ACRE-RW: RealWorld-SWE Benchmark

## 1. Design & Ground-Truth Isolation

The **ACRE RealWorld-SWE Benchmark** evaluates software investigation on real-world open-source software failures:
- 25 reproducible pilot tasks covering diverse failure modes (concurrency, caching, configuration, database deadlocks, pagination, serialization, timeouts).
- **Ground-Truth Isolation**: The gold patch, commit messages, and expected fix symbols are strictly encapsulated in evaluator-only private fields. The investigator is barred from viewing future commit history or gold patches.

---

## 2. Evaluation Metrics

1. **Root-Cause File Recall@1, Recall@5, Recall@10**
2. **Root-Cause Symbol Recall**
3. **Experiments to Localization**
4. **Prediction Accuracy & Mismatch Rate**
5. **LLM Calls and Tool Invocation Count**
