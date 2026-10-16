"""Deterministic Composition & Slot-Filling Engine for Generative UI.

Parses card slots deterministically using regex, AST arithmetic, and structured rules.
Combines atomic components into single, stacked, or composite UI layout structures
with zero generative hallucinations.
"""

from __future__ import annotations

import ast
import math
import operator
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from src.acre.retrieval_ui.components import COMPONENT_REGISTRY, ComponentSpec


@dataclass(frozen=True)
class ComposedCard:
    component_id: str
    title: str
    card_data: Dict[str, Any]
    source_text: str
    confidence: float
    is_ghost: bool = False
    alternative_options: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class ComposedLayout:
    layout_type: str  # "SINGLE_CARD", "STACKED_CARDS", "COMPOSITE_PATTERN", "CHOOSE_MODAL"
    cards: List[ComposedCard]
    summary_text: str
    metadata: Dict[str, Any] = field(default_factory=dict)


def _extract_numbers(text: str) -> List[float]:
    # Match numbers with optional decimal point or comma
    matches = re.findall(r"(?<!\w)-?\d+(?:[.,]\d+)?", text)
    return [float(m.replace(",", ".")) for m in matches[:12]]


_BINARY_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def safe_arithmetic_eval(text: str) -> Optional[float]:
    candidate = text.strip().replace("×", "*").replace("÷", "/").replace("^", "**")
    # Percentage calculation: "X% of Y" or "X% van Y"
    percent = re.search(r"(\d+(?:[.,]\d+)?)\s*%\s*(?:of|van)\s*(\d+(?:[.,]\d+)?)", candidate, re.IGNORECASE)
    if percent:
        p = float(percent.group(1).replace(",", "."))
        total = float(percent.group(2).replace(",", "."))
        return round(p * total / 100.0, 4)

    # Clean expression
    expr_candidate = re.sub(r"[^\d\s+\-*/().,%]", "", candidate).replace(",", ".")
    if not expr_candidate.strip():
        return None

    try:
        tree = ast.parse(expr_candidate, mode="eval")
    except SyntaxError:
        return None

    def _eval(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPS:
            l, r = _eval(node.left), _eval(node.right)
            val = float(_BINARY_OPS[type(node.op)](l, r))
            if not math.isfinite(val) or abs(val) > 1e14:
                raise ValueError("math out of bounds")
            return val
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
            return float(_UNARY_OPS[type(node.op)](_eval(node.operand)))
        raise ValueError("unsupported syntax")

    try:
        return round(_eval(tree), 4)
    except Exception:
        return None


def parse_component_slots(intent: str, text: str) -> Dict[str, Any]:
    """Extracts typed slots from text deterministically according to the component type."""
    data: Dict[str, Any] = {"type": intent, "source_text": text}
    numbers = _extract_numbers(text)

    if intent == "split":
        amount = numbers[0] if numbers else None
        people = int(numbers[1]) if len(numbers) > 1 and numbers[1] > 0 else 2
        per_person = round(amount / people, 2) if amount is not None and people > 0 else None
        currency = "EUR" if "€" in text or "euro" in text.lower() else "USD" if "$" in text else None
        data.update({"amount": amount, "people": people, "per_person": per_person, "currency": currency})

    elif intent == "calc":
        result = safe_arithmetic_eval(text)
        data.update({"expression": text, "result": result})

    elif intent == "todo":
        cleaned = re.sub(
            r"^(?:buy|get|haal|koop|todo|to do|tasks?|boodschappen(?:lijstje)?|takenlijst)(?:\s*:|\s+)",
            "",
            text,
            flags=re.IGNORECASE,
        )
        items = [item.strip(" .") for item in re.split(r",|\s+(?:and|en|&)\s+", cleaned) if item.strip(" .")]
        data.update({"items": items if items else [text]})

    elif intent == "timer":
        match = re.search(
            r"(\d+(?:[.,]\d+)?)\s*(hours?|hrs?|h|minutes?|mins?|min|m|seconds?|secs?|s)\b",
            text,
            re.IGNORECASE,
        )
        if match:
            data["duration"] = {"value": float(match.group(1).replace(",", ".")), "unit": match.group(2).lower()}
        else:
            val = numbers[0] if numbers else 25.0
            data["duration"] = {"value": val, "unit": "min"}
        label_match = re.search(r"(?:for|van|voor)\s+([\w\s]+?)(?:timer|$)", text, re.IGNORECASE)
        data["label"] = label_match.group(1).strip() if label_match else "Focus"

    elif intent == "event":
        data["title"] = text
        time_match = re.search(r"(\d{1,2}(?::\d{2})?\s*(?:am|pm|uur)?|\b(?:tomorrow|morgen|friday|vrijdag|monday|maandag)\b)", text, re.IGNORECASE)
        data["datetime"] = time_match.group(0) if time_match else "Upcoming"

    elif intent == "reminder":
        task_clean = re.sub(r"^(?:remind me to|don't forget to|herinner mij eraan om|vergeet niet om)\s+", "", text, flags=re.IGNORECASE)
        data.update({"task": task_clean, "when": "Later today / specified time"})

    elif intent == "habit":
        data.update({"habit": text, "frequency": "Daily / Recurring"})

    elif intent == "color":
        hex_match = re.search(r"#[0-9a-fA-F]{3,8}\b", text)
        rgb_match = re.search(r"rgb\([^)]+\)", text, re.IGNORECASE)
        data["color"] = hex_match.group(0) if hex_match else rgb_match.group(0) if rgb_match else text.strip()

    elif intent == "expense":
        data.update({
            "amount": numbers[0] if numbers else None,
            "currency": "EUR" if "€" in text or "euro" in text.lower() else "USD" if "$" in text else None,
            "description": text,
        })

    elif intent == "convert":
        m = re.search(r"(\d+(?:[.,]\d+)?)\s*([a-zA-Z]+)\s*(?:to|in|naar|omrekenen naar)\s*([a-zA-Z]+)", text, re.IGNORECASE)
        if m:
            val = float(m.group(1).replace(",", "."))
            from_u = m.group(2).lower()
            to_u = m.group(3).lower()
            # Standard conversion lookup
            res = None
            if from_u in ("miles", "mijl", "mi") and to_u in ("km", "kilometer"):
                res = round(val * 1.60934, 2)
            elif from_u in ("km", "kilometer") and to_u in ("miles", "mijl", "mi"):
                res = round(val / 1.60934, 2)
            elif from_u in ("kg", "kilo") and to_u in ("lbs", "pounds", "pond"):
                res = round(val * 2.20462, 2)
            elif from_u in ("f", "fahrenheit") and to_u in ("c", "celsius"):
                res = round((val - 32) * 5.0 / 9.0, 2)
            data.update({"value": val, "from_unit": from_u, "to_unit": to_u, "result": res})
        else:
            data.update({"source_value": numbers[0] if numbers else None, "note": text})

    elif intent == "travel":
        dest_match = re.search(r"(?:to|naar|in)\s+([A-Z][a-zA-Z\s]+)", text)
        dest = dest_match.group(1).strip() if dest_match else "Destination"
        mode = "flight" if "flight" in text.lower() or "vlucht" in text.lower() else "train" if "train" in text.lower() or "trein" in text.lower() else "trip"
        data.update({"destination": dest, "transport_mode": mode})

    elif intent == "poll":
        options = [o.strip(" ?.") for o in re.split(r"\s+(?:or|of|vs)\s+", text, flags=re.IGNORECASE) if o.strip(" ?.")]
        data.update({"options": options if options else ["Option A", "Option B"]})

    elif intent == "contact":
        emails = re.findall(r"[\w.+-]+@[\w-]+\.[\w.-]+", text)
        phones = re.findall(r"\+?[\d][\d\s().-]{6,}\d", text)
        data.update({"name": text.split()[0] if text.split() else "Contact", "emails": emails, "phones": phones})

    elif intent == "link":
        urls = re.findall(r"https?://[^\s]+", text)
        data.update({"urls": urls, "note": text})

    elif intent == "countdown":
        data.update({"milestone": text, "days_left": int(numbers[0]) if numbers else 7})

    elif intent == "timezone":
        data.update({"query": text})

    elif intent == "random":
        data.update({"action": "roll/pick", "text": text})

    elif intent == "goal":
        target = numbers[0] if numbers else 100.0
        current = numbers[1] if len(numbers) > 1 else 0.0
        data.update({"target": target, "current": current, "title": text})

    else:
        # Fallback / note
        data.update({"title": "Note", "text": text})

    return data


class DeterministicComposer:
    """Assembles layout structures and parsed cards for single, stacked, or composite UI outputs."""

    def compose_single(self, intent: str, text: str, confidence: float, is_ghost: bool = False, alt_options: Optional[List[str]] = None) -> ComposedLayout:
        spec = COMPONENT_REGISTRY.get(intent)
        title = spec.title if spec else intent.capitalize()
        card_data = parse_component_slots(intent, text)
        card = ComposedCard(
            component_id=intent,
            title=title,
            card_data=card_data,
            source_text=text,
            confidence=confidence,
            is_ghost=is_ghost,
            alternative_options=alt_options or [],
        )
        layout_type = "GHOST_CARD" if is_ghost else "SINGLE_CARD"
        return ComposedLayout(
            layout_type=layout_type,
            cards=[card],
            summary_text=f"{title}: {text[:60]}",
            metadata={"primary_intent": intent, "confidence": confidence},
        )

    def compose_stacked(self, spans_data: List[Tuple[str, str, float]]) -> ComposedLayout:
        """Composes multiple independent cards into a unified stacked layout."""
        cards: List[ComposedCard] = []
        for intent, span_text, conf in spans_data:
            spec = COMPONENT_REGISTRY.get(intent)
            title = spec.title if spec else intent.capitalize()
            card_data = parse_component_slots(intent, span_text)
            cards.append(
                ComposedCard(
                    component_id=intent,
                    title=title,
                    card_data=card_data,
                    source_text=span_text,
                    confidence=conf,
                )
            )

        intents_str = " + ".join(c.component_id for c in cards)
        return ComposedLayout(
            layout_type="STACKED_CARDS",
            cards=cards,
            summary_text=f"Multi-intent ({intents_str})",
            metadata={"span_count": len(cards), "intents": [c.component_id for c in cards]},
        )

    def compose_composite_pattern(self, pattern_id: str, query: str, confidence: float) -> ComposedLayout:
        """Composes an interconnected composite pattern with shared slot binding."""
        pattern_spec = COMPONENT_REGISTRY.get(pattern_id)
        if not pattern_spec:
            return self.compose_single("note", query, confidence)

        sub_cards: List[ComposedCard] = []
        for sub_id in pattern_spec.sub_component_ids:
            sub_spec = COMPONENT_REGISTRY.get(sub_id)
            title = sub_spec.title if sub_spec else sub_id.capitalize()
            card_data = parse_component_slots(sub_id, query)
            sub_cards.append(
                ComposedCard(
                    component_id=sub_id,
                    title=title,
                    card_data=card_data,
                    source_text=query,
                    confidence=confidence,
                )
            )

        return ComposedLayout(
            layout_type="COMPOSITE_PATTERN",
            cards=sub_cards,
            summary_text=f"Composite: {pattern_spec.title}",
            metadata={"pattern_id": pattern_id, "confidence": confidence},
        )

    def compose_choose_modal(self, option_a: str, option_b: str, text: str, confidence_a: float, confidence_b: float) -> ComposedLayout:
        """Presents an ambiguous near-tie as an explicit two-way choice modal."""
        card_a = ComposedCard(
            component_id=option_a,
            title=(COMPONENT_REGISTRY.get(option_a).title if option_a in COMPONENT_REGISTRY else option_a),
            card_data=parse_component_slots(option_a, text),
            source_text=text,
            confidence=confidence_a,
            alternative_options=[option_b],
        )
        card_b = ComposedCard(
            component_id=option_b,
            title=(COMPONENT_REGISTRY.get(option_b).title if option_b in COMPONENT_REGISTRY else option_b),
            card_data=parse_component_slots(option_b, text),
            source_text=text,
            confidence=confidence_b,
            alternative_options=[option_a],
        )
        return ComposedLayout(
            layout_type="CHOOSE_MODAL",
            cards=[card_a, card_b],
            summary_text=f"Ambiguous choice: {option_a} vs {option_b}",
            metadata={"options": [option_a, option_b], "confidences": [confidence_a, confidence_b]},
        )
