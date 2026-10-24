# Onderzoeksplan H6: Gerichte UI-patches uit taaktoestand (h06_patch)

## 1. Onderzoeksvraag & Doelstelling

**Centrale Onderzoeksvraag:**
*Kan een compacte selector alleen de relevante bestaande UI-instanties wijzigen en tegelijk taakcorrectheid en gebruikersstaat behouden?*

In generatieve UI-paradigma's (zoals OpenUI) genereert een taalmodel bij elke gebruikersinteractie de volledige componentenspecificatie of DSL-stream opnieuw. Dit leidt in productiesystemen tot drie ernstige gebreken:
1. **Verlies van gebruikersstaat:** Lokale interactieve clientstatus (zoals afgevinkte taken in `Tasks`, aangepaste datumfilters in `DataControls`, getypte formulierinvoer in `Form`, of actieve toggles in `Settings`) wordt gewist doordat React componenten unmount en remount wanneer instance-IDs wijzigen of ontbreken.
2. **Onbedoelde neveneffecten (Unintended Side-Effects):** Niet-genoemde componenten kunnen stilzwijgend worden gemuteerd, herordend of verwijderd.
3. **Ambiguïteit bij meervoudige instanties:** Wanneer een interface meerdere instanties van hetzelfde componenttype bevat (bijv. twee `BarChart`s: `barchart` en `barchart-2`), faalt een type-level voorspeller in het bepalen wélke instantie gemuteerd moet worden.

Dit onderzoek toetst empirisch of een compacte, state-conditioned selector (retrieval, MediaPipe/EmbeddingGemma-keuzeroute, of trainbare selector) superieur is aan een deterministische symbolische compositor/diff, of dat bestaande deterministische diffing het probleem reeds optimaal en veiliger oplost.

---

## 2. Geverifieerde Aannames & Audit van het Gemini-rapport

Conform het `COMMON.md` protocol zijn de claims uit `research-track1.md` geauditeerd en onafhankelijk geverifieerd via primaire bronnen:

| Onderwerp | Claim in Gemini-rapport (`research-track1.md`) | Geverifieerde Werkelijkheid & Primaire Bron | Impact op H6 |
| :--- | :--- | :--- | :--- |
| **Mind2Web Licentie** | "MIT / Open" | **Gedeeltelijk onjuist**: De *code* is MIT, maar de *dataset* is gelicenseerd onder **Creative Commons Attribution 4.0 International (CC BY 4.0)** (OSU-NLP-Group/Mind2Web repository). | Licentievermelding in result.json gecorrigeerd naar CC BY 4.0. |
| **Generatieve UI (OpenUI)** | "OpenUI (thesysdev/openui) gestuurd door Gemma-4-E4B-it laat bij elke beurt een volledige OpenUI Lang component-stream uitschrijven." | **OpenUI** (Thesys, MIT) specificeert inderdaad OpenUI Lang voor component-streaming, maar **Gemma-4-E4B-it is een fictief/niet-bestaand model**. | Fictief model afgewezen; we vergelijken tegen echte lokale componenten en een gesimuleerde full-regeneration baseline. |
| **Patch-formaat** | "UI-patches zijn JSON-Patch (RFC 6902) of getypeerde prop-mutaties op bestaande component-ID's." | **RFC 6902** (IETF, Bryan & Nottingham 2013) definieert 6 operaties (`add`, `remove`, `replace`, `move`, `copy`, `test`). ACRE gebruikt in `contracts.py` en `planner.py` getypeerde blokmutaties en diagnostics-plannen. | We ondersteunen zowel een getypeerd ACRE-patchprotocol als RFC 6902-compatibele paden zonder aanname dat de client puur RFC 6902 vereist. |
| **UI-JEPA Referentie** | "arXiv:2409.04081" | **Geverifieerd**: *UI-JEPA: Towards Active Perception of User Intent through Onscreen User Activity* (Sep 2024), richt zich op self-supervised latente intentieherkenning uit videoschermacties. | Relevant als context voor state-transition abstractie, maar ACRE heeft directe toegang tot de gestructureerde AST. |
| **ACRE Runtime & Planner** | "MediaPipe Decision Maker evalueert de dirty subgraph en kiest deterministisch uit een register van circa 25 atomaire UI-mutaties." | In de feitelijke repository (`src/acre/reference_app/edge/planner.py`) bevat de `Planner` reeds een deterministische boom-compositor met ordinale/titel-gebaseerde disambiguatie en stabiele ID's (`b.id`). | De deterministische compositor uit `planner.py` fungeert als de verplichte, sterke baseline. |

---

## 3. Pre-geregistreerde Evaluatiecriteria & Metrieken

Alle methoden worden geëvalueerd op identieke invoer, registerinformatie en testpartities met de volgende formele metrieken:

1. **Valid Patch Rate (VPR) [$\%$]:**
   $$\text{VPR} = \frac{N_{\text{valid}}}{N_{\text{total}}} \times 100$$
   Percentage gegenereerde patches dat strikt voldoet aan de Pydantic `acre.ui` contracts en zonder uitzonderingen kan worden toegepast op de `UISpec`.
2. **Semantic Patch Accuracy (SPA) [$\%$]:**
   $$\text{SPA} = \frac{N_{\text{correct\_semantic}}}{N_{\text{total}}} \times 100$$
   Percentage episodes waarin de geselecteerde operatie (`add`, `update`, `remove`, `clarify`, `reject`), het doel-instantie-ID en de payload exact overeenkomen met de onafhankelijke ground-truth annotatie.
3. **Preserved UI State Rate (PUSR) [$\%$]:**
   $$\text{PUSR} = \frac{\sum_{i} \text{preserved\_state\_elements}_i}{\sum_{i} \text{expected\_state\_elements}_i} \times 100$$
   Percentage interactieve gebruikersstatus (bijv. checkbox `done: true` in `Tasks`, custom datumbereik `from`/`to` in `DataControls`, toggle in `Settings`) op niet-gemuteerde blokken dat na patchtoepassing ongewijzigd behouden blijft.
4. **Unintended Mutation Rate (UMR / USER) [$\%$]:**
   $$\text{UMR} = \frac{N_{\text{unintended\_mutations}}}{N_{\text{unaffected\_blocks}}} \times 100$$
   Percentage niet-aangeroepen componentblokken waarvan eigenschappen, data of bindingen stilzwijgend zijn gewijzigd of verwijderd.
5. **Ambiguity Disambiguation Correctness (ADC) [$\%$]:**
   $$\text{ADC} = \frac{N_{\text{correct\_clarification\_or\_disambiguation}}}{N_{\text{ambiguous\_episodes}}} \times 100$$
   Nauwkeurigheid op taken met meerdere gelijksoortige componenten: het systeem moet bij een vage referentie ("wijzig de grafiek") om verduidelijking vragen (`clarify`), en bij een specifieke referentie ("de tweede grafiek", `“registraties”`) exact de juiste instantie aanwijzen.
6. **Unsupported Request Rejection Rate (URR) [$\%$]:**
   $$\text{URR} = \frac{N_{\text{correct\_reject}}}{N_{\text{unsupported\_episodes}}} \times 100$$
   Percentage niet-ondersteunde verzoeken (buiten de catalogus) dat veilig wordt geweigerd zonder foute UI-mutaties toe te passen.
7. **End-to-End Latency [ms]:**
   Gemiddelde en p95-verwerkingstijd per patch-beslissing.

---

## 4. Benchmark Dataset & Lekvrije Splits

We genereren een gebalanceerde benchmark van **300 taak-episodes** afgeleid van realistische ACRE-gebruiksscenario's verdeeld over vijf domeinen:
1. `bike_analytics` (historische fietsverhuur-dashboards met metrics, tabellen en barcharts)
2. `project_management` (takenlijsten, taakvoortgang, status-overzichten)
3. `system_settings` (configuratie-toggles, beveiligingsopties, notificaties)
4. `customer_feedback` (invoerformulieren, samenvattingen, contact)
5. `commercial_pricing` (prijstabellen, abonnementsvormen)

### Scenario-categorieën per episode:
- `CREATE`: Aanmaken van een nieuwe interface vanuit een lege staat.
- `ADD`: Toevoegen van een nieuw blok aan een reeds bevolkte interface zonder bestaande blokken te verstoren.
- `UPDATE_SINGLE`: Gerichte mutatie van een uniek aanwezig blok (bijv. filter toevoegen, titel wijzigen).
- `UPDATE_DISAMBIGUATED`: Gerichte mutatie waarbij twee gelijke componenten aanwezig zijn (`barchart` en `barchart-2`), aangestuurd via ordinaal ("de tweede grafiek") of titel.
- `AMBIGUOUS_TARGET`: Verzoek gericht aan een type waarvan meerdere instanties bestaan, zonder specificatie ("wijzig de grafiek") $\rightarrow$ vereist `clarify`.
- `REMOVE`: Verwijderen van een specifiek blok met strikt behoud van de overige blokken en hun lokale interactieve toestand.
- `UNSUPPORTED`: Verzoek om niet-bestaande componenten (bijv. "voeg een videospeler toe", "toon 3D-weergave") $\rightarrow$ vereist `reject`.
- `STATE_PRESERVATION_CHECK`: Ieder add/update/remove scenario injecteert interactieve gebruikersstatus (aangevinkte taken, aangepaste filters) om PUSR te kwantificeren.

### Data Splits (Lekvrij gesplitst op episode-ID en taaksjabloon):
- **Train Split**: 180 episodes (60%)
- **Validation/Calibration Split**: 60 episodes (20%)
- **Test Split**: 60 episodes (20%)

---

## 5. Vergelijkende Methoden & Ablaties

We evalueren vijf architecturen onder identieke registerkennis:
1. **Full-Regeneration Baseline (`full_regeneration`):** Simuleert gangbare LLM/OpenUI generatie waarbij de volledige UI-boom bij iedere beurt opnieuw wordt opgebouwd.
2. **Unconditioned Retrieval Selector (`retrieval_unconditioned`):** Selecteert mutaties puur op semantische/lexicale similarity tussen gebruikersinvoer en componentencatalogus, zonder kennis van actieve blokken of graph-toestand.
3. **Decision-Route Selector (`decision_route`):** MediaPipe / EmbeddingGemma 2 bounded choice provider die dynamisch kandidaat-acties rankt (`[add X, update Y, remove Z, clarify, reject]`).
4. **Trainable State-Conditioned Selector (`trainable_patch_selector`):** Een compacte multi-task classifier/MLP getraind op de gecombineerde representatie van (prompt embedding + actieve graph-toestandsvector).
5. **Deterministic Tree Compositor & Diff (`deterministic_compositor`):** De symbolische contract-bewakende compositor gebaseerd op ACRE `planner.py` met ordinale resolutie en stabiele instance-ID's.

### Ablatiestudies:
- **A1: Graph Context Ablation:** Trainable selector met vs. zonder actieve instance-context (blind voor reeds actieve component-ID's).
- **A2: State Tracking Ablation:** Met vs. zonder expliciete gebruikersstaat-behoudslogica in de patch-engine.

---

## 6. Beslisregel & Eerlijke Uitkomstbeoordeling

Conform de specifieke valkuil in de opdracht:
> *"Bestaande diffing en conditionele UI kunnen het probleem al oplossen. Is er geen winst boven de compositor, lever dan een negatieve uitkomst. Volledig nieuwe schermcode genereren is een andere taak."*

- **Voorwaarde voor SUPPORTED:** De trainbare of neurale selector moet een statistisch significante meerwaarde aantonen ten opzichte van de deterministische compositor (hogere taakaccuratesse bij complexe verwoordingen, zonder toename in foutieve mutaties of verlies van gebruikersstaat).
- **Voorwaarde voor NOT_SUPPORTED / INCONCLUSIVE:** Indien de deterministische compositor reeds $\ge 98\%$ semantische correctheid behaalt, 0% onbedoelde mutaties heeft en superieure latentie vertoont, en de neurale modellen geen meetbare meerwaarde leveren of vatbaar zijn voor classificatiefouten bij ambigue targets, dan wordt de hypothese dat een compacte *neurale* selector noodzakelijk is expliciet als **NOT_SUPPORTED** of de winst als afwezig gerapporteerd.
