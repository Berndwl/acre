"""Local retrieval -> typed wireframe -> UI. No autoregressive model in this path."""
from __future__ import annotations

from collections import OrderedDict
from copy import deepcopy
import json
from pathlib import Path
import re
from threading import RLock
import time

import numpy as np

from .catalog import CATALOG, DEMOS, fingerprint
from .contracts import Block, GenerateRequest, UISpec
from .grounding import extract_content

INDEX = Path(__file__).with_name("catalog.npz")
SEMANTIC_MIN_SCORE = 0.60
SEMANTIC_MIN_MARGIN = 0.04
STOP = set("a an the de het een van voor met mijn me mij ik je we wij dit dat die deze toon show maak create make geef give please graag en and of or op in per to een als is zijn naar wil zou kunnen kunnen you your aan bij".split())


def tokens(text):
    return set(re.findall(r"[\w-]+", text.casefold())) - STOP


class EdgeEngine:
    def __init__(self, provider=None, index_path=INDEX):
        self._provider = provider
        self.index_path = Path(index_path)
        self._vectors = None
        self._namespace = None
        self._lock = RLock()
        self._queries = OrderedDict()
        self._failure = None
        self._retry_after = 0.0

    def provider(self):
        if self._provider is None:
            # Share the existing GenUI Gemma instance and its inference lock.
            from acre.structured_semantics.semantic_retriever import SemanticIntentRetriever
            self._provider = SemanticIntentRetriever.get_instance()._get_embedder()
        return self._provider

    def warmup(self):
        """Load local weights and run an embedding before serving the first visitor."""
        result = self.generate(GenerateRequest(prompt="Toon een dashboard"))
        if result["diagnostics"]["fallback"]:
            raise RuntimeError("GenUI Edge Gemma warmup failed: " + result["diagnostics"]["fallback"])
        return result["diagnostics"]

    @staticmethod
    def normalize(rows):
        rows = np.asarray(rows, dtype=np.float32)
        if rows.ndim != 2 or not np.isfinite(rows).all():
            raise ValueError("Invalid embedding matrix")
        norms = np.linalg.norm(rows, axis=1, keepdims=True)
        if (norms <= 0).any():
            raise ValueError("Zero embedding vector")
        return rows / norms

    def prepare(self, persist=False):
        from acre.developer_platform.embeddings import embed_with_role, provider_namespace
        with self._lock:
            provider = self.provider()
            namespace = provider_namespace(provider)
            if self._vectors is not None and namespace == self._namespace:
                return
            manifest = {"catalog": fingerprint(), "provider": namespace, "ids": [item["id"] for item in CATALOG]}
            vectors = None
            if self.index_path.is_file():
                try:
                    with np.load(self.index_path, allow_pickle=False) as index:
                        if json.loads(str(index["manifest"].item())) == manifest:
                            vectors = self.normalize(index["vectors"])
                            if vectors.shape[0] != len(CATALOG):
                                vectors = None
                except (ValueError, KeyError, OSError):
                    vectors = None
            if vectors is None:
                vectors = self.normalize(embed_with_role(provider, [item["description"] for item in CATALOG], "DOCUMENT"))
            if persist:
                np.savez_compressed(self.index_path, vectors=vectors, manifest=json.dumps(manifest))
            self._vectors, self._namespace = vectors, namespace
            self._queries.clear()
            self._failure = None

    def retrieve(self, clauses, mode):
        started = time.perf_counter()
        semantic, cache_hit, fallback = None, False, None
        if mode == "hybrid":
            with self._lock:
                if time.monotonic() < self._retry_after:
                    fallback = self._failure
                else:
                    try:
                        from acre.developer_platform.embeddings import embed_with_role
                        self.prepare()
                        key = (self._namespace, tuple(clauses))
                        cache_hit = key in self._queries
                        if cache_hit:
                            semantic = self._queries[key].copy()
                            self._queries.move_to_end(key)
                        else:
                            query = self.normalize(embed_with_role(self.provider(), clauses, "QUERY"))
                            semantic = query @ self._vectors.T
                            self._queries[key] = semantic.copy()
                            if len(self._queries) > 256:
                                self._queries.popitem(last=False)
                    except Exception as exc:
                        # Failure is observable; never present lexical matches as Gemma output.
                        fallback = type(exc).__name__
                        self._failure, self._retry_after = fallback, time.monotonic() + 30
        rankings = []
        for i, clause in enumerate(clauses):
            words = tokens(clause)
            ranked = []
            for j, item in enumerate(CATALOG):
                overlap = words & tokens(item["description"] + " " + item["id"])
                lexical = min(1.0, len(overlap) / max(1, min(3, len(words))))
                dense = float(semantic[i, j]) if semantic is not None else None
                score = lexical if dense is None else 0.45 * lexical + 0.55 * max(0, dense)
                ranked.append({"component": item["id"], "score": round(score, 4), "lexical": round(lexical, 4), "semantic": round(dense, 4) if dense is not None else None, "matches": sorted(overlap)})
            rankings.append(sorted(ranked, key=lambda x: x["score"], reverse=True))
        return rankings, {"mode": "hybrid" if semantic is not None else "lexical", "model": getattr(self._provider, "model", None) if semantic is not None else None, "cache_hit": cache_hit, "fallback": fallback, "retrieval_ms": round((time.perf_counter() - started) * 1000, 2), "score_kind": "ranking_score_not_probability", "location": "local-service"}

    def generate(self, request: GenerateRequest):
        started = time.perf_counter()
        prompt = request.prompt.strip()
        clauses = [part.strip() for part in re.split(r"[;\n]|\s+(?:en|and|plus)\s+", prompt, flags=re.I) if part.strip()][:8]
        rankings, diagnostics = self.retrieve(clauses, request.retrieval)
        selected = []
        for ranked in rankings:
            best = ranked[0]
            # An evidence threshold, not a calibrated confidence estimate.
            semantic_gap = (best["semantic"] or 0) - (ranked[1]["semantic"] or 0)
            if best["lexical"] > 0 or ((best["semantic"] or 0) >= SEMANTIC_MIN_SCORE and semantic_gap >= SEMANTIC_MIN_MARGIN):
                if best["component"] not in selected:
                    selected.append(best["component"])
        if tokens(prompt) & {"dashboard"}:
            selected = list(dict.fromkeys(["Metrics", "BarChart", *selected]))
        remove = bool(re.search(r"\b(verwijder|remove|haal weg|zonder|without)\b", prompt, re.I))
        append = bool(re.search(r"\b(voeg|add|ook|also)\b", prompt, re.I))
        edit = bool(re.search(r"\b(pas|wijzig|update|change|verander|hernoem|rename)\b", prompt, re.I))
        previous = request.previous.model_copy(deep=True) if request.previous else UISpec()
        layout_intent = bool(re.search(r"\b(grid|naast elkaar|kolommen|columns|onder elkaar|stack)\b", prompt, re.I))
        blocks = previous.blocks if append or remove or edit or layout_intent else []
        if remove:
            blocks = [block for block in blocks if block.content.component not in selected]
        else:
            existing = {block.content.component: block for block in blocks}
            for cid in selected:
                if cid in existing and not edit:
                    continue
                meta = next(item for item in CATALOG if item["id"] == cid)
                content = {"component": cid, **deepcopy(DEMOS[cid])}
                source = "demo"
                if cid in existing:
                    content, source = existing[cid].content.model_dump(), existing[cid].source
                if cid == "Summary":
                    content["text"], source = prompt, "input"
                if cid == "Form":
                    requested = tokens(prompt)
                    field_aliases = {"name": {"naam", "name"}, "email": {"email", "e-mail", "emailadres"}, "message": {"bericht", "message", "feedback"}}
                    fields = [field for field in content["fields"] if requested & field_aliases.get(field["name"], {field["name"]})]
                    if fields:
                        content["fields"] = fields
                if cid in request.data:
                    content, source = request.data[cid].model_dump(), "provided"
                elif grounded := extract_content(cid, prompt):
                    content, source = grounded, "input"
                title = existing[cid].title if cid in existing else meta["title"]
                if quoted := re.search(r'["“]([^"”]{1,160})["”]', prompt):
                    title = quoted.group(1)
                new_block = Block(id=cid.lower(), title=title, source=source, content=content)
                if cid in existing:
                    blocks = [new_block if block.content.component == cid else block for block in blocks]
                else:
                    blocks.append(new_block)
        layout = "grid" if re.search(r"\b(grid|naast elkaar|kolommen|columns)\b", prompt, re.I) else "stack" if layout_intent else previous.layout if append or remove or edit else "stack"
        spec = UISpec(layout=layout, blocks=blocks[:12])
        ambiguous = not selected and not (layout_intent and previous.blocks)
        message = ("Ik kan deze vraag nog niet betrouwbaar aan een UI koppelen. Probeer een tabel, grafiek, formulier, takenlijst, instellingen of abonnementen." if ambiguous else "De geselecteerde onderdelen zijn verwijderd." if remove else "Hier is je interactieve overzicht. Je kunt onderdelen toevoegen of verwijderen met een vervolgvraag.")
        if ambiguous:
            spec = previous
        diagnostics.update({"total_ms": round((time.perf_counter() - started) * 1000, 2), "llm_calls": 0, "catalog_size": len(CATALOG), "selected": selected, "status": "needs_clarification" if ambiguous else "ready", "candidates": [{"clause": clause, "top": ranked[:3]} for clause, ranked in zip(clauses, rankings)]})
        return {"message": message, "spec": spec.model_dump(), "diagnostics": diagnostics}


ENGINE = EdgeEngine()
