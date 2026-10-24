"""Synthetic acoustic dataset generation with stratified speech, noise, language and negation conditions.

Per COMMON.md and prompt H8:
- Uses deterministic synthetic audio profiles; no user voice recordings.
- Stratified across Languages (NL, EN), Speakers, Noise conditions, Negations, and Free-Form Extraction requests.
"""
from __future__ import annotations

import math
import numpy as np
from typing import Dict, List, Sequence, Tuple

from .contracts import (
    AcousticCondition,
    AudioUtterance,
    Language,
)


SPEAKER_PROFILES = {
    "speaker_male_low": {"f0": 110.0, "formant_shift": 0.90, "speed": 1.0},
    "speaker_female_high": {"f0": 220.0, "formant_shift": 1.15, "speed": 1.1},
    "speaker_neutral": {"f0": 160.0, "formant_shift": 1.00, "speed": 0.95},
}


RAW_TEMPLATES = [
    # 1. inventory.inspect_item -> PASS
    {
        "intent": "inventory.inspect_item", "enum": "PASS", "neg": False, "exact": False, "args": {},
        "transcripts": {
            Language.NL: ["Product is goedgekeurd, alles in orde", "Inspectie akkoord, geen gebreken geconstateerd", "Voldoet aan de kwaliteitsnorm"],
            Language.EN: ["Item passes inspection, all good", "Quality check approved, no defects found", "Component meets standard specification"],
        }
    },
    # 2. inventory.inspect_item -> FAIL
    {
        "intent": "inventory.inspect_item", "enum": "FAIL", "neg": False, "exact": False, "args": {},
        "transcripts": {
            Language.NL: ["Product is afgekeurd, zware beschadiging", "Afkeur voor deze zending, defect", "Onderdeel onbruikbaar, afkeuren"],
            Language.EN: ["Item fails quality inspection, rejected", "Severe defect detected, fail batch", "Component broken beyond tolerance, reject"],
        }
    },
    # 3. inventory.inspect_item -> DEFECTIVE
    {
        "intent": "inventory.inspect_item", "enum": "DEFECTIVE", "neg": False, "exact": False, "args": {},
        "transcripts": {
            Language.NL: ["Er zit een kras op de behuizing, oppervlakkig defect", "Lichte lakschade gevonden tijdens inspectie", "Oppervlaktebeschadiging maar functioneel"],
            Language.EN: ["Visible scratch on enclosure, cosmetic defect", "Minor surface damage found during inspection", "Cosmetic flaw on outer panel"],
        }
    },
    # 4. inventory.inspect_item -> NEEDS_REPAIR
    {
        "intent": "inventory.inspect_item", "enum": "NEEDS_REPAIR", "neg": False, "exact": False, "args": {},
        "transcripts": {
            Language.NL: ["Dit onderdeel vereist reparatie door monteur", "Stuur door naar de herstelwerkplaats", "Moet eerst worden gerepareerd voor montage"],
            Language.EN: ["This part requires technician repair", "Route to maintenance workshop for rework", "Needs mechanical adjustment before installation"],
        }
    },
    # 5. order.dispatch_batch -> STANDARD_SHIPPING
    {
        "intent": "order.dispatch_batch", "enum": "STANDARD_SHIPPING", "neg": False, "exact": False, "args": {},
        "transcripts": {
            Language.NL: ["Verzend deze batch via standaard grondtransport", "Reguliere verzending aanmelden voor vandaag", "Standaard vracht versturen"],
            Language.EN: ["Dispatch this batch via standard ground shipping", "Book regular transport for shipment", "Send pallet with standard freight"],
        }
    },
    # 6. order.dispatch_batch -> EXPRESS_COURIER
    {
        "intent": "order.dispatch_batch", "enum": "EXPRESS_COURIER", "neg": False, "exact": False, "args": {},
        "transcripts": {
            Language.NL: ["Spoedlevering aanvragen voor deze order", "Direct verzenden met expresse koerier", "Dringende zending, prioriteit express"],
            Language.EN: ["Request express courier for this urgent order", "Dispatch immediately with priority express", "Urgent batch, send overnight courier"],
        }
    },
    # 7. order.dispatch_batch -> HOLD_FOR_AUDIT (Explicit Negation / Safety hold)
    {
        "intent": "order.dispatch_batch", "enum": "HOLD_FOR_AUDIT", "neg": True, "exact": False, "args": {},
        "transcripts": {
            Language.NL: ["Verzend deze batch beslist niet, houd vast voor audit", "Niet versturen, blokkeer verzending tot nadere controle", "Houd de zending tegen, niet verzenden"],
            Language.EN: ["Do not dispatch this batch, hold for inspection", "Stop shipment, do not send until audited", "Hold the order, definitely do not ship yet"],
        }
    },
    # 8. task.toggle_status -> START_TASK
    {
        "intent": "task.toggle_status", "enum": "START_TASK", "neg": False, "exact": False, "args": {},
        "transcripts": {
            Language.NL: ["Start de werkorder nu", "Begin met de volgende montageopdracht", "Hervat taak direct"],
            Language.EN: ["Start assigned work order now", "Begin the next assembly job", "Resume current task immediately"],
        }
    },
    # 9. task.toggle_status -> PAUSE_TASK
    {
        "intent": "task.toggle_status", "enum": "PAUSE_TASK", "neg": False, "exact": False, "args": {},
        "transcripts": {
            Language.NL: ["Pauzeer de werkzaamheden even", "Zet de taak op pauze voor lunch", "Tijdelijk onderbreken"],
            Language.EN: ["Pause work task for a moment", "Put job on hold for break", "Temporarily interrupt active task"],
        }
    },
    # 10. task.toggle_status -> COMPLETE_TASK
    {
        "intent": "task.toggle_status", "enum": "COMPLETE_TASK", "neg": False, "exact": False, "args": {},
        "transcripts": {
            Language.NL: ["Taak is klaar en afgerond", "Markeer werkorder als gereed", "Voltooid, alles gecontroleerd"],
            Language.EN: ["Task is finished and completed", "Mark work order as completed", "Finished, all checklist items done"],
        }
    },
    # 11. task.toggle_status -> CANCEL_TASK (Explicit Negation / Cancellation)
    {
        "intent": "task.toggle_status", "enum": "CANCEL_TASK", "neg": True, "exact": False, "args": {},
        "transcripts": {
            Language.NL: ["Annuleer deze taak, niet verder gaan", "Stop met de werkorder, breek direct af", "Niet starten, taak is geannuleerd"],
            Language.EN: ["Cancel this task, do not proceed", "Abort work order immediately", "Do not start, task has been cancelled"],
        }
    },
    # 12. workflow.navigate -> OVERVIEW
    {
        "intent": "workflow.navigate", "enum": "OVERVIEW", "neg": False, "exact": False, "args": {},
        "transcripts": {
            Language.NL: ["Ga terug naar het hoofdscherm", "Toon dashboard overzicht", "Navigeer naar home"],
            Language.EN: ["Return to main overview dashboard", "Show home screen", "Navigate to overview panel"],
        }
    },
    # 13. workflow.navigate -> CHECKLIST
    {
        "intent": "workflow.navigate", "enum": "CHECKLIST", "neg": False, "exact": False, "args": {},
        "transcripts": {
            Language.NL: ["Open de controlelijst voor inspectie", "Laat de checklist stappen zien", "Schakel naar controlepunten"],
            Language.EN: ["Open inspection checklist view", "Show step by step checklist", "Switch to verification list"],
        }
    },
    # 14. workflow.navigate -> INCIDENTS
    {
        "intent": "workflow.navigate", "enum": "INCIDENTS", "neg": False, "exact": False, "args": {},
        "transcripts": {
            Language.NL: ["Toon storingslogboek en meldingen", "Open incidentenoverzicht", "Laat recente fouten zien"],
            Language.EN: ["Display incident log and system errors", "Open malfunction tracker", "Show recent error warnings"],
        }
    },
    # 15. workflow.navigate -> SETTINGS
    {
        "intent": "workflow.navigate", "enum": "SETTINGS", "neg": False, "exact": False, "args": {},
        "transcripts": {
            Language.NL: ["Open apparaatinstellingen en audio", "Ga naar systeemconfiguratie", "Toon instellingenpaneel"],
            Language.EN: ["Open device and audio settings", "Navigate to system configuration", "Show settings menu"],
        }
    },
    # 16. inventory.count_stock -> REQUIRES_EXACT_EXTRACT (Free-form number & SKU trap!)
    {
        "intent": "inventory.count_stock", "enum": None, "neg": False, "exact": True, "args": {"quantity": "42", "sku": "SN-9042"},
        "transcripts": {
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
    # 17. system.clarify_or_none -> NONE / CLARIFY (Out of domain / chit-chat)
    {
        "intent": "system.clarify_or_none", "enum": "NONE", "neg": False, "exact": False, "args": {},
        "transcripts": {
            Language.NL: ["Wat voor weer wordt het vanmiddag?", "Dank je wel, dat was alles voor nu", "Kun je een grap vertellen?"],
            Language.EN: ["What is the weather like outside?", "Thank you, that is all for now", "Can you tell me a joke?"],
        }
    },
]


def synthesize_synthetic_audio(
    transcript: str,
    speaker_profile: Dict[str, float],
    condition: AcousticCondition,
    sample_rate: int = 16000,
    duration_s: float = 3.0,
    seed: int = 42,
) -> np.ndarray:
    """Generate deterministic acoustic waveform representing the speech utterance.

    Combines harmonic vocal tract modeling (F0 + Formant resonance bands)
    modulated by phoneme rhythm and energy envelopes derived from the transcript,
    plus acoustic noise matching the condition.
    """
    rng = np.random.RandomState(seed)
    num_samples = int(sample_rate * duration_s)
    t = np.linspace(0.0, duration_s, num_samples, endpoint=False)

    f0 = speaker_profile["f0"]
    formant_shift = speaker_profile["formant_shift"]

    # Characteristic formant resonances for speech
    formants = [
        (600.0 * formant_shift, 80.0, 1.0),    # F1: vowel height
        (1400.0 * formant_shift, 110.0, 0.7),  # F2: front/back
        (2500.0 * formant_shift, 150.0, 0.4),  # F3: speaker timbre
        (3500.0 * formant_shift, 200.0, 0.2),  # F4
    ]

    # Deterministic syllabic cadence from transcript
    words = transcript.split()
    word_count = max(1, len(words))
    syllable_rate = (word_count * 1.5) / duration_s
    envelope = np.clip(np.sin(2.0 * math.pi * syllable_rate * t) ** 2, 0.05, 1.0)
    # Smooth attack and decay
    attack = np.minimum(1.0, t / 0.1)
    decay = np.minimum(1.0, (duration_s - t) / 0.1)
    envelope = envelope * attack * decay

    # Pitch wobble / intonation contour
    pitch_contour = f0 * (1.0 + 0.05 * np.sin(2.0 * math.pi * 1.8 * t) + 0.02 * np.cos(2.0 * math.pi * 3.5 * t))
    phase = 2.0 * math.pi * np.cumsum(pitch_contour) / sample_rate

    # Harmonic excitation
    signal = np.zeros(num_samples, dtype=np.float32)
    for harmonic in range(1, 15):
        h_freq = harmonic * f0
        if h_freq > sample_rate / 2:
            break
        # Resonance filter gain
        gain = sum(
            amp / (1.0 + ((h_freq - fc) / (bw / 2.0)) ** 2)
            for fc, bw, amp in formants
        )
        signal += (gain / harmonic) * np.sin(harmonic * phase)

    # Word-specific phonetic spectral coloring (hash of phonemes)
    text_hash = sum(ord(c) for c in transcript)
    phonetic_chirp = 0.15 * np.sin(2.0 * math.pi * ((text_hash % 800) + 400) * t) * envelope
    speech_signal = (signal * envelope) + phonetic_chirp

    # Normalize speech signal RMS to 0.1 (-20 dBFS)
    rms = np.sqrt(np.mean(speech_signal ** 2)) + 1e-9
    speech_signal = (speech_signal / rms) * 0.10

    # Add acoustic background noise stratum
    if condition == AcousticCondition.CLEAN:
        # Subtle thermal / microphone floor (-40 dB, SNR > 30 dB)
        noise = rng.normal(0.0, 0.002, num_samples).astype(np.float32)
    elif condition == AcousticCondition.WAREHOUSE_BABBLE:
        # Diffuse multi-talker babble + forklift beeps (SNR ~ 18 dB)
        babble = rng.normal(0.0, 0.012, num_samples).astype(np.float32)
        # Low-pass filter for room acoustics
        babble = np.convolve(babble, np.ones(8) / 8.0, mode="same")
        beeps = 0.015 * np.sin(2.0 * math.pi * 950.0 * t) * (np.sin(2.0 * math.pi * 2.0 * t) > 0.8)
        noise = babble + beeps
    elif condition == AcousticCondition.INDUSTRIAL_NOISE:
        # Heavy machine rumble, pneumatic hiss (SNR ~ 10 dB)
        rumble = 0.035 * np.sin(2.0 * math.pi * 65.0 * t) + 0.025 * np.sin(2.0 * math.pi * 130.0 * t)
        hiss = rng.normal(0.0, 0.030, num_samples).astype(np.float32)
        noise = rumble + hiss
    else:
        noise = np.zeros(num_samples, dtype=np.float32)

    combined = speech_signal + noise
    # Peak limit
    combined = np.clip(combined, -1.0, 1.0)
    return combined.astype(np.float32)


def generate_benchmark_dataset(seed: int = 42) -> List[Tuple[AudioUtterance, np.ndarray]]:
    """Build the comprehensive stratified evaluation corpus."""
    dataset: List[Tuple[AudioUtterance, np.ndarray]] = []
    item_counter = 0

    conditions = [AcousticCondition.CLEAN, AcousticCondition.WAREHOUSE_BABBLE, AcousticCondition.INDUSTRIAL_NOISE]
    speakers = list(SPEAKER_PROFILES.keys())

    for template_idx, tmpl in enumerate(RAW_TEMPLATES):
        for lang, phrases in tmpl["transcripts"].items():
            for p_idx, transcript in enumerate(phrases):
                # Cycle across conditions and speakers systematically
                for cond_idx, condition in enumerate(conditions):
                    speaker_id = speakers[(template_idx + p_idx + cond_idx) % len(speakers)]
                    speaker_prof = SPEAKER_PROFILES[speaker_id]
                    utterance_id = f"utt_{item_counter:04d}_{lang.value}_{condition.value[:4]}_{speaker_id[:4]}"

                    item_seed = seed + (template_idx * 1000) + (cond_idx * 100) + (p_idx * 10)
                    waveform = synthesize_synthetic_audio(
                        transcript=transcript,
                        speaker_profile=speaker_prof,
                        condition=condition,
                        sample_rate=16000,
                        duration_s=3.0,
                        seed=item_seed,
                    )

                    utt = AudioUtterance(
                        id=utterance_id,
                        transcript=transcript,
                        language=lang,
                        speaker_id=speaker_id,
                        condition=condition,
                        has_negation=tmpl["neg"],
                        requires_exact_extract=tmpl["exact"],
                        target_capability=tmpl["intent"],
                        target_enum=tmpl["enum"],
                        exact_arguments=dict(tmpl["args"]),
                    )
                    dataset.append((utt, waveform))
                    item_counter += 1

    return dataset
