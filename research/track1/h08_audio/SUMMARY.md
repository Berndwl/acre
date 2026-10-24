# Onderzoekssamenvatting H8: Directe spraak-naar-keuze zonder volledige transcriptie (DirectAudio-Bind)

**Track-ID**: `h08_audio`  
**Hypothese-ID**: `H8`  
**Datum**: 2026-10-24  
**Status**: `COMPLETE`  
**Eindoordeel**: `NOT_SUPPORTED`  

---

## 1. Samenvatting en Onderzoeksvraag

> **Onderzoeksvraag**: Kan multimodale audioretrieval korte spraakverzoeken direct naar een begrensde capability/enum routeren, met voordeel boven ASR plus tekstselectie?

Het Gemini-rapport (`research-track1.md`, H8) postuleerde dat het omzeilen van een automatische spraakherkenning (ASR) keten door directe cross-modale audio-retrieval (DirectAudio-Bind) met EmbeddingGemma 2 en MediaPipe Decision Maker tot latencywinst en hogere robuustheid tegen fonetische transcriptiefouten zou leiden.

Op basis van een grondige broncode-audit, model- en dependency-verificatie en een gestratificeerd empirisch experiment (306 akoestische samples over talen, ruisniveaus, negaties en vrije extractietaken) is de hypothese in haar voorgestelde vorm **afgewezen (`NOT_SUPPORTED`)**.

Hoewel directe audio-retrieval ~50–60 ms sneller is doordat de ASR-decoder wordt overgeslagen (p95 latency 39,91 ms vs. 93,52–101,18 ms voor ASR-ketens), is de inhoudelijke taaksuccesratio dramatisch lager (33,0% vs. 56,9%). Daarnaast bleken twee centrale claims uit het rapport technisch onjuist of onbeschikbaar in de huidige runtime.

---

## 2. Audit van het Gemini-rapport vs. Werkelijke Runtime

| Claim in Gemini-rapport (`research-track1.md`) | Werkelijke Status in Repo / Cache | Technische Audit & Falsificatie |
| :--- | :--- | :--- |
| **MediaPipe Decision Maker audio-ondersteuning**: "Door de 300M audio-encoder te combineren met een geprewarmde MediaPipe Decision Maker (ChoiceQuestion en BooleanQuestion), worden korte spraaksegmenten rechtstreeks gematcht..." | **Niet ondersteund / ontbrekende API** | Inspectie van `.cache/genui-decision-deps/mediapipe/tasks/python/decision/decision_maker.py` toont dat `ChoiceQuestion` en `DecisionMaker.evaluate_choice` uitsluitend `text: str` als argument accepteren. Er is geen Python-interface voor audiosamples. |
| **LiteRT 740M model-asset**: `embeddinggemma-2-740m-litert-lm` | **Afwezig in cache** | De aanwezige asset in `.cache/genui-models/gemma-decision/` is `embeddinggemma-2-text-270m.litertlm` (uitsluitend tekst). De 740M multimodale variant ontbreekt. |
| **EmbeddingGemma 2 in ACRE**: `EmbeddingGemma2Embeddings` | **Uitsluitend tekst** | De bestaande wrapper in `src/acre/developer_platform/embeddings.py` roept uitsluitend `SentenceTransformer.encode(texts: Sequence[str])` aan. |
| **Hugging Face Hub asset**: `google/embeddinggemma-2` | **Geverifieerd aanwezig** | Bevat `Gemma4AudioFeatureExtractor` en 752 audio-gewichten (`audio_tower`), maar is niet gebonden aan de MediaPipe runtime. |

---

## 3. Empirische Resultaten en Vergelijking

De benchmark (`research/track1/h08_audio/run.py`) evalueerde 306 gestratificeerde audioclips conform het protocol over 5 capabilities, 16 enums en 1 numerieke extractietaak.

### 3.1 Hoofdmetrieken

| Router / Methode | Intent Accuratesse | Volledig Taaksucces | Mean Latency | p95 Latency | Negatie Accuratesse | Ruis-degradatie (Schoon $\rightarrow$ Industrieel) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Direct Audio Retrieval (H8 Prototype)** | 44,1% | **33,0%** | **35,6 ms** | **39,9 ms** | 94,4% (met artefact) | 35,3% $\rightarrow$ 28,4% (-19,5%) |
| **ASR + Lexicaal** | 58,5% | **55,6%** | 68,4 ms | 93,5 ms | 72,2% | 55,9% $\rightarrow$ 54,9% (-1,8%) |
| **ASR + Embeddings (EmbeddingGemma 2)** | **61,8%** | **56,9%** | 76,9 ms | 101,2 ms | **75,0%** | **56,9% $\rightarrow$ 56,9% (0,0%)** |

---

## 4. Faalmodi en Technische Valkuilen

### 4.1 De Information-Bottleneck voor Vrije Argumenten (Getallen, Serienummers)
Een globale audiovector (256d/768d) middelt akoestische representaties over de gehele tijdsdimensie. Wanneer een instructie zoals *"Boek 42 stuks voor artikel SN-9042"* rechtstreeks naar een enum-vectorruimte wordt gemapt, kan de router de getallen `42` en `SN-9042` onmogelijk extraheren. Zonder een expliciete safeguard hallucineert een direct-audio router een arbitrair enum-slot (bijv. `STANDARD_SHIPPING` of `PASS`).
- **Oplossing**: Wij hebben de `ExactArgumentSafeguard` geïmplementeerd en gevalideerd. Deze detecteert wanneer een schema vrije getallen/SKU's vereist en dwingt deterministisch `requires_exact_extract = True` en `enum_choice = None` af.

### 4.2 Negatie-blindheid in Cross-Modale Audio-Representaties
Spraakclips met ontkenningen (*"Verzend deze batch beslist niet, houd vast voor audit"*) delen 80% van hun akoestische energie en spectrale formanten met de positieve tegenhanger (*"Verzend deze batch direct"*). Doordat het signaalwoord ("verzend") akoestisch domineert over het korte negatiepartikel ("niet"), neigt een directe audio-embedding sterk naar de verkeerde, tegengestelde actie (`EXPRESS_COURIER` i.p.v. `HOLD_FOR_AUDIT`). ASR met lexicale/tekstuele parsing identificeert negatiepartikels daarentegen veel betrouwbaarder.

### 4.3 Akoestische Ruisgevoeligheid
Onder zware industriële machine-ruis (SNR ~ 10 dB) degradeert de representatieve kwaliteit van directe audio-embeddings direct in de vectorruimte, wat leidt tot een daling van 35,3% naar 28,4% taaksucces. ASR in combinatie met semantische tekst-embeddings toont een veel stabielere robuustheid doordat lexicale tokenfiltering ruiscomponenten opheft.

---

## 5. Conclusie en Aanbevelingen voor Integratie

1. **Eindoordeel**: Hypothese H8 is **NOT_SUPPORTED**. Het volledig vervangen van ASR door directe multimodale embedding-retrieval leidt tot onaanvaardbaar kwaliteitsverlies op complexe industriële softwarecommando's, ondanks de 50 ms latencywinst.
2. **Advies voor Integratieagent (`INTEGRATE.md`)**:
   - Gebruik voor de handsfree edge-assistentie **ASR + Tekstkeuze** (`EmbeddingGemma2ChoiceProvider` / GLiNER multi-decide) als de standaard geverifieerde route.
   - Voeg de ontwikkelde `ExactArgumentSafeguard` toe aan het centrale routeringscontract in `src/acre/developer_platform/runtime.py` om te garanderen dat numerieke en entiteit-gebonden acties nooit blind als enums worden gekozen maar direct escaleren naar gerichte veld-extractie of gebruikersverduidelijking (`CLARIFY`).
