# Onderzoeksplan H6 v2: UI-patches met een eerlijke regeneratiebaseline

**Track ID:** `h06_patch_v2`  
**Datum:** 2026-10-25  
**Protocol:** `docs/research-track1/v2/COMMON.md`  
**Referentiedocument:** `research/research-track1.md` (SHA-256: `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`)

---

## 1. Centrale Onderzoeksvraag & Deelclaims

**Hoofdvraag:**  
*Wat is de eenvoudigste betrouwbare methode om bestaande UI-instanties gericht te wijzigen? Toets afzonderlijk de waarde van patches tegenover regeneratie en de extra waarde van een geleerde state-/graphgeconditioneerde selector tegenover deterministische diffing.*

We splitsen deze hoofdvraag op in drie toetsbare deelclaims met vooraf vastgelegde besliscriteria:

### Claim 1: Patching vs. Sterke Regeneratie (De Patching-claim)
*Incrementele gerichte UI-patches behalen ten minste dezelfde complete taakkwaliteit (binnen een marge van 2 procentpunt: $\Delta \text{CTA} \ge -2.0\%$) als een sterke statebewuste regeneratiebaseline, met aantoonbaar beter behoud van delicate clientstate (focus, scroll, open accordions, onopgeslagen formulieren) óf een minimaal $2\times$ lagere p95 latentie.*
- **Falsificatiecriterium:** Als de sterke regeneratiebaseline gelijke statebehoud biedt én de latencywinst van patching minder dan $2\times$ is, vervalt de noodzaak van een apart patchprotocol ten gunste van deterministische reconciliatie.

### Claim 2: Geleerde Selector vs. Deterministische Compositor (De Selector-claim)
*Een geleerde state-/graphgeconditioneerde selector behaalt minimaal $+3.0$ procentpunt complete taakcorrectheid boven de beste deterministische baseline, met een 95%-betrouwbaarheidsinterval strikt boven 0 ($\text{BI}_{95} > 0$), zonder toename in onbedoelde mutaties.*
- **Falsificatiecriterium:** Als de deterministische compositor gelijk of beter scoort ($\Delta \le +3.0\%$ of $0 \in \text{BI}_{95}$), is de meerwaarde van een geleerd model verworpen en adviseren we de eenvoudige deterministische baseline.

### Claim 3: Graph Context Meerwaarde (De Graph-claim)
*Conditionering op de actieve graph-toestand (aantal actieve instanties, duplicaat-vlaggen, open panelen) biedt statistisch significante meerwaarde ten opzichte van een text-only selector bij het oplossen van meervoudige identieke componenten en ambiguïteit.*
- **Falsificatiecriterium:** Als text-only en graph-geconditioneerd statistisch gelijk presteren, is de meerwaarde van graph-conditionering voor UI-patchselectie onbewezen.

### Harde Integriteitseis (Nul Overtredingen)
*In alle contracttests moeten nul harde schema-, syntax- of autorisatieovertredingen optreden (0% runtime validation errors).*

---

## 2. Baselines en Vergelijkende Methoden

Alle methoden krijgen identieke invoer, registerkennis en uitvoeringsrechten:

1. **Naïeve Volledige Regeneratie (`naive_full_regeneration`)** — *Diagnostische ondergrens:*  
   Bouwt bij elke beurt de boom volledig opnieuw op, mint nieuwe willekeurige instance-ID's en wist alle lokale interactieve clientstatus.
2. **Sterke Statebewuste Regeneratie (`strong_state_aware_regeneration`)** — *Verplichte sterke baseline:*  
   Genereert een complete nieuwe specificatie, maar behoudt stabiele ID's voor gelijkblijvende componenten en past deterministische diff/reconciliatie toe om onaangetaste clientstate (zoals checkboxen en formulieren) te bewaren waar de blokidentiteit gelijk blijft.
3. **Deterministische Tree Compositor + Diff (`deterministic_compositor`)** — *Symbolische ACRE baseline:*  
   Regelgebaseerde parser (`planner.py`) met ordinale resolutie ("tweede grafiek"), titelherkenning, strikte catalogus-guards en automatische ambiguïteitsdetectie (`clarify`).
4. **Statebewuste Retrieval + Rules (`state_aware_retrieval`)** — *Hybride baseline:*  
   Catalogusretrieval gecombineerd met heuristische actieve-instantiefiltering.
5. **Geleerde Text-Only Selector (`trainable_text_only`)** — *Ablatie:*  
   Multi-output ridge/logistic classifier getraind op n-gram text-embeddings zonder kennis van actieve instanties.
6. **Geleerde Selector met State/Graph (`trainable_state_graph`)** — *Voorgestelde IG-Patch architectuur:*  
   Classifier getraind op gecombineerde text-embeddings + 20-dimensionale actieve graph-toestandsvector (instantietellingen, duplicaten, ordinale tokens, dirty flags).
7. **Echte MediaPipe Decision Maker Route (`real_mediapipe_decision`)** — *Lokale modelroute:*  
   Aangestuurd via de werkelijke lokale LiteRT LM runtime (`embeddinggemma-2-text-270m.litertlm`) over kandidaat-acties.

---

## 3. Benchmark Dataset & Geïsoleerde Groepssplits

We genereren een gebalanceerde benchmark van **meerbeurtsepisodes** verdeeld over 5 strikt gescheiden workflowfamilies:
- `wf_analytics_metrics_charts`: Meervoudige grafieken, kerncijfers, historische datafilters.
- `wf_project_management_tasks`: Takenlijsten met voortgangsstatus en afvinkacties.
- `wf_system_admin_settings`: Beveiligingstoggles, notificatie-instellingen en accordions.
- `wf_crm_forms_feedback`: Formulierinvoer, validatiestatus en samenvattingen.
- `wf_commercial_pricing_tiers`: Prijstabellen met actieve selectie en vergelijkingen.

### Scenariotypen & State-dimensies per Turn:
- `selection`: Geselecteerde rij in een tabel of gekozen abonnementsplan.
- `scroll`: Scrollpositie of tabelpagina.
- `focus`: Actief gefocust invoerveld (`#input-naam`).
- `dirty_form`: Onopgeslagen getypte tekst in een formulier (`naam: "Jan Jansen"`).
- `open_panels`: Geopende accordions (`details-panel`).
- `multi_identical`: Twee identieke componenten (`barchart` en `barchart-2`) waarbij gericht de eerste of tweede gemuteerd wordt.
- `ambiguous_target`: Verzoek aan een type met meerdere instanties zonder specificatie $\rightarrow$ vereist `clarify`.
- `unsupported_component`: Verzoek om niet-bestaande componenten (bijv. 3D-viewer) $\rightarrow$ vereist `reject`.
- `sequential_id_stability`: Opeenvolgende patches over 3 beurten; ID's moeten identiek blijven.
- `rollback_test`: Ongeldige mutatie injecteren; toestand en clientstate moeten zuiver terugrollen.

### Lekvrije Splitsing:
- **Train Split:** 120 turns (3 workflowfamilies)
- **Validation/Calibration Split:** 40 turns (1 workflowfamilie)
- **Test Split:** 40 turns (1 workflowfamilie)  
Geen rijniveau-shuffle van bijna identieke templates; strikte cross-family generalisatie.

---

## 4. Evaluatiemetrieken & Statistische Analyse

1. **Complete Task Accuracy (CTA) [$\%$]:**  
   Percentage beurten waarin zowel de semantische actie, het doel-ID, de eventuele payload als de verduidelijkings-/afwijzingsstatus exact correct zijn.
2. **Valid Patch Rate (VPR) [$\%$]:**  
   Percentage gegenereerde patches dat strikt voldoet aan Pydantic contracts zonder uitzondering.
3. **Preserved Delicate Client State Rate (PDCSR) [$\%$]:**  
   Percentage van delicate client-state elementen (`focus`, `dirty_form`, `scroll`, `selection`, `open_panels`) op onaangetaste componenten dat behouden blijft na mutatie.
4. **Unintended Mutation Rate (UMR) [$\%$]:**  
   Percentage niet-aangeroepen componenten waarvan ID, inhoud of binding stilzwijgend muteert.
5. **ID Stability Rate (ISR) [$\%$]:**  
   Percentage componenten waarvan het instance-ID exact stabiel blijft over een multi-turn sequentie.
6. **Rollback Integrity Rate (RIR) [$\%$]:**  
   Percentage geïnjecteerde ongeldige mutaties dat zonder corruptie van spec of clientstate wordt hersteld.
7. **End-to-End Latency [ms]:**  
   Gemiddelde en p95 latentie gemeten over 5 runs met afzonderlijke rapportage van koude en warme beurten.
8. **Statistische Toetsing:**  
   Gepaarde verschillen met 95%-bootstrap betrouwbaarheidsintervallen ($B=1.000$ herhalingen) op workflow-familieniveau.

---

## 5. Browserfixture Validatie

Naast de formele Python stateharness bevat de testsuite een geïsoleerde **Playwright headless Chromium fixture** (`tests/test_browser_fixture.py`) die de werkelijke DOM-ervaring valideert:
- Blijft de cursorfocus op `#input-email` na het toevoegen van een naastgelegen widget?
- Blijft niet-opgeslagen tekst in een textarea bewaard na een partiële titelupdate?
- Blijft een geopende `<details>` tag openstaan na een gerichte patch vs. bij volledige hergeneratie?
