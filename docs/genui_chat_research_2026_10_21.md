# GenUI in chat: onderzoek en experimentplan

Datum: 21 oktober 2026. Status: onderzoeksadvies; de hieronder voorgestelde chatkoppeling en modellen zijn nog niet geïmplementeerd. Bronnen zijn primaire documentatie, papers en repositories. Publicaties over toolgebruik leveren hypotheses voor UI-keuze, geen bewijs dat dezelfde resultaten voor GenUI gelden.

## Advies

Bouw een kleine interactiepolicy die kiest tussen tekst, een gegevensweergave, een verduidelijkingsvraag en een bevestiging. Laat deze policy gesprekstoestand, beschikbare gegevens en gebeurtenissen van het taalmodel combineren. Het selecteren van een component is een volgende, afzonderlijke stap. Houd de bestaande getypeerde acties, provenance en ACRE-validatie als uitvoeringsgrens.

Begin met een modelonafhankelijke eventadapter en een reproduceerbare evaluatie. Vergelijk daarna een classifier op Gemma-embeddings met een classifier op interne representaties van één lokaal taalmodel. Een volledig GenUI-taalmodel trainen is pas zinvol als deze eenvoudigere varianten aantoonbaar tekortschieten.

## Wat er nu werkelijk is

- De werkbank ondersteunt product- en contactextractie, automatische Gemma-taak/schema-ranking, optionele GLiNER-extractie, een canonieke graph, zoeken en een duurzame ACRE-reviewrun.
- De werkbank kiest de volgende toegestane interactie met de centrale ACRE-beslisengine. De aparte Gemma Choice/LiteRT Decision Maker is daar nog niet op aangesloten.
- De bestaande chatcatalogus heeft meerdere componenten en `/api/genui/v2/schema` publiceert al een `render_ui`-toolcontract. Dat is een aanknopingspunt, geen voltooide chatbotintegratie.
- `/api/genui/v2/stream` verstuurt `start`, roept vervolgens synchroon `ENGINE.generate` aan en verstuurt daarna bericht/layout/blokken. De blokken komen dus na de volledige UI-berekening; deze route observeert geen lopende tokenstream van een taalmodel.
- De eerdere praktijktests zijn kleine rookproeven. Zij tonen werking, geen SOTA-kwaliteit, gekalibreerde onzekerheid of betrouwbare latencyverdeling.

Lokale referenties: `src/acre/reference_app/edge/api.py`, `review_pipeline.py`, `review_graph.py`, `backends.py`; `docs/genui_extraction_review.md`; `results/genui_review/integration_2026_10_21.json`.

## Wanneer UI waarde heeft

| Situatie | Voorgestelde interactie | Voorwaarde |
|---|---|---|
| Een feit uitleggen of een open gesprek voeren | Tekst | Geen extra interactie nodig |
| Meerdere producten vergelijken | Tabel met keuze/filter | Herleidbare vergelijkingsgegevens beschikbaar |
| Datum, budget of voorkeur verzamelen | Gerichte keuzevraag of klein formulier | Het ontbrekende gegeven verandert de volgende stap |
| Extractie bevat meerdere prijzen | Kandidaten met bronfragmenten | Bronankers en verschillende interpretaties zichtbaar |
| Een tijdreeks onderzoeken | Grafiek met filters | Getallen komen uit een dataset/tool, eenheden zijn bekend |
| Een handeling bevestigen | Samenvatting met expliciete bevestigingsactie | Actie bestaat, parameters zijn gevalideerd, bevoegdheid gecontroleerd |
| Onvoldoende gegevens voor de gevraagde grafiek | Verduidelijking of gegevens ophalen | Geen fictieve meetwaarden invullen |

Optimaliseer uiteindelijk taakvoltooiing en menselijke inspanning. Een klik of een mooie kaart is geen bewijs dat UI beter was dan tekst. Ook geen UI tonen moet een expliciet leerbaar resultaat zijn.

## Hookmomenten

| Moment | Signalen | Gebruik | Belangrijkste beperking |
|---|---|---|---|
| Voor generatie | Gebruikersvraag, recente beurten, huidige taak, gegevensschema, ontbrekende velden | Waarschijnlijke patronen ophalen; eventueel een eenvoudige vraag direct afhandelen | Nog geen kennis van toekomstige toolresultaten |
| Na promptverwerking, vóór antwoordtokens | Interne representaties van een lokaal model | Kleine classifier voor interactiebehoefte | Serving-engine moet representaties toegankelijk maken; modelafhankelijk |
| Tijdens tekstgeneratie | Afgeronde zinnen/blokken plus gesprekstoestand | Nieuwe kandidaten voorstellen als alleen tekst beschikbaar is | Onvolledige of later tegengesproken zinnen; extra encoderwerk |
| Bij getypeerde tool-/state-events | Toolnaam, gevalideerde argumenten/resultaten, graphwijziging | Voorkeursmoment voor echte databinding en formulierstatus | Argumentdeltas kunnen nog onvolledig zijn |
| Na het antwoord | Volledige tekst en state | Baseline, eindcontrole of fallback | UI verschijnt later |

Aanbevolen combinatie: vóór generatie patronen voorbereiden; bij complete toolresultaten of gevalideerde state-updates renderen; tekstblokken alleen als secundair voorstel gebruiken. Wacht op een compleet renderbaar object, niet noodzakelijk op het hele antwoord.

Een provider kan een toolcall direct uitsturen, maar eerst een lang tekstantwoord schrijven. Daarom ook de volgorde van events meten. De aanwezigheid van een streaming-API garandeert geen vroege UI.

## Voorgestelde architectuur

```text
vraag + gesprek + huidige taak + beschikbare dataschema's
  -> snelle interactiepolicy: tekst / data-UI / verduidelijking / bevestiging
  -> Gemma: relevante toegestane patronen ophalen

LLM-adapter
  -> text.delta ------------------------------> chattekst
  -> afgerond tekstblok ----------------------> aanvullend policyvoorstel
  -> tool.result / gevalideerde state-update --> gegevens + provenance

policyvoorstel + gegevens + graph
  -> ACRE: toegestane interactie en getypeerde acties
  -> gevalideerde UI-specificatie
  -> shadcn-renderer
  -> gebruikersactie -> nieuwe graphrevisie -> hervatten gesprek/run
```

De eventnamen hierboven zijn intern ontwerp, geen claim van AG-UI-protocolcompatibiliteit. Maak een adapter naar een vastgelegde externe protocolversie en test die apart.

Behoud stabiele IDs voor berichten, tools, surfaces en revisies. Annuleren moet ook lopende classificaties/patches stoppen; verouderde resultaten mogen een nieuwe beurt niet overschrijven. UI-acties keren terug als getypeerde gebeurtenissen met hun oorspronkelijke context, niet uitsluitend als vrije tekst zoals ‘optie twee’.

Bij tekstobservatie: buffer afgeronde blokken, behoud rol/negatie/context, begrens de hoeveelheid tekst en coalesce updates wanneer de classifier achterloopt. Niet na elk token een embedding berekenen. Een losse vermelding als ‘geen grafiek nodig’ mag geen trigger zijn. De LLM-tekst blijft een modelvoorstel en bewijst geen productprijs. Toolresultaten en bronfragmenten moeten ook op schema, herkomst en uitvoerbaarheid worden gecontroleerd.

Een voorlopig skelet kan vroeg verschijnen. Interactieve acties worden pas beschikbaar als het bijbehorende object compleet, gevalideerd en actueel is. Houd ingevulde velden, focus en bestaande keuzes stabiel wanneer nieuwe tekst binnenkomt.

## Direct relevante literatuur

1. **OpenUI** beschrijft een componentcatalogus die een prompt bepaalt en een taalmodel dat OpenUI Lang streamt naar een progressieve renderer. Neem de componentcontracten en progressieve verwerking mee; het is een andere route dan onze embeddingselectie. [Repository](https://github.com/thesysdev/openui).

2. **AG-UI** scheidt tekst-, tool-, state- en lifecycle-events. **A2UI** beschrijft declaratieve interfaces met eigen catalogi en acties. De eerste helpt bij transport/gebeurtenissen, de tweede bij UI-beschrijving; geen van beide leert vanzelf wanneer UI helpt. [AG-UI-events](https://docs.ag-ui.com/concepts/events), [A2UI](https://a2ui.org/).

3. **When2Call** onderzoekt tools gebruiken, direct antwoorden, aanvullende informatie vragen en niet kunnen antwoorden. De dataset bevat ook trainingsmateriaal. Gebruik deze besliscategorieën als inspiratie en externe test, niet als rechtstreekse UI-ground-truth. [Paper](https://arxiv.org/abs/2504.18851), [data/code](https://github.com/NVIDIA/When2Call).

4. **When2Tool / Probe&Prefill** onderzoekt een lineaire probe op representaties vóór antwoordgeneratie. De paper rapporteert AUROC 0,89–0,96 voor toolnoodzaak over zes modellen. Dit motiveert een proef voor UI-noodzaak; de studie meet geen UI-nut of onze Gemma-pipeline. De gepubliceerde variant gebruikt representaties van alle lagen; vergelijk bij ons ook een goedkopere selectie van lagen. [Paper](https://arxiv.org/abs/2605.09252).

5. **Macaron-A2UI / A2UI-Bench** beoordeelt ook de geschiktheid van UI-triggers, interactievolledigheid en meerwaarde boven tekst. Onderdeel van die beoordeling gebruikt modeljudges. Neem die dimensies over en voeg menselijke taakmetingen toe; de grote gepubliceerde modellen zijn geen vanzelfsprekend edge-ontwerp. [Paper](https://arxiv.org/abs/2605.24830), [benchmark](https://github.com/MindLab-Research/Macaron-A2UI-Bench).

6. **KnowNo** koppelt onzekerheid aan hulp vragen met conformal prediction. Onderzoek dit voor ‘één geschikt patroon’, ‘meerdere kandidaten’ en ‘onvoldoende steun’. Conformal coverage vereist passende kalibratiedata en aannames over de verdeling; het garandeert geen prettige UI of foutloze acties. [Paper](https://arxiv.org/abs/2307.01928).

7. **XGrammar 2** onderzoekt efficiënte begrensde generatie voor dynamische gestructureerde uitvoer. Relevant wanneer het taalmodel zelf korte UI-intenties of toolargumenten gaat genereren. Schema-validiteit bewijst geen inhoudelijke juistheid. [Paper](https://arxiv.org/abs/2601.04426).

8. **GLiNER2** combineert schema-aangestuurde extractie en classificatie. Blijf de actuele lokale GLiNER2.5-route evalueren voor velden en spans; dat beantwoordt een andere vraag dan ‘helpt een formulier hier?’. [Architectuurpaper](https://arxiv.org/abs/2507.18546).

9. **Thesys generative-ui-bench** publiceert screen briefs en beoordelingen over meerdere formaten. Bruikbaar voor uitvoer-/rendererregressies; onze beperkte catalogus ondersteunt nog niet automatisch alle benchmarktaken. [Benchmark](https://github.com/thesysdev/generative-ui-bench).

## Interne modelrepresentaties: concreet experiment

Kies één lokaal ondersteund chatmodel en verzamel de representatie van de laatste promptpositie na prefill. Begin met een lineaire classifier of kleine MLP voor de vier interactiemodi. Vergelijk laatste laag, enkele lagen en alle lagen; log ook geheugen- en synchronisatiekosten. Trainen van deze classifier vereist geen LoRA van het taalmodel.

Vergelijk dit met Gemma-embeddings plus dezelfde taak-/graphfeatures. Dit zijn verschillende representatieruimten: een LLM-hidden state kan niet rechtstreeks met de huidige Gemma-catalogusvectors worden vergeleken. Houd retrieval via Gemma of leer expliciet een projectie met gepaarde data.

Een probe gebruikt geen extra autoregressieve antwoordtokens, maar moet wel op prefill wachten. De werkelijke overhead hangt af van ondersteuning in onze serving-engine, GPU/CPU-overdracht en batching. Een engine die alleen tekst exposeert heeft eerst instrumentatie nodig. Test opnieuw bij wijzigingen van model, quantisatie, prompttemplate of tools. Voer geen besturing van modelactivaties in voordat een voorspellende probe aantoonbaar helpt.

Een optionele latere stap is distillatie: een grotere teacher levert beoordeelde interactievoorstellen; de kleine classifier leert de beslissing. Gebruik menselijke controles en tekst-only voorbeelden, anders kopieert hij overmatig UI-gebruik.

## Prioriteiten voor de werkbank

| Prioriteit | Uitbreiding | Onderzoeksvraag |
|---|---|---|
| P0 | Chatadapter + opgenomen eventstreams opnieuw afspelen | Welke hook geeft vroeg een bruikbare, stabiele interactie? |
| P0 | Evalset met tekst-only, ambiguïteit, ontbrekende data en multi-turn correcties | Kan de policy UI betrouwbaar onderdrukken? |
| P1 | Gemma + kleine classifier; vergelijk huidige regels, Choice/LiteRT en GLiNER-classificatie | Welke route levert de beste fout-/latencyafweging? |
| P1 | Prijsrollen, eenheden en expliciete veldvalidators | Verdwijnen fouten zoals btw als verkoopprijs? |
| P1 | Vraagselectie op verwachte foutreductie per gebruikersinspanning | Kunnen we minder en betere vragen stellen? |
| P2 | PDF/beeld -> OCR/layout -> bronankers -> bestaande review | Blijft elke waarde terug te vinden in tekst én documentuitsnede? |
| P2 | Meerdere records + entity resolution + versieverschillen | Kunnen we leveranciersgegevens vergelijken en wijzigingen controleren? |
| P3 | Hidden-state-probe op één lokaal model | Is de koppeling sneller/beter dan de modelonafhankelijke policy? |

Voor prijsrollen: label verkoopprijs, btw, verzending, oude prijs, eenheidsprijs en bundelprijs als verschillende kandidaten. Vergelijk regels met een kleine kandidaatclassifier op veld/context/eenheid. Semantische nabijheid alleen is onvoldoende. Laat een kandidaatmatching-/constraintstap onmogelijke combinaties weren.

Voor vraagselectie: begin met eenvoudige kosten per fout en per vraag. Later kan expected value of information bepalen welk ontbrekend gegeven het meeste onzekerheid wegneemt. De huidige graph helpt relaties en constraints vastleggen; een GNN toevoegen is pas nuttig als relationele fouten dat rechtvaardigen.

Voor beeldinvoer zijn twee verschillende producten mogelijk: gegevens uit een foto halen, of de structuur van een schermvoorbeeld herkennen. Begin met OCR en zichtbare bronregio's voor de eerste. Voor de tweede zijn layout-/componentannotaties en een visionmodel nodig; tekstembeddings alleen herkennen geen beeldstructuur.

## Data en evaluatie

Maak als eerste ontwikkeldoel 500–1.000 beoordeelde beurten uit meerdere volledige scenario's, met voldoende negatieve UI-voorbeelden. Dit aantal is een startbudget, geen berekende garantie. Leg gebruikersdoel, geschiedenis, data/toolstate, gewenste interactiemodus, geschikt hookmoment, patroon en vereiste parameters vast. Bij streaming hoort het oordeel alleen bij de informatie die op dat moment beschikbaar was.

Gebruik aparte train-, kalibratie- en testdelen; groepeer op gesprek, bronwebsite en sjabloon zodat varianten niet lekken. Houd naast kunstmatig gebalanceerde tests ook een test met realistische gebruiksverhoudingen. Vergelijk alle varianten op dezelfde opgeslagen gesprekken en toolresultaten.

Voor echte productdata biedt **Web Data Commons** een handmatig geannoteerde feature-extractieset met meer dan 500 productpagina's en productmatchingdata. Die annotaties dekken niet automatisch onze prijsrollen of Nederlandse chats. Voeg daarvoor eigen, onafhankelijk nagekeken voorbeelden toe. [Datasetbeschrijving](https://webdatacommons.org/productcorpus/).

Meet minimaal:

- Onterecht getoonde UI en gemiste nuttige UI, uitgesplitst per taak/taal.
- Tijd tot eerste bruikbare UI en tijd tot afgeronde taak, p50/p95.
- Aantal vragen, correcties, misclicks en instabiele componentwissels.
- Veldcorrectheid, juiste prijsrol, juiste bronverbinding en abstention/coverage.
- Geldige acties, stateconflicten, annuleren en herstel.
- Cold/warm latency, cachemiss/cachehit, encoderwerk, piekgeheugen en invloed op chat-TTFT/tokensnelheid bij gelijktijdig GPU-gebruik.

Replay maakt een eerlijke offline vergelijking mogelijk, maar bewijst geen gebruikersnut. Vergelijk daarna in kleine taakproeven tekst, altijd-UI en adaptieve UI. Pas als er voldoende uitkomstdata zijn, is een contextuele bandit voor presentatiekeuze zinvol; train niet op klikken als enige beloning.

## Meest concrete toepassingen

1. Leveranciersgegevens controleren: URL/PDF -> kandidaten -> prijs-/eenheidsverschillen -> alleen de onduidelijke velden navragen -> export.
2. CRM-invoer voorbereiden: ondertekening/tekst/foto -> contactvelden -> review -> later een expliciete CRM-actie.
3. Supportintake: beschrijving -> ontbrekende informatie bepalen -> gerichte vraag -> gestructureerd ticket. Dit vraagt een nieuw schema en connector.
4. Analysechat: tool levert tabel -> grafiek/filter -> vervolgvragen gebruiken dezelfde databinding. Geen cijfers uit vrije tekst promoveren tot brongegevens.
5. Wijzigingen beoordelen: herhaalde bronnen vergelijken -> uitsluitend materiële verschillen en conflicten laten nalopen. Dit vraagt versiebeheer, matching en ingestieplanning.

Producthypothese: een lokale laag die ongestructureerde informatie omzet in controleerbare gegevens en gerichte interacties. Test die waarde eerst in één workflow met meetbare tijdwinst en foutreductie.
