# ACRE-productpagina, zelfstandige voorbeelden en bedrijfsflows

Open [de nieuwe productpagina](http://127.0.0.1:8012/showcase). Dit is een afzonderlijke pagina naast de bestaande GenUI-werkbank. Het ontwerp gebruikt de ruime, donkere productpresentatie en interactieve productvoorbeelden van Thesys als referentie, met eigen vormgeving, illustraties en tekst. De lichte werkapp gebruikt bestaande shadcn-primitives.

## Twaalf zelfstandige platformvoorbeelden

De standaardingang is nu **Losse mogelijkheden** op `/showcase?demo=capabilities`. De pijlers zijn los te onderzoeken. Er is geen verplichte extractie → review → write → replay-keten. Kies eerst een pijler en daarna één van de drie voorbeelden.

| Pijler | Voorbeeld | Werking |
|---|---|---|
| Extractie | HTML → contactkaart | De bestaande bronimport en ReviewPipeline maken contactvoorstellen; klikken markeert het exacte tekstfragment. HTML blijft inert. Geen veldacceptatie of bedrijfswrite nodig. |
| Extractie | Bronnen naast elkaar | Twee productbronnen worden apart uitgelezen; kandidaten worden per veld vergeleken. Verschillen en ontbrekende waarden worden gemarkeerd, zonder winnaar of waarheidsclaim. |
| Extractie | Batch opschonen | CSV-parser met maximaal 50 rijen; controle op kolommen, verplichte waarden, e-mailvorm en dubbele adressen. Alleen geldige rijen zijn als JSON te downloaden; geen import. |
| GenUI | Vraag → visualisatie | Dezelfde fictieve ticketdata krijgen Metrics, BarChart, LineChart, DataTable of een combinatie. De bestaande LivePresentation-specificatie begrenst componenten; expliciete intentregels selecteren. Niet beschikbare data leveren een vraag, geen verzonnen visualisatie. |
| GenUI | Formulier dat meebeweegt | Workshop, reparatie en terugbellen hebben verschillende geregistreerde veldschemas. Online workshop verbergt het locatieveld. Lokale vereiste-veldvalidatie; geen verzending of opslag. |
| GenUI | Interactieve keuzehulp | Capaciteit en toegankelijkheid filteren vier fictieve locaties. Geselecteerde kaarten worden een vergelijkingstabel. Er wordt niets geboekt. |
| ACRE | Onterecht succes | Native runtime ontdekt een gecontroleerde write-zonder-effect, herstelt en leest opnieuw terug. Eén echte lokale write. |
| ACRE | Dubbele opdracht | Twee create_run-aanroepen met dezelfde idempotency key hergebruiken dezelfde native run. Eén echte lokale write. |
| ACRE | Een collega was eerder | De cliënt heeft versie 1, het record is al versie 2. De executor weigert de stale write; repair is uitgeschakeld. De waarde van de collega blijft intact. |
| Chat & replay | Contextuele datachat | Data-antwoorden krijgen inline componenten; vervolgvragen gebruiken het laatste data-antwoord als team/presentatiecontext. Bedankjes zijn tekst, onbeschikbare data krijgen verduidelijking. Maximaal tien beurten blijven in deze browser bewaard. |
| Chat & replay | Waarom deze UI? | Verander vraag, voorafgaand team en presentatie. De echte matchende regel, effectieve context, componentnamen en specificatie zijn zichtbaar. |
| Chat & replay | Opnamestudio | Lees bestaande native lab-runs uit SQLite, filter afwijkingen en scrub de echte trace. Alleen de expliciete knop voor een nieuwe testopname voert een nieuwe lab-actie uit. |

Deze voorbeelden gebruiken **expliciete regels en geregistreerde componenten, geen nieuwe model-inference**. De graafextractie en native runtime zijn aangesloten waar ze relevant zijn; filters en conditionele formulieren worden niet als AI voorgesteld. Dit demonstreert verschillende productinteracties en begrensde algoritmen, geen nieuw getraind model, transformer-hook of universele generator.

De API staat onder `/api/showcase/playground/*`; implementatie: `showcase_playground.py` en `web/frontend/showcase/capability-playground.tsx`. Native lab-records, write-journal en traces hebben aparte SQLite-tabellen/capability-ID’s. Herhaalde action-IDs hergebruiken het opgeslagen resultaat. Een onbekende uitvoeringsuitkomst wordt niet automatisch opnieuw uitgevoerd. Opnamelijst en GET-opname voeren geen executors uit.

De bronextractie- en ACRE-labacties zijn onderling onafhankelijk. Je kunt dus direct brondata vergelijken, een formulier veranderen, een duplicate-delivery-experiment starten of een bestaande trace onderzoeken.

## Volledige bedrijfsflows

De demogalerij bevat vijf afzonderlijke bedrijfswerkruimtes. De oorspronkelijke Noordlicht-demo blijft beschikbaar. Elke nieuwe demo heeft een eigen bron, record, review, uitvoeringshistorie en taakassistent. De URL onthoudt de gekozen demo; de browser onthoudt per demo de geselecteerde werkruimte.

| Demo | Bron en menselijke keuze | Werkelijke lokale actie |
|---|---|---|
| [Inkoop & catalogus](http://127.0.0.1:8012/showcase?demo=catalog) · Noordlicht Supply | Stukprijs of doosprijs in een leveranciersbericht | Stukprijs van ARC-204 bijwerken |
| [IT-servicedesk](http://127.0.0.1:8012/showcase?demo=support) · Helder IT | Twee behandelteams met verschillende onderzoekstaken | IT-482 toewijzen; team en werkstatus bijwerken |
| [Onderhoudsplanning](http://127.0.0.1:8012/showcase?demo=maintenance) · Stad & Stroom | Twee tijdvakken van een locatiebeheerder | WO-318 inplannen; tijdvak en werkstatus bijwerken |
| [Projectbureau](http://127.0.0.1:8012/showcase?demo=projects) · Studio Haven | Twee oplevervarianten in een wijzigingsverzoek | Opleverdatum en mijlpaalstatus van PR-072 vastleggen |
| [CRM & relaties](http://127.0.0.1:8012/showcase?demo=crm) · Kompas Advies | Persoonlijk contactadres versus algemeen factuuradres | Contactadres en contactstatus van REL-091 bijwerken |

Voor de vier nieuwe voorbeelden: klik **Analyseer bron**, kies een voorstel en gebruik de expliciete actieknop. Je kunt ook **Analyseer de bron** via de taakassistent gebruiken. Bekijk vervolgens het opgeslagen record, de uitvoering of de replay. **Toon platformlagen** laat de echte bronposities, graph/ACRE-patroonkeuze en native controle-events zien. De vooraf gebouwde keuzecomponent heeft per domein eigen context: teams, tijdvakken, mijlpalen of contacten.

De nieuwe domeinen gebruiken een expliciete lokale label-extractor en de bestaande `ReviewPipeline.project`, canonieke graph, ACRE-decision engine en native runtime. Dit voegt geen nieuwe schemas toe aan het publieke extractiecontract. Ook hier wordt geen LLM, GLiNER of embeddingmodel uitgevoerd; de uitleg maakt dit zichtbaar. Elke keuze moet uit deze bron komen en het record-ID moet overeenkomen. Ontbrekende context, vreemde kandidaten, verkeerde records en waarden buiten de geregistreerde demo-opties blokkeren de wijziging.

De writes controleren een recordversie en een idempotent opdrachtjournal. Native effectverificatie leest **waarde, werkstatus én recordversie** terug. De optionele foutinjectie meldt eerst succes zonder te schrijven; gericht herstel leidt tot precies één echte wijziging. Taakchat voert geen writes uit. Replay en JSON-export zijn read-only. De vaste tijdvakken zijn demo-opties: er is geen externe agenda-, beschikbaarheids- of capaciteitscontrole.

De vier nieuwe demo’s gebruiken `/api/showcase/workflows/*` en dezelfde geïsoleerde lokale SQLite-opslag, met aparte capability-ID’s naast de catalogusdemo. Starten met **Nieuwe demo** bewaart eerdere werkruimtes. Bij een onbekende uitvoeringsuitkomst wordt niet automatisch opnieuw geschreven.

## Het bedrijfsproces

**Noordlicht Supply** is een fictieve interieurleverancier. Een leveranciersbericht van het eveneens fictieve Lumenwerk bevat een nieuwe stukprijs en een doosprijs voor de Arc bureaulamp, artikel `ARC-204`.

1. Klik **Ontmoet Noordlicht**, daarna **Controleer leveranciersupdate**. Je kunt ook de taakassistent gebruiken.
2. De bestaande extractiepipeline maakt productvelden, exacte bronfragmenten, een canonieke graph en reviewpatronen. Kandidaten met één voorstel worden automatisch bevestigd; de ambigue prijs vereist een expliciete gebruikerskeuze.
3. Kies **€49,00 per stuk**. Een doosprijs kan niet direct worden opgeslagen als stukprijs. De backend controleert dit onafhankelijk van de knopstatus.
4. Schakel eventueel **Test ook een onterechte succesmelding** in. Dit is een benoemde foutinjectie in de lokale democonnector.
5. Klik **Bijwerken en controleren**. De native ACRE-runtime voert de geregistreerde cataloguscapabilities uit, leest prijs en recordversie terug en verifieert de verwachte effecten.
6. Bij de gecontroleerde storing meldt de eerste write succes zonder de wijziging toe te passen. ACRE vindt het verschil, voert één gerichte herstelactie uit en leest opnieuw terug. Er wordt precies één echte cataloguswijziging opgeslagen.
7. Bekijk de catalogus of speel de opgeslagen stappen af via **Replay**. De replay-endpoint is read-only en roept geen executor aan. Het bewijs is als JSON te downloaden.

De bron kan vóór analyse worden bewerkt. Een andere stukprijs wordt echt uit die tekst gehaald en verwerkt; de UI-resultaten zijn niet als vast succesverhaal geprogrammeerd. Het doelartikel blijft bewust begrensd tot ARC-204, EUR en een expliciete prijs per stuk. Een verkeerd artikelnummer, verkeerde munteenheid, ontbrekende review of doosprijs blokkeert de wijziging.

## Vier productlagen

| Laag | Werkelijke aansluiting |
|---|---|
| Extractiewerkbank | `ReviewPipeline`, bestaande bronregels, `ReviewStore`, bronfragmenten, canonieke graph en reviewacties |
| GenUI | Bestaande reviewpatronen en dynamische veld-/keuzeweergave; taaktoestand bepaalt broncontrole, catalogus, uitvoering of replay |
| ACRE | `DeveloperPlatformRuntime.create_run` met MANAGED / NO_MODEL, geregistreerde lokale read/write-capabilities, aparte readback, effectverificatie en bestaand herstel |
| Chat & replay | Begrensde intentregels sturen dezelfde werkruimte aan; opgeslagen review- en runtime-events vormen de replay |

De demo gebruikt **geen LLM, Gemma-embeddings of GLiNER-inference**. Het productschema en deze ene bedrijfsopdracht liggen vast; de bestaande deterministische bronregels worden expliciet gebruikt. Dit is een functioneel productscenario op de bestaande platformlagen, geen demonstratie van vrije applicatiegeneratie of een universele AI-agent. De bestaande model- en embeddingexperimenten blijven bereikbaar onder **Onder de motorkap**.

## Opslag en uitvoering

### Platformlagen zichtbaar maken

Zet boven de werkapp **Toon platformlagen** aan. De instelling blijft bij verversen bewaard. De balk volgt de huidige weergave en lopende actie; elke laag kan ook afzonderlijk worden onderzocht via **Bekijk bewijs**.

- **Extractie** toont de echte gevonden velden, aantallen kandidaten, extractorversie en bronfragmenten. Een bronknop markeert het exacte tekstfragment op de opgeslagen positie.
- **GenUI** toont de actuele patroon-ID’s zoals `ReviewExtraction` en `ClarifyChoice`, plus de geselecteerde ACRE-reviewbeslissing. De toelichting onderscheidt de automatische patroonkeuze van de vooraf ontworpen prijscomponent, layout en catalogus.
- **ACRE** toont de opgeslagen runstatus, prijs en recordversie vóór/na, write-aantal en de echte verificatie- en herstelevents. Een niet geverifieerde uitvoering wordt ook zo benoemd.
- **Chat & replay** toont aantallen opdrachten, taakstappen en runtime-events, met uitleg over intentregels en read-only afspelen.

Lokale labels bij bron, prijskeuze, catalogus, uitvoering en chat verwijzen terug naar dezelfde bewijsbalk. Het uitschakelen van deze uitleg verandert de taak of catalogus niet.

De SQLite-database `.cache/showcase.sqlite3` bevat geïsoleerde bedrijfswerkruimtes, productrecords, reviewtoestanden, idempotente opdrachten en het write-journal. Elke nieuwe demo krijgt drie eigen catalogusrecords. De geselecteerde werkruimte wordt in de browser onthouden; verversen en een serverherstart behouden gegevens en de opgeslagen uitvoeringshistorie. Nieuwe demo verwijdert eerdere werkruimtes niet.

De read- en write-executors lezen en wijzigen echte lokale SQLite-records. De write gebruikt een recordversiecontrole en een opdrachtjournal. Herhaalde actie-IDs geven hetzelfde resultaat; een hergebruikte ID met andere inhoud wordt geweigerd. Reviews en uitvoeringen hebben afzonderlijke runtimescopes: het afronden van de review is nog geen bewijs van de cataloguswijziging. Alleen geslaagde native readback van prijs en recordversie levert de geverifieerde uitvoering op.

Een onbekende uitvoeringsuitkomst wordt niet automatisch opnieuw uitgevoerd. De werkruimte wordt onderbroken, de actuele catalogus blijft beschikbaar en een nieuwe geïsoleerde demo kan worden gestart. Na een procescrash kan een gereserveerde actie open blijven staan; de oorspronkelijke actie wordt niet blind herhaald. De opgeslagen native trace is een opname; de algemene in-memory runregistry hoeft na een herstart niet hetzelfde run-ID te bevatten.

Dit blijft een lokale demo met dezelfde vertrouwensgrens als de bestaande hub. Er is geen echte leveranciers-, mailbox- of ERP-koppeling. Voor gedeelde hosting zijn authenticatie, tenantautorisatie, retentie, limieten en operationeel beheer nog productwerk. Deze routes maken geen deel uit van het bevroren publieke v1-OpenAPI-contract.

## Ontwikkelen

```powershell
cd src/acre/reference_app/web/frontend
npm run typecheck:showcase
npm run build:showcase
```

De backend en routes staan in `src/acre/reference_app/showcase.py`. De losse React-entry en stylesheet staan in `web/frontend/showcase/`. De bestaande edge-bundel en werkbank blijven afzonderlijk. De nieuwe pagina gebruikt `/showcase` en `/api/showcase/*`.

```powershell
.venv/Scripts/python.exe -m pytest tests/test_showcase.py tests/test_showcase_workflows.py tests/test_showcase_playground.py tests/test_genui_review.py tests/test_genui_review_integration.py tests/test_public_api_v1_contract.py tests/test_developer_platform_v01.py tests/test_genui_native_acre.py -q
```

De vier extra domeinen staan in `src/acre/reference_app/showcase_workflows.py`, met UI en styles in `web/frontend/showcase/workflow-demo.tsx` en `workflow.css`. De domeinregressies staan in `tests/test_showcase_workflows.py`.

## Verificatie op 22 oktober 2026

- Twaalf specifieke productdemotests slagen: normale uitvoering, gecontroleerde fout plus herstel, prijs-/eenheidcontrole, actie-idempotentie, conflicterende revisies, sessie-isolatie, persistentie, taakchat, read-only replay, HTTP, onbekende uitkomst, een gewijzigde bronprijs en uitleg/patroonkeuze bij nul of één prijskandidaat.
- De regressiereeks inclusief ACRE, publieke API, extractie en native GenUI slaagde; TypeScript-controle en frontendbuild slagen.
- Desktop: echte bronanalyse, prijskandidaten, handmatige selectie, foutinjectie, native herstel en readback gecontroleerd. Eén write, prijs 4900 cent, versie 2.
- Mobiel op 390 × 844: navigatie, assistent als ingang, blokkeren van doosprijs, selecteren stukprijs, normale uitvoering en keyboardbediening van replay gecontroleerd. Geen horizontale overloop.
- Na serverherstart bleef de oorspronkelijke uitvoering en catalogus beschikbaar.
- De platformlagenmodus is in de browser gecontroleerd: echte patroon-ID’s, exacte bronmarkering, native herstelbewijs, read-only replay, statisch cataloguslabel en onthouden aan/uit-instelling. Op 390 × 844 passen de vier lagen in twee kolommen zonder horizontale overloop.
- Alle vier extra domeinen zijn in de browser van bron tot opgeslagen record doorlopen. Servicedesk: Netwerkteam, status Toegewezen, herstel na foutinjectie. Onderhoud: tweede tijdvak 2026-10-27 13:00. Project: tweede oplevervariant 2026-11-13. CRM: persoonlijk adres noor@example.org, ook na verversen. Elk record kreeg versie 2 en één write.
- Op mobiel 390 × 844 is een nieuwe onderhoudstaak volledig uitgevoerd en replay via het toetsenbord naar de laatste stap gezet: één write, geen horizontale overloop. Afzonderlijke demowerkruimtes blijven bij wisselen behouden.
- De gerichte regressiereeks `test_showcase.py`, `test_showcase_workflows.py`, `test_genui_review_integration.py` en `test_public_api_v1_contract.py` slaagt met 44 tests. TypeScript en build slagen. Nieuwe browserbeelden: `tmp/acre-showcase-five-demos.jpg`, `tmp/acre-showcase-servicedesk.jpg` en `tmp/acre-showcase-workflows-mobile.jpg`; de browserconsole bevatte geen waarschuwingen of fouten.
- De zelfstandige voorbeelden hebben 14 extra tests voor exacte HTML-bronposities, bronconflicten, CSV-validatie, componentkeuze, geen-UI-beslissingen, gesprekcontext, native herstel, run-idempotentie, versieconflicten en read-only persistentie. De gerichte reeks met `test_showcase_playground.py`, `test_showcase.py`, `test_showcase_workflows.py` en het publieke API-contract slaagt met 47 tests.
- Alle twaalf zelfstandige voorbeelden zijn in de browser doorlopen. Contactbewijs markeert het e-mailadres; twee offertes tonen prijs- en voorraadverschillen; CSV toont geldige, foutieve en dubbele rijen. GenUI wisselt tussen grafiek, tabel, kerncijfers, formuliercondities en vergelijking. Een niet ondersteunde datavraag geeft nul componenten. Chat houdt teamcontext vast en een bedankje krijgt geen UI. Opnamestudio toont de echte afwijking `task.version: 1` tegenover verwacht 2, zonder opnieuw uit te voeren.
- Responsive controles op 1280 × 900 en 390 × 844 tonen geen horizontale overloop. Op mobiel is een terugbelformulier volledig ingevuld en lokaal gevalideerd. Beelden: `tmp/acre-showcase-capabilities-desktop.jpg` en `tmp/acre-showcase-capabilities-mobile.jpg`.
- Browserexports: `results/showcase/browser_repair.json` en `results/showcase/browser_normal_mobile.json`. Dit zijn gecontroleerde fictieve bedrijfsgevallen, geen klantresultaten of onafhankelijke kwaliteitsbenchmark.
- Eindbeelden: `tmp/acre-showcase-desktop.jpg`, `tmp/acre-showcase-workspace.jpg` en `tmp/acre-showcase-mobile.jpg`. De browserconsole bevatte bij de eindcontrole geen waarschuwingen of fouten.
