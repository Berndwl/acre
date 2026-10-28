"""Strict data contracts and candidate schemas for H8 v2.

Enforces structural impossibility of answer-conditioned simulation:
InferenceAudioSample contains ONLY acoustic waveform, sample rate, allowed context, and candidate set.
Gold labels are strictly isolated in EvaluationGroundTruth.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Sequence
import numpy as np


class AcousticCondition(str, Enum):
    CLEAN = "clean"
    WAREHOUSE_BABBLE = "warehouse_babble"
    INDUSTRIAL_NOISE = "industrial_noise"


class Language(str, Enum):
    NL = "nl"
    EN = "en"


@dataclass(frozen=True)
class DecisionCandidate:
    """A bounded candidate choice exposed to the model at inference time."""
    candidate_id: str          # e.g. "inventory.inspect_item:PASS"
    capability_id: str         # e.g. "inventory.inspect_item"
    enum_name: Optional[str]   # e.g. "PASS", or None for exact extraction
    description: str
    synonyms: Sequence[str] = field(default_factory=tuple)
    requires_exact_extract: bool = False


@dataclass(frozen=True)
class InferenceAudioSample:
    """The ONLY data structure exposed to model.predict().

    Contains ZERO gold labels, zero transcript, zero target attributes.
    """
    sample_id: str
    waveform: np.ndarray       # Float32 mono waveform
    sample_rate: int           # Native audio sample rate (e.g. 16000)
    context: str = ""          # Optional user dialogue context
    candidate_set: Sequence[DecisionCandidate] = field(default_factory=tuple)

    def __post_init__(self):
        # Enforce that no gold label attributes can be smuggled into the inference sample
        prohibited = {"target_capability", "target_enum", "transcript", "gold_label", "ground_truth", "has_negation", "requires_exact_extract"}
        for attr in prohibited:
            if hasattr(self, attr):
                raise ValueError(f"Prohibited label attribute '{attr}' detected on InferenceAudioSample!")


@dataclass(frozen=True)
class EvaluationGroundTruth:
    """Isolated ground-truth annotations for evaluator use only."""
    sample_id: str
    transcript: str
    language: Language
    speaker_id: str
    condition: AcousticCondition
    has_negation: bool
    requires_exact_extract: bool
    target_capability: str
    target_enum: Optional[str]
    exact_arguments: Dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class RoutingDecision:
    """Result of router inference."""
    sample_id: str
    capability_id: str
    enum_choice: Optional[str]
    confidence: float
    requires_exact_extract: bool
    extracted_arguments: Dict[str, str] = field(default_factory=dict)
    prediction_set: List[str] = field(default_factory=list)
    latency_breakdown_ms: Dict[str, float] = field(default_factory=dict)
    total_latency_ms: float = 0.0
    router_id: str = ""
    metadata: Dict[str, str] = field(default_factory=dict)


# Exact 18 discrete candidates across the enterprise domain (17 enums + 1 free extraction)
BOUNDED_CANDIDATES: Sequence[DecisionCandidate] = (
    # inventory.inspect_item (4 enums)
    DecisionCandidate(
        "inventory.inspect_item:PASS", "inventory.inspect_item", "PASS",
        "Item meets quality standards. Goedgekeurd, voldoet aan kwaliteitsnormen.",
        ("goedgekeurd", "pass", "akkoord", "in orde", "geen gebreken", "approved"),
    ),
    DecisionCandidate(
        "inventory.inspect_item:FAIL", "inventory.inspect_item", "FAIL",
        "Item fails inspection. Afgekeurd, ernstig defect, onbruikbaar.",
        ("afgekeurd", "fail", "onbruikbaar", "ongeschikt", "rejected", "severe defect"),
    ),
    DecisionCandidate(
        "inventory.inspect_item:DEFECTIVE", "inventory.inspect_item", "DEFECTIVE",
        "Item has cosmetic defect or scratch. Beschadigd, oppervlakkig defect, kras.",
        ("beschadigd", "kras", "defect", "deuk", "cosmetic", "surface damage"),
    ),
    DecisionCandidate(
        "inventory.inspect_item:NEEDS_REPAIR", "inventory.inspect_item", "NEEDS_REPAIR",
        "Item requires repair or maintenance. Vereist reparatie of herstel.",
        ("reparatie", "herstel", "repareren", "opknappen", "repair", "rework"),
    ),

    # order.dispatch_batch (3 enums)
    DecisionCandidate(
        "order.dispatch_batch:STANDARD_SHIPPING", "order.dispatch_batch", "STANDARD_SHIPPING",
        "Dispatch via standard freight. Standaardverzending over land, regulier transport.",
        ("standaard", "normaal", "regulier", "grondvervoer", "standard shipping", "regular transport"),
    ),
    DecisionCandidate(
        "order.dispatch_batch:EXPRESS_COURIER", "order.dispatch_batch", "EXPRESS_COURIER",
        "Dispatch immediately with priority express courier. Spoedverzending per koerier.",
        ("spoed", "express", "dringend", "direct verzenden", "express courier", "urgent"),
    ),
    DecisionCandidate(
        "order.dispatch_batch:HOLD_FOR_AUDIT", "order.dispatch_batch", "HOLD_FOR_AUDIT",
        "Hold batch, do not ship, wait for inspection. Vasthouden, beslist niet versturen, audit.",
        ("vasthouden", "hold", "niet verzenden", "beslist niet", "houd vast", "do not dispatch", "stop shipment"),
    ),

    # task.toggle_status (4 enums)
    DecisionCandidate(
        "task.toggle_status:START_TASK", "task.toggle_status", "START_TASK",
        "Start or resume assigned work order. Start of hervat werktaak.",
        ("start", "begin", "hervat", "aan de slag", "start task", "begin job"),
    ),
    DecisionCandidate(
        "task.toggle_status:PAUSE_TASK", "task.toggle_status", "PAUSE_TASK",
        "Temporarily pause work task. Pauzeer werkzaamheden, onderbreek taak.",
        ("pauze", "pauzeren", "onderbreek", "even stoppen", "pause", "hold job"),
    ),
    DecisionCandidate(
        "task.toggle_status:COMPLETE_TASK", "task.toggle_status", "COMPLETE_TASK",
        "Mark task as completed and verified. Rond taak succesvol af, gereed.",
        ("klaar", "afgerond", "voltooid", "gereed", "complete", "finished"),
    ),
    DecisionCandidate(
        "task.toggle_status:CANCEL_TASK", "task.toggle_status", "CANCEL_TASK",
        "Abort and cancel work task. Breek werkorder af en annuleer, niet starten.",
        ("annuleer", "afbreken", "stopzetten", "stop taak", "niet starten", "cancel", "abort"),
    ),

    # workflow.navigate (4 enums)
    DecisionCandidate(
        "workflow.navigate:OVERVIEW", "workflow.navigate", "OVERVIEW",
        "Navigate to dashboard overview home. Toon hoofdscherm of overzicht.",
        ("overzicht", "hoofdscherm", "dashboard", "home", "main overview"),
    ),
    DecisionCandidate(
        "workflow.navigate:CHECKLIST", "workflow.navigate", "CHECKLIST",
        "Open inspection checklist view. Toon controlelijst en stappen.",
        ("checklist", "controlelijst", "stappen", "verification list"),
    ),
    DecisionCandidate(
        "workflow.navigate:INCIDENTS", "workflow.navigate", "INCIDENTS",
        "Display incident log and system warnings. Toon storingslogboek en incidenten.",
        ("incidenten", "storingen", "foutenlog", "incident log", "error warnings"),
    ),
    DecisionCandidate(
        "workflow.navigate:SETTINGS", "workflow.navigate", "SETTINGS",
        "Open device settings menu. Toon systeem- en apparaatinstellingen.",
        ("instellingen", "configuratie", "settings", "device settings"),
    ),

    # inventory.count_stock (Exact Numeric/SKU Extraction - NOT an arbitrary closed enum!)
    DecisionCandidate(
        "inventory.count_stock:EXACT_EXTRACT", "inventory.count_stock", None,
        "Record exact inventory count and SKU number. Registreer getelde voorraad en artikelcode.",
        ("tel", "count", "stuks", "eenheden", "voorraadmutatie", "sku", "artikel"),
        requires_exact_extract=True,
    ),

    # system.clarify_or_none (2 enums)
    DecisionCandidate(
        "system.clarify_or_none:CLARIFY", "system.clarify_or_none", "CLARIFY",
        "Ambiguous command, request user clarification. Vraag verduidelijking aan gebruiker.",
        ("onduidelijk", "wat bedoel je", "herhaal", "clarify", "repeat"),
    ),
    DecisionCandidate(
        "system.clarify_or_none:NONE", "system.clarify_or_none", "NONE",
        "Unrelated conversation or greeting. Geen actie vereist, begroeting of weerbericht.",
        ("hallo", "bedankt", "weerbericht", "grap", "hello", "weather", "thanks"),
    ),
)
