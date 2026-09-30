"""
Natural Language Parser & Semantic Graph Extractor for CR-LDT V4.1 Playground.

Translates arbitrary text statements into the explicit 4-valued signed graph
representation required by CR-LDT V4.1.
"""

from __future__ import annotations
import re
from typing import List, Dict, Any, Optional, Tuple, Union
import torch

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
from src.playground.schemas import EntityItem, EvidenceItem, RuleItem, CompileResponse


RULE_FORMULAS = {
    RULE_POS_POS: "{src} -> {dst}",
    RULE_POS_NEG: "{src} -> ~{dst}",
    RULE_NEG_POS: "~{src} -> {dst}",
    RULE_NEG_NEG: "~{src} -> ~{dst}",
}


def clean_entity_clause(text: str) -> str:
    """Extracts a clean, canonical entity name from a clause."""
    t = text.strip()
    # Strip sensor or reporting prefixes
    t = re.sub(
        r'^(?:sensor\s+[a-zA-Z0-9_\-]+\s+(?:reports|confirms|verifies|indicates|shows)\s+(?:that\s+)?(?:the\s+)?)',
        '', t, flags=re.IGNORECASE
    ).strip()
    t = re.sub(
        r'^(?:telemetry\s+(?:reports|confirms|verifies|indicates|shows)\s+(?:that\s+)?(?:the\s+)?)',
        '', t, flags=re.IGNORECASE
    ).strip()
    t = re.sub(
        r'^(?:operator\s+reports\s+(?:verify|verifies)\s+(?:that\s+)?(?:the\s+)?)',
        '', t, flags=re.IGNORECASE
    ).strip()
    t = re.sub(r'^(?:if|then|whenever|as designed|that)\s+', '', t, flags=re.IGNORECASE).strip()

    # Do not strip single capital letters like 'A is active'
    if not re.match(r'^[A-Z]\s+(?:is|was|becomes)', t):
        t = re.sub(r'^(?:the|a|an)\s+', '', t, flags=re.IGNORECASE).strip()

    # Strip predicate tails
    t = re.sub(
        r'\s+(?:is|are|becomes|remains|was|were|has|have)\s+(?:not\s+)?(?:active|running|operational|open|closed|true|false|energized|failed|online|offline|dormant|halted|triggered)\b.*$',
        '', t, flags=re.IGNORECASE
    ).strip()
    t = re.sub(
        r'\s+(?:does|do|did)\s+not\s+(?:circulate|run|operate|function|flow|activate)\b.*$',
        '', t, flags=re.IGNORECASE
    ).strip()
    t = re.sub(
        r'\s+(?:circulates|rises|runs|operates|functions|flows|activates|triggers)\b.*$',
        '', t, flags=re.IGNORECASE
    ).strip()
    return t.strip()


def detect_clause_polarity(clause: str) -> str:
    """Determines whether a clause expresses positive or negative polarity."""
    c_lower = clause.lower()
    # Negation indicators
    neg_cues = [
        "not", "never", "fail", "failed", "fails", "offline",
        "closed", "closes", "dormant", "halted", "false",
        "unresponsive", "disabled", "cannot", "does not", "~"
    ]
    if any(re.search(rf'\b{re.escape(cue)}\b', c_lower) or cue in c_lower for cue in neg_cues):
        return "FALSE"
    return "TRUE"


def parse_natural_language(
    text: Union[str, List[str]],
    candidates: Optional[List[str]] = None,
    compiler_v4: Optional[Any] = None,
    master_embeddings: Optional[Dict[str, torch.Tensor]] = None,
) -> CompileResponse:
    """
    Parses natural language input into a CompileResponse containing entities, evidence, and rules.
    """
    # 1. Normalize lines into discrete sentences
    sentences: List[str] = []
    if isinstance(text, str):
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        for l in lines:
            sub = [s.strip() for s in l.replace("?", ".").split(".") if s.strip()]
            sentences.extend(sub)
    else:
        for item in text:
            sub = [s.strip() for s in str(item).replace("?", ".").split(".") if s.strip()]
            sentences.extend(sub)

    entities: List[EntityItem] = []
    entity_map: Dict[str, int] = {}

    def get_or_create_entity(raw_name: str) -> Tuple[int, str]:
        canonical = raw_name.strip()
        # Case normalization for matching while preserving presentation
        key = canonical.lower()
        for existing_name, existing_id in entity_map.items():
            if existing_name.lower() == key:
                return existing_id, existing_name
        eid = len(entities)
        entities.append(EntityItem(id=eid, name=canonical))
        entity_map[canonical] = eid
        return eid, canonical

    evidence_dict: Dict[str, EvidenceItem] = {}
    rules_list: List[RuleItem] = []
    seen_rules = set()

    for sent in sentences:
        s_clean = sent.strip().rstrip(".").strip()
        if not s_clean:
            continue

        # Check for conditional rule patterns
        # 1. "If <ant>, [then] <cons>" or "Whenever <ant>, <cons>"
        m_if = re.search(r'^(?:if|whenever)\s+(.*?),\s+(?:then\s+)?(.*)$', s_clean, re.IGNORECASE)
        # 2. "<ant> implies <cons>" or "<ant> -> <cons>"
        m_imp = re.search(r'^(.*?)\s+(?:implies|->)\s+(.*)$', s_clean, re.IGNORECASE) if not m_if else None

        if m_if or m_imp:
            ant_clause, cons_clause = m_if.groups() if m_if else m_imp.groups()
            ant_pol = detect_clause_polarity(ant_clause)
            cons_pol = detect_clause_polarity(cons_clause)

            ant_name = clean_entity_clause(ant_clause)
            cons_name = clean_entity_clause(cons_clause)

            if not ant_name or not cons_name or ant_name == cons_name:
                continue

            # Determine rule type:
            # 0: A -> B, 1: A -> ~B, 2: ~A -> B, 3: ~A -> ~B
            if ant_pol == "TRUE" and cons_pol == "TRUE":
                rtype = RULE_POS_POS
            elif ant_pol == "TRUE" and cons_pol == "FALSE":
                rtype = RULE_POS_NEG
            elif ant_pol == "FALSE" and cons_pol == "TRUE":
                rtype = RULE_NEG_POS
            else:
                rtype = RULE_NEG_NEG

            u_id, u_name = get_or_create_entity(ant_name)
            v_id, v_name = get_or_create_entity(cons_name)

            rule_key = (u_id, v_id, rtype)
            if rule_key not in seen_rules:
                seen_rules.add(rule_key)
                formula = RULE_FORMULAS[rtype].format(src=u_name, dst=v_name)
                rules_list.append(RuleItem(
                    source=u_name,
                    source_id=u_id,
                    target=v_name,
                    target_id=v_id,
                    rule_type=rtype,
                    formula=formula,
                    confidence=0.98,
                    text=s_clean
                ))
        else:
            # Fact / Evidence statement
            pol = detect_clause_polarity(s_clean)
            ent_name = clean_entity_clause(s_clean)
            if not ent_name:
                continue

            eid, canonical_name = get_or_create_entity(ent_name)

            if canonical_name in evidence_dict:
                # Belnap lattice join
                prev_state = evidence_dict[canonical_name].state
                if (prev_state == "TRUE" and pol == "FALSE") or (prev_state == "FALSE" and pol == "TRUE"):
                    new_state = "CONFLICT"
                else:
                    new_state = prev_state
                evidence_dict[canonical_name].state = new_state
                evidence_dict[canonical_name].source = f"{evidence_dict[canonical_name].source} | {s_clean}"
            else:
                evidence_dict[canonical_name] = EvidenceItem(
                    entity=canonical_name,
                    entity_id=eid,
                    state=pol,
                    confidence=0.99,
                    source=s_clean
                )

    # If simple parser found no rules but compiler_v4 is available and text is complex
    if len(rules_list) == 0 and compiler_v4 is not None and len(sentences) > 2:
        try:
            from src.data.zero_oracle import create_sanitized_input
            raw_full = " ".join(sentences)
            cands = candidates if candidates else []
            inp = create_sanitized_input("playground_compile", raw_full, cands)
            g4 = compiler_v4.parse_to_graph(inp, master_embeddings=master_embeddings)

            # Map from g4 entities to our response
            for e_idx, e_name in enumerate(g4.entity_names):
                get_or_create_entity(e_name)

            for n_i in range(g4.num_entities):
                best_st = int(g4.initial_evidence[n_i].argmax())
                if best_st != BELIEF_UNKNOWN:
                    st_names = ["UNKNOWN", "TRUE", "FALSE", "CONFLICT"]
                    st_str = st_names[best_st]
                    en = g4.entity_names[n_i]
                    eid, _ = get_or_create_entity(en)
                    evidence_dict[en] = EvidenceItem(
                        entity=en,
                        entity_id=eid,
                        state=st_str,
                        confidence=float(g4.initial_evidence[n_i, best_st]),
                        source="Extracted by SemanticCompilerV4"
                    )

            for e_i in range(g4.edge_mask.sum()):
                u_i = int(g4.edge_index[0, e_i])
                v_i = int(g4.edge_index[1, e_i])
                r_t = int(g4.edge_type[e_i])
                u_n = g4.entity_names[u_i]
                v_n = g4.entity_names[v_i]
                u_id, _ = get_or_create_entity(u_n)
                v_id, _ = get_or_create_entity(v_n)
                formula = RULE_FORMULAS.get(r_t, "{src} -> {dst}").format(src=u_n, dst=v_n)
                rules_list.append(RuleItem(
                    source=u_n,
                    source_id=u_id,
                    target=v_n,
                    target_id=v_id,
                    rule_type=r_t,
                    formula=formula,
                    confidence=float(g4.edge_confidences[e_i]),
                    text=f"Rule {formula} (CompilerV4)"
                ))
        except Exception:
            pass

    return CompileResponse(
        entities=entities,
        evidence=list(evidence_dict.values()),
        rules=rules_list,
    )
