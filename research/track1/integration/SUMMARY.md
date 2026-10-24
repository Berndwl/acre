# Audit H1-H12 tegen research-track1.md

Datum: 24 oktober 2026. Dit is een onafhankelijke controle van de aangeleverde resultaten, geen nieuwe productimplementatie en geen herhaling van alle modelbenchmarks.

**Conclusie: de twaalf resultaten valideren het voorgestelde systeem niet.** Er zijn bruikbare prototypes en beperkte positieve signalen, maar de positieve hoofdverdicts overschrijden geregeld de reikwijdte van de experimenten. De sterkste vervolgrichtingen zijn eenvoudiger dan de voorgestelde neurale stack: gewone correctieretrieval, ruimtelijke DOM-features, deterministische UI-patches en expliciete uitvoeringsguards.

## Referentie en methode

De daadwerkelijke referentie is [research/research-track1.md](../../research-track1.md), SHA-256 `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`. De rootlocatie in de prompts bestaat niet. H1, H4 en H11 hebben daardoor hun referentie-audit als ontbrekend gemeld. Hun historische melding wordt niet stilzwijgend veranderd; de referentie is voor deze audit wel gelezen.

Alle twaalf tracks hebben `PLAN.md`, `SUMMARY.md`, `run.py`, `result.json` en tests. Alle opgegeven implementatiepaden bestaan. De 23 geselecteerde bronbestanden komen bij deze audit overeen met `BASELINE.json`. Dit bewijst geen volledige onveranderlijkheid van de checkout of historische baselinecontrole tijdens eerdere runs.

Gecontroleerd: resultaatcontracten, aanbevelingen, relevante data-/model-/evaluatiecode, aanwezige ruwe outputs, referentiehashes en gerichte tegenvoorbeelden. Bestaande tests zijn afzonderlijk herhaald onder één compute-lease, met downloads uitgeschakeld en cache en tijdelijke bestanden uitsluitend in de integratiemap. De embeddingmodeltests van H9 en H12 zijn expliciet overgeslagen. H12 controleert daarnaast bestaande lokale modelassets en de lokale serverstatus. Uitkomst: **97 tests geslaagd, 1 mislukt, 2 overgeslagen via deselectie**. De mislukte H12-compatibiliteitstest vereist een actieve server op poort 1237; die was bij deze controle niet actief. Dit is een omgevingsafhankelijkheid, geen bewijs van een modelkwaliteitsfout. Exacte logs staan in `evidence-matrix.json` en `.cache/research-track1/integration/test-results.json`.

De referentie noemt harde vergelijkingen met onder meer BFCL, SOTAB-SM, Kleister-NDA, WebSRC, GLiNER en een sterke generatieve baseline. De opgeleverde lokale proeven vervullen die gezamenlijke eisen niet. Er is geen verdedigbare gezamenlijke kwaliteitsscore, productie-FAR-garantie of SOTA-conclusie. Externe literatuur en actuele leveranciersclaims zijn in deze audit niet opnieuw onderzocht; uitspraken hieronder betreffen de lokale bewijsvoering.

## Beoordeling per track

| Track | Aangeleverd verdict | Audit van de hoofdclaim | Verdedigbare beperkte uitkomst |
|---|---|---|---|
| H1 CNS | INCONCLUSIVE | Behouden | MLP scoort 77,46% complete match op 71 templatevoorbeelden; 100% capabilityselectie is geen 100% taakcorrectheid. |
| H2 SGC | SUPPORTED | INCONCLUSIVE | Eén correctie helpt in de fixture, maar gewone retrieval en graphvarianten halen beide 100%; graphmeerwaarde ontbreekt. |
| H3 CEV | NOT_SUPPORTED | Negatieve uitkomst behouden, risicoclaims corrigeren | Fallbackdoel niet gehaald; 0% FAR bij nul autonome commits bewijst geen veilige autonomie. |
| H4 DBSA | SUPPORTED | INCONCLUSIVE | StatsOnly F1 0,9773 versus 0,9682 voor hybride/structuur; geen bewezen meerwaarde van embeddings of graph. |
| H5 DOM | SUPPORTED | INCONCLUSIVE voor volledige DOM-VG; positief signaal voor geometrie | Text+Geometry F1 0,7222 versus volledige DOM-VG 0,2870. |
| H6 Patch | INCONCLUSIVE | Behouden | Deterministische patches zijn bruikbaar; trainbare selector evenaart de 91,67% semantische score zonder graphwinst. |
| H7 Latent | NOT_SUPPORTED | Alleen als negatieve prototype-uitkomst behouden | Symbolische planner haalt 99% in-domain; latent prototype 0%. Geen algemene weerlegging van latente modellen. |
| H8 Audio | NOT_SUPPORTED | INCONCLUSIVE; uitvoering PARTIAL | Simulator gebruikt goldlabels en aangenomen latenties; echte audio-inferentie ontbreekt. |
| H9 NLI | SUPPORTED | INCONCLUSIVE; voorgestelde neurale route niet ondersteund | Regels macro-F1 0,7962 versus GraphNLI 0,7428; GLiNER mist 84,38% conflicten. |
| H10 EGER | SUPPORTED | INCONCLUSIVE | 25,90% minder vragen dan formulierorde, maar meer dan alfabetische volgorde; geen entropiemeerwaarde boven GBS. |
| H11 Distill | SUPPORTED | INCONCLUSIVE; uitvoering PARTIAL | Synthetische adaptatie werkt, maar causale gatingwinst en betere dekking dan retrieval zijn onbewezen. |
| H12 Logits | SUPPORTED | INCONCLUSIVE | Eén-tokenkeuze is veel sneller dan de begrensde CoT-run; echte zero-decodebrug en conforme kalibratie zijn niet aangetoond. |

Deze auditlabels gaan over de onderzoekshypothesen uit de referentie. Een ontbrekende of ongeschikte toets betekent INCONCLUSIVE, niet automatisch dat het idee onwaar is. De oorspronkelijke trackbestanden blijven ongewijzigd.

## Bevindingen met directe gevolgen

### H1: templates, losse metrics en onvolledige referentietoets

`dataset.py` maakt varianten uit een kleine vaste promptverzameling en shuffelt deze op rijniveau voor `create_splits`. Templates zijn dus niet gescheiden; de gerichte probe vindt **36 van 71 testqueryteksten letterlijk terug in train**. Dit betreft queryteksten; de volledige voorbeelden kunnen andere contextwaarden hebben. Correcte slotnamen zijn ook al als contextlabels beschikbaar. De proef meet een veel eenvoudiger taak dan zelfstandige interpretatie van nieuwe bronnen.

`evaluate.py` controleert in de slotvergelijking alleen voorspelde bindings en telt typevaliditeit apart. Ontbrekende goldslots worden niet volledig via een gelijkheidscontrole over de gehele slotset afgevangen. De 98,59% complete match van de onbeschermde ablatie kan daarom niet als schema-gevalideerde taakcorrectheid worden gelezen. Latency sluit embeddingberekening uit. De gerapporteerde referentie-baseline met constrained generatie is niet uitgevoerd.

### H2: retrieval werkt, graphmeerwaarde is niet vastgesteld

`result.json` rapporteert bij K=1/3/5 dezelfde 100% voor flat retrieval, prototypes, symbolische prototypes en SGC. De aanbeveling noemt dit toch een substantiële winst van `+0.0%`. De referentie vraagt meerwaarde boven een sterke extractor; de gerapporteerde extractor is `rules`, met gelijke kandidaatconfidence en eerste positie als tie-break. In de generator staat de juiste stukprijs consequent na de afleiders. Een nulscore van deze baseline bewijst geen algemene extractiezwakte.

De foutcorrectieproef laat 60% voor retrieval en 100% voor meerdere prototypevarianten zien; dit is geen isolatie van de SGC-outliergate. De zogenoemde exacte match accepteert span-IoU vanaf 0,25 en controleert geen exacte karaktergrenzen of volledige basisgelijkheid. Latency wordt over methoden en budgets samengevoegd en vervolgens als dezelfde p50/p95 bij alle vergelijkingen gezet. De encoder kan stil terugvallen op hashing; modelgebruik moet expliciet in de uitvoer komen.

### H3: nul autonome commits en onvolledige routekosten

De gereviseerde track heeft zinvolle regressietests voor verborgen labelgradiënten en semantische controle na REOBSERVE. Het negatieve fallbackverdict is eerlijk. Maar B2/B3 rapporteren gemiddeld **nul autonome commits**; `cev_engine.py` zet FAR bij een lege noemer op 0. Dit moet als niet meetbaar worden gerapporteerd. De uitspraak dat false acceptances geëlimineerd zijn, kan niet worden onderbouwd.

Na REOBSERVE kunnen review en LLM-fallback volgen, maar `route_counts`, kosten en technische LLM-escalaties tellen alleen de eerste routerbeslissing. Daarmee bewijst de gerapporteerde 83% reductie geen besparing op daadwerkelijk uitgevoerde LLM-calls. Review en LLM gebruiken bovendien simulator-ground-truth als perfecte corrector. De harde broneis van gezamenlijke reductie van LLM- en reviewlast bij vast risico is niet gehaald.

### H4: sterkste eenvoudige baseline wint

De targetprofielen zijn in `perturb_table` grotendeels kopieën van bronprofielen, inclusief statistieken en voorbeeldwaarden. Het terugvinden van kolommen via identieke profielvingerafdrukken is hierdoor relatief eenvoudig. StatsOnly haalt F1 0,9773; de drie embeddingvarianten 0,9682. De structurele variant heeft in deze vergelijking 36,15 ms per probleem, niet de geclaimde verwaarloosbare submilliseconde-overhead. Embeddinglatenties zijn ook gevoelig voor gedeelde caching en volgorde. Magneto/SOTAB-SM en de voorgestelde geleerde Gated MLP/Sinkhornroute zijn niet getoetst.

### H5: kies eerst geometrie; beeldwinst is hier negatief

Op de gemuteerde testset stijgt F1 van 0,1389 voor tekst naar 0,7222 met geometrie. De volledige DOM-VG-route valt terug naar 0,2870: **43,52 procentpunt slechter** dan geometrie. Tegen DOM-only is de winst slechts 2,78 punt. Een verdict gebaseerd op alleen de zwakke tekstbaseline mist deze cruciale ablatie. De crops kunnen in deze proef niet als aangetoonde meerwaarde worden aanbevolen. Het gaat om offline gegenereerde pagina's, niet om WebSRC of onafhankelijke live sites.

### H6: bruikbaar patchprotocol, beperkte modelvergelijking

De deterministische compositor en de trainbare selector halen beide 91,67% semantische patchaccuracy; de text-only trainbare ablatie haalt dezelfde score. Het benchmarkresultaat ondersteunt geen noodzaak voor graphconditionering. `DecisionRouteSelector` is een heuristische simulatie, geen gemeten MediaPipe-route. `FullRegenerationBaseline` retourneert standaard een vervangpatch; de 100% state loss is hierdoor ingebouwd. Dit is een geldige regressiefixture voor behoud van state, maar geen vergelijking met een sterke statebewuste generatieve implementatie.

### H7: negatief prototype, geen algemene veiligheidsstelling

Het symbolische model heeft toegang tot de exacte transitiesimulator. De latente varianten leren uit simulatortraces en gebruiken geen echte EmbeddingGemma-representaties. De score 0% voor meerdere geleerde planners vraagt om eerst herstel-/leerbaarheidscontroles en sterkere datadekking. De gemeten schade van dit prototype rechtvaardigt dat het niet als uitvoeringsguard wordt ingezet. Zij bewijst niet dat latente effectmodellen in het algemeen ongeschikt zijn. De aanbeveling noemt bovendien 0,1 versus 3,5 ms waar de actuele in-domain tabel 1,203 versus 12,443 ms p95 rapporteert.

### H8: antwoordlekkage en gesimuleerde modelkwaliteit

`DirectAudioRouter._embed_audio` selecteert de basisvector via `utterance.target_capability` en `target_enum`. FFT-features worden berekend maar niet gebruikt in de geretourneerde vector. De gerichte probe controleert dat een totaal andere waveform exact dezelfde embedding geeft, terwijl alleen het goldlabel veranderen de embedding verandert. ASR werkt vanuit het aangeleverde transcript met handgeschreven corrupties. De latenties bevatten vaste aangenomen modeltijden (onder meer 34 ms voor audio en 8,5 ms voor tekst).

Dit valideert noch weerlegt een echte audio-encoder. De recommendation over 55–60% negatiefouten en gevaarlijke enumhallucinaties strookt ook niet met de opgeslagen metrics: 94,44% negationaccuracy en 0% exact-argumenthallucinaties. Ontbrekende echte modelinference is een afhankelijkheid en maakt de uitvoering onvolledig.

Daarnaast maakt `_init_targets` door de inspringing slechts één vector per capability, voor de laatste enum, terwijl de keuzelijst alle enums bevat. De gemeten prestaties zijn dus ook binnen de simulator beïnvloed door een onvolledige kandidaatset.

### H9: regellogica heet ten onrechte cross-encoder

`CrossEncoderWithoutContext` bestaat uit string-, negatie- en bedragchecks. `GraphNLIAttributeConditioned` bestaat eveneens uit handgeschreven regels. Hun submilliseconde-latentie zegt niets over een neurale cross-encoder. De echte GLiNERroute mist 84,38% conflicten en heeft p50 236,18 ms. De sterke regelbaseline is op macro-F1 en gemiste conflicten beter dan de GraphNLI-variant. Het bewaren van machinevoorstellen met provenance is wel een bruikbaar contractpatroon. De neurale hoofdclaim uit de referentie is niet positief getoetst.

### H10: verkeerd geëxporteerde reducties en te sterke aanbeveling

De opgeslagen gemiddelden zijn 2,78 vragen voor formulierorde, 1,92 voor alfabetische orde en 2,06 voor GBS/gekalibreerde EGER/VoI. De reductie versus formulierorde is **25,90%**, versus alfabetisch is het **7,29% meer vragen**. VoI-kosten dalen van 2,844 naar 2,212: **22,22%**, niet meer dan 40%. Daarbij verschilt de oplossingsgraad: 66%, 100% en 94%; vergelijk kwaliteit en belasting gezamenlijk.

`run.py` berekent keys met `fixed_form`/`fixed_alpha`, maar exporteert oude keys met `fixed`, met 0 als default. Daardoor staan de reducties onterecht op nul in `result.json`. De gewichten van de zogenoemde gekalibreerde kandidaatverdeling bewijzen geen conformele kalibratie. Geen fouten in 50 simulatorgevallen vormen geen productiegarantie.

### H11: eerdere review bevestigd

`export_result_json` schrijft COMPLETE/SUPPORTED hardcoded, ook bij mock-smoke. De synthetische SemanticOnly- en DualGate-policies accepteren exact dezelfde 63 items; verschillen tussen de resultaten isoleren daarom geen technische-gate-effect. Python-/Torch-trainingsrandomness is niet vastgezet. De stream krijgt timestamps, maar support wordt uit de hele stream gekozen en daarna in één batch aangepast. Echte chronologische prequential replay ontbreekt.

De incrementele head heeft 40% dekking tegenover 97,5% voor retrieval. Ruwe overallaccuracy is iets anders dan correcte autonoom geaccepteerde dekking bij gelijk risico. Retrieval is hier 0,132 ms tegenover 0,160 ms voor de head. De statische meting gebruikt koude embeddings, de latere routes delen de warme cache. Retrieval filtert standaard al op tenant; de gerapporteerde kruisbesmetting is niet aangetoond. Ruwe cross-tenant scores zijn 57,5%/92,5%, waar SUMMARY 22,5%/52,5% noemt. De aanbeveling over 0% poisoning is in strijd met de opgeslagen 2,94%.

### H12: snelle letterkeuze, geen bewezen zero-decode/conformal bridge

`LlamaLogitZeroDecodeAdapter` vraagt `n_predict=1`; de meting meldt ook één decode-token. Dit is een korte constrained generatie met logprobs. De beslisletter komt uit `res.content`, terwijl confidence en set worden berekend na een afzonderlijke priorcorrectie. Keuze en gekalibreerde score zijn daarmee niet per definitie dezelfde beslisregel.

De voorspelde sets stoppen bij 90% cumulatieve modelmassa zonder kalibratiesplit of conformele quantielschatting. De gemeten setcoverage is slechts 73,33%. De bi-encoder in de code is MiniLM of een lexical fallback; het modelmanifest noemt die niet. De MediaPipe-route doet prewarm binnen de getimede evaluatie. De generatieve baseline eindigt gemiddeld precies op het maximum van 128 tokens en haalt 30% accuracy; parsing valt bij ontbrekend antwoord terug op de eerste kandidaat. Dit vraagt om een sterke baseline met expliciete truncatie-/parsemetingen voordat een kwaliteitsvergelijking verdedigbaar is. De CPU-winst op deze korte-keuzetaak is een lokaal signaal, geen bevestiging van de oorspronkelijke gedeelde KV-cachebrug.

## Eerste vervolgstap

**Kies H5 Text+Geometry als eerste beperkte onderzoekskandidaat.** Deze variant heeft in de aangeleverde ablatie de duidelijkste winst, terwijl de toegevoegde multimodale route juist slechter scoort. Test dit eerst op onafhankelijke, per website/template gescheiden pagina's, met dezelfde kandidaten en een sterke DOM-regelbaseline. Hanteer de gate en stopcriteria uit `next-experiment.md`.

Herbruikbare ondersteunende onderdelen: H6-patchcontract en statebehoudtests, H3-OCC/readback/semantische-herbeoordelingtests, H2-geïsoleerd correctiegeheugen en H9-provenance van voorstellen. Geen automatische productie-integratie of samengestelde H1/H2/H10-score: de taakcontracten en datasets sluiten daarvoor nog onvoldoende aan.
