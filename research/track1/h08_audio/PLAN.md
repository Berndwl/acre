# Onderzoeksplan H8: Directe spraak-naar-keuze zonder volledige transcriptie (DirectAudio-Bind)

**Track-ID**: `h08_audio`  
**Datum**: 2026-10-24  
**Status**: Vooraf vastgelegd onderzoeksplan conform `docs/research-track1/COMMON.md`  

---

## 1. Onderzoeksvraag en Doel

> **Onderzoeksvraag**: Kan multimodale audioretrieval korte spraakverzoeken direct naar een begrensde capability/enum routeren, met voordeel boven ASR plus tekstselectie?

In industriële, inspectie- en logistieke contexten (magazijnen, cleanrooms, buitendienstmonteurs) worden spraakgestuurde interfaces vaak gehinderd door:
1. Extra latency van een volledige spraak-naar-tekst (ASR) transcriptieketen;
2. Vervorming van domeinjargon, codewoorden of compacte commando's tijdens fonetische transcriptie;
3. Computationele overhead van meerdere sequentiële neurale modellen op edge-hardware.

Het Gemini-rapport (`research-track1.md`, H8 / DirectAudio-Bind) stelt dat een multimodale audio-encoder (in het bijzonder de 300M audio-encoder van `google/embeddinggemma-2` of een geprewarmde `MediaPipe Decision Maker`) 3 tot 5 seconden durende audioclips direct kan koppelen aan geregistreerde capability-ID's en enum-slots in een gedeelde 768d/256d embeddingruimte, zonder tussenliggende transcriptie.

Dit onderzoeksplan toetst deze hypothese kritisch, falsifieert onbewezen claims en meet de werkelijke prestaties, latency en faalmodi tegen sterke baselines.

---

## 2. Geverifieerde Aannames & Omgeving

### 2.1 Referentiedocument en Baseline-Integriteit
1. **Referentiedocument**:
   - `research-track1.md` ontbreekt in de repository-root (`research-track1.md`), maar is wel aanwezig als `research/research-track1.md` (SHA256: `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`).
   - Wij auditen de claims uit dit document direct en leggen eventuele afwijkingen vast.
2. **Baseline code-integriteit**:
   - Alle 23 bronbestanden in `docs/research-track1/BASELINE.json` vertonen geverifieerd 0 afwijkingen (`deviations: []`).

### 2.2 Model- en API-Audit
1. **MediaPipe Decision Maker audio-ondersteuning**:
   - De lokaal aanwezige asset onder `.cache/genui-models/gemma-decision/` is `embeddinggemma-2-text-270m.litertlm` (uitsluitend tekst).
   - De geclaimde `embeddinggemma-2-740m-litert-lm` asset is niet aanwezig in `.cache/genui-models/` of Hugging Face cache.
   - Inspectie van de Python-implementatie (`.cache/genui-decision-deps/mediapipe/tasks/python/decision/decision_maker.py`) toont dat `ChoiceQuestion` en `DecisionMaker.evaluate_choice` uitsluitend tekst accepteren (`text: str`). Er bestaat in de huidige Python MediaPipe-binding geen methode om directe audiosamples aan de keuzeroute aan te bieden.
   - **Conclusie**: De claim dat MediaPipe Decision Maker direct audio-samples evalueert via de bestaande Python API is een architectonische non-existentie/ontbrekende afhankelijkheid.
2. **EmbeddingGemma 2 Multimodale Architectuur**:
   - In Hugging Face hub (`models--google--embeddinggemma-2`, revisie `914f7f89142e33e77833254d9c9b90c3cef7303b`) zijn `audio_config` (`Gemma4AudioFeatureExtractor`) en 752 audiogewichten in `model.safetensors` aanwezig.
   - De officiële ACRE-implementatie `src/acre/developer_platform/embeddings.py` (`EmbeddingGemma2Embeddings`) wikkelt uitsluitend `SentenceTransformer.encode(texts: Sequence[str])` af en ondersteunt geen audiosignalen.
3. **Hardware & Compute Lease**:
   - Exclusieve compute-lease via `scripts/research_track1/run_isolated.py --track h08_audio --resource compute`.

---

## 3. Te Vergelijken Methoden & Baselines

1. **Directe Audio Retrieval (DirectAudio)**:
   - Het audiosignaal (16 kHz mono waveform) wordt via een audio-feature-extractor en audio-encoder ingebed in een vectorruimte en vergeleken met tekstuele embeddingrepresentaties van geregistreerde capabilities en enum-waarden via cosine similarity.
2. **ASR + Lexicaal**:
   - Akoestische transcriptie (ASR-hypothese) gevolgd door deterministische token-matching / keyword-matching over gestandaardiseerde capability-synoniemen en enum-definities.
3. **ASR + Tekst Embeddings**:
   - Akoestische transcriptie gevolgd door semantische cosine similarity tussen de getranscribeerde tekst en de capability/enum-beschrijvingen (met `EmbeddingGemma2Embeddings` / semantic matching).
4. **Audio + Decision Maker Adapter**:
   - Geëvalueerd via ASR-gekoppelde Decision Maker (bij gebrek aan native audio-invoer in MediaPipe Python).
5. **Vrije Argument Detectie / Abstention Safeguard**:
   - Toetsing of de router probeert vrije getallen of serienummers uit audio embeddings af te leiden, versus een expliciete `REQUIRES_EXACT_EXTRACT` / `ABSTAIN` route.

---

## 4. Evaluatie-opzet en Gestratificeerde Splits

### 4.1 Bounded Commands en Enums
Een industrieel scenario met 5 begrensde capabilities en 16 specifieke enum-acties plus een `none`/abstain categorie:
1. `inventory.inspect_item`: enums `[PASS, FAIL, DEFECTIVE, NEEDS_REPAIR]`
2. `order.dispatch_batch`: enums `[STANDARD_SHIPPING, EXPRESS_COURIER, HOLD_FOR_AUDIT]`
3. `task.toggle_status`: enums `[START_TASK, PAUSE_TASK, COMPLETE_TASK, CANCEL_TASK]`
4. `workflow.navigate`: enums `[OVERVIEW, CHECKLIST, INCIDENTS, SETTINGS]`
5. `inventory.count_stock`: vereist exact vrij getal + artikelnummer (`REQUIRES_EXACT_EXTRACT` / niet via pure enum op te lossen!)
6. `system.clarify_or_none`: fallback bij onduidelijke, out-of-domain of ambigue spraak.

### 4.2 Stratificatie
De testverzameling wordt geëvalueerd over 4 orthogonale dimensies:
1. **Taal (Languages)**:
   - Nederlands (NL)
   - Engels (EN)
2. **Akoestische Ruis (Noise / Acoustic Conditions)**:
   - Schoon (Clean studio / rustige omgeving, SNR > 30 dB)
   - Magazijnrumoer (Warehouse ambient babble, SNR ~ 18 dB)
   - Fabriekslawaai (Industrial machinery / motor noise, SNR ~ 10 dB)
3. **Semantische Ontkenningen (Negations)**:
   - Positieve instructies ("Start taak direct", "Verzend met spoed")
   - Negaties / contracties ("Start de taak beslist niet", "Niet verzenden, houd vast", "Annuleer de inspectie")
4. **Vrije Argumenten vs. Enums**:
   - Vaste enum-commando's versus vrije numerieke invoer ("Boek 42 stuks van artikel SN-9042").

---

## 5. Succes- en Falsificatiecriteria

Conform `research-track1.md` en prompt H8:
- **Falsificatiecriterium**: Lagere intent-accuratesse of hogere totale latency dan een geoptimaliseerde ASR + tekst-classifier keten.
- **Specifieke valkuil 1 (Ontkenningen)**: Directe audiomodellen missen subtiele negatiepartikels ("niet", "geen", "don't") door lexicale dominantie van de actiewoorden. Directe audio moet ten minste 80% nauwkeurigheid op de negatie-stratum behalen om als betrouwbaar te gelden.
- **Specifieke valkuil 2 (Vrije Getallen/Namen)**: Direct audio routeren mag GEEN arbitraire enumwaarde toewijzen wanneer een vrij getal gevraagd wordt; het moet `ABSTAIN` of `REQUIRES_EXACT_EXTRACT` signaleren.

---

## 6. Databronnen en Licenties
- Synthetisch gegenereerde spraaksamples (TTS) met gediversifieerde akoestische profielen (formanten, toonhoogte, spreeksnelheid, akoestische ruis).
- Expliciet gelabeld conform COMMON.md: geen gebruikersopnames, strikt reproduceerbaar via deterministische zaadwaarden (`seed=42`).
