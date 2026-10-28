# REFERENCE-AUDIT: Track 1 H9 v2 (Graph-NLI)

**Referentiedocument:** `research/research-track1.md`  
**Referentie SHA-256:** `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`  
**Datum Audit:** 25 oktober 2026  
**Auditor:** Track 1 H09 v2 Onderzoeksagent  

---

## 1. Letterlijke Citaten uit het Referentierapport

### Citaat 1: Hypothesetabel (Sectie H9)
> *"H9: Graph-NLI: Attribuut-geconditioneerde 3-weg NLI (ENTAILS, CONTRADICTS, TEMPORAL) via cross-encoder. Paren van SUPPORTED_BY bronfragmenten voor hetzelfde veld met conflictlabel. Standaard DeBERTa-v3-large NLI en Gemma-4-E4B-it. Minder dan +10 procentpunt precisiewinst op echte attribuutconflicten t.o.v. ongeconditioneerde DeBERTa-NLI."*

### Citaat 2: Architectuurbeschrijving (Sectie 1.3 / H9)
> *"H9 – Sub-Milliseconde Bronconflict- en Entailment-Detectie in de Graph (Graph-NLI): Bij multi-document extractie en bronvergelijking ontstaan regelmatig inhoudelijke tegenstrijdigheden die niet met een string-vergelijking (!=) te detecteren zijn, waarvoor nu grote LLMs worden ingezet om bronnen te vergelijken. Graph-NLI gebruikt eerst het asymmetrische task: fact checking | query: {claim} prefix van EmbeddingGemma 2 om kandidaat-claims voor hetzelfde HAS_ATTRIBUTE-veld te koppelen aan relevante bewijs-spans (SUPPORTED_BY). Vervolgens scoort een compacte cross-encoder (GLiNER2.5-Decide 340M, voortbouwend op de gerapporteerde winst van +24,75 punten op XNLI in GLiNER2.5) het paar geconditioneerd op de specifieke attribuutdefinitie op de klassen ENTAILS, CONTRADICTS en COMPLEMENTARY_TEMPORAL. Bij een gedetecteerd conflict legt ACRE een CONFLICTS_WITH-edge aan en activeert het automatisch de bronvergelijkings-UI."*

### Citaat 3: Beslis- en Review-Integratie (Sectie 7.2)
> *"Waar ontwikkelaars in reguliere software voor elk nieuw schema handmatig validatie- en disambiguatieschermen moeten bouwen, berekent de ACRE-beslisengine via verwachte entropiereductie (EGER, H10) over de USES_SCHEMA- en CONFLICTS_WITH-relaties automatisch welk minimaal veld moet worden uitgevraagd en projecteert dit direct naar een geregistreerd React/shadcn review-patroon (RENDERED_AS)."*

---

## 2. Kritische Analyse van de Aannames

1. **Sub-milliseconde claim voor Cross-Encoder:**  
   *Claim:* "Sub-Milliseconde Bronconflict- en Entailment-Detectie in de Graph (Graph-NLI)".  
   *Audit:* Fysisch en computationeel onmogelijk voor een transformer cross-encoder van 340M (of zelfs compacte DeBERTa-v3 van 44M parameters) op CPU of GPU. Neurale cross-encoders vereisen tokenisatie, cross-attention over de aaneengeschakelde sequentie en forward pass door meerdere transformerlagen. Latenties liggen tussen ~15 ms (GPU) en >200 ms (CPU). Sub-milliseconde (< 0.5 ms) is uitsluitend haalbaar met deterministische syntactische/algebraïsche regels.
2. **GLiNER2.5-Decide als NLI-classifier:**  
   *Claim:* GLiNER2.5-Decide kan zonder verdere aanpassingen een 3-weg NLI-classificatie uitvoeren op `[ENTAILS, CONTRADICTS, COMPLEMENTARY_TEMPORAL]`.  
   *Audit:* Weerlegd in de Track 1 integratieaudit (`research/track1/integration/evidence-matrix.json` en v1 metingen). GLiNER is getraind voor token span extraction en label matching, niet voor deductieve logische relaties tussen premisse en hypothese. GLiNER miste 84.4% van de conflicten.
3. **Echte Neurale NLI Modellen:**  
   De v1 experimenten gebruikten regex- en heuristische regels onder de namen `CrossEncoderWithoutContext` en `GraphNLIAttributeConditioned`. In v2 zetten we een echte pre-trained NLI cross-encoder in (`cross-encoder/nli-deberta-v3-small`), specifiek getraind op MNLI/SNLI premise-hypothesis paren (`0: contradiction, 1: entailment, 2: neutral`), en vergelijken deze met en zonder attribuutcontext.
4. **Adjudicatie & Unknown Context:**  
   Een andere datum of valuta impliceert niet automatisch een compatibel feit. Als twee bronnen voor dezelfde unieke entiteit en dezelfde periode strijdige data bevatten, is het een conflict. Als relevante context ontbreekt (onvolledig bewijs), moet de adjudicatie `UNKNOWN` zijn.

---

## 3. Vooraf Vastgelegde Falsificatiecriteria voor H9 v2

1. **Kwaliteitsclaim (Neurale NLI Meerwaarde):**  
   Attribuut-geconditioneerde NLI (`neural_nli_attribute_conditioned`) moet minimaal **+3.0 macro-F1 punten** hoger scoren dan de sterkste eenvoudige baseline (`normalized_rules`) én dan ongeconditioneerde NLI (`neural_nli_unconditioned`), met een gepaard 95%-betrouwbaarheidsinterval boven 0.
2. **False-Alarm Budget (Reviewkosten):**  
   In een zakelijke reviewomgeving (ACRE UI) is de False Alarm Rate (FAR) op niet-conflicten begrensd op maximaal **15%**. Een model dat meer dan 15% valse alarmen genereert, overbelast de gebruiker en faalt voor productie-inzet.
3. **Latentietoets (Sub-milliseconde Claim):**  
   Toets de inferentietijd van neurale modellen en regels afzonderlijk. Indien alleen regels < 1.0 ms halen en neurale cross-encoders > 10 ms vergen, wordt de submilliseconde-hoofdclaim van het Gemini-rapport definitief verworpen.
