# PLAN: H5 — Cross-Modale DOM-Visie-Graph Grounding voor Robuuste Web-Extractie (DOM-VG)

## 1. Onderzoeksvraag & Doelstelling

**Onderzoeksvraag:**
Helpen geometrie en lokale visuele regio’s bij label-waarde-grounding wanneer DOM/CSS of leesvolgorde verandert?

In hedendaagse webextractie breken deterministische CSS/XPath-selectors en zuiver sequentiële taalmodellen zodra website-ontwikkelaars:
1. CSS Flexbox/Grid gebruiken om de visuele leesvolgorde om te draaien ten opzichte van de DOM-stroom (`flex-direction: row-reverse`, `order: 2`);
2. CSS-klassenamen minifiëren of obfusceren (`class="_8x9f_12"` in plaats van `product-price`);
3. Diepe geneste wrapper-DOM-bomen introduceren waardoor de boomafstand tussen een label-anker ("Prijs:") en de waarde ("€ 99,00") kunstmatig explodeert;
4. Waarden en labels in gescheiden kolommen of responsieve kaarten plaatsen waar de visuele nabijheid behouden blijft, maar de lineaire HTML-stroom uiteenloopt.

De door het Gemini-rapport voorgestelde oplossing **DOM-VG** hypotheseert dat:
- Een browser-layout-engine pagina's kan opdelen in begrensde visuele regio's;
- Een relationele scoringskop die lokale visuele beeldregio's (`<|image|>` crops) en relatieve geometrische vectoren $(\Delta x, \Delta y, d_{\text{DOM}})$ combineert met tekstuele representaties, significant robuuster is tegen DOM/CSS-mutaties dan tekst-only of DOM-only extractors.

## 2. Geverifieerde Aannames & Systeembegrenzing

| Dimensie | Status in Repository | Geverifieerd Feit |
| :--- | :--- | :--- |
| **Referentierapport** | Aanwezig (`research-track1.md`) | SHA-256: `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c` |
| **Baseline Manifest** | Aanwezig (`docs/research-track1/BASELINE.json`) | 20 van 20 bronbestanden geverifieerd; 0 afwijkingen. |
| **Model Assets** | Aanwezig in HuggingFace cache | `google/embeddinggemma-2` (740M) snapshot `914f7f89142e33e77833254d9c9b90c3cef7303b` met 270M tekst + 170M visie + 300M audio. |
| **Transformers & SDK** | `transformers` 5.19.0 in `.venv` | Bevat native `EmbeddingGemma2Config`, `EmbeddingGemma2Model`, `EmbeddingGemma2Processor`. |
| **Modality Protocol** | Natively geverifieerd via smoke test | Vereist expliciete `<|image|>` placeholder in `text` per aangeboden PIL-crop (`validate_inputs`). |
| **Numerieke Restrictie** | Gevalideerd conform rapport §1.4 | Model moet draaien in `bfloat16` of `float32`; FP16 veroorzaakt exponent-overflow en NaN degradatie. |
| **Lokale Hardware** | NVIDIA RTX 2000 Ada Laptop GPU | 8.58 GB GDDR6 VRAM, CUDA 12.x ondersteuning. VRAM ruim voldoende voor 740M bfloat16 (~1.5 GB). |
| **Browser Runtime** | Playwright Chromium 153.0 | Beschikbaar via `.venv/Lib/site-packages/playwright`. Kan offline HTML renderen, bounding boxes meten en pixel-perfecte screenshots produceren. |
| **Schrijfeigendom** | Conform COMMON.md | Exclusief `research/track1/h05_dom/` en `.cache/research-track1/h05_dom/`. |

## 3. Kwantitatieve Falsificatiecriteria & Succesgrenzen

Conform de specificatietabel in `research-track1.md` (H5: DOM-VG):
- **Kwantitatief falsificatiecriterium:**
  $$\Delta \text{F1} = \text{F1}_{\text{DOM-VG}} - \text{F1}_{\text{Tekst-Baseline}} < +8,0 \text{ procentpunt op CSS/DOM-gemuteerde webpagina's.}$$
  Indien de gecombineerde geometrie + visie-methode minder dan +8 F1-punten winst boekt ten opzichte van de sterke tekstbaseline onder perturbaties, wordt de hypothese als **NOT_SUPPORTED** of **INCONCLUSIVE** gerapporteerd.

- **Primaire Metrieken:**
  1. **Grounding Accuracy & Macro-F1 (Label-Waarde Link Prediction):** Is de correcte waarde-node gekoppeld aan het bijbehorende veld/label?
  2. **Exact Match (EM) Value Extraction:** Komt de geëxtraheerde tekst-substring exact overeen met het ground truth veld? (Geen hallucinatie; waarden komen uit DOM-spans).
  3. **Perturbation Robustness Retention:**
     $$\text{Retention} = \frac{\text{F1}_{\text{mutated}}}{\text{F1}_{\text{clean}}}$$
     Meet hoeveel kwaliteit behouden blijft wanneer de DOM-stroom wordt gemuteerd.
  4. **Kandidaatregio-reductie & Computational Efficiency:**
     - Kandidaatreductieratio: $\frac{|\mathcal{V}_{\text{cand}}|}{|\mathcal{V}_{\text{all\_DOM}}|}$.
     - End-to-end CPU/GPU latency per pagina (gesplitst in layout filtering, cropping, inference, scoring).

## 4. Benchmark Dataset & Perturbatiesuite

Om datalekken en oneerlijke scores te voorkomen, hanteren we een strikte domein- en website-gescheiden partitionering.

### 4.1 De 16 Webpagina-Templates over 16 Domeinen:
1. `tech_store_alpha` (Consumentenelektronica: product_name, price, brand, sku, availability)
2. `fashion_boutique_beta` (Mode/Kleding: product_name, price, sale_price, brand, color)
3. `hardware_depot_gamma` (Gereedschap: product_name, sku, unit_price, stock_status, manufacturer)
4. `bookstore_delta` (Boeken: title, author, isbn, price, publisher)
5. `invoice_portal_epsilon` (Facturatie: invoice_id, date, subtotal, tax_amount, total_amount)
6. `cloud_saas_zeta` (Software-abonnementen: tier_name, monthly_price, annual_price, user_limit)
7. `auto_dealer_eta` (Occasion autoverkoop: vehicle_name, vin, mileage, asking_price)
8. `pharma_care_theta` (Apotheek/Gezondheid: item_name, ndc_code, price, dosage)
9. `grocer_direct_iota` (Supermarkt: product_name, weight, price, origin)
10. `hotel_booking_kappa` (Hotelreservering: hotel_name, room_type, nightly_rate, total_price)
11. `real_estate_lambda` (Vastgoed: property_title, mls_id, listing_price, square_feet)
12. `appliance_hub_mu` (Witgoed: model_name, model_number, energy_rating, price)
13. `restaurant_menu_nu` (Horeca/Menu: dish_name, category, price, calories)
14. `telecom_plans_xi` (Mobiele abonnementen: plan_name, monthly_cost, data_allowance)
15. `b2b_wholesale_omicron` (Groothandel: item_description, part_number, bulk_price, min_qty)
16. `service_quote_pi` (Aannemersofferte: quote_ref, labor_cost, material_cost, final_total)

### 4.2 Gecontroleerde Perturbaties (4 condities per template, 64 pagina's totaal):
1. **`clean`**: Standaard semantische HTML5 lay-out, logische leesvolgorde, klassieke klassennamen.
2. **`css_reading_order_mutation`**: CSS `flex-direction: row-reverse` en `order: 2`. De HTML DOM-volgorde plaatst de waarde vóór het label, maar visueel staat het label links of boven de waarde.
3. **`dom_wrapper_obfuscation`**: Geobfusceerde willekeurige hash-klassen (`class="x9f_0a"`), geneste dummy `div`-wrappers die de DOM-boomafstand vergroten van 1 naar 6+.
4. **`spatial_shift_mutation`**: Meerkoloms lay-out waarin waarden en labels in afzonderlijke parallelle containers zitten (bijvoorbeeld linker label-kolom, rechter waarde-kolom), waardoor DOM-adjacentie verdwijnt maar 2D geometrische afstemming behouden blijft.

### 4.3 Data Splits (Template-Disjoint):
- **Train Split (8 templates, 32 pagina's):** Alpha, Beta, Gamma, Delta, Epsilon, Zeta, Eta, Theta.
- **Dev/Cal Split (3 templates, 12 pagina's):** Iota, Kappa, Lambda.
- **Test Split (5 templates, 20 pagina's):** Mu, Nu, Xi, Omicron, Pi.
*Strikte voorwaarde: Geen enkele HTML-template of domein uit de Test-set komt voor in Train of Dev.*

## 5. Te Vergelijken Architecturen & Ablaties

Alle varianten vertrekken vanaf exact dezelfde gefilterde kandidaatregio's $\mathcal{V}_{\text{cand}}$:
1. **Baseline 1: `DOM-Only Heuristic`**
   - Ranks candidates by inverse DOM-tree distance to candidate label anchor, normalized DOM index distance, and tag heuristics.
2. **Baseline 2: `Text-Only Embedding Scorer`**
   - Uses text embeddings from `EmbeddingGemma 2` (256d MRL) of candidate text versus target field query/label anchor.
3. **Ablation 3: `Text + Geometrie (Text+Spatial)`**
   - Combines 256d text embedding similarity with spatial geometric features: relative displacement $(\Delta x, \Delta y)$, Euclidean distance $d_E = \sqrt{\Delta x^2 + \Delta y^2}$, horizontal/vertical collinearity flags, and normalized DOM-tree distance $d_{\text{tree}}$.
4. **Ablation 4: `Text + Beeldregio (Multimodal Crop, No Geometry)`**
   - Encodes regional visual image crop + candidate text using multimodal `EmbeddingGemma 2` (`<|image|>` + text) into a 256d multimodal vector, evaluated against the label representation without explicit spatial coordinate vectors.
5. **DOM-VG: `Volledige Combinatie (DOM-VG)`**
   - Full architecture: Multimodal crop representation + Text representation + Spatial geometric displacement vector $(\Delta x, \Delta y, d_E, \text{alignment}) + \text{DOM-tree distance}$, scored via a Gated Bilinear Fusion Head.

## 6. Risico's en Onderzoekshygiëne

1. **Synthetische versus real-world pagina's:**
   Hoewel de 16 templates representatief zijn voor echte commerciële patronen, is een gecontroleerde offline benchmark per definitie synthetisch opgebouwd. We zullen expliciet vermelden dat gecontroleerde perturbaties de wiskundige eigenschappen van layout-invariance isoleren, maar geen garantie vormen voor onbegrensde live web-scraping.
2. **Kosten van Region Cropping:**
   Het genereren en encoderen van tientallen image crops per webpagina brengt aanzienlijke latency met zich mee. We meten nauwgezet de kandidaat-filterstap en rapporteren per-crop latency versus winst.
3. **Eerlijke rapportage:**
   Indien visuele crops geen meerwaarde bieden boven pure 2D bounding-box geometrie (omdat tekst + coördinaten al alle nodige informatie bevatten), zal dit expliciet als negatieve of nuancerende uitkomst worden gerapporteerd.
