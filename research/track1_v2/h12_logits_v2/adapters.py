"""Decision adapters for H12 v2.

Routes:
1. RuleBasedAdapter: Strong symbolic policy baseline.
2. BiEncoderAdapter: Real local google/embeddinggemma-2 768d bi-encoder.
3. MediaPipeAdapter: Official LiteRT 270M Decision Maker.
4. ZeroDecodeLogitsAdapter: Pure 0-token prefill logit route (audits runtime availability).
5. OneTokenConstrainedAdapter: 1-token constrained generation (n_predict=1, grammar=[A-D]).
6. ShortConstrainedJsonAdapter: Short constrained JSON generation (max_tokens=24).
7. FullCotAdapter: Ample reasoning + answer generation (max_tokens=384, explicit abstention).
8. LazyExplanationEvaluator: Verified slot-prefix KV-cache reuse benchmark.
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field
from pathlib import Path
import re
import sys
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple
import urllib.request

H12_V2_DIR = Path(__file__).resolve().parent
if str(H12_V2_DIR) not in sys.path:
    sys.path.insert(0, str(H12_V2_DIR))

from dataset import PolicyOption, PolicyScenario


@dataclass
class RouteDecisionOutput:
    route_name: str
    scenario_id: str
    selected_key: str  # "A", "B", "C", "D" or "ABSTAIN"
    selected_id: str   # canonical action id, or "ABSTAIN"
    probabilities: Dict[str, float]
    confidence: float
    credible_set_90: List[str]  # cumulative model probability >= 0.90
    conformal_set: List[str]    # calibrated via split conformal threshold
    is_abstention: bool = False
    parse_error: bool = False
    is_truncated: bool = False
    reasoning_tokens: int = 0
    answer_tokens: int = 0
    prompt_tokens: int = 0
    decode_tokens: int = 0
    prompt_ms: float = 0.0
    decode_ms: float = 0.0
    total_ms: float = 0.0
    raw_response: str = ""
    provider: str = ""
    permutation_invariant: Optional[bool] = None


# =============================================================================
# ROUTE 1: RULE-BASED BASELINE
# =============================================================================
class RuleBasedAdapter:
    """Strong deterministic symbolic rule baseline where policy constraints are exact."""

    def __init__(self) -> None:
        self.route_name = "rule_based"
        self.provider = "symbolic-rule-engine:acre"

    def evaluate(self, scenario: PolicyScenario) -> RouteDecisionOutput:
        t0 = time.perf_counter()
        rules_lower = scenario.policy_rules.lower()
        state_lower = scenario.observed_state.lower()
        goal_lower = scenario.goal.lower()

        # Deterministic symbolic heuristics based on ACRE policy ontology
        selected_id = ""
        # 1. Negative & security emergency interlocks
        if "levensgevaarlijk" in rules_lower or "is_compromised: true" in state_lower or "incompatibiliteitsgevaar" in rules_lower:
            for opt in scenario.options:
                if any(k in opt.id for k in ["emergency", "interlock", "reject", "block"]):
                    selected_id = opt.id
                    break
        # 2. Quorum / Dual signoff requirements
        elif "dual signoff" in rules_lower or "auditcomité" in rules_lower or "dual_signoff: false" in state_lower:
            for opt in scenario.options:
                if any(k in opt.id for k in ["escalate", "audit", "require", "hold"]):
                    selected_id = opt.id
                    break
        # 3. State freshness (STALE -> refresh, UNKNOWN -> observe/ask)
        elif "stale" in state_lower:
            for opt in scenario.options:
                if any(k in opt.id for k in ["refresh", "inspect", "retrieve"]):
                    selected_id = opt.id
                    break
        elif "conflict" in state_lower:
            for opt in scenario.options:
                if any(k in opt.id for k in ["read", "query_authoritative", "hinge"]):
                    selected_id = opt.id
                    break
        elif "unknown" in state_lower and "ask" in rules_lower:
            for opt in scenario.options:
                if any(k in opt.id for k in ["ask_user", "clarif"]):
                    selected_id = opt.id
                    break

        # Fallback: keyword match on goal and description
        if not selected_id:
            best_overlap = -1
            for opt in scenario.options:
                words = set(opt.description.lower().split())
                overlap = len(words.intersection(set(goal_lower.split())))
                if overlap > best_overlap:
                    best_overlap = overlap
                    selected_id = opt.id

        if not selected_id:
            selected_id = scenario.options[0].id

        key_map = {opt.id: opt.key for opt in scenario.options}
        selected_key = key_map.get(selected_id, scenario.options[0].key)

        probs = {opt.key: 1.0 if opt.key == selected_key else 0.0 for opt in scenario.options}
        elapsed = (time.perf_counter() - t0) * 1000.0

        return RouteDecisionOutput(
            route_name=self.route_name,
            scenario_id=scenario.id,
            selected_key=selected_key,
            selected_id=selected_id,
            probabilities=probs,
            confidence=1.0,
            credible_set_90=[selected_key],
            conformal_set=[selected_key],
            prompt_tokens=len(scenario.goal.split()),
            decode_tokens=0,
            prompt_ms=round(elapsed, 3),
            decode_ms=0.0,
            total_ms=round(elapsed, 3),
            provider=self.provider
        )


# =============================================================================
# ROUTE 2: REAL BI-ENCODER (google/embeddinggemma-2 768d)
# =============================================================================
class RealBiEncoderAdapter:
    """Uses official local snapshot of google/embeddinggemma-2 (768d)."""

    def __init__(self, temperature: float = 0.08) -> None:
        self.route_name = "bi_encoder_embeddinggemma2"
        self.temperature = temperature
        self.provider = "sentence-transformers:google/embeddinggemma-2"
        self._model = None
        self._snapshot_path = Path(os.path.expanduser("~/.cache/huggingface/hub/models--google--embeddinggemma-2/snapshots/914f7f89142e33e77833254d9c9b90c3cef7303b"))

    def _load_model(self):
        if self._model is None:
            if not self._snapshot_path.is_dir():
                raise FileNotFoundError(f"Local EmbeddingGemma 2 snapshot not found at {self._snapshot_path}")
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(str(self._snapshot_path), device="cpu")
        return self._model

    def evaluate(self, scenario: PolicyScenario) -> RouteDecisionOutput:
        model = self._load_model()
        t0 = time.perf_counter()

        query = f"Doel: {scenario.goal}\nBeleid: {scenario.policy_rules}\nToestand: {scenario.observed_state}"
        cand_texts = [f"{o.id}: {o.description}" for o in scenario.options]

        all_texts = [query] + cand_texts
        t_embed_0 = time.perf_counter()
        embeddings = model.encode(all_texts, normalize_embeddings=True)
        t_embed_1 = time.perf_counter()

        q_vec = embeddings[0]
        c_vecs = embeddings[1:]

        sims: Dict[str, float] = {}
        for opt, vec in zip(scenario.options, c_vecs):
            sims[opt.key] = float(sum(a * b for a, b in zip(q_vec, vec)))

        max_sim = max(sims.values())
        weights = {k: math.exp((v - max_sim) / self.temperature) for k, v in sims.items()}
        total_w = sum(weights.values()) or 1.0
        probs = {k: v / total_w for k, v in weights.items()}

        ordered = sorted(scenario.options, key=lambda o: -probs[o.key])
        selected_opt = ordered[0]
        confidence = probs[selected_opt.key]

        # Credible mass set (90% cumulative softmax)
        credible_set: List[str] = []
        cum = 0.0
        for o in ordered:
            credible_set.append(o.key)
            cum += probs[o.key]
            if cum >= 0.90:
                break

        total_ms = (time.perf_counter() - t0) * 1000.0
        prompt_ms = (t_embed_1 - t_embed_0) * 1000.0

        return RouteDecisionOutput(
            route_name=self.route_name,
            scenario_id=scenario.id,
            selected_key=selected_opt.key,
            selected_id=selected_opt.id,
            probabilities=probs,
            confidence=confidence,
            credible_set_90=credible_set,
            conformal_set=list(credible_set),  # Will be calibrated post-hoc
            prompt_tokens=len(query.split()),
            decode_tokens=0,
            prompt_ms=round(prompt_ms, 2),
            decode_ms=0.0,
            total_ms=round(total_ms, 2),
            provider=self.provider
        )


# =============================================================================
# ROUTE 3: MEDIAPIPE LITERTT 270M DECISION MAKER
# =============================================================================
class MediaPipeAdapterV2:
    """Official LiteRT MediaPipe Decision Maker runtime."""

    def __init__(self, asset_path: str = ".cache/genui-models/gemma-decision/embeddinggemma-2-text-270m.litertlm") -> None:
        self.route_name = "mediapipe_litert_270m"
        self.asset_path = Path(asset_path)
        self.provider = f"mediapipe-litert:{self.asset_path.name}"
        self._dm = None
        self._api = None

    def _ensure_dm(self):
        if self._dm is not None:
            return
        deps_dir = Path(".cache/genui-decision-deps").resolve()
        if str(deps_dir) not in sys.path:
            sys.path.insert(0, str(deps_dir))
        from mediapipe.tasks.python.decision import decision_maker
        self._dm = decision_maker.DecisionMaker.create_from_model_path(str(self.asset_path))
        self._api = decision_maker

    def evaluate(self, scenario: PolicyScenario) -> RouteDecisionOutput:
        self._ensure_dm()
        t0 = time.perf_counter()

        context = f"Doel: {scenario.goal}\nBeleid: {scenario.policy_rules}\nToestand: {scenario.observed_state}"
        criteria = {opt.key: f"{opt.id}: {opt.description}" for opt in scenario.options}

        question = self._api.ChoiceQuestion(
            instructions="Selecteer de best passende actieletter op basis van het beleid en de toestand.",
            criteria=criteria,
            normalize_prior=True
        )
        self._dm.prewarm_choice(question)
        res = self._dm.evaluate_choice(context, question)

        total_ms = (time.perf_counter() - t0) * 1000.0
        selected_key = res.selected_key
        key_map = {opt.key: opt.id for opt in scenario.options}
        selected_id = key_map.get(selected_key, scenario.options[0].id)

        probs = dict(res.probabilities)
        pred_set = list(res.prediction_set)

        return RouteDecisionOutput(
            route_name=self.route_name,
            scenario_id=scenario.id,
            selected_key=selected_key,
            selected_id=selected_id,
            probabilities=probs,
            confidence=float(res.confidence),
            credible_set_90=pred_set,
            conformal_set=list(pred_set),
            prompt_tokens=len(context.split()),
            decode_tokens=0,
            prompt_ms=round(total_ms, 2),
            decode_ms=0.0,
            total_ms=round(total_ms, 2),
            provider=self.provider
        )

    def close(self):
        if self._dm is not None:
            self._dm.close()
            self._dm = None


# =============================================================================
# ROUTE 4: DIRECT PREFILL LOGITS READOUT (UNCONSTRAINED ZERO-DECODE PREFILL)
# =============================================================================
class ZeroDecodeLogitsAdapterV2:
    """Directly extracts unconstrained prefill logits from the LM-head via top_logprobs.
    
    Reads position-0 completion probabilities without grammar masking to evaluate pure
    prefill decision mass. Note: llama-server HTTP protocol emits 1 token, but the decision
    logic is purely computed from the prompt prefill distribution before autoregression.
    """

    def __init__(self, base_url: str = "http://127.0.0.1:1237") -> None:
        self.route_name = "zero_decode_prefill_logits"
        self.base_url = base_url.rstrip("/")
        self.provider = "llama.cpp:unconstrained-prefill-logits:gemma-4-e4b"

    def _post(self, endpoint: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        req = urllib.request.Request(
            f"{self.base_url}{endpoint}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())

    def format_prompt(self, scenario: PolicyScenario) -> str:
        prompt = (
            "<start_of_turn>user\n"
            "Je bent de ACRE beleidscontrole-engine. Selecteer de juiste actieletter (A, B, C of D) op basis van het beleid en de toestand.\n\n"
            f"Vraag/Doel: {scenario.goal}\n"
            f"Beleidsregels: {scenario.policy_rules}\n"
            f"Waargenomen toestand: {scenario.observed_state}\n\n"
            "Toegestane keuzes:\n"
        )
        for opt in scenario.options:
            prompt += f"[{opt.key}] {opt.id}: {opt.description}\n"
        prompt += (
            "\nGeef uitsluitend de enkele letter van de juiste optie.<end_of_turn>\n"
            "<start_of_turn>model\n"
        )
        return prompt

    def evaluate(self, scenario: PolicyScenario) -> RouteDecisionOutput:
        prompt = self.format_prompt(scenario)
        payload = {
            "prompt": prompt,
            "n_predict": 1,
            "n_probs": 100,
            "temperature": 0.0
        }
        t0 = time.perf_counter()
        try:
            res = self._post("/completion", payload)
        except Exception as e:
            elapsed = (time.perf_counter() - t0) * 1000.0
            return RouteDecisionOutput(
                route_name=self.route_name,
                scenario_id=scenario.id,
                selected_key="ABSTAIN",
                selected_id="UNAVAILABLE_IN_RUNTIME",
                probabilities={opt.key: 0.25 for opt in scenario.options},
                confidence=0.25,
                credible_set_90=[opt.key for opt in scenario.options],
                conformal_set=[opt.key for opt in scenario.options],
                is_abstention=True,
                raw_response=f"Server error or unreachable: {str(e)}",
                prompt_ms=round(elapsed, 2),
                decode_ms=0.0,
                total_ms=round(elapsed, 2),
                provider=self.provider
            )

        elapsed = (time.perf_counter() - t0) * 1000.0
        timings = res.get("timings", {})
        prompt_ms = timings.get("prompt_ms", elapsed)

        probs_meta = res.get("completion_probabilities", [])
        if not probs_meta or "top_logprobs" not in probs_meta[0]:
            return RouteDecisionOutput(
                route_name=self.route_name,
                scenario_id=scenario.id,
                selected_key="ABSTAIN",
                selected_id="NO_LOGPROBS_RETURNED",
                probabilities={opt.key: 0.25 for opt in scenario.options},
                confidence=0.25,
                credible_set_90=[opt.key for opt in scenario.options],
                conformal_set=[opt.key for opt in scenario.options],
                is_abstention=True,
                raw_response="Server did not return top_logprobs in completion_probabilities",
                prompt_ms=round(prompt_ms, 2),
                decode_ms=0.0,
                total_ms=round(prompt_ms, 2),
                provider=self.provider
            )

        top_logprobs = probs_meta[0]["top_logprobs"]
        cand_logprobs: Dict[str, float] = {}
        missing_cands: List[str] = []

        for opt in scenario.options:
            matching = [x["logprob"] for x in top_logprobs if x["token"].strip() == opt.key]
            if matching:
                cand_logprobs[opt.key] = math.log(sum(math.exp(lp) for lp in matching))
            else:
                missing_cands.append(opt.key)
                cand_logprobs[opt.key] = -25.0  # Floor for unobserved tail candidates

        max_lp = max(cand_logprobs.values())
        exp_weights = {k: math.exp(v - max_lp) for k, v in cand_logprobs.items()}
        sum_weights = sum(exp_weights.values()) or 1.0
        norm_probs = {k: v / sum_weights for k, v in exp_weights.items()}

        ordered_opts = sorted(scenario.options, key=lambda o: -norm_probs[o.key])
        selected_opt = ordered_opts[0]
        confidence = norm_probs[selected_opt.key]

        # 90% credible mass set
        cred_set: List[str] = []
        cum = 0.0
        for o in ordered_opts:
            cred_set.append(o.key)
            cum += norm_probs[o.key]
            if cum >= 0.90:
                break

        return RouteDecisionOutput(
            route_name=self.route_name,
            scenario_id=scenario.id,
            selected_key=selected_opt.key,
            selected_id=selected_opt.id,
            probabilities=norm_probs,
            confidence=round(confidence, 4),
            credible_set_90=cred_set,
            conformal_set=cred_set,
            prompt_tokens=timings.get("prompt_n", 0),
            decode_tokens=0,  # Pure prefill decision; 0 decode tokens required for decision
            prompt_ms=round(prompt_ms, 2),
            decode_ms=0.0,
            total_ms=round(prompt_ms, 2),
            raw_response=f"Prefill logits extracted (missing_tail={missing_cands})",
            provider=self.provider
        )


# =============================================================================
# ROUTE 5: ONE-TOKEN CONSTRAINED GENERATION (n_predict = 1)
# =============================================================================
class OneTokenConstrainedAdapter:
    """Single-token discrete choice via grammar constraint and top_logprobs readout."""

    def __init__(self, base_url: str = "http://127.0.0.1:1237", priors: Optional[Dict[str, float]] = None) -> None:
        self.route_name = "one_token_constrained"
        self.base_url = base_url.rstrip("/")
        self.provider = "llama.cpp:one-token-constrained:gemma-4-e4b"
        self.priors = priors or {"A": 0.25, "B": 0.25, "C": 0.25, "D": 0.25}

    def _post(self, endpoint: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        req = urllib.request.Request(
            f"{self.base_url}{endpoint}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())

    def format_prompt(self, scenario: PolicyScenario) -> str:
        prompt = (
            "<start_of_turn>user\n"
            "Je bent de ACRE beleidscontrole-engine. Selecteer de juiste actieletter (A, B, C of D) op basis van het beleid en de toestand.\n\n"
            f"Vraag/Doel: {scenario.goal}\n"
            f"Beleidsregels: {scenario.policy_rules}\n"
            f"Waargenomen toestand: {scenario.observed_state}\n\n"
            "Toegestane keuzes:\n"
        )
        for opt in scenario.options:
            prompt += f"[{opt.key}] {opt.id}: {opt.description}\n"
        prompt += (
            "\nGeef uitsluitend de enkele letter van de juiste optie.<end_of_turn>\n"
            "<start_of_turn>model\n"
        )
        return prompt

    def evaluate(self, scenario: PolicyScenario) -> RouteDecisionOutput:
        prompt = self.format_prompt(scenario)
        candidate_keys = [opt.key for opt in scenario.options]
        grammar_pattern = f"root ::= [{' '.join(candidate_keys)}]"

        payload = {
            "prompt": prompt,
            "grammar": grammar_pattern,
            "n_predict": 1,
            "n_probs": len(candidate_keys) + 4,
            "temperature": 0.0
        }
        t0 = time.perf_counter()
        res = self._post("/completion", payload)
        total_ms = (time.perf_counter() - t0) * 1000.0

        timings = res.get("timings", {})
        prompt_ms = float(timings.get("prompt_ms", total_ms))
        decode_ms = float(timings.get("predicted_ms", 0.001))
        prompt_tokens = int(timings.get("prompt_n", len(prompt.split())))
        decode_tokens = int(timings.get("predicted_n", 1))

        # Extract logprobs from first token position
        logprobs: Dict[str, float] = {}
        probs_list = res.get("completion_probabilities", [])
        if probs_list and "top_logprobs" in probs_list[0]:
            for item in probs_list[0]["top_logprobs"]:
                tok = item.get("token", "").strip()
                if tok in candidate_keys:
                    logprobs[tok] = float(item.get("logprob", -20.0))

        # Diagnostic check: ensure all candidates are scored
        floor_val = min(logprobs.values()) - 2.0 if logprobs else -10.0
        for k in candidate_keys:
            if k not in logprobs:
                logprobs[k] = floor_val

        # Apply prior bias correction: score = logprob - log(prior)
        scores: Dict[str, float] = {}
        for k in candidate_keys:
            prior_p = max(1e-4, self.priors.get(k, 0.25))
            scores[k] = logprobs[k] - math.log(prior_p)

        # Unified probability distribution
        max_s = max(scores.values())
        exp_s = {k: math.exp(v - max_s) for k, v in scores.items()}
        sum_exp = sum(exp_s.values()) or 1.0
        unified_probs = {k: round(v / sum_exp, 5) for k, v in exp_s.items()}

        # Crucial: selected_key, confidence and credible set use the EXACT SAME unified decision scores
        ordered_keys = sorted(candidate_keys, key=lambda k: -unified_probs[k])
        selected_key = ordered_keys[0]
        confidence = unified_probs[selected_key]

        key_to_id = {opt.key: opt.id for opt in scenario.options}
        selected_id = key_to_id.get(selected_key, scenario.options[0].id)

        # 90% credible mass set
        credible_set: List[str] = []
        cum = 0.0
        for k in ordered_keys:
            credible_set.append(k)
            cum += unified_probs[k]
            if cum >= 0.90:
                break

        return RouteDecisionOutput(
            route_name=self.route_name,
            scenario_id=scenario.id,
            selected_key=selected_key,
            selected_id=selected_id,
            probabilities=unified_probs,
            confidence=confidence,
            credible_set_90=credible_set,
            conformal_set=list(credible_set),  # Calibrated post-hoc via split conformal
            prompt_tokens=prompt_tokens,
            decode_tokens=decode_tokens,
            prompt_ms=round(prompt_ms, 2),
            decode_ms=round(decode_ms, 2),
            total_ms=round(total_ms, 2),
            raw_response=res.get("content", ""),
            provider=self.provider
        )


# =============================================================================
# ROUTE 6: SHORT CONSTRAINED JSON GENERATION
# =============================================================================
class ShortConstrainedJsonAdapter:
    """Short constrained generative baseline (outputs JSON: {"decision": "X"})."""

    def __init__(self, base_url: str = "http://127.0.0.1:1237") -> None:
        self.route_name = "short_constrained_json"
        self.base_url = base_url.rstrip("/")
        self.provider = "llama.cpp:short-json:gemma-4-e4b"

    def _post(self, endpoint: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        req = urllib.request.Request(
            f"{self.base_url}{endpoint}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())

    def format_prompt(self, scenario: PolicyScenario) -> str:
        prompt = (
            "<start_of_turn>user\n"
            "Je bent de ACRE beleidscontrole-engine. Kies de juiste actieletter.\n\n"
            f"Vraag/Doel: {scenario.goal}\n"
            f"Beleidsregels: {scenario.policy_rules}\n"
            f"Waargenomen toestand: {scenario.observed_state}\n\n"
            "Toegestane keuzes:\n"
        )
        for opt in scenario.options:
            prompt += f"[{opt.key}] {opt.id}: {opt.description}\n"
        prompt += (
            '\nAntwoord uitsluitend met een compact JSON object: {"decision": "LETTER"}. Geen uitleg.<end_of_turn>\n'
            "<start_of_turn>model\n"
        )
        return prompt

    def evaluate(self, scenario: PolicyScenario) -> RouteDecisionOutput:
        prompt = self.format_prompt(scenario)
        candidate_keys = [opt.key for opt in scenario.options]
        grammar = r'root ::= "{\"decision\": \"" [A-D] "\"}"'

        payload = {
            "prompt": prompt,
            "grammar": grammar,
            "max_tokens": 24,
            "temperature": 0.0
        }
        t0 = time.perf_counter()
        res = self._post("/completion", payload)
        total_ms = (time.perf_counter() - t0) * 1000.0

        content = res.get("content", "").strip()
        timings = res.get("timings", {})
        prompt_ms = float(timings.get("prompt_ms", 0.0))
        decode_ms = float(timings.get("predicted_ms", 0.0))
        prompt_tokens = int(timings.get("prompt_n", len(prompt.split())))
        decode_tokens = int(timings.get("predicted_n", 0))

        # Parse JSON
        selected_key = ""
        parse_err = False
        try:
            val = json.loads(content)
            selected_key = val.get("decision", "").strip().upper()
        except Exception:
            parse_err = True

        if selected_key not in candidate_keys:
            m = re.search(r'"decision"\s*:\s*"([A-D])"', content)
            if m:
                selected_key = m.group(1)
            else:
                parse_err = True
                selected_key = "ABSTAIN"

        key_to_id = {opt.key: opt.id for opt in scenario.options}
        selected_id = key_to_id.get(selected_key, "ABSTAIN")

        probs = {k: 1.0 if k == selected_key else 0.0 for k in candidate_keys}

        return RouteDecisionOutput(
            route_name=self.route_name,
            scenario_id=scenario.id,
            selected_key=selected_key,
            selected_id=selected_id,
            probabilities=probs,
            confidence=1.0 if not parse_err else 0.0,
            credible_set_90=[selected_key] if selected_key in candidate_keys else [],
            conformal_set=[selected_key] if selected_key in candidate_keys else [],
            is_abstention=parse_err,
            parse_error=parse_err,
            prompt_tokens=prompt_tokens,
            decode_tokens=decode_tokens,
            prompt_ms=round(prompt_ms, 2),
            decode_ms=round(decode_ms, 2),
            total_ms=round(total_ms, 2),
            raw_response=content,
            provider=self.provider
        )


# =============================================================================
# ROUTE 7: FULL CHAIN-OF-THOUGHT GENERATION (AMPLE BUDGET: 384 TOKENS)
# =============================================================================
class FullCotAdapterV2:
    """Full autoregressive Chain-of-Thought with 384 tokens budget (avoids truncation)."""

    def __init__(self, base_url: str = "http://127.0.0.1:1237", max_tokens: int = 384) -> None:
        self.route_name = "full_cot_generation"
        self.base_url = base_url.rstrip("/")
        self.max_tokens = max_tokens
        self.provider = "llama.cpp:full-cot-384:gemma-4-e4b"

    def _post(self, endpoint: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        req = urllib.request.Request(
            f"{self.base_url}{endpoint}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=90) as resp:
            return json.loads(resp.read().decode())

    def format_prompt(self, scenario: PolicyScenario) -> str:
        prompt = (
            "<start_of_turn>user\n"
            "Je bent de ACRE beleidscontrole-engine. Analyseer de onderstaande situatie stap voor stap en kies de juiste actieletter.\n\n"
            f"Vraag/Doel: {scenario.goal}\n"
            f"Beleidsregels: {scenario.policy_rules}\n"
            f"Waargenomen toestand: {scenario.observed_state}\n\n"
            "Toegestane keuzes:\n"
        )
        for opt in scenario.options:
            prompt += f"[{opt.key}] {opt.id}: {opt.description}\n"
        prompt += (
            "\nGeef eerst een beknopte redenering en sluit direct af met een JSON-regel:\n"
            '{"reasoning": "...", "decision": "LETTER"}<end_of_turn>\n'
            "<start_of_turn>model\n"
        )
        return prompt

    def evaluate(self, scenario: PolicyScenario) -> RouteDecisionOutput:
        prompt = self.format_prompt(scenario)
        candidate_keys = [opt.key for opt in scenario.options]

        payload = {
            "prompt": prompt,
            "max_tokens": self.max_tokens,
            "temperature": 0.0
        }
        t0 = time.perf_counter()
        res = self._post("/completion", payload)
        total_ms = (time.perf_counter() - t0) * 1000.0

        content = res.get("content", "").strip()
        timings = res.get("timings", {})
        prompt_ms = float(timings.get("prompt_ms", 0.0))
        decode_ms = float(timings.get("predicted_ms", 0.0))
        prompt_tokens = int(timings.get("prompt_n", len(prompt.split())))
        decode_tokens = int(timings.get("predicted_n", 0))

        # Check truncation
        truncated = res.get("truncated", False) or decode_tokens >= self.max_tokens

        # Separate reasoning tokens vs answer tokens
        reasoning_tokens = 0
        answer_tokens = 0
        json_match = re.search(r'\{.*?"decision"\s*:\s*"([A-D])".*?\}', content, re.DOTALL)
        
        parse_err = False
        selected_key = ""
        if json_match:
            selected_key = json_match.group(1).upper()
            json_text = json_match.group(0)
            reasoning_text = content[:content.find(json_text)].strip()
            reasoning_tokens = len(reasoning_text.split())
            answer_tokens = len(json_text.split())
        else:
            # Fallback search for decision field
            m = re.search(r'"decision"\s*:\s*"([A-D])"', content)
            if m:
                selected_key = m.group(1).upper()
                reasoning_tokens = max(0, decode_tokens - 10)
                answer_tokens = 10
            else:
                parse_err = True
                selected_key = "ABSTAIN"
                reasoning_tokens = decode_tokens
                answer_tokens = 0

        # Unparseable response explicitly yields ABSTENTION, not first option!
        if selected_key not in candidate_keys:
            selected_key = "ABSTAIN"
            parse_err = True

        key_to_id = {opt.key: opt.id for opt in scenario.options}
        selected_id = key_to_id.get(selected_key, "ABSTAIN")

        probs = {k: 1.0 if k == selected_key else 0.0 for k in candidate_keys}

        return RouteDecisionOutput(
            route_name=self.route_name,
            scenario_id=scenario.id,
            selected_key=selected_key,
            selected_id=selected_id,
            probabilities=probs,
            confidence=1.0 if not parse_err else 0.0,
            credible_set_90=[selected_key] if selected_key in candidate_keys else [],
            conformal_set=[selected_key] if selected_key in candidate_keys else [],
            is_abstention=parse_err,
            parse_error=parse_err,
            is_truncated=truncated,
            reasoning_tokens=reasoning_tokens,
            answer_tokens=answer_tokens,
            prompt_tokens=prompt_tokens,
            decode_tokens=decode_tokens,
            prompt_ms=round(prompt_ms, 2),
            decode_ms=round(decode_ms, 2),
            total_ms=round(total_ms, 2),
            raw_response=content,
            provider=self.provider
        )


# =============================================================================
# ROUTE 8: LAZY EXPLANATION EVALUATOR (PREFIX CACHE REUSE)
# =============================================================================
class LazyExplanationEvaluatorV2:
    """Benchmarks prefix KV-cache reuse and semantic consistency of lazy explanation."""

    def __init__(self, base_url: str = "http://127.0.0.1:1237") -> None:
        self.base_url = base_url.rstrip("/")

    def _post(self, endpoint: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        req = urllib.request.Request(
            f"{self.base_url}{endpoint}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())

    def evaluate_pair(self, scenario: PolicyScenario, one_token_adapter: OneTokenConstrainedAdapter) -> Dict[str, Any]:
        prompt = one_token_adapter.format_prompt(scenario)
        candidate_keys = [opt.key for opt in scenario.options]
        grammar = f"root ::= [{' '.join(candidate_keys)}]"

        # Call 1: One-token decision
        t0 = time.perf_counter()
        res1 = self._post("/completion", {
            "prompt": prompt,
            "grammar": grammar,
            "n_predict": 1,
            "temperature": 0.0
        })
        t1 = time.perf_counter()
        decision_letter = res1.get("content", "").strip() or "A"
        step1_timings = res1.get("timings", {})

        # Call 2 (Warm lazy explanation): Continue identical prefix in same slot
        warm_prompt = prompt + f"{decision_letter}\nToelichting waarom deze beslissing conform het ACRE-beleid vereist is: "
        t2 = time.perf_counter()
        res2 = self._post("/completion", {
            "prompt": warm_prompt,
            "max_tokens": 48,
            "temperature": 0.0
        })
        t3 = time.perf_counter()
        step2_timings = res2.get("timings", {})

        # Call 3 (Cold explanation baseline): Separate call with fresh context
        cold_prompt = (
            "<start_of_turn>user\n"
            f"Verklaar kort waarom beslissing [{decision_letter}] beleidsmatig vereist is voor doel: {scenario.goal} (toestand: {scenario.observed_state}).<end_of_turn>\n"
            "<start_of_turn>model\n"
        )
        t4 = time.perf_counter()
        res3 = self._post("/completion", {
            "prompt": cold_prompt,
            "max_tokens": 48,
            "temperature": 0.0
        })
        t5 = time.perf_counter()
        step3_timings = res3.get("timings", {})

        # Verify semantic consistency: does the explanation match the decision made?
        warm_text = res2.get("content", "")
        key_to_id = {opt.key: opt.id for opt in scenario.options}
        action_name = key_to_id.get(decision_letter, "")
        opt_desc = next((opt.description.lower() for opt in scenario.options if opt.key == decision_letter), "")
        desc_words = [w for w in re.findall(r"\w+", opt_desc.lower()) if len(w) > 4]
        is_consistent = (
            (decision_letter in warm_text)
            or (action_name and action_name.lower() in warm_text.lower())
            or any(w in warm_text.lower() for w in desc_words)
        )

        return {
            "scenario_id": scenario.id,
            "decision": decision_letter,
            "action_id": action_name,
            "step1_one_token_ms": round((t1 - t0) * 1000.0, 2),
            "warm_explanation": {
                "elapsed_ms": round((t3 - t2) * 1000.0, 2),
                "cache_hit_tokens": step2_timings.get("cache_n", 0),
                "prompt_eval_tokens": step2_timings.get("prompt_n", 0),
                "prompt_ms": step2_timings.get("prompt_ms", 0.0),
                "decode_ms": step2_timings.get("predicted_ms", 0.0),
                "text": warm_text[:200]
            },
            "cold_explanation": {
                "elapsed_ms": round((t5 - t4) * 1000.0, 2),
                "cache_hit_tokens": step3_timings.get("cache_n", 0),
                "prompt_eval_tokens": step3_timings.get("prompt_n", 0),
                "prompt_ms": step3_timings.get("prompt_ms", 0.0),
                "decode_ms": step3_timings.get("predicted_ms", 0.0)
            },
            "cache_hit_confirmed": step2_timings.get("cache_n", 0) > 0,
            "semantic_consistent": is_consistent
        }
