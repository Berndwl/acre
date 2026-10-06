# ACRE-RW: Future Work & Architectural Backlog

This backlog records scientific discoveries, potential optimizations, and future capabilities identified during external validation. Per the freeze protocol, these features are deliberately deferred to maintain benchmark integrity.

---

## 1. Candidate Architectural Extensions

### 1.1 Contrastive Candidate Ranker (CLM)
- While the current multi-provider ensemble and multi-dimensional epistemic assessment achieve strong coverage, inserting a lightweight contrastive cross-encoder between proposal and VOI could improve ranking latency on repositories with over 100 candidate symbols.

### 1.2 Multi-Language Deep Semantic Indexing
- Extend AST parsing beyond Python to full Language Server Protocol (LSP) / Tree-sitter backends for C#, Go, Java, and TypeScript to achieve equal call-graph depth across all languages.

### 1.3 Asynchronous Distributed Sandboxing
- Implement parallel sandbox container orchestration for Lookahead VOI counterfactual simulations across independent branches.

### 1.4 Dynamic Token-Budget Allocation
- Dynamically adjust VOI lookahead depth based on task complexity signals rather than a fixed depth setting.
