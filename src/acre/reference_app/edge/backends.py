"""Optional bounded model routes. No downloads or training occur in request handlers."""
from __future__ import annotations

from pathlib import Path
import sys
from threading import RLock
import time

from .catalog import CATALOG

ROOT = Path(__file__).resolve().parents[4]
GLINER_PATH = ROOT / ".cache/genui-models/gliner2.5-multi-v1"
GLINER_DECIDE_PATH = ROOT / ".cache/genui-models/gliner2.5-multi-decide"
MEDIAPIPE_PATH = ROOT / ".cache/genui-models/gemma-decision/embeddinggemma-2-text-270m.litertlm"
CRITERIA = {item["id"]: item["description"] for item in CATALOG}
CRITERIA["none"] = "No interface requested: general conversation, greetings, knowledge questions, weather facts or unrelated requests. Geen UI nodig, begroeting, algemene kennisvraag."


def optional_dependencies(name):
    directory = ROOT / f".cache/genui-{name}-deps"
    if directory.is_dir() and str(directory) not in sys.path:
        sys.path.insert(0, str(directory))


class BackendPool:
    def __init__(self):
        self.models = {}
        self.lock = RLock()

    def status(self):
        return [
            {"id": "retrieval", "label": "Gemma retrieval", "available": True, "role": "hybride componentretrieval"},
            {"id": "gemma_choice", "label": "Gemma keuze (Python)", "available": True, "role": "begrensde keuze; genormaliseerde similarity"},
            {"id": "mediapipe", "label": "Gemma Decision Maker (LiteRT)", "available": MEDIAPIPE_PATH.is_file() and (ROOT / ".cache/genui-decision-deps/mediapipe").is_dir(), "role": "echte MediaPipe-keuzeroute, lokaal op CPU"},
            {"id": "gliner", "label": "GLiNER2.5 meertalig", "available": GLINER_PATH.is_dir() and (ROOT / ".cache/genui-gliner-deps/gliner2").is_dir(), "role": "schema-classificatie en spanextractie"},
            {"id": "gliner_decide", "label": "GLiNER2.5 multi-Decide", "available": (GLINER_DECIDE_PATH / "model.safetensors").is_file() and (ROOT / ".cache/genui-gliner-deps/gliner2").is_dir(), "role": "gespecialiseerde meertalige keuzeclassifier"},
        ]

    def gliner(self, backend="gliner"):
        if backend not in self.models:
            optional_dependencies("gliner")
            path = GLINER_DECIDE_PATH if backend == "gliner_decide" else GLINER_PATH
            if not path.is_dir():
                raise RuntimeError("Local GLiNER snapshot missing")
            from gliner2 import AutoExtractor
            import torch
            model = AutoExtractor.from_pretrained(str(path), map_location="cuda" if torch.cuda.is_available() else "cpu", local_files_only=True)
            model.eval()
            self.models[backend] = model
        return self.models[backend]

    def choose(self, backend, text, embedding_factory=None):
        started = time.perf_counter()
        try:
            with self.lock:
                if backend in {"gliner", "gliner_decide"}:
                    model = self.gliner(backend)
                    result = model.classify_text(text, {"component": {"labels": CRITERIA}}, include_confidence=True)
                    choice = result.get("component", result.get("classifications", {}).get("component", {}))
                    selected, confidence = choice.get("label", "none"), float(choice.get("confidence", 0))
                    return {"backend": backend, "selected": selected, "accepted": selected != "none" and confidence >= .5, "confidence": confidence, "confidence_kind": "model_score_not_locally_calibrated", "probabilities": None, "elapsed_ms": round((time.perf_counter() - started) * 1000, 2)}
                from acre.developer_platform.decision_maker import DecisionCandidate, DecisionRequest, EmbeddingGemma2ChoiceProvider, MediaPipeEmbeddingGemma2DecisionProvider
                if backend not in self.models:
                    if backend == "gemma_choice":
                        if embedding_factory is None:
                            raise RuntimeError("Gemma embedding provider required")
                        self.models[backend] = EmbeddingGemma2ChoiceProvider(embedding_factory())
                    elif backend == "mediapipe":
                        optional_dependencies("decision")
                        self.models[backend] = MediaPipeEmbeddingGemma2DecisionProvider(MEDIAPIPE_PATH)
                    else:
                        raise RuntimeError("Unsupported inference route")
                decision = self.models[backend].choose(DecisionRequest(text, "Choose the UI function requested by the user, or none if no UI is requested."), [DecisionCandidate(key, description) for key, description in CRITERIA.items()])
                probabilities = decision.probabilities
                ordered = sorted(probabilities.values(), reverse=True)
                margin = ordered[0] - ordered[1]
                # These are provisional acceptance heuristics, not conformal coverage guarantees.
                accepted = decision.selected_id != "none" and probabilities[decision.selected_id] >= .30 and margin >= .05
                return {"backend": backend, "selected": decision.selected_id, "accepted": accepted, "confidence": decision.confidence, "confidence_kind": decision.confidence_kind, "probabilities": probabilities, "prediction_set": decision.prediction_set, "elapsed_ms": round((time.perf_counter() - started) * 1000, 2)}
        except Exception as exc:
            raise RuntimeError(f"{backend}: {type(exc).__name__}") from exc

    def extract(self, text):
        with self.lock:
            model = self.gliner()
            result = model.extract_entities(text, {
                "measure": "Requested numeric measure, for example verhuur, registered rentals, incidentele gebruikers, temperature.",
                "time_range": "A year or date range, for example 2011 or januari 2012.",
                "time_grain": "Time grouping, for example per maand, monthly, per dag or yearly.",
                "target": "An ordinal or named UI component being edited, for example tweede grafiek or first table.",
            }, include_confidence=True, include_spans=True)
            return result.get("entities", {})


BACKENDS = BackendPool()
