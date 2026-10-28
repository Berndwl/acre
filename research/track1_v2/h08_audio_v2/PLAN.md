# Onderzoeksplan H8 v2: Echte audio-naar-keuze zonder antwoordgeconditioneerde simulatie

**Track-ID**: `h08_audio_v2`  
**Datum**: 2026-10-25  
**Status**: Vooraf vastgelegd onderzoeksplan conform `docs/research-track1/v2/COMMON.md`  

---

## 1. Primaire Hypothese en Deelclaims

### 1.1 Primaire Hypothese
> **Vraag**: Kan een werkelijk beschikbare audio-naar-tekst-embeddingroute korte spraak direct naar een eindige capability-/enumset routeren met voldoende kwaliteit en lagere end-to-end latency dan een echte ASR-pijplijn?

### 1.2 Getoetste Deelclaims
1. **Deelclaim C1 (Latency-voordeel)**: Directe audio-embedding behaalt ten minste 25% lagere p95 latency dan ASR + tekstroutering door eliminatie van de autoregressieve/CTC-transcriptiestap.
2. **Deelclaim C2 (Kwaliteitsbehoud op gesloten enums)**: Directe audio-retrieval behaalt op gesloten-keuze commando's een balanced intent/enum-accuratesse die binnen een non-inferioriteitsmarge van 3 procentpunt ($p < 0,05$) van de beste ASR-baseline blijft.
3. **Deelclaim C3 (Negatie-robuustheid)**: Directe audio-retrieval scoort op minimale negatie-paren (bijv. *"start taak"* vs. *"start de taak beslist niet"*) niet meer dan 3 procentpunt slechter dan bevestigende commando's.
4. **Deelclaim C4 (Exacte Argument Extractie vs. Enum Trap)**: Monolithische audio-embeddings kunnen vrije getallen en serienummers (SKU's) niet exact behouden. Beide routes moeten deterministisch escaleren naar abstention / extractie in plaats van enums te hallucineren.

---

## 2. Harde Scheiding en Preventie van Antwoordlekkage

Om de in v1 vastgestelde antwoordconditionering structureel onmogelijk te maken, worden strikt gescheiden contracten gedefinieerd:

1. **`InferenceAudioSample`**:
   - Bevat uitsluitend: `waveform: np.ndarray`, `sample_rate: int`, `context: str`, `candidate_set: Sequence[DecisionCandidate]`.
   - Bevat **GEEN** `transcript`, **GEEN** `target_capability`, **GEEN** `target_enum`, **GEEN** `has_negation`, en **GEEN** `requires_exact_extract`.
   - Modellen accepteren in `predict()` uitsluitend `InferenceAudioSample`.
2. **`EvaluationGroundTruth`**:
   - Bevat de ware labels en metadata voor scoring door de onafhankelijke evaluator.
   - De evaluator heeft geen toegang tot de interne feature-tensors van het model.
3. **Kandidatenrepresentaties**:
   - Alle 18 enums in de catalogus krijgen exact 1 geverifieerde vectorrepresentatie in de keuzeruimte (oplossing van de v1-inspringingsbug).

---

## 3. Te Vergelijken Methoden

1. **DirectAudioRouter (EmbeddingGemma 2 Multimodal)**:
   - Neemt 16 kHz ruwe waveform.
   - Voert echte feature-extractie uit via `Gemma4AudioFeatureExtractor` (128 mel-bins) en forward pass door `EmbeddingGemma2Model` (`audio_tower`, 12 transformer-lagen).
   - Mean-pooling over de resulterende audiosofttokens, genormaliseerd naar 768d vectorruimte.
   - Cosine-similarity matching tegen vooraf berekende tekstembeddings van de 18 capability/enum kandidaten.
2. **ASR + Lexicale Router (Sterke Baseline)**:
   - Akoestische spraaktranscriptie via ASR-pijplijn.
   - Deterministische synoniemen- en negatieregels over de gestandaardiseerde enum-definities.
3. **ASR + Tekstembedding Router**:
   - Akoestische spraaktranscriptie via ASR-pijplijn.
   - Tekstuele representatie via `EmbeddingGemma2Model` tekst-encoder en cosine similarity / softmax keuzeroute.
4. **Exact Argument Escalation / Safeguard**:
   - Zelfde escalatieregel voor alle methoden: indien een kandidaat vrije argumenten vereist, dwingt de route `requires_exact_extract=True` en `enum_choice=None` af.

---

## 4. Gegevens en Pilotopzet

1. **Afwezigheid van Echte Menselijke Opnames**:
   - Lokale inspectie toont 0 gelicenseerde meertalige menselijke spraakbestanden.
   - Conform `v2/COMMON.md` voeren we een expliciet als zodanig gedocumenteerde **akoestische TTS-pilot** uit om API-aanroep, latenties, negatiegevoeligheid en ruisdegradatie te meten.
   - De formele status wordt daarom begrensd op `PARTIAL` en `INCONCLUSIVE` (geen claims over menselijk spraakgebruik zonder menselijke opnames).
2. **Stratificatie en Splits**:
   - **Talen**: Nederlands (NL) en Engels (EN).
   - **Sprekers**: 3 akoestisch verschillende sprekers (man laag 110 Hz, vrouw hoog 220 Hz, neutraal 160 Hz).
   - **Ruisstrata**: Schoon (>30 dB SNR), Magazijnrumoer (~18 dB SNR), Zwaar Industrieel (~10 dB SNR).
   - **Groepssplitsing**: Train (60%), Validation/Calibration (20%), Test (20%), strikt gesplitst op spreker en zins-template; alle ruisvarianten van een utterance blijven in dezelfde partitie.

---

## 5. Metrieken en Falsificatiecriteria

1. **Balanced Intent/Enum Accuracy**: Ongewogen gemiddelde accuratesse over alle 18 discrete enum-klassen.
2. **Volledige Taakaccuratesse**: Correcte capability EN correcte enum (of correcte afwezigheid van enum bij numerieke extractie).
3. **Latency**: Preprocessing, model inference, en matching; p50, p95 en Real-Time Factor (RTF = audio-duur / verwerkingstijd).
4. **Negatiegevoeligheid**: Nauwkeurigheidsverschil tussen minimale positieve en negatieve commando-paren.
5. **Numerieke Hallucinatie-ratio**: Percentage waarin een model ten onrechte een vaste enum toekent aan een verzoek dat een getal/SKU vereist.

---

## 6. Reproduceerbaarheid en Seeds

- Python random seed: `42`
- NumPy seed: `42`
- PyTorch seed: `42`
- Alle runs worden gelogd onder `.cache/research-track1/h08_audio_v2/`.
