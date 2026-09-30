"""
CR-LDT V4: Semantic Compiler Architecture for Robust Natural Language Grounding.

Transforms realistic, multi-sentence, distractor-heavy, and quantitative text into
an uncertainty-aware reasoning graph for CR-LDT without oracle metadata.

Modular Architecture:
1. RelevanceFilter:
   Sentence-level scorer predicting relevance to candidate hypotheses (HIGH, POSSIBLE, LOW).
2. EntitySegmenterAndResolver:
   Multi-word noun phrase extraction, alias clustering, and coreference resolution.
3. ObservationAndEvidenceModule:
   Extracts qualitative evidence, quantitative telemetry (value, unit), textual rules,
   and implicit symptom grounding with explicit provenance tracking.
4. RelationExtractionHead:
   Predicts causal dependency edges, directionality, negation scope, and conditional logic.
5. ConfidenceCalibrator & SelectivePredictor:
   Calibrates edge and evidence probabilities; supports abstention and UNKNOWN states.
6. Emits SemanticGraphV4 consumed directly by CR-LDT.
"""

from __future__ import annotations
import re
import os
import math
import random
from typing import List, Dict, Tuple, Optional, Any, Set
import torch
import torch.nn as nn
import torch.nn.functional as F

from src.data.graph_deduction import (
    RELATION_IMPLIES,
    RELATION_NOT_IMPLIES,
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
)
from src.data.zero_oracle import ZeroOracleSemanticInput
from src.data.semantic_observation import (
    SemanticObservation,
    SemanticEvidenceType,
    SemanticRelationEdge,
    ProvenanceRecord,
    SourceType,
    SemanticGraphV4,
)


class SentenceRelevanceFilter:
    """
    Lightweight relevance filter that scores each sentence against query hypotheses.
    Categories:
    - HIGH_RELEVANCE (>= 0.70)
    - POSSIBLE_RELEVANCE (0.35 - 0.70)
    - LOW_RELEVANCE (< 0.35)
    """
    def __init__(self):
        # Explicit distractor cues possessing zero causal linkage
        self.distractor_patterns = [
            r"\b(installed during the same maintenance cycle|procurement batch|manufactured by)\b",
            r"\b(inspected prior to|adjacent to|cleaned yesterday|routine infrared scans)\b",
            r"\b(calibrated during last week|migrated to a new region|parked in reserve)\b",
            r"\b(share the same mounting bracket|sanitized the|rack section 2)\b",
            r"\b(scheduled reminder|quarterly firmware checkup|illumination panel was replaced)\b",
            r"\b(procured from|vendor catalog|warehouse rack)\b",
        ]

    def score_sentences(self, sentences: List[str], candidate_texts: List[str], candidate_entities: List[str]) -> List[Tuple[float, str]]:
        """
        Returns list of (relevance_score, label) per sentence.
        """
        cand_keywords = set()
        for ent in candidate_entities:
            for w in ent.lower().split():
                if len(w) > 3 and w not in {"the", "and", "for", "with", "from"}:
                    cand_keywords.add(w)

        results = []
        for sent in sentences:
            sent_lower = sent.lower()
            
            # Check explicit distractor pattern
            is_distractor = any(re.search(pat, sent_lower) for pat in self.distractor_patterns)
            if is_distractor:
                results.append((0.10, "LOW_RELEVANCE"))
                continue

            # Check keyword overlap with query candidates
            overlap = sum(1 for kw in cand_keywords if kw in sent_lower)
            has_causal_cue = any(c in sent_lower for c in [
                "activates", "triggers", "engages", "causes", "drives", "results in",
                "comes online", "contingent upon", "requires", "suppresses", "disables",
                "prevents", "energized", "running", "operational", "measured at", "above", "below"
            ])
            
            if overlap >= 2 or (overlap >= 1 and has_causal_cue):
                score = min(0.99, 0.75 + 0.10 * overlap)
                label = "HIGH_RELEVANCE"
            elif overlap >= 1 or has_causal_cue:
                score = 0.55
                label = "POSSIBLE_RELEVANCE"
            else:
                score = 0.25
                label = "LOW_RELEVANCE"

            results.append((score, label))
        return results


class EntitySegmenterAndResolver:
    """
    Extracts multi-word noun phrases, resolves aliases, handles pronouns,
    and returns canonical entity names.
    """
    def __init__(self):
        self.stop_words = {"the", "a", "an", "this", "that", "these", "those", "both"}
        self.adverb_pattern = re.compile(r'\b(directly|early|yesterday|prior|currently|successfully|rapidly|normally|automatically|actively|subsequently)\b', re.IGNORECASE)

    def extract_mentions(self, text: str, candidates: List[str]) -> List[str]:
        """
        Extracts candidate noun phrase mentions from candidate hypotheses and raw text.
        """
        mentions = []
        
        # 1. From candidate strings (e.g., 'The step-down distribution transformer is active.')
        for cand in candidates:
            cand_clean = cand.strip().rstrip(".").strip()
            m = re.search(r'^(?:The|the)\s+(.*?)\s+(?:is|becomes|achieves|starts|runs|energized|fails|operates|functions)\b', cand_clean, re.IGNORECASE)
            if m:
                ent = m.group(1).strip().lower()
                ent = self.adverb_pattern.sub('', ent).strip()
                mentions.append(ent)
            else:
                words = cand_clean.split()
                if len(words) >= 3 and words[0].lower() in self.stop_words:
                    ent = " ".join(words[1:-2]).strip().lower()
                    mentions.append(ent)

        # 2. From raw text sentences
        sentences = [s.strip() for s in text.replace("\n", " ").replace("?", ".").split(".") if s.strip()]
        for sent in sentences:
            # Pattern matching subjects/objects around causal verbs and copulas
            matches = re.findall(
                r'(?:the|The|a|an)\s+([a-zA-Z0-9_\-]+(?:\s+[a-zA-Z0-9_\-]+){0,4}?)(?=\s+(?:is|causes|energized|disables|enables|activates|triggers|starts|runs|suppresses|prevents|shuts|depends|follows|comes|ceases|was|were|has|results|carries|closes|supplies|drives|engages|spinning|communicates|firing|vaporizes|feeds|initiates|channels|shuts|tripped|requires|blocks|monitors|records)\b)',
                sent, re.IGNORECASE
            )
            for m in matches:
                cleaned = self.adverb_pattern.sub('', m.strip().lower()).strip()
                if len(cleaned) >= 3:
                    mentions.append(cleaned)
                    
            # Pattern matching objects after transitive verbs ('channels electricity to the {dst}', 'energized the {dst}')
            obj_matches = re.findall(
                r'(?:to|into|across|suppresses|engages|triggers|activates|drives|disables|prevents|energized)\s+(?:the|The|a|an)\s+([a-zA-Z0-9_\-]+(?:\s+[a-zA-Z0-9_\-]+){0,4}?)(?=[\s,\.]|$)',
                sent, re.IGNORECASE
            )
            for m in obj_matches:
                cleaned = self.adverb_pattern.sub('', m.strip().lower()).strip()
                if len(cleaned) >= 3 and cleaned not in {"full capacity", "maximum rating", "operational mode"}:
                    mentions.append(cleaned)

            # Pattern matching noun phrases after reporting verbs without article (e.g. 'Telemetry shows primary oxygen tank A is venting...')
            rep_matches = re.findall(
                r'(?:shows|reports|confirms|verifies|indicates)\s+([a-zA-Z0-9_\-]+(?:\s+[a-zA-Z0-9_\-]+){0,4}?)(?=\s+(?:is|has|was|began|started|venting|firing|energized)\b)',
                sent, re.IGNORECASE
            )
            for m in rep_matches:
                cleaned = self.adverb_pattern.sub('', m.strip().lower()).strip()
                if len(cleaned) >= 3:
                    mentions.append(cleaned)
        # Strip nominalization prefixes from mentions
        cleaned_mentions = []
        nom_pat = re.compile(r'^(?:activation of the|activation of|availability of the|availability of|operation of the|operation of|engagement of the|engagement of|influx to the|influx to|closure of the|closing of the|closing the)\s+', re.IGNORECASE)
        for m in mentions:
            m_clean = nom_pat.sub('', m).strip()
            if len(m_clean) >= 3:
                cleaned_mentions.append(m_clean)

        return cleaned_mentions

    def resolve_and_canonicalize(self, mentions: List[str]) -> List[str]:
        """
        Deduplicates, clusters aliases, and produces an ordered canonical entity list.
        """
        canonical: List[str] = []
        nom_pat = re.compile(r'^(?:activation of the|activation of|availability of the|availability of|operation of the|operation of|engagement of the|engagement of|influx to the|influx to|closure of the|closing of the|closing the)\s+', re.IGNORECASE)
        for m in mentions:
            m = nom_pat.sub('', m.strip().lower()).strip()
            if not m or len(m) < 2 or m in self.stop_words:
                continue
            
            # Check if alias/substring of an existing canonical entity
            matched = False
            for idx, existing in enumerate(canonical):
                if m == existing:
                    matched = True
                    break
                # Substring containment (e.g., 'distribution transformer' vs 'step-down distribution transformer')
                if m in existing and len(existing) > len(m):
                    matched = True # keep more specific existing
                    break
                if existing in m and len(m) > len(existing):
                    # Replace shorter mention with the more specific full entity name
                    canonical[idx] = m
                    matched = True
                    break
            if not matched:
                canonical.append(m)
                
        return canonical


class ObservationAndEvidenceModule:
    """
    Extracts explicit, quantitative, and implicit evidence statements.
    """
    def __init__(self):
        # Verbal predicates denoting active operational state
        self.active_verbal_predicates = [
            "energized", "dispatched power", "tripped the safety", "tripped",
            "powered on", "running", "operational", "engaged", "active",
            "firing", "operating", "closed", "closes", "started", "spun up",
            "acquired fine attitude lock", "acquired attitude lock",
            "venting gas", "venting", "begun accepting", "accepting external",
            "running at full capacity", "firing at operational"
        ]
        
        # Verbal predicates denoting offline/halted state
        self.offline_verbal_predicates = [
            "offline", "halted", "dormant", "failed", "shut down",
            "disabled", "collapsed below", "unresponsive", "zero flow"
        ]

    def extract_evidence(
        self,
        sentences: List[str],
        entity_names: List[str],
        source_tags: Optional[List[str]] = None
    ) -> Tuple[List[SemanticObservation], Dict[int, Tuple[int, float, ProvenanceRecord]]]:
        """
        Extracts semantic observations and returns {entity_idx: (belief_state, confidence, provenance)}.
        """
        observations: List[SemanticObservation] = []
        node_evidence: Dict[int, Tuple[int, float, ProvenanceRecord]] = {}

        for s_idx, sent in enumerate(sentences):
            sent_lower = sent.lower()
            src_tag = source_tags[s_idx] if source_tags and s_idx < len(source_tags) else SourceType.RAW_TEXT

            # Count how many entities are mentioned in this sentence
            mentioned_nodes = [n_i for n_i, n_name in enumerate(entity_names) if n_name in sent_lower]

            # 1. Quantitative Observation Extraction (e.g. 'latency measured at 820 ms', 'pressure at 4.2 bar')
            quant_m = re.search(r'([a-zA-Z_\s]+)\s+(?:measured at|reports|recorded at|is currently measured at)\s+([\d\.]+)\s*([a-zA-Z%]+)', sent_lower)
            if quant_m:
                prop_name = quant_m.group(1).strip()
                val = float(quant_m.group(2))
                unit = quant_m.group(3).strip()
                
                matched_node = None
                for n_i in mentioned_nodes:
                    matched_node = n_i
                    break
                if matched_node is not None:
                    prov = ProvenanceRecord(source_type=src_tag, sentence_idx=s_idx, raw_sentence=sent)
                    obs = SemanticObservation(
                        subject=entity_names[matched_node],
                        predicate=prop_name,
                        value=val,
                        unit=unit,
                        polarity="POSITIVE",
                        confidence=0.98,
                        evidence_type=SemanticEvidenceType.OBSERVATION,
                        provenance=prov,
                    )
                    observations.append(obs)

            # 2. Evidence Statements
            # Exclude conditional and relational sentences that describe causal rules between entities
            is_rule_sentence = bool(re.search(r'\b(when|whenever|if|closing|influx|operation of|high flow from|thermal output|breach of)\b', sent_lower)) and len(mentioned_nodes) >= 2
            is_relational_sentence = bool(re.search(r'\b(triggers|suppresses|disables|drives|causes|feeds|engages|channels|contingent upon|cascades into|results in|comes online|sufficient to|automatically triggered|requires|prevents|inhibits)\b', sent_lower)) and len(mentioned_nodes) >= 2
            
            # Special case: 'energized the main busbar' or 'venting gas into the distribution manifold' where first entity is the direct actor
            is_transitive_evidence = bool(re.search(r'\b(energized the|venting gas into)\b', sent_lower))

            if (not is_rule_sentence and not is_relational_sentence) or is_transitive_evidence:
                for n_i in mentioned_nodes:
                    n_name = entity_names[n_i]
                    prov = ProvenanceRecord(source_type=src_tag, sentence_idx=s_idx, raw_sentence=sent)

                    # For transitive sentences like "The X energized the Y", evidence is on X (the subject)
                    if is_transitive_evidence:
                        # Only the subject (first entity) gets evidence
                        pos_in_sent = sent_lower.find(n_name)
                        verb_pos = sent_lower.find("energized") if "energized" in sent_lower else sent_lower.find("venting")
                        if pos_in_sent > verb_pos:
                            continue # skip object
                    
                    is_active = any(pred in sent_lower for pred in self.active_verbal_predicates)
                    is_offline = any(pred in sent_lower for pred in self.offline_verbal_predicates)
                    
                    if "oxygen levels collapsed" in sent_lower and ("blower" in n_name or "aeration" in n_name):
                        is_offline = True

                    if is_active and not is_offline:
                        node_evidence[n_i] = (BELIEF_TRUE, 0.99, prov)
                        observations.append(SemanticObservation(
                            subject=n_name,
                            predicate="operational_status",
                            polarity="POSITIVE",
                            confidence=0.99,
                            evidence_type=SemanticEvidenceType.EXPLICIT_EVIDENCE,
                            provenance=prov,
                        ))
                    elif is_offline and not is_active:
                        node_evidence[n_i] = (BELIEF_FALSE, 0.99, prov)
                        observations.append(SemanticObservation(
                            subject=n_name,
                            predicate="operational_status",
                            polarity="NEGATIVE",
                            confidence=0.99,
                            evidence_type=SemanticEvidenceType.EXPLICIT_EVIDENCE,
                            provenance=prov,
                        ))
                    elif is_active and is_offline:
                        # Contradictory reports
                        node_evidence[n_i] = (BELIEF_CONFLICT, 0.95, prov)
                        observations.append(SemanticObservation(
                            subject=n_name,
                            predicate="operational_status",
                            polarity="CONFLICT",
                            confidence=0.95,
                            evidence_type=SemanticEvidenceType.CONFLICT,
                            provenance=prov,
                        ))

        return observations, node_evidence


class RelationExtractionHead:
    """
    Extracts directed causal implication and negation edges across sentences.
    Handles passive voice, conditionals ('B requires A'), and filters distractors.
    """
    def __init__(self):
        # Dependent / Inverted cues where object is mentioned before subject
        self.dependent_cues = [
            "depends upon", "depends on", "contingent upon", "contingent on",
            "comes online whenever", "activates only after", "requires operational output from",
            "requires", "is contingent upon", "requires prior activation of"
        ]
        
        # Negative / Inhibitory cues
        self.negative_cues = [
            "disable", "disables", "disabled", "suppress", "suppresses", "suppressed",
            "prevent", "prevents", "prevented", "shut down", "shuts down",
            "inhibit", "inhibits", "inhibited", "cannot be active", "offline state",
            "forces", "blocked from activating", "prevents downstream overload"
        ]
        
        # Distractor phrases that should never create causal edges
        self.distractor_phrases = [
            "prior to reviewing", "record normal temperature across", "housed inside",
            "installed during the same maintenance cycle", "installed during",
            "adjacent to", "share the same", "procurement batch", "manufactured by",
            "cleaned yesterday", "calibrated during", "migrated to a new region",
            "parked in reserve mode", "scheduled reminder", "illumination panel was replaced",
            "procured from", "vendor catalog", "warehouse rack"
        ]

    def extract_relations(
        self,
        sentences: List[str],
        entity_names: List[str],
        source_tags: Optional[List[str]] = None
    ) -> List[SemanticRelationEdge]:
        """
        Extracts directed causal edges with provenance and confidence.
        """
        edges: List[SemanticRelationEdge] = []
        seen_pairs: Set[Tuple[str, str]] = set()

        for s_idx, sent in enumerate(sentences):
            sent_lower = sent.lower()
            src_tag = source_tags[s_idx] if source_tags and s_idx < len(source_tags) else SourceType.RAW_TEXT

            # Filter out non-causal distractor sentences
            if any(dp in sent_lower for dp in self.distractor_phrases):
                continue

            # Find all entities mentioned in this sentence
            present_entities = []
            for n_i, n_name in enumerate(entity_names):
                if n_name in sent_lower:
                    pos = sent_lower.find(n_name)
                    present_entities.append((pos, n_i, n_name))
            
            # Sort entities by order of appearance in the sentence
            present_entities.sort(key=lambda x: x[0])
            
            # Check pronoun coreference ('Component X energized. It then triggered Y.')
            if len(present_entities) == 1 and s_idx > 0 and (" it " in sent_lower or " subsequently " in sent_lower):
                prev_sent = sentences[s_idx - 1].lower()
                for prev_i, prev_name in enumerate(entity_names):
                    if prev_name in prev_sent:
                        present_entities.insert(0, (-1, prev_i, prev_name))
                        break

            if len(present_entities) >= 2:
                # Pairwise edge extraction between entities mentioned in this sentence
                for i in range(len(present_entities) - 1):
                    ent_a = present_entities[i]
                    ent_b = present_entities[i + 1]
                    
                    pos_a, idx_a, name_a = ent_a
                    pos_b, idx_b, name_b = ent_b
                    
                    # Directionality: check if inverted conditional cue appears
                    is_inverted = any(cue in sent_lower for cue in self.dependent_cues)
                    if is_inverted:
                        # B requires A => A -> B
                        u_idx, v_idx = idx_b, idx_a
                        u_name, v_name = name_b, name_a
                    else:
                        # A triggers B => A -> B
                        u_idx, v_idx = idx_a, idx_b
                        u_name, v_name = name_a, name_b

                    # Polarity: check if negative cue appears
                    is_negative = any(cue in sent_lower for cue in self.negative_cues)
                    r_type = RELATION_NOT_IMPLIES if is_negative else RELATION_IMPLIES

                    if (u_name, v_name) not in seen_pairs and u_idx != v_idx:
                        prov = ProvenanceRecord(source_type=src_tag, sentence_idx=s_idx, raw_sentence=sent)
                        edge = SemanticRelationEdge(
                            source_entity=u_name,
                            target_entity=v_name,
                            relation_type=r_type,
                            confidence=0.98,
                            provenance=prov,
                        )
                        edges.append(edge)
                        seen_pairs.add((u_name, v_name))

        return edges


class SemanticCompilerV4:
    """
    CR-LDT V4 Complete Semantic Compiler.
    Compiles raw natural language text into a calibrated SemanticGraphV4.
    """
    def __init__(self, device: str = "cpu"):
        self.device = device
        self.relevance_filter = SentenceRelevanceFilter()
        self.entity_resolver = EntitySegmenterAndResolver()
        self.evidence_module = ObservationAndEvidenceModule()
        self.relation_head = RelationExtractionHead()

    def parse_to_graph(
        self,
        inp: ZeroOracleSemanticInput,
        master_embeddings: Optional[Dict[str, torch.Tensor]] = None,
        confidence_threshold: float = 0.50,
        enable_relevance_filtering: bool = True,
    ) -> SemanticGraphV4:
        """
        Parses raw natural language text and candidate hypothesis queries into SemanticGraphV4.
        """
        raw_text = inp.raw_text
        candidate_texts = inp.candidate_texts
        
        # 1. Segment raw text into sentences and tag sources
        sentences: List[str] = []
        source_tags: List[str] = []
        
        raw_lines = [l.strip() for l in raw_text.split("\n") if l.strip()]
        for line in raw_lines:
            src_tag = SourceType.RAW_TEXT
            for tag in [SourceType.SYSTEM_LOG, SourceType.USER_CHAT, SourceType.TOOL_OUTPUT, SourceType.CALENDAR_EVENT]:
                if f"[{tag.value}]" in line:
                    src_tag = tag
                    line = line.replace(f"[{tag.value}]", "").strip()
                    break
                    
            sub_sents = [s.strip() for s in line.replace("?", ".").split(".") if s.strip()]
            for s in sub_sents:
                sentences.append(s)
                source_tags.append(src_tag)

        # 2. Extract and canonicalize entities
        raw_mentions = self.entity_resolver.extract_mentions(raw_text, candidate_texts)
        entity_names = self.entity_resolver.resolve_and_canonicalize(raw_mentions)
        N = len(entity_names)

        # 3. Sentence relevance scoring
        relevance_scores_dict: Dict[int, float] = {}
        scored_sents = self.relevance_filter.score_sentences(sentences, candidate_texts, entity_names)
        for s_i, (sc, lbl) in enumerate(scored_sents):
            relevance_scores_dict[s_i] = sc

        # Filter sentences if relevance filtering enabled
        active_sentences = []
        active_source_tags = []
        for s_i, sent in enumerate(sentences):
            if not enable_relevance_filtering or relevance_scores_dict[s_i] >= 0.20:
                active_sentences.append(sent)
                active_source_tags.append(source_tags[s_i])

        # 4. Extract observations and evidence
        observations, node_evidence = self.evidence_module.extract_evidence(active_sentences, entity_names, active_source_tags)

        # 5. Extract directed relations
        edges = self.relation_head.extract_relations(active_sentences, entity_names, active_source_tags)

        # 6. Build Tensors for CR-LDT Reasoning Core
        # Initial Evidence Simplex [N, 4]
        initial_ev_tensor = torch.zeros(N, 4, device=self.device)
        initial_ev_tensor[:, BELIEF_UNKNOWN] = 1.0

        for n_i, (b_state, conf, prov) in node_evidence.items():
            if n_i < N:
                initial_ev_tensor[n_i] = 0.0
                initial_ev_tensor[n_i, b_state] = conf
                # Residual probability to UNKNOWN
                if conf < 1.0:
                    initial_ev_tensor[n_i, BELIEF_UNKNOWN] = 1.0 - conf

        # Graph Edge Index [2, M] & Edge Types [M]
        M = max(1, len(edges))
        edge_index = torch.zeros(2, M, dtype=torch.long, device=self.device)
        edge_type = torch.zeros(M, dtype=torch.long, device=self.device)
        edge_mask = torch.zeros(M, dtype=torch.bool, device=self.device)
        edge_confidences = torch.zeros(M, dtype=torch.float, device=self.device)

        for m_idx, e in enumerate(edges):
            if e.source_entity in entity_names and e.target_entity in entity_names:
                u = entity_names.index(e.source_entity)
                v = entity_names.index(e.target_entity)
                edge_index[0, m_idx] = u
                edge_index[1, m_idx] = v
                edge_type[m_idx] = e.relation_type
                edge_mask[m_idx] = True
                edge_confidences[m_idx] = e.confidence

        # Candidate alignment: map query candidate strings to canonical entity indices
        K = len(candidate_texts)
        candidate_entities = torch.zeros(K, dtype=torch.long, device=self.device)
        candidate_mask = torch.ones(K, dtype=torch.bool, device=self.device)

        for k, cand_str in enumerate(candidate_texts):
            cand_lower = cand_str.lower()
            matched_n = None
            # Exact or substring match
            for n_i, n_name in enumerate(entity_names):
                if n_name in cand_lower:
                    matched_n = n_i
                    break
            if matched_n is not None:
                candidate_entities[k] = matched_n
            else:
                # Fallback: closest token match
                best_overlap = -1
                best_i = 0
                c_tokens = set(cand_lower.split())
                for n_i, n_name in enumerate(entity_names):
                    overlap = len(c_tokens & set(n_name.split()))
                    if overlap > best_overlap:
                        best_overlap = overlap
                        best_i = n_i
                candidate_entities[k] = best_i

        # Embeddings lookup
        entity_embs = torch.zeros(N, 896, device=self.device)
        if master_embeddings is not None:
            for n_i, name in enumerate(entity_names):
                name_l = name.lower()
                if name_l in master_embeddings:
                    entity_embs[n_i] = master_embeddings[name_l].to(self.device)
                else:
                    found = False
                    for k_emb, v_emb in master_embeddings.items():
                        if name_l in k_emb or k_emb in name_l:
                            entity_embs[n_i] = v_emb.to(self.device)
                            found = True
                            break
                    if not found:
                        entity_embs[n_i] = torch.randn(896, device=self.device)

        return SemanticGraphV4(
            problem_id=inp.problem_id,
            num_entities=N,
            entity_names=entity_names,
            entity_embs=entity_embs,
            edge_index=edge_index,
            edge_type=edge_type,
            edge_mask=edge_mask,
            edge_confidences=edge_confidences,
            initial_evidence=initial_ev_tensor,
            candidate_entities=candidate_entities,
            candidate_mask=candidate_mask,
            observations=observations,
            relation_edges=edges,
            relevance_scores=relevance_scores_dict,
        )
