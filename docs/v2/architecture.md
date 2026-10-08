# ACRE v2 architecture (alpha)

ACRE v2 is an additive control runtime mounted under `/v2`. The frozen v1 application remains the compatibility surface; mounting the v2 sub-application does not add v2 paths to v1's OpenAPI document.

The runtime has one domain-neutral cycle:

`state → frontier → executable plan nodes → capability/control choice → execute → verify → evidence → replan`

The concepts are deliberately separate:

| Concept | Meaning | Lifetime |
|---|---|---|
| Run State | Current values applicable to one run | One run |
| Evidence | A sourced observation supporting a state update | One run; may propose knowledge |
| Goal Frontier | Requirements still open, satisfied, blocked, stale, or conflicted | Recomputed each cycle |
| Plan Skeleton | Dependency graph of requirement nodes; not a rigid full plan | One run, revisable |
| Hypothesis | A candidate explanation with supporting/contradicting evidence and discriminators | One run |
| Persistent Knowledge | Scoped, promoted, contradicted, and time-bounded cross-run facts | Workspace/environment |
| Skill | A versioned reusable requirement graph | Workspace |
| Capability | An executable read or action registered in the existing capability registry | Deployment/workspace |
| Control Mode | How much semantic control is delegated | Per action |
| Event | An external change considered by the attention policy | Persistent event log |

SQLite currently stores run snapshots, knowledge, skills, and events in separate tables. This is sufficient for alpha restart tests, but run internals are not yet normalized into separate relational tables.

The v2 runtime reuses v1 capability discovery and executor registries. It does not modify the legacy ACRE research core or frozen selector.
