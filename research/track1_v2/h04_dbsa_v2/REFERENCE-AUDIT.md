# Reference Audit — H4: Distributie- en Structuurbewuste Schema-Matching (DBSA)

**Track-ID:** `h04_dbsa_v2`  
**Datum:** 2026-10-25  
**Referentiedocument:** `research/research-track1.md`  
**Actuele SHA-256:** `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`  

---

## 1. Referentietekst en Oorspronkelijke Claims

In het referentiedocument `research/research-track1.md` wordt Hypothese H4 (DBSA) op twee plaatsen formeel beschreven:

### 1.1 Overzichtstabel Hypothese H4
> *"H4: DBSA — Bipartiete kolom-alignering met Gated MLP + gedifferentieerde Sinkhorn/Hongaarse toewijzingsloss. Gepaarde brontabellen en doelschema's (Valentine / WDC SOTAB-SM). Magneto (arXiv:2412.08194), SemStruct (arXiv:2605.30729) en COMA 3.0. Meer dan 2 F1-punten achterstand op Magneto's LLM-reranker op SOTAB-SM tegen < 5% van de compute-kosten."*

### 1.2 Gedetailleerde Hypothese-uitwerking
> *"H4 — Distributie-Bewuste Bipartiete Schema-Aligner voor Data-Integratie (DBSA): Bij data-integratie moeten honderden onbekende klantkolommen—vaak voorzien van ondoorzichtige namen zoals COL_04 of K_NR—worden gekoppeld aan een canoniek doelschema in de graph. Waar systemen als Table-GPT en Magneto een LLM-reranker aanroepen om kolomnamen en celwaarden te interpreteren, combineert DBSA drie lokale signalen per kolompaar: de 256d EmbeddingGemma 2 similariteit over een steekproef van celwaarden, achttien deterministische distributie- en tekenstatistieken (zoals Jaccard-overlap, entropie en quantielen), en de structurele co-occurence van attributen binnen bestaande USES_SCHEMA-nodes. Een Gated MLP projecteert deze signalen naar een affiniteitsmatrix, waarna een gedifferentieerd Sinkhorn-algoritme een globaal consistente 1-op-1 toewijzing berekent en conformele drempels uitsluitend de ambigue rijen naar de ACRE review-UI sturen. Dit bouwt voort op bevindingen uit SemStruct (arXiv:2605.30729) en BDIViz (arXiv:2604.10763), en voegt daar conformele bipartiete selectie aan toe. Het voornaamste risico ligt bij tabellen waarin zowel kolomnamen als alle celwaarden volledig versleuteld of gehasht zijn."*

---

## 2. Audit van de v1-Implementatie en -Resultaten

In de H1–H12 integratie-audit (`research/track1/integration/SUMMARY.md` en `evidence-matrix.json`) is de v1-uitvoering van H4 geanalyseerd en geclassificeerd als **INCONCLUSIVE**:

1. **Valse profielkopiëring (Fingerprint Cloning):**
   In `research/track1/h04_dbsa/dataset.py` kopieerde `perturb_table` brondata direct naar het doeltabel-profiel:
   - Exact dezelfde steekproefwaarden (`old_prof.sample_values`)
   - Exact dezelfde kwantielstatistieken (`old_prof.quantiles`)
   - Exact dezelfde cardinaliteit, null-ratio en type-metadata.  
   Hierdoor was het matchen triviaal en had `StatsOnly` een kunstmatig perfecte score (1.000 op `Opaque_Stripped`), wat in de echte wereld (en in SOTAB-SM) onmogelijk is omdat verschillende databases verschillende steekproeven, datumbereiken, munteenheden en null-percentages bevatten.

2. **Geen bewezen meerwaarde van embeddings of structuur in v1:**
   De gemeten test-F1 scores in v1 waren:
   - `StatsOnly`: **0.9773** (latency 0.23 ms)
   - `FrozenEmbeddings`: **0.9682** (latency 102.99 ms)
   - `EmbeddingsPlusStats` (DBSA-Hybrid): **0.9682** (latency 5.04 ms)
   - `EmbeddingsPlusStatsPlusStructure` (DBSA-Struct): **0.9682** (latency 36.15 ms)  
   De embeddings en de structurele module waren *slechter* dan de eenvoudige statistische baseline, terwijl de rekentijd met een factor 150x toenam. Toch werd in v1 het verdict `SUPPORTED` geclaimd op basis van de winst ten opzichte van de zwakke `NamesOnly`-baseline (0.1925). De integratie-audit oordeelde terecht dat de hoofdclaim van neurale/structurele meerwaarde niet bewezen was.

3. **Ontbrekende componenten uit de referentie:**
   - Geen geleerde **Gated MLP** getest (alleen vaste heuristische gewichten).
   - Geen vergelijking van **Sinkhorn** versus **Hungarian** toewijzing.
   - Geen echte benchmarkvergelijking met Magneto of SOTAB-SM.

---

## 3. Eisen en Falsificatiecriteria voor H4 v2

Conform `docs/research-track1/v2/h04-schema-matching.md` en `docs/research-track1/v2/COMMON.md`:

1. **Strikt onafhankelijke populaties:**
   Bron- en doeltabellen worden gegenereerd uit afzonderlijke datasteekproeven met onafhankelijke marges, ontbrekende waarden, verschillende coderingen (bijv. Unix timestamp vs. ISO 8601 string, 'Y'/'N' vs. boolean, munteenheden met wisselkoersen) en gedeeltelijke overlap.
2. **Kritische testscenario's:**
   - *Clean names* (lexicaal herkenbaar)
   - *Opaque / stripped names* (`col_0`, `col_1`, `attr_x` zoals in SOTAB-SM)
   - *Distribution shift* (veranderde gemiddelden, spreidingen en null-fracties)
   - *Gelijkende distributies met andere betekenis* (bijv. `birth_date` vs `hire_date`; `shipping_zip` vs `billing_zip`; `unit_price` vs `discount_amount` vs `tax_amount`) — dé toetssteen waar StatsOnly tekortschiet en semantische/relationele context noodzakelijk is.
   - *Foreign keys / relationele structuur* (inclusief een ablatie met verstoorde/geswapte foreign keys).
   - *Unmatched kolommen* en *many-to-one* (vooraf gedefinieerd; concat/splitsing wordt niet als 1-op-1 geteld).
3. **Kwantitatieve succescriteria:**
   - **Hybridedeelclaim:** vereist minimaal **+3 F1-punt** boven de beste eenvoudige baseline (`LexicalTypeBaseline` of `StatsOnly`) met een 95%-bootstrap-betrouwbaarheidsinterval strikt boven 0.
   - **Structuurdeelclaim:** vereist daarboven minimaal **+2 F1-punt** in vooraf vastgelegde relationeel ambigue gevallen, zonder meer dan 1 punt verlies op het totale testcorpus.
   - **Gated MLP:** moet vergeleken worden met de handgewogen vaste hybride matcher.
   - **Foutanalyse:** expliciet rapporteren waar StatsOnly wint of waar alle methoden terecht abstainen (`UNMATCHED`).
