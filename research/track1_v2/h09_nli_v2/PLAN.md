# PLAN: Track 1 H9 v2 — Echte NLI tegenover Sterke Normalisatieregels

**Track-ID:** `h09_nli_v2`  
**Datum:** 25 oktober 2026  
**Status:** Pre-experimenteel vastgelegd  

---

## 1. Probleemstelling & Onderzoeksvraag

**Centrale Onderzoeksvraag:**  
*Wanneer helpt een echte attribuut-/provenancegeconditioneerde NLI-route bij bronconflicten boven regels en ongeconditioneerde NLI? Toets de bronclaim over submilliseconde-inferentie afzonderlijk van de kwaliteitsclaim.*

### Aparte Deelclaims:
1. **Kwaliteitsclaim (NLI Meerwaarde):**  
   Biedt een echte neurale cross-encoder (DeBERTa-v3-small) met attribuut- en provenancecontext een statistisch significante kwaliteitswinst van minimaal **+3.0 macro-F1 punten** boven sterke genormaliseerde regels én boven dezelfde NLI-encoder zonder context?
2. **False-Alarm Budget (Zakelijke Reviewtoepassing):**  
   Kan de NLI-gebaseerde route binnen een acceptabel vals-alarmbudget van maximaal **15% False Alarm Rate** blijven op niet-conflicten (vooral geldige tijd- en eenheidsverschillen)?
3. **Latentieclaim (Sub-milliseconde):**  
   Kan een neurale cross-encoder daadwerkelijk sub-milliseconde inferentie (< 1.0 ms) behalen, of is sub-milliseconde detectie uitsluitend het domein van deterministische regels?

---

## 2. Label Taxonomie & Formele Adjudicatieregels

In v2 introduceren we expliciet vijf onderling uitsluitende klassen met strikte adjudicatiecriteria:

| Label | Definitie | Voorbeeld | Adjudicatieregel |
|---|---|---|---|
| `ENTAILS` | Beide claims bevestigen hetzelfde feit of zijn semantisch/rekenkundig equivalent. | `"€ 100,- excl. 21% btw"` vs `"€ 121,- incl. btw"` | Beide claims kunnen gelijktijdig waar zijn en impliceren dezelfde onderliggende waarheidswaarde. |
| `CONTRADICTS` | De claims spreken elkaar direct tegen over hetzelfde feit, zelfde entiteit en zelfde geldigheidsperiode. | `"Op voorraad"` vs `"Uitverkocht"` op 2026-10-01 | Beide claims sluiten elkaar logisch uit; ze kunnen onmogelijk gelijktijdig waar zijn. |
| `TEMPORAL_UPDATE` | Claims beschrijven verschillende tijdstippen, geldigheidsintervallen of historische wijzigingen. | `"Prijs in 2022: € 499"` vs `"Prijs in 2026: € 549"` | Beide feiten zijn geldig in hun eigen expliciet aantoonbare temporele context. |
| `COMPLEMENTARY_UNIT` | Claims beschrijven verschillende meeteenheden, verpakkingsgroottes of toepassingsscopes. | `"€ 2,- per stuk"` vs `"€ 18,- per doos van 10"` | Verschillende meeteenheid of staffel; geen tegenspraak. |
| `UNKNOWN` | Onvolledig bewijs, ontbrekende context, niet-verifieerbare valuta zonder wisselkoers, of onbeslisbare bewering. | `"Prijs: 100"` vs `"Prijs: 120 USD"` zonder valuta-aanduiding bij claim A | De verhouding kan niet logisch of rekenkundig worden vastgesteld zonder extra aannames. |

> **Cruciaal:** De ground-truth labels worden onafhankelijk geadjudiceerd op basis van deze logische regels en NOOIT afgeleid van de voorspellende regex- of modelheuristieken.

---

## 3. Datasetontwerp & Lekvrije Splits

We bouwen een onafhankelijk geannoteerde benchmark (`dataset.json`) met 130 representatieve bronfragmenten:
- **Train / Calibration:** 40 voorbeelden (voor drempelkalibratie en prompts)
- **Dev:** 20 voorbeelden (voor hyperparameter-validatie)
- **Test:** 70 voorbeelden (strikt ongezien)

### Stratificatie & Isolatie:
- **Groepssplitsing:** Splitsing vindt plaats op **Entiteit / Documentfamilie / Claimtemplate**. Geen enkel bedrijf, product, websitetemplate of juridische instantie uit de testset komt voor in de train- of devset.
- **Minimale varianten:** Parafrases of kleine variaties van hetzelfde feit blijven strikt binnen dezelfde split.
- **Categorieën:**
  1. *negation* (polariteit, 'geen', 'vrij van', 'niet leverbaar')
  2. *currency* (valutaconversie, ISO codes, niet-verifieerbare valuta -> UNKNOWN)
  3. *vat* (BTW 21%, 9%, 0%, verlegd, rekenkundige checks)
  4. *packaging_units* (per stuk, bulk, kg/g, l/ml, doos/krat)
  5. *temporal_validity* (jaartallen, peildata, functietermijnen, overgangen)
  6. *conflicting_identity* (single-occupancy functies zoals CEO, KvK-adres)
  7. *modality_and_scope* (onvolledig bewijs, conditionaliteit, UNKNOWN gevallen)

---

## 4. Te Vergelijken Systemen (Baselines & Modellen)

1. **`exact_string` (Naïeve Baseline):**  
   Karakter-voor-karakter vergelijking (`claim1 == claim2 ? ENTAILS : CONTRADICTS`).
2. **`normalized_rules` (Sterke Regel-Baseline):**  
   Witteken- en kastnormalisatie, algebraïsche BTW-formules, eenheidsomrekening en datumparsing.
3. **`embedding_retrieval_cosine` (Retrieval/Bi-Encoder Baseline):**  
   Dichte embeddingovereenkomst via `sentence-transformers/all-MiniLM-L6-v2` / `google/embeddinggemma-2`.
4. **`neural_nli_unconditioned` (Echte Neurale NLI Zonder Context):**  
   Echte pre-trained cross-encoder `cross-encoder/nli-deberta-v3-small` (44M parameters, getraind op MNLI). Input: `(claim_a, claim_b)`.
5. **`neural_nli_attribute_conditioned` (Echte Neurale NLI Mét Context):**  
   Exact hetzelfde model (`cross-encoder/nli-deberta-v3-small`), maar de inputsequentie is geconditioneerd op attribuutnaam, schema-definitie en provenance:  
   `Premisse: [Attribuut: {attr} ({desc})] [Tijd A: {time_a}] {quote_a}`  
   `Hypothese: [Tijd B: {time_b}] {quote_b}`.
6. **`guards_nli_hybrid` (Hybride Tweetraps-Architectuur):**  
   Deterministische eenheid-, tijd- en BTW-guards draaien eerst in <0.1 ms. Als de guards uitsluitsel geven (zekerheid > 0.95), wordt die beslissing direct overgenomen. Bij overblijvende semantische ambiguïteit of ontbrekende numerieke structuur wordt de geconditioneerde DeBERTa cross-encoder aangeroepen.

---

## 5. Meting, Criteria & Stop/Go-Regels

- **Macro-F1 & 4/5-Klasse Accuratesse:** Berekend over alle labels inclusief UNKNOWN.
- **False Alarm Rate (FAR):** Percentage niet-conflicten dat onterecht als `CONTRADICTS` wordt aangemerkt (noemer: alle ground-truth non-conflicts).
- **Missed Conflict Rate (MCR):** Percentage werkelijke conflicten dat niet als `CONTRADICTS` wordt aangemerkt (noemer: alle ground-truth conflicts).
- **Gepaarde 95%-Betrouwbaarheidsintervallen:** Via 1.000 bootstrap-replicates over de testgevallen.
- **Latentietest (P50 & P95):** Batchgrootte 1, gemeten in milliseconden met opwarming. Neuraal op CPU en GPU afzonderlijk gemeten.
- **Vooraf Vastgelegde Drempels:**
  - *Kwaliteitsdrempel:* Minimaal +3.0 Macro-F1 punten winst voor neurale context t.o.v. regels en ongeconditioneerde NLI.
  - *Vals-Alarm Plafond:* Maximaal 15.0% FAR voor een acceptabele reviewervaring.
  - *Latentiedrempel:* Sub-milliseconde (< 1.0 ms) vereist voor real-time Graph-NLI zonder wachtrijen.
- **Stop/Go Beslisregel:**  
  Indien `neural_nli_attribute_conditioned` de +3.0 Macro-F1 winst niet haalt of het FAR-budget overschrijdt, luidt het verdict voor de neurale hoofdclaim `NOT_SUPPORTED`.
