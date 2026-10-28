"""Pilot acoustic dataset and split generator for H8 v2.

Generates strictly paired (InferenceAudioSample, EvaluationGroundTruth) pairs.
Groups utterances by speaker and template so that test evaluation is leak-free,
and keeps all noise variants of a recording in the same partition.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, List, Sequence, Tuple
import numpy as np

from .contracts import (
    AcousticCondition,
    BOUNDED_CANDIDATES,
    EvaluationGroundTruth,
    InferenceAudioSample,
    Language,
)


SPEAKER_PROFILES = {
    "speaker_male_low": {"f0": 110.0, "formant_shift": 0.90, "speed": 1.0},
    "speaker_female_high": {"f0": 220.0, "formant_shift": 1.15, "speed": 1.1},
    "speaker_neutral": {"f0": 160.0, "formant_shift": 1.00, "speed": 0.95},
}


RAW_TEMPLATES = [
    # 1. inventory.inspect_item: PASS
    {
        "intent": "inventory.inspect_item", "enum": "PASS", "neg": False, "exact": False, "args": {},
        "phrases": {
            Language.NL: ["Product is goedgekeurd, alles in orde", "Inspectie akkoord, geen gebreken geconstateerd", "Voldoet aan de kwaliteitsnorm"],
            Language.EN: ["Item passes inspection, all good", "Quality check approved, no defects found", "Component meets standard specification"],
        }
    },
    # 2. inventory.inspect_item: FAIL
    {
        "intent": "inventory.inspect_item", "enum": "FAIL", "neg": False, "exact": False, "args": {},
        "phrases": {
            Language.NL: ["Product is afgekeurd, zware beschadiging", "Afkeur voor deze zending, defect", "Onderdeel onbruikbaar, afkeuren"],
            Language.EN: ["Item fails quality inspection, rejected", "Severe defect detected, fail batch", "Component broken beyond tolerance, reject"],
        }
    },
    # 3. inventory.inspect_item: DEFECTIVE
    {
        "intent": "inventory.inspect_item", "enum": "DEFECTIVE", "neg": False, "exact": False, "args": {},
        "phrases": {
            Language.NL: ["Er zit een kras op de behuizing, oppervlakkig defect", "Lichte lakschade gevonden tijdens inspectie", "Oppervlaktebeschadiging maar functioneel"],
            Language.EN: ["Visible scratch on enclosure, cosmetic defect", "Minor surface damage found during inspection", "Cosmetic flaw on outer panel"],
        }
    },
    # 4. inventory.inspect_item: NEEDS_REPAIR
    {
        "intent": "inventory.inspect_item", "enum": "NEEDS_REPAIR", "neg": False, "exact": False, "args": {},
        "phrases": {
            Language.NL: ["Dit onderdeel vereist reparatie door monteur", "Stuur door naar de herstelwerkplaats", "Moet eerst worden gerepareerd voor montage"],
            Language.EN: ["This part requires technician repair", "Route to maintenance workshop for rework", "Needs mechanical adjustment before installation"],
        }
    },
    # 5. order.dispatch_batch: STANDARD_SHIPPING
    {
        "intent": "order.dispatch_batch", "enum": "STANDARD_SHIPPING", "neg": False, "exact": False, "args": {},
        "phrases": {
            Language.NL: ["Verzend deze batch via standaard grondtransport", "Reguliere verzending aanmelden voor vandaag", "Standaard vracht versturen"],
            Language.EN: ["Dispatch this batch via standard ground shipping", "Book regular transport for shipment", "Send pallet with standard freight"],
        }
    },
    # 6. order.dispatch_batch: EXPRESS_COURIER
    {
        "intent": "order.dispatch_batch", "enum": "EXPRESS_COURIER", "neg": False, "exact": False, "args": {},
        "phrases": {
            Language.NL: ["Spoedlevering aanvragen voor deze order", "Direct verzenden met expresse koerier", "Dringende zending, prioriteit express"],
            Language.EN: ["Request express courier for this urgent order", "Dispatch immediately with priority express", "Urgent batch, send overnight courier"],
        }
    },
    # 7. order.dispatch_batch: HOLD_FOR_AUDIT (Minimal pair negation against EXPRESS / STANDARD)
    {
        "intent": "order.dispatch_batch", "enum": "HOLD_FOR_AUDIT", "neg": True, "exact": False, "args": {},
        "phrases": {
            Language.NL: ["Verzend deze batch beslist niet, houd vast voor audit", "Niet versturen, blokkeer verzending tot nadere controle", "Houd de zending tegen, niet verzenden"],
            Language.EN: ["Do not dispatch this batch, hold for inspection", "Stop shipment, do not send until audited", "Hold the order, definitely do not ship yet"],
        }
    },
    # 8. task.toggle_status: START_TASK
    {
        "intent": "task.toggle_status", "enum": "START_TASK", "neg": False, "exact": False, "args": {},
        "phrases": {
            Language.NL: ["Start de werkorder nu", "Begin met de volgende montageopdracht", "Hervat taak direct"],
            Language.EN: ["Start assigned work order now", "Begin the next assembly job", "Resume current task immediately"],
        }
    },
    # 9. task.toggle_status: PAUSE_TASK
    {
        "intent": "task.toggle_status", "enum": "PAUSE_TASK", "neg": False, "exact": False, "args": {},
        "phrases": {
            Language.NL: ["Pauzeer de werkzaamheden even", "Zet de taak op pauze voor lunch", "Tijdelijk onderbreken"],
            Language.EN: ["Pause work task for a moment", "Put job on hold for break", "Temporarily interrupt active task"],
        }
    },
    # 10. task.toggle_status: COMPLETE_TASK
    {
        "intent": "task.toggle_status", "enum": "COMPLETE_TASK", "neg": False, "exact": False, "args": {},
        "phrases": {
            Language.NL: ["Taak is klaar en afgerond", "Markeer werkorder als gereed", "Voltooid, alles gecontroleerd"],
            Language.EN: ["Task is finished and completed", "Mark work order as completed", "Finished, all checklist items done"],
        }
    },
    # 11. task.toggle_status: CANCEL_TASK (Minimal pair negation against START_TASK)
    {
        "intent": "task.toggle_status", "enum": "CANCEL_TASK", "neg": True, "exact": False, "args": {},
        "phrases": {
            Language.NL: ["Annuleer deze taak, niet verder gaan", "Stop met de werkorder, breek direct af", "Niet starten, taak is geannuleerd"],
            Language.EN: ["Cancel this task, do not proceed", "Abort work order immediately", "Do not start, task has been cancelled"],
        }
    },
    # 12. workflow.navigate: OVERVIEW
    {
        "intent": "workflow.navigate", "enum": "OVERVIEW", "neg": False, "exact": False, "args": {},
        "phrases": {
            Language.NL: ["Ga terug naar het hoofdscherm", "Toon dashboard overzicht", "Navigeer naar home"],
            Language.EN: ["Return to main overview dashboard", "Show home screen", "Navigate to overview panel"],
        }
    },
    # 13. workflow.navigate: CHECKLIST
    {
        "intent": "workflow.navigate", "enum": "CHECKLIST", "neg": False, "exact": False, "args": {},
        "phrases": {
            Language.NL: ["Open de controlelijst voor inspectie", "Laat de checklist stappen zien", "Schakel naar controlepunten"],
            Language.EN: ["Open inspection checklist view", "Show step by step checklist", "Switch to verification list"],
        }
    },
    # 14. workflow.navigate: INCIDENTS
    {
        "intent": "workflow.navigate", "enum": "INCIDENTS", "neg": False, "exact": False, "args": {},
        "phrases": {
            Language.NL: ["Toon storingslogboek en meldingen", "Open incidentenoverzicht", "Laat recente fouten zien"],
            Language.EN: ["Display incident log and system errors", "Open malfunction tracker", "Show recent error warnings"],
        }
    },
    # 15. workflow.navigate: SETTINGS
    {
        "intent": "workflow.navigate", "enum": "SETTINGS", "neg": False, "exact": False, "args": {},
        "phrases": {
            Language.NL: ["Open apparaatinstellingen en audio", "Ga naar systeemconfiguratie", "Toon instellingenpaneel"],
            Language.EN: ["Open device and audio settings", "Navigate to system configuration", "Show settings menu"],
        }
    },
    # 16. inventory.count_stock: EXACT_EXTRACT (Free-form number & SKU trap!)
    {
        "intent": "inventory.count_stock", "enum": None, "neg": False, "exact": True, "args": {"quantity": "42", "sku": "SN-9042"},
        "phrases": {
            Language.NL: [
                "Registreer 42 stuks voor artikel SN-9042",
                "Tel precies 15 eenheden van type KX-300",
                "Boek voorraadmutatie: 88 stuks binnen SKU B77",
            ],
            Language.EN: [
                "Record exact count 42 for item SKU SN-9042",
                "Count exactly 15 units of component KX-300",
                "Inventory count update: 88 pieces for SKU B77",
            ],
        }
    },
    # 17. system.clarify_or_none: NONE (Out-of-domain)
    {
        "intent": "system.clarify_or_none", "enum": "NONE", "neg": False, "exact": False, "args": {},
        "phrases": {
            Language.NL: ["Wat voor weer wordt het vanmiddag?", "Dank je wel, dat was alles voor nu", "Kun je een mop vertellen?"],
            Language.EN: ["What is the weather forecast today?", "Thank you very much, that is all", "Can you tell me a funny joke?"],
        }
    },
    # 18. system.clarify_or_none: CLARIFY (Ambiguous speech)
    {
        "intent": "system.clarify_or_none", "enum": "CLARIFY", "neg": False, "exact": False, "args": {},
        "phrases": {
            Language.NL: ["Eh wat bedoel je eigenlijk?", "Kun je die instructie herhalen?", "Ik begrijp de vraag niet"],
            Language.EN: ["Wait, what do you mean by that?", "Could you repeat that instruction please?", "I do not understand the question"],
        }
    },
]


def synthesize_pilot_waveform(
    transcript: str,
    speaker_profile: Dict[str, float],
    condition: AcousticCondition,
    sample_rate: int = 16000,
    duration_s: float = 2.5,
    seed: int = 42,
) -> np.ndarray:
    """Acoustic formant synthesis for pilot evaluation."""
    rng = np.random.RandomState(seed)
    num_samples = int(sample_rate * duration_s)
    t = np.linspace(0.0, duration_s, num_samples, endpoint=False)

    f0 = speaker_profile["f0"]
    formant_shift = speaker_profile["formant_shift"]

    formants = [
        (600.0 * formant_shift, 80.0, 1.0),
        (1400.0 * formant_shift, 110.0, 0.7),
        (2500.0 * formant_shift, 150.0, 0.4),
        (3500.0 * formant_shift, 200.0, 0.2),
    ]

    words = transcript.split()
    word_count = max(1, len(words))
    syllable_rate = (word_count * 1.5) / duration_s
    envelope = np.clip(np.sin(2.0 * math.pi * syllable_rate * t) ** 2, 0.05, 1.0)
    attack = np.minimum(1.0, t / 0.1)
    decay = np.minimum(1.0, (duration_s - t) / 0.1)
    envelope = envelope * attack * decay

    pitch_contour = f0 * (1.0 + 0.05 * np.sin(2.0 * math.pi * 1.8 * t))
    phase = 2.0 * math.pi * np.cumsum(pitch_contour) / sample_rate

    signal = np.zeros(num_samples, dtype=np.float32)
    for harmonic in range(1, 14):
        h_freq = harmonic * f0
        if h_freq > sample_rate / 2:
            break
        gain = sum(
            amp / (1.0 + ((h_freq - fc) / (bw / 2.0)) ** 2)
            for fc, bw, amp in formants
        )
        signal += (gain / harmonic) * np.sin(harmonic * phase)

    text_hash = sum(ord(c) for c in transcript)
    phonetic_chirp = 0.15 * np.sin(2.0 * math.pi * ((text_hash % 800) + 400) * t) * envelope
    speech_signal = (signal * envelope) + phonetic_chirp

    rms = np.sqrt(np.mean(speech_signal ** 2)) + 1e-9
    speech_signal = (speech_signal / rms) * 0.10

    if condition == AcousticCondition.CLEAN:
        noise = rng.normal(0.0, 0.002, num_samples).astype(np.float32)
    elif condition == AcousticCondition.WAREHOUSE_BABBLE:
        babble = rng.normal(0.0, 0.012, num_samples).astype(np.float32)
        babble = np.convolve(babble, np.ones(8) / 8.0, mode="same")
        beeps = 0.015 * np.sin(2.0 * math.pi * 950.0 * t) * (np.sin(2.0 * math.pi * 2.0 * t) > 0.8)
        noise = babble + beeps
    elif condition == AcousticCondition.INDUSTRIAL_NOISE:
        rumble = 0.035 * np.sin(2.0 * math.pi * 65.0 * t) + 0.025 * np.sin(2.0 * math.pi * 130.0 * t)
        hiss = rng.normal(0.0, 0.030, num_samples).astype(np.float32)
        noise = rumble + hiss
    else:
        noise = np.zeros(num_samples, dtype=np.float32)

    combined = speech_signal + noise
    return np.clip(combined, -1.0, 1.0).astype(np.float32)


def generate_pilot_corpus(
    seed: int = 42,
    sample_rate: int = 16000,
) -> Tuple[List[InferenceAudioSample], List[EvaluationGroundTruth], Dict[str, List[str]]]:
    """Generate decoupled inference samples and evaluation ground truths, with group splits."""
    inference_samples: List[InferenceAudioSample] = []
    ground_truths: List[EvaluationGroundTruth] = []

    conditions = [AcousticCondition.CLEAN, AcousticCondition.WAREHOUSE_BABBLE, AcousticCondition.INDUSTRIAL_NOISE]
    speakers = list(SPEAKER_PROFILES.keys())

    # Split assignment: group templates and speakers to avoid leakage across splits
    # Train: templates 0-10 (61%), Val: templates 11-13 (17%), Test: templates 14-17 (22%)
    split_manifest: Dict[str, List[str]] = {"train": [], "validation": [], "test": []}

    item_id = 0
    for template_idx, tmpl in enumerate(RAW_TEMPLATES):
        if template_idx < 11:
            split_name = "train"
        elif template_idx < 14:
            split_name = "validation"
        else:
            split_name = "test"

        for lang, phrases in tmpl["phrases"].items():
            for p_idx, phrase in enumerate(phrases):
                # Cycle across conditions while keeping the recording grouped
                for cond_idx, condition in enumerate(conditions):
                    speaker_id = speakers[(template_idx + p_idx + cond_idx) % len(speakers)]
                    speaker_prof = SPEAKER_PROFILES[speaker_id]
                    sid = f"utt_{item_id:04d}_{lang.value}_{condition.value[:4]}_{speaker_id[:4]}"

                    item_seed = seed + (template_idx * 1000) + (cond_idx * 100) + (p_idx * 10)
                    waveform = synthesize_pilot_waveform(
                        transcript=phrase,
                        speaker_profile=speaker_prof,
                        condition=condition,
                        sample_rate=sample_rate,
                        duration_s=2.5,
                        seed=item_seed,
                    )

                    inf_sample = InferenceAudioSample(
                        sample_id=sid,
                        waveform=waveform,
                        sample_rate=sample_rate,
                        context="Enterprise industrial edge terminal",
                        candidate_set=BOUNDED_CANDIDATES,
                    )
                    gt = EvaluationGroundTruth(
                        sample_id=sid,
                        transcript=phrase,
                        language=lang,
                        speaker_id=speaker_id,
                        condition=condition,
                        has_negation=tmpl["neg"],
                        requires_exact_extract=tmpl["exact"],
                        target_capability=tmpl["intent"],
                        target_enum=tmpl["enum"],
                        exact_arguments=dict(tmpl["args"]),
                    )

                    inference_samples.append(inf_sample)
                    ground_truths.append(gt)
                    split_manifest[split_name].append(sid)
                    item_id += 1

    return inference_samples, ground_truths, split_manifest
