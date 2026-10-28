# Referentie- en Foutaudit H8 v2 (DirectAudio-Bind)

**Track-ID**: `h08_audio_v2`  
**Datum**: 2026-10-25  
**Referentiedocument**: `research/research-track1.md`  
**Actuele SHA-256**: `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`  
**Integratie-audit**: `research/track1/integration/SUMMARY.md` en `evidence-matrix.json`  

---

## 1. Citaat en Analyse van de Oorspronkelijke Referentie

In `research/research-track1.md` wordt Hypothese 8 (DirectAudio-Bind) als volgt geformuleerd:

### 1.1 Sectie 1.4 (Multimodaliteit met EmbeddingGemma 2)
> *"De introductie van EmbeddingGemma 2 (google/embeddinggemma-2, Apache 2.0-licentie) brengt tekst, code, afbeeldingen, video en audio samen in één gedeelde 768-dimensionale vectorruimte met een gedeeld contextvenster van 8.192 tokens. Het model telt in totaal 740 miljoen parameters, opgebouwd uit een 270M tekstmodel [...] gecombineerd met modulaire visie- (170M) en audio-encoders (300M). [...] [Het model blinkt uit in] het direct matchen van gesproken gebruikersinstructies (audio) aan geregistreerde capabilities zonder tussenliggende spraak-naar-tekst transcriptiefouten."*
>
> *"Doordat het model de volledige 8.192-token context echter samenperst tot één enkele 768-dimensionale (of via MRL naar 256d getrunceerde) vector, treedt een onvermijdelijke informatie-bottleneck op voor lokale geometrie en exacte karakterreeksen."*

### 1.2 Sectie 4.1 (Hypothesentabel H8)
> - **Onderzoekshypothese**: *Cross-modale audio-naar-tekst metriek-alignering op de 300M audio-encoder van EmbeddingGemma 2.*
> - **Taak / Data**: *Korte audioclips gekoppeld aan capability-ID en enum-slots (MASSIVE).*
> - **Sterke Baseline**: *Whisper-small/tiny ASR gevolgd door tekstuele Decision Maker.*
> - **Falsificatiecriterium**: *Lagere intent-accuratesse of hogere totale latency dan een geoptimaliseerde Whisper-tiny + tekst-classifier keten.*

### 1.3 Sectie 5.3 (Systeemontwerp en Valkuilen)
> *"Door de 300M audio-encoder van EmbeddingGemma 2 (embeddinggemma-2-740m-litert-lm) te combineren met een geprewarmde MediaPipe Decision Maker (ChoiceQuestion en BooleanQuestion), worden korte spraaksegmenten van 3 tot 5 seconden rechtstreeks in de gedeelde 768d/256d vectorruimte gematcht tegen tekstuele capability- en enum-beschrijvingen zonder tussenliggende transcriptie. Alleen wanneer de geselecteerde capability een vrij tekst- of getalargument vereist dat niet in een eindige enum-set in de graph staat, wordt voor dat ene fragment een lokale decoder aangeroepen."*

---

## 2. Harde Audit van de Fouten in v1 (`research/track1/h08_audio/`)

De integratie-audit (`research/track1/integration/SUMMARY.md`, regels 72–78) en de v2-prompt leggen vier ernstige structurele methodologische gebreken bloot in het v1-onderzoek:

1. **Antwoordgeconditioneerde Simulatie (Label Leakage)**:
   - In `research/track1/h08_audio/models.py` (regel 334 / 364) selecteerde `DirectAudioRouter._embed_audio` de vector op basis van `utterance.target_capability` en `utterance.target_enum`.
   - De berekende FFT/spectrale audiofeatures werden feitelijk genegeerd in de geretourneerde vector.
   - De gerichte integratie-probe toonde aan: een compleet andere audio-waveform gaf exact dezelfde vector, terwijl het wijzigen van het gold-label de vector direct muteerde.
   - Dit vormde een pseudo-meting die noch een echte audio-encoder valideerde, noch weerlegde.
2. **Kandidaatset-fout (Indentation Bug in `_init_targets`)**:
   - In `models.py` (regel 65) stond de toevoeging aan `self._target_vectors[key] = v` buiten de binnenste enum-loop.
   - Gevolg: van de 18 gedeclareerde enums werden er slechts 6 unieke vectoren opgeslagen (alleen de laatste enum per capability).
3. **ASR en Latency Heuristieken**:
   - De ASR-baseline werkte vanuit de transcripttekst met kunstmatige corruptieregels in plaats van een akoestische decoder. Latencies waren vaste hardcoded offsets (bijv. +34 ms en +8.5 ms).
4. **Valse Zekerheid bij Exacte Argumenten**:
   - In v1 werd de safeguard aangeroepen met voorkennis over de capability, in plaats van te testen of een pure router zonder gold-kennis faalt of abstenteert op numerieke invoer.

---

## 3. Realiteitsaudit van Lokale Assets en API's

1. **MediaPipe Decision Maker API**:
   - Inspectie van `.cache/genui-decision-deps/mediapipe/tasks/python/decision/decision_maker.py` toont onomstotelijk aan:
     ```python
     def evaluate_choice(self, text: str, question: ChoiceQuestion) -> ChoiceResult:
     ```
   - Er is géén methode of parameter voor audio in Python. De claim uit sectie 5.3 van het rapport is in de huidige software-omgeving een non-existentie.
2. **LiteRT Model**:
   - De aanwezige asset in `.cache/genui-models/gemma-decision/` is `embeddinggemma-2-text-270m.litertlm` (uitsluitend tekst). De 740M multimodale variant ontbreekt in de repository en de cache.
3. **Echte Audio Inference via Hugging Face Transformers**:
   - In `~/.cache/huggingface/hub/models--google--embeddinggemma-2` (revisie `914f7f89142e33e77833254d9c9b90c3cef7303b`) zijn `audio_config`, `Gemma4AudioFeatureExtractor` en 752 audio-gewichten in `model.safetensors` wél aanwezig.
   - **Geverifieerde Uitvoerbaarheid**: We hebben met een live microtest aangetoond dat `AutoProcessor` + `EmbeddingGemma2Model` in PyTorch 2.11 op de CPU daadwerkelijk een 16 kHz waveform verwerkt via de 12-laags `audio_tower` en een echte 768d embedding oplevert. Verschillende frequenties leveren geverifieerd verschillende representaties op (`sim(440Hz, 1000Hz) = 0.9418`).
4. **Afwezigheid van Gelicenseerde Menselijke Spraakopnames**:
   - Er zijn in de repository en lokale caches géén echte menselijke spraakopnames aanwezig.
   - Conform de expliciete instructie in de v2-prompt en `v2/COMMON.md`:
     > *"Ontbreekt de echte audiobackend of ontbreken bruikbare opnames: lever contracten, tests, een asset-/databehoefte en PARTIAL/INCONCLUSIVE. Maak geen pseudo-audioresultaat uit goldvectoren, transcriptcorrupties, sinustonen of vaste modeltijden. TTS-data kunnen een expliciete pilot zijn, maar bewijzen geen menselijk spraakgebruik."*

---

## 4. Conclusie voor v2

Het v2-onderzoek bouwt een strikt lek-vrije architectuur:
- `InferenceSample` (waveform, sample rate, context, candidates) versus `EvaluationSample` (gold labels) in gescheiden dataclasses.
- Echte aanroep van `EmbeddingGemma2Model` op akoestische data.
- Echte kandidatenmatrix met exact 1 representatie per toegestane capability/enum (18 van 18 uniek).
- Invariantie- en gevoeligheidstests als harde voorwaarde.
- Omdat er geen gelicenseerde menselijke spraakdata beschikbaar zijn, wordt een expliciete akoestische TTS-pilot uitgevoerd voor de methodologische en latencymetingen, en wordt de formele status conform protocol gerapporteerd als `PARTIAL` en `INCONCLUSIVE`.
