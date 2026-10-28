# PLAN: H5 v2 — Geometrie en Pixels Afzonderlijk Bewijzen

## 1. Doelstelling & Twee Strikt Gescheiden Claims

De kernvraag van dit v2-onderzoek is tweeledig:
1. **Helpt 2D bounding-box geometrie bij label-waardekoppeling op nieuwe, ongeziene websitetemplates wanneer DOM/CSS gemuteerd is?**
2. **Voegen echte visuele beeldregio-crops (pixels) daar nog aantoonbare meerwaarde aan toe?**

In v1 bleek `Text + Geometrie` aanzienlijk beter te presteren dan `DOM-VG` (met beeldcrops), omdat de v1-fusionhead leed onder signaalverdunning en het verlies van scherpe 2D coördinaten. In v2 ontkoppelen we de twee claims formeel en onderzoeken we waarom beeldcrops tekortschoten, zonder een positief crop-resultaat af te dwingen.

### 1.1 Formele Acceptatiecriteria
- **Claim 1 (Geometrie):**
  $$\Delta \text{F1}_{\text{geom}} = \text{F1}_{\text{Text+Geom}} - \text{F1}_{\text{beste\_eenvoudige\_baseline}} \ge +5,0 \text{ procentpunt}$$
  op de ongeziene Test-split onder CSS/DOM-mutaties, met een gepaard 95%-betrouwbaarheidsinterval strikt boven 0 ($\text{CI}_{95\%} > 0$).
- **Claim 2 (Pixels / Beeldregio-Crops):**
  $$\Delta \text{F1}_{\text{pixel}} = \text{F1}_{\text{Full\_Fusion}} - \text{F1}_{\text{Text+Geom}} \ge +3,0 \text{ procentpunt}$$
  specifiek op het vooraf vastgelegde **visueel ambigue stratum** (bijv. doorgestreepte prijzen, kleurgecodeerde statusbadges en identieke herhaalde tokens), met maximaal 1,0 procentpunt verlies op de totale testset, en binnen het productlatencybudget (< 50 ms per pagina).
- **Pixelablatie-eis:**
  Aantonen van echte visuele afhankelijkheid via gemaskeerde pixels (blanco/ruis) en omgekeerde ablatie (visie zonder tekst/geometrie). Indien pixel-masking geen significant kwaliteitsverlies oplevert op het visuele stratum, wordt de pixelclaim als **NOT_SUPPORTED** beschouwd.

---

## 2. Benchmarkdataset: 24 Onafhankelijke Templates over 24 Domeinen

Om datalekken uit te sluiten en de steekproefgrootte van minimaal 20 groepen te overtreffen, construeren we 24 unieke website-ontwerpen over 24 domeinen:

### 2.1 Domein- en Template-Indeling
- **Train-Split (12 templates, 48 gerenderde pagina's):**
  1. `tech_store_alpha` (Elektronica: product_name, price, brand, sku, stock)
  2. `fashion_boutique_beta` (Kleding: product_name, regular_price, sale_price, brand, color)
  3. `hardware_depot_gamma` (Gereedschap: product_name, sku, unit_price, stock_status, manufacturer)
  4. `bookstore_delta` (Boeken: title, author, isbn, price, publisher)
  5. `invoice_portal_epsilon` (Facturatie: invoice_id, date, subtotal, tax_amount, total_amount)
  6. `cloud_saas_zeta` (SaaS-prijzen: tier_name, monthly_price, annual_price, user_limit)
  7. `auto_dealer_eta` (Occasions: vehicle_name, vin, mileage, asking_price)
  8. `pharma_care_theta` (Apotheek: item_name, ndc_code, price, dosage)
  9. `sports_outlet_iota` (Sportartikelen: item_name, size, list_price, promo_price, brand)
  10. `furniture_craft_kappa` (Meubels: furniture_name, material, dimensions, retail_price)
  11. `flight_booking_lambda` (Vliegtickets: flight_no, origin_dest, departure_time, fare_total)
  12. `job_board_mu` (Vacatures: job_title, company, salary_range, contract_type)

- **Dev/Cal-Split (4 templates, 16 gerenderde pagina's):**
  13. `grocer_direct_nu` (Supermarkt: product_name, weight, price, origin)
  14. `hotel_resort_xi` (Hotelboeking: hotel_name, room_type, nightly_rate, total_price)
  15. `real_estate_omicron` (Vastgoed: property_title, mls_id, listing_price, square_meters)
  16. `energy_utility_pi` (Energiecontract: plan_name, kwh_rate, estimated_annual, contract_period)

- **Test-Split (8 templates, 32 gerenderde pagina's — Strikt Gescheiden):**
  17. `appliance_hub_rho` (Witgoed: model_name, model_number, energy_rating, price)
  18. `restaurant_menu_sigma` (Horeca/Menu: dish_name, category, price, calories)
  19. `telecom_mobile_tau` (Mobiel: plan_name, monthly_cost, data_cap, network)
  20. `b2b_fasteners_upsilon` (Groothandel: item_desc, part_number, bulk_price, min_qty)
  21. `contractor_estimate_phi` (Offerte: quote_ref, labor_cost, material_cost, final_total)
  22. `banking_loan_chi` (Financieel/Leningen: loan_type, interest_rate, apr_rate, max_amount)
  23. `medical_lab_psi` (Diagnostiek: test_name, test_code, turnaround_time, fee)
  24. `insurance_policy_omega` (Verzekeringen: policy_name, deductible, annual_premium, coverage_limit)

*Totaal: 24 templates x 4 condities = 96 gerenderde webpagina's via Playwright Chromium.*

### 2.2 Gecontroleerde Condities per Template
1. `clean`: Standaard semantische HTML5-lay-out.
2. `css_reading_order_mutation`: Flexbox `flex-direction: row-reverse` en CSS `order: 2`.
3. `dom_wrapper_obfuscation`: Diepe geneste dummy `div`-wrappers en geobfusceerde classnames.
4. `spatial_shift_mutation`: Meerkoloms lay-out met ontkoppelde label- en waarde-containers.

### 2.3 Uitdagende Foutstrata en Afleiders
- **Visueel ambigu stratum:** Doorgestreepte adviesprijzen versus actieve verkoopprijzen (`<del>€ 199</del>` vs `€ 149`), gekleurde statusbadges ("In Stock" in groen vs "Backorder" in oranje), en identieke bedragen in subtotalen.
- **Afleiders:** Verborgen elementen (`display: none`, `visibility: hidden`), valuta- en eenheidsafleiders, lange alfanumerieke codes, en herhaalde labels in gerelateerde productkaarten.
- **Label-lekpreventie:** Element-ID's en classnames bevatten willekeurige hashes of neutrale tags; er lekken geen veldnamen (`val_price`, etc.) naar de rankingfeatures.

---

## 3. Te Vergelijken Methoden & Ablaties

Alle methoden ontvangen exact dezelfde gefilterde kandidaatnodes per pagina:
1. **DOM-Only Heuristic:** Rangschikking op basis van DOM-stroomvolgorde en boomafstand.
2. **Text-Only Bi-Encoder:** Cosinus-similariteit tussen taak-/labelstring en kandidaattekst via `EmbeddingGemma 2` (256d MRL).
3. **Geometry-Only:** Rangschikking uitsluitend op basis van genormaliseerde 2D relatieve vector $(\Delta x, \Delta y)$, Euclidische afstand $d_E$, en horizontale/verticale uitlijning (zonder tekstinhoud).
4. **Text + Geometrie (Text+Spatial):** Gewogen combinatie van tekstsimilariteit en de 10-dimensionale ruimtelijke featurevector.
5. **Crop + Tekst (Multimodal Crop, No Geometry):** Multimodale regiocrop `<|image|>` + tekst via `EmbeddingGemma 2` zonder ruimtelijke coördinaten.
6. **Full Fusion (DOM-VG v2):** Volledige combinatie waarin de 10D ruimtelijke geometrievector expliciet behouden blijft naast de multimodale crop-embedding.

### 3.1 Pixelablaties
- **Masked-Pixel Ablatie:** Vervang de afbeeldingscrop door een effen grijze patch (`(128, 128, 128)`), terwijl tekst en geometrie behouden blijven.
- **Permuted-Pixel Ablatie:** Verwissel de afbeeldingscrops willekeurig tussen kandidaten op dezelfde pagina.
- **Inverted Ablatie:** Evalueer de afbeeldingscrops puur visueel zonder tekst en zonder geometrie.

---

## 4. Meting, Statistische Verantwoording & Latencybudget

- **Primaire Metriek:** Complete label-waarde koppelingsaccuratesse en Exact Match (EM) span-F1 op template- en brongroepniveau.
- **Onzekerheid:** Gepaarde 95%-bootstrap betrouwbaarheidsintervallen (1.000 iteraties) over de onafhankelijke websitetemplates van de testset.
- **Product Latencybudget:**
  - Rendering + DOM/kandidaat-extractie: < 15 ms
  - 2D Bounding-Box Geometrie scoring: < 0,5 ms per pagina
  - Multimodale Beeld-Crops + Encoding: < 35 ms per pagina
  - **Totaal Latencybudget:** **< 50 ms** per pagina voor realtime evaluatie.
