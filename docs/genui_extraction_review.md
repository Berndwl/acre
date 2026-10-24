# Geïntegreerde GenUI-werkbank

Open `/genui/v2?mode=review`. De werkbank gebruikt nu dezelfde EmbeddingGemma 2-provider en exacte embeddingcache als de GenUI Edge-chat, de bestaande `CanonicalSemanticGraph` en de centrale ACRE-run- en beslisruntime.

## Proberen

1. Kies **Twee prijzen**, laat **EmbeddingGemma 2 · gedeelde pipeline** en **Automatisch selecteren** staan en klik **Analyseer bron**.
2. De pipelinebalk toont de gekozen taak/schema, graphgrootte en volgende ACRE-interactie. Klik **Bekijk graph & ACRE**.
3. Onder **Selectie** staan de echte taak-, schema- en patroonrankings. Onder **ACRE-run** staan run-ID, status, stapmetingen, gebeurtenissen en een link naar de native `/v1/runs/{id}`-API.
4. Onder **Graph** kun je nodes en hun relaties inspecteren. Een bronfragment opent de precieze positie in de brontekst.
5. Onder **Semantisch zoeken** kun je bijvoorbeeld `prijs per stuk` zoeken. Eerdere controles tellen alleen mee als je dat aanvinkt.
6. Kies de juiste prijs, bevestig de andere voorstellen, corrigeer eventueel een veld en rond af. Graph, index en run worden bijgewerkt.
7. Kies **Nieuwe bron → Visitekaartje → Analyseer bron**. Gemma moet nu contactextractie en het contactschema voorstellen.
8. Verversen herstelt dezelfde review. Een serverherstart herstelt ook de native ACRE-run zonder bronimport of extractie opnieuw uit te voeren.

Bij een **oudere controle** verschijnt **Koppel aan Gemma, graph en ACRE**. Dat behoudt de opgeslagen bron, baseline, waarden en correcties. Er wordt geen oude URL opnieuw opgehaald en geen extractie opnieuw uitgevoerd.

## Taken, schema’s en verantwoordelijkheden

De serverregistry bevat twee uitvoerbare taken:

| Taak | Schema | Velden |
|---|---|---|
| `extract_product` | Productgegevens | Productnaam, merk, artikelnummer, prijs, beschikbaarheid |
| `extract_contact` | Contactgegevens | Naam, e-mailadres, telefoonnummer, organisatie |

Gemma rangschikt taak-, schema- en patroonbeschrijvingen met rolbewuste QUERY-/DOCUMENT-embeddings van 256 dimensies. De bron is begrensde datacontext; uitvoer blijft beperkt tot deze registry. Een niet ondersteunde taak of onvoldoende schemamarge geeft een zichtbare fout. Je kunt de opdracht aanpassen of zelf een ondersteund schema kiezen. Afkapregels zijn voorlopige heuristieken, niet gekalibreerde betrouwbaarheden.

Een expliciet gekozen schema blijft een menselijke keuze. **Bronregels · zonder embeddings** is een expliciete baseline: die gebruikt het gekozen schema, of standaard het productschema. Ook die route heeft een canonieke graph en een native ACRE-run, maar geen embeddingindex. Modeluitval veroorzaakt geen verborgen wissel naar deze baseline.

De extractor is onafhankelijk van de router. **Bronregels + JSON-LD** gebruikt begrensde NL/EN labels, geldpatronen, JSON-LD Product, H1-koppen, expliciete voorraadtermen en e-mailpatronen. **Bronregels + GLiNER2.5** voegt de lokaal aanwezige schema-extractor toe. GLiNER-spans moeten exact in de bron passen; afwijkende offsets worden uitsluitend bij één unieke verbatim match herplaatst. Scores zijn niet gekalibreerd. Er is geen generatieve LLM-call of automatische training.

## Gedeelde embeddings

`EdgeEngine.embeddings()` levert één `SharedEmbeddingManager` met dezelfde provider als de chat. `embed_many()` deelt batches en hergebruikt maximaal 512 exacte cache-items, gescheiden naar providernamespace, dimensies en embeddingrol. Getallen, hoofdletters, leestekens en artikelnummers worden niet weggepoetst. QUERY en DOCUMENT delen nooit onbedoeld een vector. Deze veilige batchmethode staat naast de oudere experimentele genormaliseerde cache-API.

De review indexeert begrensde representaties van kandidaatwaarden en handmatige waarden, met veldnaam en broncontext. De volledige webpagina wordt niet stilzwijgend door een encoder afgekapt. Ongewijzigde nodevectors kunnen ook na herstart uit de opgeslagen index worden hergebruikt.

## Graph bepaalt de interactie

De bestaande canonieke graph bevat taak, schema, bron, velden, kandidaatwaarden, exacte bronfragmenten, handmatige waarden, reviewacties en UI-patronen.

- `USES_SCHEMA`: taak naar ondersteund schema.
- `HAS_ATTRIBUTE` en `HAS_VALUE`: schema, veld en voorstellen.
- `SUPPORTED_BY`: voorstel naar een exact gecontroleerd bronfragment. Dit bewijst een tekstverbinding, niet de waarheid van de bron of juistheid van de veldinterpretatie.
- `SELECTS`: menselijke keuze voor een kandidaat of handmatige waarde.
- `CORRECTS`: handmatige correctie. Die krijgt geen verzonnen bronbewijs.
- `SEMANTICALLY_SIMILAR`: maximaal één buur per geïndexeerde node bij cosine similarity >= 0,75. Deze experimentele kNN-relatie is geen bewijs of gelijkstelling.
- `RENDERED_AS`: koppelt de taak aan de door ACRE toegestane GenUI-interacties.

De centrale `AcreDecisionEngine` krijgt veldtoestanden uit deze graph en kiest de volgende toegestane interactie. `ReviewExtraction` blijft beschikbaar; `ClarifyChoice` verschijnt alleen voor een werkelijk ontbrekend of ambigu veld. Gemma’s patroonranking is een voorstel in de inspectie, geen bevoegdheid om noodzakelijke controles over te slaan.

De graphinterface toont de geselecteerde node, maximaal zestien buren en dertig bijbehorende relaties. De opgeslagen graph en export bevatten de volledige toestand.

## Native ACRE-run en opslag

De centrale `DeveloperPlatformRuntime` voert servergedefinieerde workflowstappen uit: import, taak/schema selecteren, extractie en graphopbouw. Dit zijn lokale workflowstappen met echte uitvoeringsmetingen; ze voeren geen willekeurige clientcode uit en gaan niet via de demo-executor.

Na import wacht de run op `WAITING_FOR_USER`. Elke geaccepteerde reviewopdracht levert een nieuwe revisie, graph, besluit en native trace op. Afronden geeft `VERIFIED_SUCCESS` voor de **afgeronde reviewworkflow**. De bronwaarheid is daarmee niet onafhankelijk bewezen. Heropenen hervat dezelfde run. Annuleren via de native ACRE-API wordt door de duurzame review-eigenaar verwerkt: de controle wordt `cancelled`, verdere wijzigingen worden geweigerd en de status blijft na herstart behouden. Een afgeronde run annuleren is een no-op.

In `.cache/genui-reviews.sqlite3` staan reviewtoestand, baseline en actielog, native runsnapshots en nodevectors. Review, index en runsnapshot worden in één SQLite-transactie opgeslagen. Pas daarna wordt de nieuwe revisie in de centrale in-memory runtime gepubliceerd. Bij startup worden snapshots hersteld zonder oude stappen opnieuw uit te voeren.

Opdrachten gebruiken UUID-actie-ID’s en verwachte revisies. Dezelfde opdracht opnieuw sturen retourneert hetzelfde resultaat; ander hergebruik of een verouderde revisie geeft een conflict. Bij projectie-/modelfouten wordt de wijziging niet opgeslagen. De native centrale beslisengine is vluchtig; eerdere beslisresultaten blijven als snapshots in review en trace bewaard.

Getypeerde acties: `accept_candidate`, `correct_field`, `skip_field`, `confirm_singles`, `finalize`, `reopen`, `integrate` en `cancel`.

## Bronnen, grenzen en exports

Tekst, HTML, `.txt`/`.html`/`.htm` en openbare HTTP(S)-URL’s worden ondersteund. Bestanden maximaal 200 kB, invoer maximaal 200.000 tekens, canonieke tekst maximaal 60.000 tekens en opgehaalde pagina’s maximaal 2 MB. GLiNER is begrensd op 8.000 tekens, met overlappende woordvensters. HTML is inert; de renderer voert geen aangeleverde code uit. URL-import valideert DNS en iedere redirect, verbindt met een gevalideerd publiek unicast-IP, verifieert TLS met de hostnaam en gebruikt geen cookies of omgevingsproxy’s.

Er is geen login, JavaScript-rendering, OCR of PDF-parser. Eén record per bron is het werkgebied. Meerdere JSON-LD Product-objecten worden afgewezen. De canonieke JSON-LD-bronsectie is een gelabelde tekstrepresentatie, geen bytepositie in de oorspronkelijke HTML. Bronposities zijn Unicode-codepoints; de browser behandelt ook emoji correct.

Prijsextractie blijft een baseline. Btw, korting en verzendkosten kunnen extra kandidaten opleveren. Bedragen zonder valuta worden niet ingevuld. Dollar wordt voorlopig USD. Bij meerdere bedragen op één regel wordt geen eenheid aan een bedrag gegokt. Ook productentiteiten buiten JSON-LD en ongebruikelijke contactsjablonen kunnen menselijke correctie vragen.

Resultaat en trainingsrecord zijn alleen na afronding beschikbaar. Beide bevatten schema/routing, graph en provenance; het trainingsrecord houdt oorspronkelijke voorstellen en menselijke doelwaarden apart. Interne vectorarrays en de interne runsnapshot worden niet naar de gewone UI-response of export gekopieerd. Menselijke reviewlabels zijn geen onafhankelijk geannoteerde ground truth. Splits toekomstige evaluaties op bron/domein en houd ze buiten training.

Dit blijft een lokale hub met dezelfde vertrouwensgrens als de bestaande app. Een gedeeld product vraagt nog authenticatie, tenantisolatie, bewaarbeleid en beheer voor verwijderen/exporteren. De playgroundroutes blijven buiten het bevroren publieke v1-OpenAPI-contract.

## API en verificatie

Prefix `/api/genui/v2/review`:

| Methode | Pad | Doel |
|---|---|---|
| GET | `/catalog` | Ondersteunde taken/schema’s, patronen en voorbeelden |
| POST | `/sessions` | `{kind, content, instruction, routing, schema_id, backend}` |
| GET | `/sessions` | Recente controles |
| GET | `/sessions/{id}` | Publieke reviewtoestand, graph en native runinformatie |
| POST | `/sessions/{id}/actions` | Getypeerde opdracht |
| GET | `/sessions/{id}/search?q=...&across=false` | Gemma-zoekactie; maximaal zes resultaten uit maximaal 5.000 actuele nodes met dezelfde providernamespace |
| GET | `/sessions/{id}/export?training=false` | Resultaat of trainingsrecord |

Tests: `test_genui_review.py`, `test_genui_review_integration.py` en `test_genui_edge_browser.py`, plus regressies voor bestaande chat, embeddings, canonieke graph, centrale runtime en publieke v1-contracten. Frontend: `npm run typecheck:edge` en `npm run build:edge`.

De eerdere losse extractor-rookmetingen blijven in `results/genui_review/smoke_2026_10_21.json`. Die meten de nieuwe Gemma/graph/ACRE-pipeline niet. Actuele integratiemetingen staan apart in `results/genui_review/integration_2026_10_21.json`; dit zijn kleine ontwikkelproeven, geen onafhankelijke kwaliteitsbenchmark of gekalibreerde SOTA-claim.
