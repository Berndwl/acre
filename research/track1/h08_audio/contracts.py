"""Typed contracts and schema definitions for H8 Direct Audio Routing."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Sequence


class AcousticCondition(str, Enum):
    CLEAN = "clean"
    WAREHOUSE_BABBLE = "warehouse_babble"
    INDUSTRIAL_NOISE = "industrial_noise"


class Language(str, Enum):
    NL = "nl"
    EN = "en"


@dataclass(frozen=True)
class EnumOption:
    name: str
    description: str
    synonyms: Sequence[str] = field(default_factory=tuple)


@dataclass(frozen=True)
class CapabilityDescriptor:
    id: str
    description: str
    requires_exact_extract: bool
    enums: Sequence[EnumOption] = field(default_factory=tuple)


# Enterprise Edge Bounded Capabilities Catalog
CAPABILITY_CATALOG: Dict[str, CapabilityDescriptor] = {
    "inventory.inspect_item": CapabilityDescriptor(
        id="inventory.inspect_item",
        description="Inspect item for damage, quality check or defects. Inspecteer productkwaliteit en schade.",
        requires_exact_extract=False,
        enums=(
            EnumOption("PASS", "Item meets quality standards. Goedgekeurd, voldoet aan normen.", ("goedgekeurd", "pass", "akkoord", "in orde", "geen gebreken")),
            EnumOption("FAIL", "Item fails inspection. Afgekeurd, ernstig defect.", ("afgekeurd", "fail", "onbruikbaar", "ongeschikt")),
            EnumOption("DEFECTIVE", "Item has cosmetic or minor defects. Beschadigd, oppervlakkig defect.", ("beschadigd", "kras", "defect", "deuk")),
            EnumOption("NEEDS_REPAIR", "Item requires repair or rework. Vereist reparatie of herstel.", ("reparatie", "herstel", "repareren", "opknappen")),
        ),
    ),
    "order.dispatch_batch": CapabilityDescriptor(
        id="order.dispatch_batch",
        description="Dispatch shipment or order batch. Verzend verzamelde batch of order.",
        requires_exact_extract=False,
        enums=(
            EnumOption("STANDARD_SHIPPING", "Send via standard ground shipping. Standaardverzending over land.", ("standaard", "normaal", "regulier", "grondvervoer")),
            EnumOption("EXPRESS_COURIER", "Send via urgent express courier. Spoedverzending per koerier.", ("spoed", "express", "dringend", "direct verzenden")),
            EnumOption("HOLD_FOR_AUDIT", "Hold batch, do not ship, wait for inspection. Vasthouden, niet versturen, audit vereist.", ("vasthouden", "hold", "niet verzenden", "niet versturen", "houd vast", "beslist niet", "blokkeren", "wachten", "stop shipment", "do not dispatch", "do not send")),
        ),
    ),
    "task.toggle_status": CapabilityDescriptor(
        id="task.toggle_status",
        description="Start, pause, complete or cancel work task. Wijzig taakstatus van werkorder.",
        requires_exact_extract=False,
        enums=(
            EnumOption("START_TASK", "Start or resume assigned task. Start of hervat werktaak.", ("start", "begin", "hervat", "aan de slag")),
            EnumOption("PAUSE_TASK", "Temporarily pause work task. Pauzeer werkzaamheden.", ("pauze", "pauzeren", "onderbreek", "even stoppen")),
            EnumOption("COMPLETE_TASK", "Mark task as finished and verified. Rond taak succesvol af.", ("klaar", "afgerond", "voltooid", "gereed")),
            EnumOption("CANCEL_TASK", "Abort and cancel work task. Breek werkorder af en annuleer.", ("annuleer", "afbreken", "stopzetten", "stop taak", "niet starten", "do not start", "cancel", "abort")),
        ),
    ),
    "workflow.navigate": CapabilityDescriptor(
        id="workflow.navigate",
        description="Switch screen view or navigate dashboard. Wissel weergave of scherm op dashboard.",
        requires_exact_extract=False,
        enums=(
            EnumOption("OVERVIEW", "Show dashboard overview. Toon hoofdscherm of overzicht.", ("overzicht", "hoofdscherm", "dashboard", "home")),
            EnumOption("CHECKLIST", "Show current inspection checklist. Toon inspectiechecklist.", ("checklist", "controlelijst", "stappen")),
            EnumOption("INCIDENTS", "Show incident and error logs. Toon incidenten en storingslogboek.", ("incidenten", "storingen", "foutenlog")),
            EnumOption("SETTINGS", "Open device and system settings. Toon apparaatinstellingen.", ("instellingen", "configuratie", "settings")),
        ),
    ),
    "inventory.count_stock": CapabilityDescriptor(
        id="inventory.count_stock",
        description="Record exact counted stock number and item SKU. Registreer exacte getelde voorraad en artikelnummer.",
        requires_exact_extract=True,  # Exact numbers and SKU IDs are NOT pure enums!
        enums=(),
    ),
    "system.clarify_or_none": CapabilityDescriptor(
        id="system.clarify_or_none",
        description="Unrelated conversation, ambiguous utterance or out-of-domain command. Buiten domein of onduidelijk.",
        requires_exact_extract=False,
        enums=(
            EnumOption("CLARIFY", "Request user clarification. Vraag verduidelijking aan gebruiker.", ("herhaal", "onduidelijk", "wat bedoel je")),
            EnumOption("NONE", "No system action needed. Geen actie vereist.", ("hallo", "bedankt", "tot ziens")),
        ),
    ),
}


@dataclass(frozen=True)
class AudioUtterance:
    id: str
    transcript: str
    language: Language
    speaker_id: str
    condition: AcousticCondition
    has_negation: bool
    requires_exact_extract: bool
    target_capability: str
    target_enum: Optional[str]
    exact_arguments: Dict[str, str] = field(default_factory=dict)
    sample_rate: int = 16000
    duration_s: float = 3.0


@dataclass(frozen=True)
class RoutingPrediction:
    capability_id: str
    enum_choice: Optional[str]
    confidence: float
    requires_exact_extract: bool
    extracted_arguments: Dict[str, str] = field(default_factory=dict)
    prediction_set: List[str] = field(default_factory=list)
    latency_ms: float = 0.0
    router_id: str = ""
    metadata: Dict[str, str] = field(default_factory=dict)
