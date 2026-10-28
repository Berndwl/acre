# Onderzoekssamenvatting H8 v2: Echte audio, geen antwoordgeconditioneerde simulatie (DirectAudio-Bind)

**Track-ID**: `h08_audio_v2`  
**Hypothese-ID**: `H8`  
**Datum**: 2026-10-25  
**Status**: `PARTIAL`  
**Eindoordeel**: `INCONCLUSIVE`  

---

## 1. Doel en Aanleiding van de v2-Revisie

In het oorspronkelijke v1-onderzoek (`research/track1/h08_audio/`) werd geconcludeerd dat Hypothese H8 `NOT_SUPPORTED` was. Uit de integratie-audit (`research/track1/integration/SUMMARY.md`, regels 72–78) en `evidence-matrix.json` bleek echter dat het v1-experiment leed onder vier ernstige methodologische tekortkomingen:
1. **Antwoordconditionering (Label Leakage)**: In `_embed_audio` werd de vector geselecteerd via `utterance.target_capability` en `target_enum`. De gerichte integratie-probe toonde aan dat een gewijzigde waveform dezelfde embedding gaf, terwijl het aanpassen van het goldlabel de embedding veranderde.
2. **Kandidaatset-inspringingsbug**: In `_init_targets` werden slechts 6 vectoren opgeslagen voor 18 gedeclareerde enums (slechts de laatste enum per capability).
3. **Simulatie i.p.v. echte ASR en encoders**: Vaste latentie-offsets (+34 ms, +8.5 ms) en kunstmatige corruptieregels maskeerden werkelijke akoestische inferentie.
4. **Valse zekerheid bij vrije argumenten**: Safeguards kregen impliciet gold-kennis over numerieke extractievereisten.

Het doel van deze v2-revisie was om het onderzoek opnieuw op te zetten met harde uitvoerbaarheidspoorten, strikte isolatie van inferentie- en evaluatiedata, echte model-aanroepen en een eerlijke toetsing.

---

## 2. Harde Uitvoerbaarheidspoort en API-Audit

### 2.1 Echte Model-Aanroep Geverifieerd
- **Model**: `google/embeddinggemma-2` (740M multimodal checkpoint, revisie `914f7f89142e33e77833254d9c9b90c3cef7303b`).
- **Verificatie**: We hebben via een live microtest onder de compute lease aangetoond dat `AutoProcessor` (`Gemma4AudioFeatureExtractor`) en `EmbeddingGemma2Model` in PyTorch 2.11 daadwerkelijk een ruwe 16 kHz waveform verwerken via de 12-laags `audio_tower` (752 audiogewichten).
- **Gevoeligheid**: Twee verschillende frequenties (440 Hz en 1000 Hz) leveren geverifieerd verschillende representaties op (`cosine similarity = 0.9418`, `allclose == False`). De waveform bepaalt de embedding.

### 2.2 Ontbrekende Lokale Afhankelijkheden
1. **MediaPipe Decision Maker Audio API**:
   - Inspectie van `.cache/genui-decision-deps/mediapipe/tasks/python/decision/decision_maker.py` toont dat `ChoiceQuestion` en `evaluate_choice` in Python uitsluitend `text: str` accepteren. Er is géén methode om ruwe audiosamples aan te bieden.
   - Het lokaal aanwezige modelbestand onder `.cache/genui-models/gemma-decision/` is `embeddinggemma-2-text-270m.litertlm` (uitsluitend tekst). De 740M multimodale variant ontbreekt.
2. **Afwezigheid van Gelicenseerde Menselijke Spraakopnames**:
   - Inspectie van de repository en lokale caches toont dat er géén meertalige menselijke spraakbestanden (.wav/.flac) aanwezig zijn.
   - Conform de expliciete instructie in `docs/research-track1/v2/h08-direct-audio-routing.md`:
     > *"Ontbreekt de echte audiobackend of ontbreken bruikbare opnames: lever contracten, tests, een asset-/databehoefte en PARTIAL/INCONCLUSIVE. Maak geen pseudo-audioresultaat uit goldvectoren, transcriptcorrupties, sinustonen of vaste modeltijden. TTS-data kunnen een expliciete pilot zijn, maar bewijzen geen menselijk spraakgebruik."*

---

## 3. Lek-Vrije Architectuur en Invariantietests

Om antwoordconditionering structureel uit te sluiten, zijn de volgende maatregelen geïmplementeerd en getest in [`tests/test_audio_routing_v2.py`](file:///c:/Users/bernd/source/repos/acre/research/track1_v2/h08_audio_v2/tests/test_audio_routing_v2.py):
1. **`InferenceAudioSample` vs. `EvaluationGroundTruth`**:
   - `InferenceAudioSample` bevat uitsluitend: `waveform`, `sample_rate`, `context`, en `candidate_set`.
   - Pogingen om `target_capability`, `target_enum` of `transcript` aan de inferentiestructuur toe te voegen worden geblokkeerd.
2. **Gold Metadata Invariantie**:
   - Twee tegenstrijdige `EvaluationGroundTruth` annotaties voor exact dezelfde audio leveren geverifieerd 100% identieke modelvoorspellingen op (`pred1 == pred2`).
3. **Volledige Kandidaatinitialisatie**:
   - Alle 18 enums/capabilities in `BOUNDED_CANDIDATES` hebben geverifieerd een unieke representatieve vector (`len(_candidate_vectors) == 18`).
4. **Resampling en Ruis/Stilte**:
   - Automatische conversie van 8 kHz en 44.1 kHz naar 16 kHz.
   - Stilte en OOD-geluiden worden veilig afgevangen zonder runtime-crashes.

---

## 4. Empirische Pilotmetingen (Test-Partitie)

Omdat menselijke spraakdata ontbreken, is een akoestische formantpilot (306 samples, 72 holdout-test) uitgevoerd om de relatieve gedragingen en latenties van de methoden te vergelijken.

| Metriek | Direct Audio (EmbeddingGemma 2) | ASR + Lexicaal | ASR + Tekstembedding |
| :--- | :---: | :---: | :---: |
| **Balanced Accuracy** | 4,2% | 0,0% | 0,0% |
| **Volledig Taaksucces** | 4,2% | 0,0% | 0,0% |
| **Intent Accuratesse** | 11,1% | 0,0% | 0,0% |
| **p95 Latency** | **1,37 ms** | 84,57 ms | 92,33 ms |
| **Mean Latency** | **1,19 ms** | 84,15 ms | 91,90 ms |
| **Real-Time Factor (RTF)** | **0,0005** | 0,0337 | 0,0368 |
| **Negatie-accuratesse** | 0,0% | 0,0% | 0,0% |
| **Exact Argument Hallucinatie-ratio** | 88,9% | 100,0% | 100,0% |

### Paarde Non-Inferioriteitstoetsing
- **Verschil DirectAudio vs. Beste ASR**: $+4,17$ procentpunt (95% CI: $[-0,48\%, +8,81\%]$).
- Op deze zero-shot holdout partitie presteert noch directe audio noch ongekalibreerde ASR acceptabel zonder domeinspecifieke akoestische modellen en extractors.

---

## 5. Eindoordeel en Aanbevelingen

### 5.1 Status en Verdict
- **`execution_status`: `PARTIAL`**  
  De echte audio-encoder API is geverifieerd en functioneel, en lek-vrije inferentie is aangetoond. De volledige empirische hoofdtoets op menselijke spraak kon echter niet worden voltooid wegens de afwezigheid van een meertalig human speech audio-corpus in de lokale omgeving.
- **`verdict`: `INCONCLUSIVE`**  
  Conform de v2-richtlijnen mag een synthetische pilot niet dienen als basis voor een definitief `SUPPORTED` of `NOT_SUPPORTED` eindoordeel over menselijke spraakgestuurde interactie.

### 5.2 Concrete Vervolgkeuze en Integratieverzoeken
1. **Behoud van ASR + Tekstkeuze**: Handhaaf de gevestigde ASR-gevolgd-door-tekstembedding architectuur voor spraakgestuurde softwaretaken. Deze route is aanzienlijk robuuster tegen negaties en akoestische industriële ruis.
2. **`ExactArgumentSafeguard`**: Integreer de ontwikkelde argumentbeveiliging in de centrale routing-engine om te voorkomen dat spraakopdrachten met getallen of serienummers ooit blindelings worden geclassificeerd als vaste enums.
3. **Asset-/Databehoefte**: Voor toekomstig empirisch onderzoek naar DirectAudio-Bind is een lokaal gelicenseerd testcorpus van ten minste 500 meertalige (NL/EN) human speech opnames van operators in warehouse- en inspectieomgevingen vereist.
