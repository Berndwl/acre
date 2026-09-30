"""
Proof Chain Reconstruction and Debug Trace Generator for CR-LDT V4.1.
"""

from __future__ import annotations
from typing import List, Dict, Any, Optional, Tuple

from src.models.logical_rule_gate import (
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
    RULE_POS_POS,
    RULE_POS_NEG,
    RULE_NEG_POS,
    RULE_NEG_NEG,
)
from src.playground.schemas import (
    ProofItem,
    TraceIteration,
    RuleFiringRecord,
    RuleBlockedRecord,
)

STATE_NAMES = ["UNKNOWN", "TRUE", "FALSE", "CONFLICT"]

RULE_FORMULAS = {
    RULE_POS_POS: "{src} -> {dst}",
    RULE_POS_NEG: "{src} -> ~{dst}",
    RULE_NEG_POS: "~{src} -> {dst}",
    RULE_NEG_NEG: "~{src} -> ~{dst}",
}


def build_proof_trees(
    entity_names: List[str],
    initial_evidence: Dict[int, Tuple[str, str]],  # ent_id -> (state, source_text)
    final_beliefs: List[str],
    first_derived_step: Dict[int, int],
    firing_edges: Dict[int, Tuple[int, int, str, int]], # ent_id -> (parent_id, rule_type, formula, step_t)
) -> List[ProofItem]:
    """
    Constructs backward-chaining proof DAGs for each entity in the graph.
    """
    proofs: List[ProofItem] = []

    def get_proof_chain(ent_id: int, visited: Optional[set] = None) -> Dict[str, Any]:
        if visited is None:
            visited = set()
        if ent_id in visited:
            return {"entity": entity_names[ent_id], "cycleDetected": True}
        visited.add(ent_id)

        name = entity_names[ent_id]
        state = final_beliefs[ent_id]

        # Case 1: Direct Evidence
        if ent_id in initial_evidence:
            st, src = initial_evidence[ent_id]
            return {
                "entity": name,
                "state": state,
                "isEvidence": True,
                "directEvidence": src,
                "explanation": f"{name} = {state} because direct evidence: \"{src}\"",
            }

        # Case 2: Derived by an activated rule
        if ent_id in firing_edges:
            parent_id, r_type, formula, step_t = firing_edges[ent_id]
            parent_name = entity_names[parent_id]
            parent_st = final_beliefs[parent_id]
            parent_proof = get_proof_chain(parent_id, visited.copy())

            expl = (
                f"{name} = {state}\n"
                f"  because rule [{formula}] fired at iteration {step_t}\n"
                f"  from antecedent {parent_name} = {parent_st}\n"
                f"  because:\n"
                f"    {parent_proof.get('explanation', parent_name)}"
            )

            return {
                "entity": name,
                "state": state,
                "isEvidence": False,
                "derivedAtIteration": step_t,
                "rule": formula,
                "ruleType": r_type,
                "antecedent": parent_name,
                "antecedentState": parent_st,
                "antecedentProof": parent_proof,
                "explanation": expl,
            }

        # Case 3: Remains UNKNOWN
        return {
            "entity": name,
            "state": state,
            "isEvidence": False,
            "explanation": f"{name} = {state} (no satisfying evidence or activated rule path)",
            "reason": "Antecedent condition unsatisfied or no incoming rules",
        }

    for i, name in enumerate(entity_names):
        is_ev = i in initial_evidence
        p_tree = get_proof_chain(i)
        proofs.append(ProofItem(
            entity=name,
            state=final_beliefs[i],
            isEvidence=is_ev,
            explanation=p_tree.get("explanation", f"{name} = {final_beliefs[i]}"),
            proofChain=p_tree,
        ))

    return proofs


def build_debug_trace(
    entity_names: List[str],
    rules: List[Any],  # RuleItem or dict
    trajectory_beliefs: Any,  # [T+1, N, 4] tensor or numpy
    firing_traces: List[Dict[str, Any]],
) -> List[TraceIteration]:
    """
    Builds per-iteration debug trace detailing:
    - belief changes
    - rules fired (with gate=1.0)
    - rules blocked (with required vs actual belief, gate=0.0, and reason)
    """
    trace_iterations: List[TraceIteration] = []
    T_plus_1 = trajectory_beliefs.shape[0]

    # Pre-index rules: (u, v) -> RuleItem
    rule_lookup: Dict[Tuple[int, int], List[Dict[str, Any]]] = {}
    for r in rules:
        u_id = r.source_id if hasattr(r, "source_id") else r["source_id"]
        v_id = r.target_id if hasattr(r, "target_id") else r["target_id"]
        r_type = r.rule_type if hasattr(r, "rule_type") else r["rule_type"]
        formula = r.formula if hasattr(r, "formula") else r.get("formula", "")
        src_name = r.source if hasattr(r, "source") else r["source"]
        tgt_name = r.target if hasattr(r, "target") else r["target"]
        rule_lookup.setdefault((u_id, v_id), []).append({
            "source": src_name,
            "target": tgt_name,
            "rule_type": r_type,
            "formula": formula,
            "u_id": u_id,
            "v_id": v_id,
        })

    # Group firing records by step_t
    step_firings: Dict[int, List[Dict[str, Any]]] = {}
    for rec in firing_traces:
        t = rec.get("step_t", 1)
        step_firings.setdefault(t, []).append(rec)

    for t in range(1, T_plus_1):
        prev_beliefs = [STATE_NAMES[int(trajectory_beliefs[t - 1, i].argmax())] for i in range(len(entity_names))]
        curr_beliefs = [STATE_NAMES[int(trajectory_beliefs[t, i].argmax())] for i in range(len(entity_names))]

        # 1. Detect belief changes
        belief_changes = []
        for i, name in enumerate(entity_names):
            if curr_beliefs[i] != prev_beliefs[i]:
                belief_changes.append({
                    "entity": name,
                    "fromState": prev_beliefs[i],
                    "toState": curr_beliefs[i],
                    "probabilities": {
                        STATE_NAMES[k]: round(float(trajectory_beliefs[t, i, k]), 4)
                        for k in range(4)
                    }
                })

        # 2. Extract fired rules from firing_traces
        fired_records: List[RuleFiringRecord] = []
        fired_pairs = set()

        if t in step_firings:
            for rec in step_firings[t]:
                if rec.get("fired", False) or rec.get("gate", 0.0) > 0.5:
                    u = rec["source"]
                    v = rec["target"]
                    r_type = rec["rule_type"]
                    u_name = entity_names[u] if u < len(entity_names) else f"Node_{u}"
                    v_name = entity_names[v] if v < len(entity_names) else f"Node_{v}"
                    formula = RULE_FORMULAS.get(r_type, "{src} -> {dst}").format(src=u_name, dst=v_name)
                    ant_belief = prev_beliefs[u] if u < len(prev_beliefs) else "UNKNOWN"

                    cons_produced = "TRUE" if (r_type in [RULE_POS_POS, RULE_NEG_POS]) else "FALSE"
                    fired_records.append(RuleFiringRecord(
                        source=u_name,
                        target=v_name,
                        rule_type=r_type,
                        formula=formula,
                        antecedentBelief=ant_belief,
                        consequentProduced=cons_produced,
                        gate=float(rec.get("gate", 1.0)),
                    ))
                    fired_pairs.add((u, v, r_type))

        # 3. Check blocked rules
        blocked_records: List[RuleBlockedRecord] = []
        for (u, v), r_list in rule_lookup.items():
            for r_info in r_list:
                r_type = r_info["rule_type"]
                if (u, v, r_type) not in fired_pairs:
                    u_name = entity_names[u]
                    v_name = entity_names[v]
                    formula = r_info["formula"]
                    actual_b = prev_beliefs[u]

                    req_b = "TRUE" if r_type in [RULE_POS_POS, RULE_POS_NEG] else "FALSE"
                    reason = (
                        f"Rule [{formula}] requires antecedent '{u_name}' = {req_b}, "
                        f"but actual belief at iteration {t-1} was {actual_b} (gate=0.0)"
                    )
                    blocked_records.append(RuleBlockedRecord(
                        source=u_name,
                        target=v_name,
                        rule_type=r_type,
                        formula=formula,
                        requiredBelief=req_b,
                        actualBelief=actual_b,
                        gate=0.0,
                        reason=reason,
                    ))

        trace_iterations.append(TraceIteration(
            iteration=t,
            beliefChanges=belief_changes,
            rulesFired=fired_records,
            rulesBlocked=blocked_records,
        ))

    return trace_iterations
