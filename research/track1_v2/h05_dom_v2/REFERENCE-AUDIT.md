# REFERENCE-AUDIT: H5 v2 — Geometrie en Pixels Afzonderlijk Bewijzen

## 1. Referentiedocument en Integriteitsverificatie

- **Referentiedocument:** `research/research-track1.md`
- **Geverifieerde SHA-256:** `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`
- **Baseline Manifest:** `docs/research-track1/BASELINE.json` (20 van 20 bronbestanden geverifieerd; 0 afwijkingen).

---

## 2. Lokale Citaatcontrole uit het Referentierapport

### 2.1 Formulering van Hypothese H5 in Sectie 3
> *"H5 — Cross-Modale DOM-Visie-Graph Grounding voor Robuuste Web-Extractie (DOM-VG): Web-scrapers breken wanneer websites CSS-klassen obfusceren, shadow-DOM's inzetten of waarden visueel buiten de logische HTML-volgorde plaatsen. Multimodale LLMs krijgen hiervoor nu volledige pagina-screenshots plus ruwe HTML aangeboden. DOM-VG gebruikt de browser-layout-engine om de pagina op te delen in visueel begrensde DOM-subbomen en codeert elke kandidaat-regio met de 440M tekst+visie variant van EmbeddingGemma 2 (embeddinggemma-2-text-vision-440m-litert-lm) via expliciete interleaving van de regionale schermuitsnede (<|image|>) en de lokale DOM-tekst. Een lichte relationele scoringskop leert vervolgens niet alleen de veld-embedding, maar ook de relatieve geometrische vector $(\Delta x, \Delta y, \text{DOM-tree-distance})$ ten opzichte van het ondersteunende label-anker in de graph. Dit ondervangt de eerder geïdentificeerde permutatie-blindheid van globale beeldembeddings, met als voornaamste uitdaging dat het aantal kandidaat-regio's per pagina via snelle DOM-heuristieken moet worden voorgefilterd om CPU-latency laag te houden."*

### 2.2 Oorspronkelijk Kwantitatief Falsificatiecriterium (Tabel Sectie 3)
> *"Minder dan +8 F1-punten winst op CSS/DOM-gemuteerde websites t.o.v. tekstuele GLiNER2.5."*

### 2.3 Geverifieerde Multimodale Beperkingen (Sectie 1.4)
Het rapport benadrukt twee cruciale inherente faalmodi van multimodale bi-encoders:
1. **Permutatie-blindheid:** *"een screenshot van een factuur met de velden 'Totaal Excl. BTW: € 100,00' en 'Totaal Incl. BTW: € 121,00' levert vrijwel exact dezelfde globale 256d/768d embedding op wanneer de twee bedragen visueel van kolom of rij zijn verwisseld, omdat de gepoolde vector wel de aanwezigheid van de concepten codeert, maar de exacte 2D-ruimtelijke koppeling $(x, y)$ tussen label en bedrag verliest."*
2. **Signaalverdunning:** *"wanneer een dense DOM- en schermopname door de vision-encoder wordt gepatchified ... beslaat een statusicoon slechts een fractie van één visuele patch, waardoor de vector wordt gedomineerd door de achtergrondinhoud."*

---

## 3. Analyse van de v1-Bevindingen en Integratie-Audit

In de parallelle v1-fase (`research/track1/h05_dom/` en `evidence-matrix.json`) rapporteerde H5 de volgende cijfers op de gemuteerde testset:
- **Tekst-only baseline:** F1 = 0,1389
- **DOM-only heuristiek:** F1 = 0,2593
- **Tekst + 2D Geometrie:** F1 = **0,7222**
- **DOM-VG (volledige combinatie met beeldcrops):** F1 = 0,2870

### Bevindingen uit `evidence-matrix.json` en `next-experiment.md`:
1. **Misleidend V1 Verdict:** In v1 werd H5 als `SUPPORTED` gerapporteerd op basis van een vergelijking tussen DOM-VG (0,2870) en de zwakke tekstbaseline (0,1389), wat een winst van +14,81 pp opleverde. De integratie-audit stelde echter vast dat `Text + Geometrie` (0,7222) maar liefst **43,52 pp beter presteerde dan DOM-VG**, wat DOM-VG in werkelijkheid disfunctioneel maakte ten opzichte van een zuiver geometrische baseline zonder pixels.
2. **Ontbreken van Echte Visuele Noodzaak:** In v1 bevatte de dataset geen expliciete visuele ambiguïteit (zoals kleurgecodeerde badges, visuele doorhalingen, of iconen zonder tekst), waardoor de VLM-crops uitsluitend ruis toevoegden aan de reeds beschikbare tekst en coördinaten.
3. **Beperkte Pilotomvang:** V1 gebruikte 16 templates. De integratie-audit vereist voor v2 minimaal 20 onafhankelijke websitetemplates/brongroepen, strikte template-disjoint splitsing, en aparte hypothesetests voor geometrie en beeldregio's.

---

## 4. Hypotheseherformulering voor H5 v2

In v2 worden de claims strikt ontkoppeld:
- **Claim 1 (Geometrie):** 2D bounding-box geometrie $(\Delta x, \Delta y, d_E, \text{uitlijning})$ verhoogt de label-waardekoppeling op nieuwe, ongeziene templates met minimaal **+5,0 procentpunt** ten opzichte van de beste eenvoudige baseline (DOM-nabijheid / tekst), met een gepaard 95%-betrouwbaarheidsinterval strikt boven 0.
- **Claim 2 (Pixels / Beeldcrops):** Echte beeldregio-crops voegen minimaal **+3,0 procentpunt F1-winst** toe bovenop de beste methode zonder pixels (`Text + Geometrie`) op een vooraf gedefinieerd visueel ambigu stratum (waar DOM-tekst identiek is maar visuele styling zoals doorhaling, kleur of badges de ground truth bepaalt), zonder meer dan 1,0 pp verlies op de totale testset, en binnen het vooraf vastgelegde latencybudget (< 50 ms).
- **Pixelablatie-eis:** Aantonen dat beeldcrops echte visuele afhankelijkheid vertonen door pixel-maskering/ruis toe te passen (performance moet dalen als pixels gemaskeerd worden) en omgekeerde ablatie (beeld zonder tekst/geometrie).
