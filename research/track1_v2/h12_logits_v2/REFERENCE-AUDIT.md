# Reference Audit H12 v2: Zero-Decode Bridge & Logitkeuze

**Track-ID**: `h12_logits_v2`  
**Datum**: 2026-10-25  
**Referentiedocument**: `research/research-track1.md`  
**Referentie SHA-256**: `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`  
**Integratie Audit Matrix**: `research/track1/integration/evidence-matrix.json` (audit status: `INCONCLUSIVE` / `PARTIAL`)  

---

## 1. Oorspronkelijke Claims in `research-track1.md`

In het brondocument `research/research-track1.md` wordt Hypothese 12 als volgt geformuleerd:

### Tabel 3 (Overzichtshypothesen H1 - H12)
> **ID & Naam**: `H12: Zero-Decode Bridge`  
> **Doeltaak & Leerdoelstelling**: *Single-pass logit-evaluatie met geprewarmde KV-cache prefixes op Gemma 4 + lazy explanation decoding.*  
> **Benodigd Labeltype**: *Geen nieuwe training (zero-shot of lichte logit-adapter).*  
> **Sterkste Bestaande Baseline**: *Volledige autoregressieve Chain-of-Thought + JSON decoding in llama.cpp.*  
> **Kwantitatief Falsificatiecriterium**: *Meer dan 3 procentpunt lagere beslisaccuratesse op beleidsvragen dan volledige CoT-generatie van Gemma-4-E4B.*

### Sectie 3 (Uitwerking van Hypothesen)
> *"Voor complexe beleidsvragen waar een 270M bi-encoder net te weinig redeneerdiepte heeft, duurt het genereren van een volledige Chain-of-Thought met een lokaal 4B-model op CPU te lang. De Zero-Decode Bridge benut de Single-pass Logits (Gemma 4) backend van MediaPipe Decision Maker: tijdens prewarm worden het systeembeleid en het beslisschema alvast als KV-cache prefix vastgelegd. Tijdens een run voert Gemma-4-E4B slechts één prefill forward pass uit over de door de graph geselecteerde bewijs-nodes en leest direct de gekalibreerde logit-verdeling over de toegestane beslis-tokens uit zonder een enkel vervolgtoken te decoderen. Pas wanneer een gebruiker in de UI expliciet om een tekstuele verantwoording vraagt (Lazy Explanation Decoding), wordt vanuit exact dezelfde geprewarmde KV-cache de uitleg gestreamd."*

---

## 2. Audit van de Integratie-bevindingen (v1 Feedback)

In `research/track1/integration/evidence-matrix.json` en `research/track1/integration/SUMMARY.md` werden voor de v1 oplevering van `h12_logits` de volgende kwetsbaarheden vastgesteld:

1. **Afwijking tussen outputletter en beslisscore**:
   - In v1 werd de geselecteerde optie soms overgenomen uit de gegenereerde letter van llama-server (`res['content']`), terwijl de confidence/prediction set berekend werd uit prior-gecorrigeerde logprob-scores. In v2 moeten keuze, confidence én predictieset strikt uit dezelfde coherente beslisscore voortkomen.
2. **Conformele predictiesets vs. ruwe modelmassa**:
   - In v1 werd een 90% top-prob accumulatie ("credible set") gepresenteerd als conformele set. Dit biedt geen statistische dekkingsgarantie onder distributieverschuiving. In v2 is een formele **Split Conformal Prediction** poort vereist met een dedicated held-out kalibratieset.
3. **Manifestatie van de Bi-Encoder**:
   - In v1 werd een generic MiniLM/fallback gebruikt in plaats van het echte lokale `google/embeddinggemma-2` model. In v2 is het lokale `google/embeddinggemma-2` snapshot direct geactiveerd via `sentence_transformers`.
4. **Onderscheid Zero-Decode vs. Één-Token Keuze**:
   - De llama.cpp server genereert bij `/completion` minimaal 1 token (`tokens_predicted: 1`), zelfs bij `n_predict: 0`. Dit is feitelijk een één-token constrained generatieroute, geen pure zero-decode prefill-readout. Dit onderscheid moet in v2 expliciet als afzonderlijke routes gemodelleerd worden.
5. **CoT Budget & Truncatie**:
   - In v1 had de Chain-of-Thought generatie een te krap tokenbudget (128 tokens), waardoor het model werd afgekapt vóór het voltooien van zijn JSON-blok. Dit vertekende de vergelijking. In v2 wordt het generatieve budget op dev afgestemd (256-384 tokens), worden truncatie en parsefouten expliciet als abstention geregistreerd, en wordt een korte constrained JSON-generatieroute toegevoegd als tussenbaseline.
6. **Server-onafhankelijkheid van tests**:
   - In v1 faalden unit tests als de achtergrondserver niet draaide (`assert server_active is True`). In v2 moeten contract- en logicatests slagen zónder actieve server, en worden endpoint-tests als readiness-checks gemarkeerd.

---

## 3. Technische Conclusie voor v2 Opzet

- De oorspronkelijke claim van een *"Single-pass Logits (Gemma 4) backend in MediaPipe Decision Maker"* blijft technisch gefalsifieerd (MediaPipe ondersteunt alleen LiteRT 270M en heeft geen generative explanation streaming API).
- De claim van herbruikbare KV-cache over runderen heen blijft eveneens gefalsifieerd (geen IPC/KV-cache sharing tussen LiteRT en llama.cpp).
- De één-token constrained route op `llama-server` met discrete grammar (`root ::= [A-D]`) is echter een reële, lokaal beschikbare route. In v2 meten we exact hoeveel latency- en kwaliteitswinst deze route oplevert ten opzichte van:
  1. Exacte symbolische regels;
  2. Echte `google/embeddinggemma-2` bi-encoder (768d);
  3. Echte MediaPipe LiteRT 270M Decision Maker;
  4. Korte constrained JSON generatie;
  5. Voldoende ruime CoT generatie (zonder kunstmatige truncatie).
