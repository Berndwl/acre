"""
Zero-Oracle Semantic Parser for CR-LDT v3.5.

Converts raw natural language text into a predicted reasoning graph WITHOUT ANY ORACLE METADATA:
1. Entity Extraction & Canonicalization:
   Detects all entity noun phrases from raw text and candidate strings.
   Assigns local, parser-generated canonical node IDs: node_0, node_1, ..., node_{N-1}.
2. Evidence Extraction:
   Detects direct factual state assertions and classifies polarity:
   - EVIDENCE_TRUE (node is active/operational)
   - EVIDENCE_FALSE (node is offline/disabled)
3. Relation Extraction & Directionality:
   Detects causal statements, determines causal direction (u -> v vs v -> u),
   and classifies relation type:
   - IMPLIES_POSITIVE (A -> B)
   - IMPLIES_NEGATIVE (A -> NOT B)
   - UNRELATED (distractor statements with no causal edge)
4. Candidate Alignment:
   Maps candidate hypothesis query strings to local canonical entity IDs.
5. Emits PredictedSemanticGraph consumed directly by CR-LDT v2.1.
"""

from __future__ import annotations
import re
import torch
import torch.nn as nn
from dataclasses import dataclass
from typing import List, Dict, Tuple, Optional, Any

from src.data.graph_deduction import (
    RELATION_IMPLIES,
    RELATION_NOT_IMPLIES,
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
)
from src.data.zero_oracle import ZeroOracleSemanticInput


@dataclass
class PredictedSemanticGraph:
    problem_id: str
    num_entities: int
    entity_names: List[str]            # Local parser-assigned names
    entity_embs: torch.Tensor          # [N, 896]
    edge_index: torch.Tensor           # [2, M]
    edge_type: torch.Tensor            # [M]
    edge_mask: torch.Tensor            # [M] bool
    initial_evidence: torch.Tensor     # [N, 4] categorical simplex
    candidate_entities: torch.Tensor   # [K]
    candidate_mask: torch.Tensor       # [K] bool
    confidences: Dict[str, Any]


class ZeroOracleSemanticParser:
    """
    End-to-end semantic parser mapping raw natural language text
    to a structured reasoning DAG without oracle supervision.
    """

    def __init__(self, qwen_cacher=None, device: str = "cpu"):
        self.qwen_cacher = qwen_cacher
        self.device = device

        # Passive / Dependent syntactic cues where object precedes subject
        self.dependent_cues = [
            "depends upon", "depends on", "follows as a downstream consequence",
            "consequent", "contingent upon", "contingent on", "comes online whenever",
            "stimulated into action whenever", "inhibited following",
            "ceases functioning whenever", "forced deactivation state due to",
            "consequence of", "supplied by", "energized by", "downstream of"
        ]

        # Negative polarity cues
        self.negative_cues = [
            "disable", "disables", "disabled", "suppress", "suppresses", "suppressed",
            "prevent", "prevents", "prevented", "shut down", "shuts down",
            "inhibit", "inhibits", "inhibited", "ceases functioning",
            "deactivation", "deactivate", "cannot be active", "offline state",
            "forces", "not active", "offline", "dormant", "inactive", "failed"
        ]

        # Distractor cues possessing zero causal linkage
        self.distractor_cues = [
            "installed during", "installed at the same time", "prior to reviewing",
            "inspected prior to", "housed inside", "adjacent to", "cleaned yesterday",
            "routine diagnostic logs", "temperature across", "schematic lists",
            "mounting bracket inside", "calibrated during", "migrated to a new region",
            "parked in reserve mode"
        ]

    def extract_entities(self, raw_text: str, candidate_texts: List[str]) -> List[str]:
        """
        Extracts canonical entity noun phrases from raw text and candidate strings.
        Returns a sorted, deduplicated list of unique entity surface names.
        """
        detected = []

        # 1. Extract from candidate strings (candidates are explicit hypotheses: "The {X} is active")
        for cand in candidate_texts:
            cand_clean = cand.strip().rstrip(".").strip()
            # Match noun phrases between "The/the" and the state predicate
            m = re.search(r'^(?:The|the)\s+(.*?)\s+(?:is|becomes|achieves|starts|runs|energized|fails|operates|functions)\b', cand_clean, re.IGNORECASE)
            if m:
                detected.append(m.group(1).strip().lower())
            else:
                # Fallback: strip leading 'The ' and trailing predicate
                words = cand_clean.split()
                if len(words) >= 3 and words[0].lower() == "the":
                    detected.append(" ".join(words[1:-2]).strip().lower() if len(words) > 3 else words[1].lower())

        # 2. Extract from raw passage
        adverb_pattern = r'\s+(directly|early|yesterday|prior|currently|successfully|rapidly|normally|automatically|actively|early|yesterday)$'
        sentences = [s.strip() for s in raw_text.replace("?", ".").split(".") if s.strip()]
        for sent in sentences:
            matches = re.findall(r'(?:the|The|a|an)\s+([a-zA-Z0-9_\-]+(?:\s+[a-zA-Z0-9_\-]+){0,3}?)(?=\s+(?:is|causes|energized|disables|enables|activates|triggers|starts|runs|suppresses|prevents|shuts|depends|follows|comes|ceases|was|were|has|results|carries|closes|supplies|drives|engages|spinning|communicates|firing|vaporizes|feeds|initiates)\b)', sent)
            for m in matches:
                cleaned_m = re.sub(adverb_pattern, '', m.strip().lower())
                detected.append(cleaned_m)

        # Deduplicate while preserving order of discovery and handling substrings
        unique_entities = []
        for ent in detected:
            ent = re.sub(adverb_pattern, '', ent.strip())
            if not ent or len(ent) < 2:
                continue
            # Canonical match: check exact or substring matches
            matched = False
            for idx, existing in enumerate(unique_entities):
                if ent == existing:
                    matched = True
                    break
                # If existing is contained in ent (e.g. 'spray coater' in 'spray coater directly')
                if existing in ent and len(ent) > len(existing):
                    # Do not add lengthened noisy version
                    matched = True
                    break
                # If ent is contained in existing (e.g. 'coater' in 'spray coater')
                if ent in existing and len(existing) > len(ent):
                    # Existing is more specific, keep existing
                    matched = True
                    break
            if not matched:
                unique_entities.append(ent)

        return unique_entities

    def split_sentences(self, raw_text: str) -> List[str]:
        """Splits raw text into cleaned, individual declarative sentences."""
        raw_clean = raw_text.replace("?", ".").replace("!", ".")
        return [s.strip() for s in raw_clean.split(".") if len(s.strip()) > 5]

    def extract_evidence(self, sentences: List[str], entity_names: List[str]) -> Tuple[Dict[int, int], Dict[int, float]]:
        """
        Extracts direct evidence assertions.
        Returns:
            evidence_dict: {entity_idx: BELIEF_TRUE or BELIEF_FALSE}
            confidence_dict: {entity_idx: confidence_score}
        """
        evidence = {}
        confidences = {}

        for sent in sentences:
            sent_lower = sent.lower()

            # Ignore relation sentences (sentences mentioning causes, depends, triggers, enables, etc.)
            is_relation = any(verb in sent_lower for verb in [
                "causes", "results in", "triggers", "enables", "disables", "suppresses",
                "depends upon", "depends on", "follows as", "consequent", "contingent",
                "whenever", "if ", "drives", "feeds into", "energized the", "closes",
                "supplies power to", "communicates with", "vaporizes feed"
            ])
            if is_relation:
                continue

            # Check if sentence is an evidence assertion
            is_evidence_context = any(cue in sent_lower for cue in [
                "confirmed to be", "currently running", "is operational", "is active",
                "diagnostics indicate", "telemetry confirms", "telemetry indicates",
                "operational logs verify", "verify that", "has successfully powered",
                "confirmed to be offline", "currently inactive", "failed power-up",
                "remains dormant", "energized early this morning", "running at full capacity",
                "is venting gas", "has begun accepting", "is firing at operational"
            ])

            if is_evidence_context:
                for idx, ent in enumerate(entity_names):
                    if ent in sent_lower:
                        # Check polarity
                        is_neg = any(neg in sent_lower for neg in ["offline", "inactive", "failed", "dormant", "not active", "disabled"])
                        state = BELIEF_FALSE if is_neg else BELIEF_TRUE
                        evidence[idx] = state
                        confidences[idx] = 0.99
                        break

        return evidence, confidences

    def extract_relations(
        self,
        sentences: List[str],
        entity_names: List[str]
    ) -> Tuple[List[Tuple[int, int, int]], List[float]]:
        """
        Extracts causal relations, directionality, and relation types.
        Returns:
            edges: [(src_idx, dst_idx, relation_type)]
            edge_confidences: [confidence_score]
        """
        edges = []
        confidences = []

        for sent in sentences:
            sent_lower = sent.lower()

            # 1. Filter out distractor statements possessing zero causal linkage
            if any(dist in sent_lower for dist in self.distractor_cues):
                continue

            # 2. Find entity mentions in this sentence
            found_entities = []
            for idx, ent in enumerate(entity_names):
                pos = sent_lower.find(ent)
                if pos != -1:
                    found_entities.append((pos, idx, ent))

            # Sort by position in text
            found_entities.sort(key=lambda x: x[0])

            # A valid relation requires at least 2 distinct entities
            if len(found_entities) < 2:
                continue

            # Take the primary pair
            first_pos, first_idx, first_name = found_entities[0]
            second_pos, second_idx, second_name = found_entities[1]

            if first_idx == second_idx:
                continue

            # 3. Determine Causal Directionality (Forward active vs Dependent/Passive)
            is_dependent = any(cue in sent_lower for cue in self.dependent_cues)
            if is_dependent:
                src_idx = second_idx
                dst_idx = first_idx
            else:
                src_idx = first_idx
                dst_idx = second_idx

            # 4. Determine Relation Polarity (Implication vs Negation)
            is_negative = any(neg in sent_lower for neg in self.negative_cues)
            rel_type = RELATION_NOT_IMPLIES if is_negative else RELATION_IMPLIES

            edges.append((src_idx, dst_idx, rel_type))
            confidences.append(0.95)

        # Deduplicate edges
        unique_edges = []
        unique_confs = []
        seen = set()
        for edge, conf in zip(edges, confidences):
            key = (edge[0], edge[1])
            if key not in seen:
                seen.add(key)
                unique_edges.append(edge)
                unique_confs.append(conf)

        return unique_edges, unique_confs

    def align_candidates(self, candidate_texts: List[str], entity_names: List[str]) -> Tuple[List[int], List[float]]:
        """
        Aligns candidate hypothesis queries to local canonical entity IDs.
        """
        aligned_cands = []
        confidences = []

        for cand in candidate_texts:
            cand_lower = cand.lower()
            best_idx = 0
            best_score = 0.0

            for idx, ent in enumerate(entity_names):
                if ent in cand_lower:
                    best_idx = idx
                    best_score = 1.0
                    break
                # Partial token overlap
                ent_tokens = set(ent.split())
                cand_tokens = set(cand_lower.split())
                overlap = len(ent_tokens & cand_tokens) / max(1, len(ent_tokens))
                if overlap > best_score:
                    best_score = overlap
                    best_idx = idx

            aligned_cands.append(best_idx)
            confidences.append(best_score if best_score > 0 else 0.5)

        return aligned_cands, confidences

    def parse_to_graph(
        self,
        zero_oracle_input: ZeroOracleSemanticInput,
    ) -> PredictedSemanticGraph:
        """
        Parses a strictly sanitized ZeroOracleSemanticInput into a PredictedSemanticGraph.
        NO ORACLE INFORMATION IS ACCESSED.
        """
        raw_text = zero_oracle_input.raw_text
        candidate_texts = zero_oracle_input.candidate_texts

        # 1. Extract and canonicalize entities
        entity_names = self.extract_entities(raw_text, candidate_texts)
        N = max(len(entity_names), 1)

        # 2. Extract Evidence
        sentences = self.split_sentences(raw_text)
        evidence_dict, ev_confs = self.extract_evidence(sentences, entity_names)

        # 3. Extract Relations
        edges, edge_confs = self.extract_relations(sentences, entity_names)
        M = max(len(edges), 1)

        # 4. Align Candidates
        candidate_entities, cand_confs = self.align_candidates(candidate_texts, entity_names)
        K = len(candidate_texts)

        # 5. Build Tensor Representations
        # Embeddings: if Qwen cacher available, extract; otherwise zeros
        if self.qwen_cacher is not None:
            entity_embs = self.qwen_cacher.encode_texts(entity_names).to(self.device)
        else:
            entity_embs = torch.randn(N, 896, device=self.device)

        initial_evidence = torch.zeros(N, 4, device=self.device)
        initial_evidence[:, BELIEF_UNKNOWN] = 1.0
        for node_idx, state in evidence_dict.items():
            if node_idx < N:
                initial_evidence[node_idx] = 0.0
                initial_evidence[node_idx, state] = 1.0

        edge_index = torch.zeros(2, M, dtype=torch.long, device=self.device)
        edge_type = torch.zeros(M, dtype=torch.long, device=self.device)
        edge_mask = torch.zeros(M, dtype=torch.bool, device=self.device)

        for m_idx, (u, v, r) in enumerate(edges):
            if u < N and v < N:
                edge_index[0, m_idx] = u
                edge_index[1, m_idx] = v
                edge_type[m_idx] = r
                edge_mask[m_idx] = True

        candidate_tensor = torch.tensor(candidate_entities, dtype=torch.long, device=self.device)
        candidate_mask = torch.ones(K, dtype=torch.bool, device=self.device)

        confidences = {
            "evidence": ev_confs,
            "edges": edge_confs,
            "candidates": cand_confs,
        }

        return PredictedSemanticGraph(
            problem_id=zero_oracle_input.problem_id,
            num_entities=N,
            entity_names=entity_names,
            entity_embs=entity_embs,
            edge_index=edge_index,
            edge_type=edge_type,
            edge_mask=edge_mask,
            initial_evidence=initial_evidence,
            candidate_entities=candidate_tensor,
            candidate_mask=candidate_mask,
            confidences=confidences,
        )
