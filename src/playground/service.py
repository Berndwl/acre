"""
Model Lifecycle and Reasoning Service for CR-LDT V4.1 Playground.
"""

from __future__ import annotations
import os
import sys
import json
from typing import Dict, Any, Optional, List, Tuple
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
from src.models.semantic_compiler_v4 import SemanticCompilerV4
from src.models.qwen_reasoner_v41 import QwenV41SemanticReasoner
from src.playground.schemas import (
    CompileRequest,
    CompileResponse,
    ReasonRequest,
    ReasonResponse,
    SolveRequest,
    SolveResponse,
    BeliefItem,
    EntityItem,
    EvidenceItem,
    RuleItem,
)
from src.playground.parser import parse_natural_language, RULE_FORMULAS
from src.playground.proofs import build_proof_trees, build_debug_trace, STATE_NAMES

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

STATE_MAP = {
    "UNKNOWN": BELIEF_UNKNOWN,
    "TRUE": BELIEF_TRUE,
    "FALSE": BELIEF_FALSE,
    "CONFLICT": BELIEF_CONFLICT,
}


class PlaygroundService:
    """Singleton service managing model lifecycle and execution."""

    def __init__(self):
        device = "cpu"
        if torch.cuda.is_available():
            try:
                _t = torch.zeros(1, device="cuda")
                device = "cuda"
            except Exception:
                device = "cpu"
        self.device = device
        self.compiler: Optional[SemanticCompilerV4] = None
        self.reasoner: Optional[QwenV41SemanticReasoner] = None
        self.master_embeddings: Dict[str, torch.Tensor] = {}
        self.initialized = False

    def initialize(self):
        """Loads models, weights, and caches once on startup."""
        if self.initialized:
            return

        print(f"[PlaygroundService] Initializing models on {self.device}...")

        # 1. Load Pre-cached Qwen entity embeddings
        cache_dir = os.path.join(ROOT_DIR, "data", "qwen_cache")
        if os.path.exists(cache_dir):
            for fname in ["train_cached.pt", "test_id.pt", "test_template_ood", "test_domain_ood.pt", "novel_entities.pt"]:
                fpath = os.path.join(cache_dir, fname)
                if os.path.exists(fpath):
                    try:
                        data = torch.load(fpath, weights_only=False, map_location="cpu")
                        if isinstance(data, list):
                            for p in data:
                                if "entity_texts" in p and "entity_embs" in p:
                                    for name, emb in zip(p["entity_texts"], p["entity_embs"]):
                                        self.master_embeddings[name.lower()] = emb.cpu()
                        elif isinstance(data, dict):
                            for name, emb in data.items():
                                if isinstance(emb, torch.Tensor):
                                    self.master_embeddings[name.lower()] = emb.cpu()
                    except Exception as e:
                        print(f"[PlaygroundService] Warning loading cache {fname}: {e}")

        print(f"[PlaygroundService] Loaded {len(self.master_embeddings)} pre-cached entity embeddings.")

        # 2. Instantiate SemanticCompilerV4
        self.compiler = SemanticCompilerV4(device=self.device)

        # 3. Instantiate QwenV41SemanticReasoner
        self.reasoner = QwenV41SemanticReasoner(
            qwen_dim=896,
            reason_dim=64,
            num_recurrent_steps=4,
            conflict_policy="evidence_preserving",
            gate_mode="hard",
        ).to(self.device)

        # 4. Load weights from V4 checkpoint
        ckpt_path = os.path.join(ROOT_DIR, "results", "cr_ldt_v4_semantic_grounding", "crldt_v4_checkpoint.pt")
        if os.path.exists(ckpt_path):
            ckpt = torch.load(ckpt_path, map_location=self.device)
            # Load entity projection weights
            self.reasoner.entity_proj.load_state_dict({
                k.replace("entity_proj.", ""): v for k, v in ckpt.items() if k.startswith("entity_proj.")
            }, strict=False)

            # Load reasoning core weights
            core_ckpt = {k.replace("reasoning_core.", ""): v for k, v in ckpt.items() if k.startswith("reasoning_core.")}
            filtered_core = {}
            for k, v in core_ckpt.items():
                if k in self.reasoner.reasoning_core.state_dict():
                    if self.reasoner.reasoning_core.state_dict()[k].shape == v.shape:
                        filtered_core[k] = v
            self.reasoner.reasoning_core.load_state_dict(filtered_core, strict=False)
            print(f"[PlaygroundService] Successfully loaded checkpoint weights from {ckpt_path}.")
        else:
            print(f"[PlaygroundService] Warning: Checkpoint {ckpt_path} not found. Running with initialized weights.")

        self.reasoner.eval()
        self.initialized = True
        print("[PlaygroundService] Initialization complete.")

    def compile(self, request: CompileRequest) -> CompileResponse:
        """Parses natural language text into a SemanticGraph."""
        return parse_natural_language(
            text=request.text,
            candidates=request.candidates,
            compiler_v4=self.compiler,
            master_embeddings=self.master_embeddings,
        )

    def reason(self, request: ReasonRequest) -> ReasonResponse:
        """Executes CR-LDT V4.1 recurrent deduction over a semantic graph."""
        if not self.initialized:
            self.initialize()

        # 1. Normalize Entity List
        raw_entities = request.entities
        entity_names: List[str] = []
        name_to_idx: Dict[str, int] = {}

        for item in raw_entities:
            name = item.name if isinstance(item, EntityItem) else str(item).strip()
            if name not in name_to_idx:
                idx = len(entity_names)
                entity_names.append(name)
                name_to_idx[name] = idx

        N = len(entity_names)
        if N == 0:
            return ReasonResponse(
                beliefs=[],
                iterations=0,
                fixedPointReached=True,
                proofs=[],
                trace=[] if request.includeTrace else None,
            )

        # 2. Build Initial Evidence Tensor [1, N, 4]
        init_ev_tensor = torch.zeros(1, N, 4, device=self.device)
        init_ev_tensor[0, :, BELIEF_UNKNOWN] = 1.0
        init_evidence_dict: Dict[int, Tuple[str, str]] = {}

        for ev in request.evidence:
            ent_name = ev.entity.strip()
            if ent_name in name_to_idx:
                idx = name_to_idx[ent_name]
                st_code = STATE_MAP.get(ev.state.upper(), BELIEF_UNKNOWN)
                init_ev_tensor[0, idx] = 0.0
                init_ev_tensor[0, idx, st_code] = ev.confidence
                init_evidence_dict[idx] = (ev.state.upper(), ev.source or "Initial statement")

        # 3. Build Graph Edge Tensors [1, 2, M], [1, M]
        rules = request.rules
        M = max(1, len(rules))
        edge_idx = torch.zeros(1, 2, M, dtype=torch.long, device=self.device)
        edge_t = torch.zeros(1, M, dtype=torch.long, device=self.device)
        edge_m = torch.zeros(1, M, dtype=torch.bool, device=self.device)

        normalized_rules: List[RuleItem] = []
        for m_i, r in enumerate(rules):
            u_name = r.source.strip()
            v_name = r.target.strip()
            # If entity not in graph, register it
            if u_name not in name_to_idx:
                u_id = len(entity_names)
                entity_names.append(u_name)
                name_to_idx[u_name] = u_id
            else:
                u_id = name_to_idx[u_name]

            if v_name not in name_to_idx:
                v_id = len(entity_names)
                entity_names.append(v_name)
                name_to_idx[v_name] = v_id
            else:
                v_id = name_to_idx[v_name]

            rtype = r.rule_type
            edge_idx[0, 0, m_i] = u_id
            edge_idx[0, 1, m_i] = v_id
            edge_t[0, m_i] = rtype
            edge_m[0, m_i] = True

            formula = r.formula or RULE_FORMULAS.get(rtype, "{src} -> {dst}").format(src=u_name, dst=v_name)
            normalized_rules.append(RuleItem(
                source=u_name,
                source_id=u_id,
                target=v_name,
                target_id=v_id,
                rule_type=rtype,
                formula=formula,
                confidence=r.confidence,
                text=r.text,
            ))

        # Re-check N in case new entities appeared in rules
        N = len(entity_names)
        if init_ev_tensor.shape[1] < N:
            new_ev = torch.zeros(1, N, 4, device=self.device)
            new_ev[0, :, BELIEF_UNKNOWN] = 1.0
            new_ev[0, :init_ev_tensor.shape[1]] = init_ev_tensor[0]
            init_ev_tensor = new_ev

        cands = torch.tensor([list(range(N))], device=self.device)
        cmask = torch.ones(1, N, dtype=torch.bool, device=self.device)
        h_init = torch.randn(1, N, 64, device=self.device)

        # 4. Execute CR-LDT V4.1 Recurrent Reasoning
        with torch.no_grad():
            out = self.reasoner.reasoning_core(
                entity_embeddings=h_init,
                edge_index=edge_idx,
                edge_type=edge_t,
                edge_mask=edge_m,
                initial_evidence=init_ev_tensor,
                candidate_entities=cands,
                candidate_mask=cmask,
                num_steps=request.steps,
                record_trace=True,
            )

        traj_probs = out["trajectory_belief_probs"][0]  # [T+1, N, 4]
        T_plus_1 = traj_probs.shape[0]

        # 5. Extract Final Beliefs & Detect Convergence
        final_b_int = [int(traj_probs[-1, i].argmax()) for i in range(N)]
        final_b_str = [STATE_NAMES[st] for st in final_b_int]

        # Find first step where state matched final state
        conv_iteration = T_plus_1 - 1
        for t in range(T_plus_1 - 1, -1, -1):
            t_beliefs = [int(traj_probs[t, i].argmax()) for i in range(N)]
            if t_beliefs == final_b_int:
                conv_iteration = t
            else:
                break

        # Fixed point reached if last two steps match
        fixed_point_reached = True
        if T_plus_1 > 1:
            p_prev = [int(traj_probs[-2, i].argmax()) for i in range(N)]
            fixed_point_reached = (p_prev == final_b_int)

        # 6. Track Firing Edges and First Derived Steps for Proof Reconstruction
        first_derived_step: Dict[int, int] = {}
        for i in range(N):
            if i in init_evidence_dict:
                first_derived_step[i] = 0
            else:
                for t in range(1, T_plus_1):
                    if int(traj_probs[t, i].argmax()) != BELIEF_UNKNOWN:
                        first_derived_step[i] = t
                        break

        firing_edges: Dict[int, Tuple[int, int, str, int]] = {}
        firing_traces = out.get("firing_traces", [])
        for rec in firing_traces:
            if rec.get("fired", False) or rec.get("gate", 0.0) > 0.5:
                v = rec["target"]
                u = rec["source"]
                r_type = rec["rule_type"]
                step_t = rec["step_t"]
                # Only record as causal producer if it matches or precedes the derivation
                if v not in firing_edges or step_t <= first_derived_step.get(v, step_t):
                    u_n = entity_names[u] if u < len(entity_names) else f"Node_{u}"
                    v_n = entity_names[v] if v < len(entity_names) else f"Node_{v}"
                    form = RULE_FORMULAS.get(r_type, "{src} -> {dst}").format(src=u_n, dst=v_n)
                    firing_edges[v] = (u, r_type, form, step_t)

        proofs = build_proof_trees(
            entity_names=entity_names,
            initial_evidence=init_evidence_dict,
            final_beliefs=final_b_str,
            first_derived_step=first_derived_step,
            firing_edges=firing_edges,
        )

        trace_data = None
        if request.includeTrace:
            trace_data = build_debug_trace(
                entity_names=entity_names,
                rules=normalized_rules,
                trajectory_beliefs=traj_probs,
                firing_traces=firing_traces,
            )

        # Build Belief Items
        beliefs_out: List[BeliefItem] = []
        for i in range(N):
            viab = float(out["final_viability"][0, i].item()) if i < out["final_viability"].shape[1] else 0.0
            probs = {STATE_NAMES[k]: round(float(traj_probs[-1, i, k].item()), 4) for k in range(4)}
            beliefs_out.append(BeliefItem(
                entity=entity_names[i],
                entity_id=i,
                state=final_b_str[i],
                viability=round(viab, 4),
                isEvidence=(i in init_evidence_dict),
                probabilities=probs,
            ))

        return ReasonResponse(
            beliefs=beliefs_out,
            iterations=conv_iteration,
            fixedPointReached=fixed_point_reached,
            proofs=proofs,
            trace=trace_data,
        )

    def solve(self, request: SolveRequest) -> SolveResponse:
        """End-to-end pipeline: natural language -> compile -> reason -> result."""
        graph_resp = self.compile(CompileRequest(text=request.text, candidates=request.candidates))
        reason_resp = self.reason(ReasonRequest(
            entities=[e.name for e in graph_resp.entities],
            evidence=graph_resp.evidence,
            rules=graph_resp.rules,
            steps=request.steps,
            includeTrace=request.includeTrace,
        ))

        return SolveResponse(
            graph=graph_resp,
            beliefs=reason_resp.beliefs,
            iterations=reason_resp.iterations,
            fixedPointReached=reason_resp.fixedPointReached,
            proofs=reason_resp.proofs,
            trace=reason_resp.trace,
        )


# Global singleton instance
playground_service = PlaygroundService()
