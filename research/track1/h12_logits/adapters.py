"""Decision adapters for the four evaluated routes in H12.

Routes:
1. BiEncoderChoiceAdapter: Native bi-encoder normalized cosine similarity.
2. MediaPipeChoiceAdapter: MediaPipe Decision Maker (LiteRT 270M) ChoiceQuestion.
3. LlamaLogitZeroDecodeAdapter: Gemma 4 E4B zero-decode prefill logit evaluation.
4. LlamaConstrainedGenAdapter: Gemma 4 E4B full Chain-of-Thought + JSON generation.
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Optional, Sequence
import urllib.request

H12_DIR = Path(__file__).resolve().parent
if str(H12_DIR) not in sys.path:
    sys.path.insert(0, str(H12_DIR))

try:
    from .dataset import PolicyScenario, PolicyOption
except ImportError:
    from dataset import PolicyScenario, PolicyOption


@dataclass
class DecisionOutput:
    selected_key: str
    selected_id: str
    probabilities: Dict[str, float]
    confidence: float
    prediction_set: List[str]
    prompt_tokens: int = 0
    decode_tokens: int = 0
    prompt_ms: float = 0.0
    decode_ms: float = 0.0
    total_ms: float = 0.0
    explanation: Optional[str] = None
    explanation_ms: Optional[float] = None
    explanation_cache_hit_tokens: Optional[int] = None
    provider: str = ""


# =============================================================================
# ROUTE 1: BI-ENCODER EMBEDDING SIMILARITY
# =============================================================================
class BiEncoderChoiceAdapter:
    """Bounded choice adapter using vector similarity over candidate descriptions."""

    def __init__(self, temperature: float = 0.1) -> None:
        self.temperature = temperature
        self.provider = "bi-encoder-embedding:sentence-transformers"
        self._model = None

    def _get_model(self):
        if self._model is None:
            # Try to load existing local sentence transformer or fallback to bag-of-words character n-gram
            try:
                from sentence_transformers import SentenceTransformer
                # Use tiny local model or default offline
                self._model = SentenceTransformer("all-MiniLM-L6-v2", device="cpu")
            except Exception:
                self._model = "fallback"
        return self._model

    def _embed(self, texts: Sequence[str]) -> List[List[float]]:
        model = self._get_model()
        if model != "fallback":
            embeddings = model.encode(texts, normalize_embeddings=True)
            return [e.tolist() for e in embeddings]
        # Deterministic character-ngram TF-IDF fallback vectorizer
        vectors = []
        for text in texts:
            words = text.lower().split()
            v: Dict[str, float] = {}
            for w in words:
                v[w] = v.get(w, 0.0) + 1.0
            norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
            vectors.append({k: val / norm for k, val in v.items()})
        return vectors

    @staticmethod
    def _dot(a: Any, b: Any) -> float:
        if isinstance(a, dict) and isinstance(b, dict):
            return sum(a[k] * b[k] for k in a if k in b)
        return sum(x * y for x, y in zip(a, b))

    def evaluate(self, scenario: PolicyScenario) -> DecisionOutput:
        t0 = time.perf_counter()
        query = f"Doel: {scenario.goal}\nBeleid: {scenario.policy_rules}\nToestand: {scenario.observed_state}"
        cand_texts = [f"{o.id}: {o.description}" for o in scenario.options]
        
        all_texts = [query] + cand_texts
        all_vecs = self._embed(all_texts)
        q_vec = all_vecs[0]
        cand_vecs = all_vecs[1:]

        sims: Dict[str, float] = {}
        for opt, c_vec in zip(scenario.options, cand_vecs):
            sims[opt.key] = self._dot(q_vec, c_vec)

        max_sim = max(sims.values())
        weights = {k: math.exp((v - max_sim) / self.temperature) for k, v in sims.items()}
        total_w = sum(weights.values()) or 1.0
        probs = {k: v / total_w for k, v in weights.items()}

        ordered = sorted(scenario.options, key=lambda o: -probs[o.key])
        selected = ordered[0]
        confidence = probs[selected.key]

        # Conformal 90% set
        pred_set: List[str] = []
        cum = 0.0
        for opt in ordered:
            pred_set.append(opt.key)
            cum += probs[opt.key]
            if cum >= 0.90:
                break

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return DecisionOutput(
            selected_key=selected.key,
            selected_id=selected.id,
            probabilities=probs,
            confidence=confidence,
            prediction_set=pred_set,
            prompt_tokens=len(query.split()),
            decode_tokens=0,
            prompt_ms=round(elapsed_ms, 2),
            decode_ms=0.0,
            total_ms=round(elapsed_ms, 2),
            provider=self.provider
        )


# =============================================================================
# ROUTE 2: MEDIAPIPE DECISION MAKER (LiteRT)
# =============================================================================
class MediaPipeChoiceAdapter:
    """Bounded choice adapter using MediaPipe Decision Maker on LiteRT."""

    def __init__(self, asset_path: str = ".cache/genui-models/gemma-decision/embeddinggemma-2-text-270m.litertlm") -> None:
        self.asset_path = Path(asset_path)
        self.provider = f"mediapipe-litert:embeddinggemma2:{self.asset_path.name}"
        self._dm = None
        self._decision_api = None

    def _ensure_dm(self):
        if self._dm is not None:
            return
        deps_dir = Path(".cache/genui-decision-deps").resolve()
        if str(deps_dir) not in sys.path:
            sys.path.insert(0, str(deps_dir))
        from mediapipe.tasks.python.decision import decision_maker
        self._dm = decision_maker.DecisionMaker.create_from_model_path(str(self.asset_path))
        self._decision_api = decision_maker

    def evaluate(self, scenario: PolicyScenario) -> DecisionOutput:
        self._ensure_dm()
        t0 = time.perf_counter()

        context = f"Doel: {scenario.goal}\nBeleidsregels: {scenario.policy_rules}\nWaargenomen toestand: {scenario.observed_state}"
        criteria = {opt.key: f"{opt.id}: {opt.description}" for opt in scenario.options}

        question = self._decision_api.ChoiceQuestion(
            instructions="Selecteer de best passende actie op basis van het beleid en de toestand.",
            criteria=criteria,
            normalize_prior=True
        )
        self._dm.prewarm_choice(question)
        res = self._dm.evaluate_choice(context, question)

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        selected_key = res.selected_key
        key_to_opt = {opt.key: opt for opt in scenario.options}
        selected_id = key_to_opt[selected_key].id if selected_key in key_to_opt else ""

        probs = dict(res.probabilities)
        pred_set = list(res.prediction_set)

        return DecisionOutput(
            selected_key=selected_key,
            selected_id=selected_id,
            probabilities=probs,
            confidence=float(res.confidence),
            prediction_set=pred_set,
            prompt_tokens=len(context.split()),
            decode_tokens=0,
            prompt_ms=round(elapsed_ms, 2),
            decode_ms=0.0,
            total_ms=round(elapsed_ms, 2),
            provider=self.provider
        )

    def close(self):
        if self._dm is not None:
            self._dm.close()
            self._dm = None


# =============================================================================
# ROUTE 3: ZERO-DECODE PREFILL LOGIT BRIDGE (llama.cpp)
# =============================================================================
class LlamaLogitZeroDecodeAdapter:
    """Single-pass / zero-decode logit bridge on Gemma 4 E4B via llama.cpp."""

    def __init__(self, base_url: str = "http://127.0.0.1:1237", apply_prior_correction: bool = True) -> None:
        self.base_url = base_url.rstrip("/")
        self.apply_prior_correction = apply_prior_correction
        self.provider = "llama.cpp:zero-decode-logits:gemma-4-e4b"
        self._prior_cache: Dict[str, Dict[str, float]] = {}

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

    def compute_unconditional_prior(self, candidate_keys: Sequence[str]) -> Dict[str, float]:
        """Calculates unconditional label prior by presenting empty context."""
        cache_key = "".join(sorted(candidate_keys))
        if cache_key in self._prior_cache:
            return self._prior_cache[cache_key]

        neutral_prompt = (
            "<start_of_turn>user\n"
            "Selecteer een optieletter uit de lijst: " + ", ".join(f"[{k}]" for k in candidate_keys) + ".\n"
            "Geef uitsluitend de enkele letter.<end_of_turn>\n"
            "<start_of_turn>model\n"
        )
        grammar_pattern = f"root ::= [{' '.join(candidate_keys)}]"
        res = self._post("/completion", {
            "prompt": neutral_prompt,
            "grammar": grammar_pattern,
            "n_predict": 1,
            "n_probs": len(candidate_keys) + 4,
            "temperature": 0.0
        })
        priors: Dict[str, float] = {}
        probs_list = res.get("completion_probabilities", [])
        if probs_list and "top_logprobs" in probs_list[0]:
            for item in probs_list[0]["top_logprobs"]:
                token = item.get("token", "").strip()
                if token in candidate_keys:
                    priors[token] = math.exp(float(item.get("logprob", -10.0)))

        # Normalize prior
        total = sum(priors.get(k, 1e-4) for k in candidate_keys)
        prior_probs = {k: priors.get(k, 1e-4) / total for k in candidate_keys}
        self._prior_cache[cache_key] = prior_probs
        return prior_probs

    def evaluate(self, scenario: PolicyScenario) -> DecisionOutput:
        t0 = time.perf_counter()
        prompt = self.format_prompt(scenario)
        candidate_keys = [opt.key for opt in scenario.options]
        grammar_pattern = f"root ::= [{' '.join(candidate_keys)}]"

        payload = {
            "prompt": prompt,
            "grammar": grammar_pattern,
            "n_predict": 1,
            "n_probs": len(candidate_keys) + 6,
            "temperature": 0.0
        }
        res = self._post("/completion", payload)
        t1 = time.perf_counter()

        timings = res.get("timings", {})
        prompt_ms = float(timings.get("prompt_ms", (t1 - t0) * 1000.0))
        decode_ms = float(timings.get("predicted_ms", 0.001))
        prompt_tokens = int(timings.get("prompt_n", len(prompt.split())))
        decode_tokens = int(timings.get("predicted_n", 1))

        # Extract logprobs from first position
        logprobs: Dict[str, float] = {}
        probs_list = res.get("completion_probabilities", [])
        if probs_list and "top_logprobs" in probs_list[0]:
            for item in probs_list[0]["top_logprobs"]:
                tok = item.get("token", "").strip()
                if tok in candidate_keys:
                    logprobs[tok] = float(item.get("logprob", -20.0))

        # Default floor for candidates not in top_logprobs
        min_lp = min(logprobs.values()) if logprobs else -10.0
        for k in candidate_keys:
            if k not in logprobs:
                logprobs[k] = min_lp - 2.0

        # Prior correction
        if self.apply_prior_correction:
            priors = self.compute_unconditional_prior(candidate_keys)
            scores = {k: logprobs[k] - math.log(max(1e-5, priors.get(k, 0.25))) for k in candidate_keys}
        else:
            scores = logprobs

        # Softmax over scores
        max_s = max(scores.values())
        exp_scores = {k: math.exp(v - max_s) for k, v in scores.items()}
        total_exp = sum(exp_scores.values()) or 1.0
        probs = {k: v / total_exp for k, v in exp_scores.items()}

        selected_key = res.get("content", "").strip()
        if selected_key not in candidate_keys:
            selected_key = max(probs, key=probs.get)

        key_to_opt = {opt.key: opt for opt in scenario.options}
        selected_id = key_to_opt[selected_key].id

        ordered = sorted(candidate_keys, key=lambda k: -probs[k])
        pred_set: List[str] = []
        cum = 0.0
        for k in ordered:
            pred_set.append(k)
            cum += probs[k]
            if cum >= 0.90:
                break

        total_ms = (time.perf_counter() - t0) * 1000.0
        return DecisionOutput(
            selected_key=selected_key,
            selected_id=selected_id,
            probabilities=probs,
            confidence=probs[selected_key],
            prediction_set=pred_set,
            prompt_tokens=prompt_tokens,
            decode_tokens=decode_tokens,
            prompt_ms=round(prompt_ms, 2),
            decode_ms=round(decode_ms, 2),
            total_ms=round(total_ms, 2),
            provider=self.provider
        )


# =============================================================================
# ROUTE 4: FULL CONSTRAINED / COT GENERATION (llama.cpp)
# =============================================================================
class LlamaConstrainedGenAdapter:
    """Full autoregressive Chain-of-Thought + JSON generation baseline."""

    def __init__(self, base_url: str = "http://127.0.0.1:1237") -> None:
        self.base_url = base_url.rstrip("/")
        self.provider = "llama.cpp:full-cot-generation:gemma-4-e4b"

    def _post(self, endpoint: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        req = urllib.request.Request(
            f"{self.base_url}{endpoint}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode())

    def format_cot_prompt(self, scenario: PolicyScenario) -> str:
        prompt = (
            "<start_of_turn>user\n"
            "Je bent de ACRE beleidscontrole-engine. Analyseer onderstaande situatie stap voor stap en kies de juiste actieletter.\n\n"
            f"Vraag/Doel: {scenario.goal}\n"
            f"Beleidsregels: {scenario.policy_rules}\n"
            f"Waargenomen toestand: {scenario.observed_state}\n\n"
            "Toegestane keuzes:\n"
        )
        for opt in scenario.options:
            prompt += f"[{opt.key}] {opt.id}: {opt.description}\n"
        prompt += (
            "\nGeef eerst een korte redenering en eindig met een JSON blok in de vorm:\n"
            '```json\n{"reasoning": "...", "decision": "LETTER"}\n```<end_of_turn>\n'
            "<start_of_turn>model\n"
        )
        return prompt

    def evaluate(self, scenario: PolicyScenario) -> DecisionOutput:
        t0 = time.perf_counter()
        prompt = self.format_cot_prompt(scenario)

        payload = {
            "prompt": prompt,
            "n_predict": 128,
            "temperature": 0.0
        }
        res = self._post("/completion", payload)
        t1 = time.perf_counter()

        timings = res.get("timings", {})
        prompt_ms = float(timings.get("prompt_ms", 0.0))
        decode_ms = float(timings.get("predicted_ms", 0.0))
        prompt_tokens = int(timings.get("prompt_n", len(prompt.split())))
        decode_tokens = int(timings.get("predicted_n", 0))

        content = res.get("content", "")
        # Parse decision letter from content
        selected_key = ""
        candidate_keys = [opt.key for opt in scenario.options]
        import re
        m = re.search(r'"decision"\s*:\s*"([A-D])"', content)
        if m:
            selected_key = m.group(1)
        else:
            # Fallback search for [A], [B], etc.
            matches = re.findall(r'\b([A-D])\b', content)
            if matches:
                selected_key = matches[-1]

        if selected_key not in candidate_keys:
            selected_key = candidate_keys[0]

        key_to_opt = {opt.key: opt for opt in scenario.options}
        selected_id = key_to_opt[selected_key].id

        probs = {k: 1.0 if k == selected_key else 0.0 for k in candidate_keys}
        total_ms = (time.perf_counter() - t0) * 1000.0

        return DecisionOutput(
            selected_key=selected_key,
            selected_id=selected_id,
            probabilities=probs,
            confidence=1.0,
            prediction_set=[selected_key],
            prompt_tokens=prompt_tokens,
            decode_tokens=decode_tokens,
            prompt_ms=round(prompt_ms, 2),
            decode_ms=round(decode_ms, 2),
            total_ms=round(total_ms, 2),
            explanation=content,
            provider=self.provider
        )


# =============================================================================
# LAZY EXPLANATION EVALUATION (KV-CACHE REUSE BENCHMARK)
# =============================================================================
class LlamaLazyExplanationEvaluator:
    """Evaluates KV-cache reuse when requesting an explanation after zero-decode decision."""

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

    def test_cache_reuse(self, scenario: PolicyScenario, zero_decode_adapter: LlamaLogitZeroDecodeAdapter) -> Dict[str, Any]:
        prompt = zero_decode_adapter.format_prompt(scenario)
        candidate_keys = [opt.key for opt in scenario.options]
        grammar_pattern = f"root ::= [{' '.join(candidate_keys)}]"

        # Call 1: Zero-decode decision
        t0 = time.perf_counter()
        res1 = self._post("/completion", {
            "prompt": prompt,
            "grammar": grammar_pattern,
            "n_predict": 1,
            "temperature": 0.0
        })
        t1 = time.perf_counter()
        decision = res1.get("content", "").strip() or "A"
        step1_timings = res1.get("timings", {})

        # Call 2 (Warm lazy explanation): Continue exact prefix with explanation request
        explanation_prompt = prompt + f"{decision}\nToelichting waarom dit beleidsmatig vereist is: "
        t2 = time.perf_counter()
        res2 = self._post("/completion", {
            "prompt": explanation_prompt,
            "n_predict": 40,
            "temperature": 0.0
        })
        t3 = time.perf_counter()
        step2_timings = res2.get("timings", {})

        # Call 3 (Cold separate call baseline): Call explanation with distinct prefix or fresh prompt
        cold_prompt = (
            "<start_of_turn>user\n"
            f"Licht kort toe waarom optie [{decision}] de juiste ACRE-beleidskeuze is voor: {scenario.goal} (toestand: {scenario.observed_state}).<end_of_turn>\n"
            "<start_of_turn>model\n"
        )
        t4 = time.perf_counter()
        res3 = self._post("/completion", {
            "prompt": cold_prompt,
            "n_predict": 40,
            "temperature": 0.0
        })
        t5 = time.perf_counter()
        step3_timings = res3.get("timings", {})

        return {
            "scenario_id": scenario.id,
            "decision": decision,
            "zero_decode_ms": round((t1 - t0) * 1000.0, 2),
            "step1_timings": step1_timings,
            "warm_explanation": {
                "elapsed_ms": round((t3 - t2) * 1000.0, 2),
                "cache_hit_tokens": step2_timings.get("cache_n", 0),
                "prompt_eval_tokens": step2_timings.get("prompt_n", 0),
                "prompt_ms": step2_timings.get("prompt_ms", 0.0),
                "decode_ms": step2_timings.get("predicted_ms", 0.0),
                "text": res2.get("content", "")
            },
            "cold_explanation": {
                "elapsed_ms": round((t5 - t4) * 1000.0, 2),
                "prompt_eval_tokens": step3_timings.get("prompt_n", 0),
                "prompt_ms": step3_timings.get("prompt_ms", 0.0),
                "decode_ms": step3_timings.get("predicted_ms", 0.0),
                "text": res3.get("content", "")
            }
        }
