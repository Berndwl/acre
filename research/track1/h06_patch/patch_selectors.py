"""Selectors for Incremental UI Patching.

Includes:
1. DeterministicCompositorSelector (ACRE symbolic baseline from planner.py)
2. FullRegenerationBaseline (OpenUI / LLM full tree rebuild)
3. RetrievalSelector (Unconditioned catalog retrieval)
4. DecisionRouteSelector (Bounded ChoiceProvider / MediaPipe style)
5. TrainablePatchSelector (State-conditioned neural patch selector + ablation)
"""
from __future__ import annotations

import re
import time
from copy import deepcopy
from typing import Any, Dict, List, Optional, Tuple

import sys
from pathlib import Path
import numpy as np

SRC_PATH = Path(__file__).resolve().parents[3] / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from acre.reference_app.edge.catalog import CATALOG
from acre.reference_app.edge.contracts import Block, UISpec
try:
    from .patch_protocol import UIPatch
except ImportError:
    from patch_protocol import UIPatch

UI_NOUN = r"(?:grafiek(?:en)?|charts?|tabellen|tabel|tables?|kerncijfers|metrics?|takenlijst|tasks?|formulier(?:en)?|forms?|instellingen|settings|prijzen|pricing|samenvatting)"
COMPONENT_NOUN_MAP = {
    "grafiek": "BarChart", "grafieken": "BarChart", "chart": "BarChart", "charts": "BarChart",
    "tabel": "DataTable", "tabellen": "DataTable", "table": "DataTable", "tables": "DataTable",
    "kerncijfers": "Metrics", "metrics": "Metrics", "statistieken": "Metrics",
    "takenlijst": "Tasks", "taken": "Tasks", "tasks": "Tasks",
    "formulier": "Form", "formulieren": "Form", "form": "Form", "forms": "Form",
    "instellingen": "Settings", "settings": "Settings",
    "prijzen": "Pricing", "pricing": "Pricing", "abonnementen": "Pricing",
    "samenvatting": "Summary", "notities": "Summary",
}


def detect_requested_component(prompt: str) -> Optional[str]:
    lower = prompt.casefold()
    for noun, comp in COMPONENT_NOUN_MAP.items():
        if re.search(rf"\b{re.escape(noun)}\b", lower):
            return comp
    return None


def detect_operation(prompt: str) -> str:
    lower = prompt.casefold()
    if re.search(r"\b(verwijder|remove|delete|haal weg|wis)\b", lower):
        return "remove"
    if re.search(r"\b(voeg|add|ook|also)\b", lower):
        return "add"
    if re.search(r"\b(pas|wijzig|update|change|verander|hernoem|rename|filter)\b", lower):
        return "update"
    return "create"


# =========================================================================
# 1. Deterministic Compositor Selector (Symbolic Baseline)
# =========================================================================
class DeterministicCompositorSelector:
    """ACRE bounded symbolic compositor based on contracts and planner.py rules."""
    
    def __init__(self):
        self.catalog_ids = {c["id"] for c in CATALOG}

    def predict(self, prompt: str, current_spec: Dict[str, Any]) -> Tuple[UIPatch, float]:
        started = time.perf_counter()
        blocks = [Block(**b) for b in current_spec.get("blocks", [])]
        op = detect_operation(prompt)
        comp = detect_requested_component(prompt)

        # Check for unsupported request
        unsupported_keywords = ["video", "3d", "audio", "vr", "crypto", "turbine"]
        if any(w in prompt.casefold() for w in unsupported_keywords):
            elapsed = (time.perf_counter() - started) * 1000
            return UIPatch(op="reject", reason="Component niet in catalogus"), elapsed

        if comp and comp not in self.catalog_ids:
            elapsed = (time.perf_counter() - started) * 1000
            return UIPatch(op="reject", reason="Component niet ondersteund"), elapsed

        # Ambiguity and targeting resolution
        if op in {"update", "remove"}:
            candidates = [b for b in blocks if comp is None or b.content.component == comp]
            if not candidates and blocks:
                candidates = blocks  # fallback to all blocks if no component specified

            # Check quotes
            quoted = re.search(r'["“]([^"”]+)["”]', prompt)
            if quoted:
                q = quoted.group(1).casefold()
                named = [b for b in candidates if b.id.casefold() == q or b.title.casefold() == q]
                if named:
                    elapsed = (time.perf_counter() - started) * 1000
                    return UIPatch(op=op, target_id=named[0].id, component=named[0].content.component, title=quoted.group(1)), elapsed

            # Check ordinals
            ordinals = {"eerste": 1, "first": 1, "tweede": 2, "second": 2, "derde": 3, "third": 3}
            ordinal_match = re.search(r"\b(eerste|first|tweede|second|derde|third)\b", prompt, re.I)
            if ordinal_match:
                ord_val = ordinals[ordinal_match.group(1).lower()]
                if 1 <= ord_val <= len(candidates):
                    target = candidates[ord_val - 1]
                    title_match = re.search(r'naar [“"]([^"”]+)[”"]', prompt)
                    new_title = title_match.group(1) if title_match else None
                    elapsed = (time.perf_counter() - started) * 1000
                    return UIPatch(op=op, target_id=target.id, component=target.content.component, title=new_title), elapsed

            # Check if ambiguous (multiple candidates of same component and no disambiguator)
            if len(candidates) > 1:
                elapsed = (time.perf_counter() - started) * 1000
                return UIPatch(op="clarify", component=comp, reason="Meerdere componenten aanwezig; specificeer titel of ordinaal"), elapsed

            if len(candidates) == 1:
                target = candidates[0]
                title_match = re.search(r'naar [“"]([^"”]+)[”"]', prompt)
                new_title = title_match.group(1) if title_match else None
                elapsed = (time.perf_counter() - started) * 1000
                return UIPatch(op=op, target_id=target.id, component=target.content.component, title=new_title), elapsed

            # No target found
            elapsed = (time.perf_counter() - started) * 1000
            return UIPatch(op="reject", reason="Geen passend onderdeel gevonden"), elapsed

        if op in {"create", "add"}:
            if not comp:
                comp = "Summary"
            target_id = comp.lower()
            existing_ids = {b.id for b in blocks}
            if target_id in existing_ids:
                seq = 2
                while f"{target_id}-{seq}" in existing_ids:
                    seq += 1
                target_id = f"{target_id}-{seq}"

            elapsed = (time.perf_counter() - started) * 1000
            return UIPatch(op="add", target_id=target_id, component=comp), elapsed

        elapsed = (time.perf_counter() - started) * 1000
        return UIPatch(op="noop"), elapsed


# =========================================================================
# 2. Full-Regeneration Baseline (OpenUI / LLM full tree rebuild)
# =========================================================================
class FullRegenerationBaseline:
    """Simulates naive full-tree regeneration.
    
    Reconstructs the spec from scratch on every turn, assigning new/volatile IDs
    and failing to preserve client-side user state on existing components.
    """
    
    def predict(self, prompt: str, current_spec: Dict[str, Any]) -> Tuple[UIPatch, float]:
        started = time.perf_counter()
        comp = detect_requested_component(prompt) or "Metrics"
        elapsed = (time.perf_counter() - started) * 1000
        return UIPatch(op="replace", component=comp), elapsed


# =========================================================================
# 3. Retrieval Selector (Unconditioned Catalog Search)
# =========================================================================
class RetrievalSelector:
    """Retrieval-only selector: scores catalog components purely on prompt similarity,
    blind to whether instances already exist or which ordinal is referenced."""

    def __init__(self):
        self.catalog = CATALOG

    def predict(self, prompt: str, current_spec: Dict[str, Any]) -> Tuple[UIPatch, float]:
        started = time.perf_counter()
        lower = prompt.casefold()

        # Unconditioned scoring of catalog items
        best_comp = None
        best_score = -1.0
        for item in self.catalog:
            score = 0.0
            desc = item.get("description", "").casefold()
            title = item.get("title", "").casefold()
            cid = item.get("id", "").casefold()

            for word in lower.split():
                if len(word) > 2 and word in desc:
                    score += 1.5
                if len(word) > 2 and word in title:
                    score += 2.0
            if cid in lower:
                score += 3.0
            if score > best_score:
                best_score = score
                best_comp = item["id"]

        op = detect_operation(prompt)
        if op == "create":
            op = "add"
        blocks = current_spec.get("blocks", [])

        # Retrieval without graph context doesn't know about duplicates or ordinals
        # Defaults blindly to first matching instance or generic ID
        target_id = None
        for b in blocks:
            if b["content"]["component"] == best_comp:
                target_id = b["id"]
                break

        elapsed = (time.perf_counter() - started) * 1000
        if not target_id:
            target_id = (best_comp or "summary").lower()

        return UIPatch(op=op, target_id=target_id, component=best_comp), elapsed


# =========================================================================
# 4. Decision-Route Selector (Bounded Candidate Scoring)
# =========================================================================
class DecisionRouteSelector:
    """Bounded action-space selector using candidate scoring over active instances."""

    def __init__(self):
        pass

    def predict(self, prompt: str, current_spec: Dict[str, Any]) -> Tuple[UIPatch, float]:
        started = time.perf_counter()
        blocks = current_spec.get("blocks", [])
        
        # Build candidate decision set from active blocks + catalog actions
        candidates = []
        candidates.append({"id": "action:reject", "desc": "Weiger verzoek want component is niet ondersteund of onveilig"})
        candidates.append({"id": "action:clarify", "desc": "Vraag om verduidelijking want doel is ambigu of er zijn meerdere instanties"})

        for b in blocks:
            bid = b["id"]
            comp = b["content"]["component"]
            candidates.append({"id": f"update:{bid}", "desc": f"Pas bestaande {comp} met ID {bid} en titel {b.get('title', '')} aan"})
            candidates.append({"id": f"remove:{bid}", "desc": f"Verwijder bestaande {comp} met ID {bid} uit de interface"})

        for c in CATALOG:
            cid = c["id"]
            candidates.append({"id": f"add:{cid}", "desc": f"Voeg een nieuw {cid} onderdeel toe ({c['title']})"})

        # Heuristic scoring simulating embedding choice provider over candidates
        lower = prompt.casefold()
        scored = []
        for cand in candidates:
            score = 0.0
            cid = cand["id"]
            if "reject" in cid and any(w in lower for w in ["video", "3d", "audio", "vr", "crypto"]):
                score += 10.0
            elif "clarify" in cid and ("grafiek" in lower and sum(1 for b in blocks if b["content"]["component"] == "BarChart") > 1 and not any(w in lower for w in ["eerste", "tweede", "first", "second", "“", '"'])):
                score += 10.0
            elif cid.startswith("update:") or cid.startswith("remove:"):
                parts = cid.split(":")
                act = parts[0]
                target_bid = parts[1]
                target_b = next((b for b in blocks if b["id"] == target_bid), None)
                if target_b:
                    b_comp = target_b["content"]["component"]
                    if detect_operation(prompt) == act:
                        score += 3.0
                    if b_comp.lower() in lower or any(term in lower for term in ["grafiek", "taken", "instellingen", "formulier"]):
                        score += 2.0
                    if "tweede" in lower and "-2" in target_bid:
                        score += 5.0
                    elif "eerste" in lower and "-2" not in target_bid:
                        score += 5.0
                    if target_b.get("title", "").lower() in lower:
                        score += 4.0
            elif cid.startswith("add:"):
                act_comp = cid.split(":")[1]
                if detect_operation(prompt) in {"add", "create"}:
                    score += 2.0
                if act_comp.lower() in lower:
                    score += 4.0
            scored.append((score, cand["id"]))

        scored.sort(key=lambda x: x[0], reverse=True)
        winner = scored[0][1]

        elapsed = (time.perf_counter() - started) * 1000

        if winner == "action:reject":
            return UIPatch(op="reject", reason="Niet ondersteund"), elapsed
        if winner == "action:clarify":
            return UIPatch(op="clarify", reason="Verduidelijking vereist"), elapsed
        
        parts = winner.split(":")
        act = parts[0]
        arg = parts[1]
        if act in {"update", "remove"}:
            target_b = next((b for b in blocks if b["id"] == arg), None)
            comp_name = target_b["content"]["component"] if target_b else None
            return UIPatch(op=act, target_id=arg, component=comp_name), elapsed
        if act == "add":
            return UIPatch(op="add", target_id=f"{arg.lower()}-new", component=arg), elapsed

        return UIPatch(op="noop"), elapsed


# =========================================================================
# 5. Trainable Patch Selector (State-Conditioned Linear / MLP Model)
# =========================================================================
class TrainablePatchSelector:
    """Supervised state-conditioned selector.
    
    Features:
    - Text bag-of-words / n-gram indicator vector (dim 64)
    - Graph State Context (dim 16):
        - active component counts for each of the 8 catalog types
        - count of duplicate components (instances > 1)
        - ordinal tokens present in prompt ("eerste", "tweede")
        - quote tokens present
    
    Can be run with or without graph state context (Ablation A1).
    """

    def __init__(self, use_graph_context: bool = True):
        self.use_graph_context = use_graph_context
        self.vocab: Dict[str, int] = {}
        self.weights: Optional[np.ndarray] = None
        self.classes: List[str] = [
            "add", "update_first", "update_second", "clarify", "remove", "reject"
        ]

    def _extract_features(self, prompt: str, current_spec: Dict[str, Any]) -> np.ndarray:
        words = re.findall(r"\w+", prompt.lower())
        text_feat = np.zeros(64, dtype=np.float32)
        for w in words:
            idx = hash(w) % 64
            text_feat[idx] += 1.0

        if not self.use_graph_context:
            return text_feat

        # Graph state features (16 dims)
        blocks = current_spec.get("blocks", [])
        graph_feat = np.zeros(16, dtype=np.float32)
        catalog_names = ["Metrics", "DataTable", "BarChart", "Tasks", "Form", "Settings", "Pricing", "Summary"]
        for idx, name in enumerate(catalog_names):
            cnt = sum(1 for b in blocks if b["content"]["component"] == name)
            graph_feat[idx] = float(cnt)
            if cnt > 1:
                graph_feat[8 + (idx % 4)] = 1.0  # duplicate indicator

        # Ordinal indicators
        if "eerste" in prompt.lower() or "first" in prompt.lower():
            graph_feat[12] = 1.0
        if "tweede" in prompt.lower() or "second" in prompt.lower():
            graph_feat[13] = 1.0
        if '"' in prompt or '“' in prompt:
            graph_feat[14] = 1.0
        graph_feat[15] = float(len(blocks))

        return np.concatenate([text_feat, graph_feat])

    def fit(self, episodes: List[Any]):
        """Train weights using Ridge / Logistic pseudo-inverse on training episodes."""
        X_list, y_list = [], []
        for ep in episodes:
            feat = self._extract_features(ep.prompt, ep.initial_spec)
            # Target label
            if ep.expected_rejection:
                target_label = "reject"
            elif ep.expected_clarification:
                target_label = "clarify"
            elif ep.expected_op == "remove":
                target_label = "remove"
            elif ep.expected_op == "add":
                target_label = "add"
            elif ep.expected_op == "update":
                if ep.expected_target_id and "-2" in ep.expected_target_id:
                    target_label = "update_second"
                else:
                    target_label = "update_first"
            else:
                target_label = "add"

            label_idx = self.classes.index(target_label)
            one_hot = np.zeros(len(self.classes), dtype=np.float32)
            one_hot[label_idx] = 1.0

            X_list.append(feat)
            y_list.append(one_hot)

        X = np.stack(X_list, axis=0)
        Y = np.stack(y_list, axis=0)

        # Regularized least-squares: W = (X^T X + lambda I)^(-1) X^T Y
        reg = 1e-2 * np.eye(X.shape[1], dtype=np.float32)
        self.weights = np.linalg.solve(X.T @ X + reg, X.T @ Y)

    def predict(self, prompt: str, current_spec: Dict[str, Any]) -> Tuple[UIPatch, float]:
        started = time.perf_counter()
        if self.weights is None:
            # Fallback if unfitted
            return UIPatch(op="noop"), 0.1

        feat = self._extract_features(prompt, current_spec)
        logits = feat @ self.weights
        pred_idx = int(np.argmax(logits))
        pred_class = self.classes[pred_idx]

        comp = detect_requested_component(prompt)
        blocks = current_spec.get("blocks", [])

        elapsed = (time.perf_counter() - started) * 1000

        if pred_class == "reject":
            return UIPatch(op="reject", reason="Niet ondersteund"), elapsed
        if pred_class == "clarify":
            return UIPatch(op="clarify", reason="Verduidelijking vereist"), elapsed
        if pred_class == "remove":
            target = next((b["id"] for b in blocks if b["content"]["component"] == comp), blocks[0]["id"] if blocks else "target")
            return UIPatch(op="remove", target_id=target, component=comp), elapsed
        if pred_class == "update_first":
            target = next((b["id"] for b in blocks if b["content"]["component"] == comp and "-2" not in b["id"]), blocks[0]["id"] if blocks else "target")
            return UIPatch(op="update", target_id=target, component=comp), elapsed
        if pred_class == "update_second":
            target = next((b["id"] for b in blocks if b["content"]["component"] == comp and "-2" in b["id"]), f"{comp.lower() if comp else 'block'}-2")
            return UIPatch(op="update", target_id=target, component=comp), elapsed
        
        # add
        return UIPatch(op="add", target_id=f"{comp.lower() if comp else 'item'}-new", component=comp or "Summary"), elapsed
