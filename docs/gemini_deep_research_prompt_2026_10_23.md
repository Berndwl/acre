# Prompt voor Gemini Deep Research

Voer diepgaand technisch onderzoek uit naar potentieel vernieuwende architecturen op het snijvlak van kleine modellen, embeddings, getypeerde graphs en geverifieerde software-uitvoering. Peildatum: 23 oktober 2026. Je hebt geen toegang tot onze repository; onderstaande beschrijving is de projectcontext. Stel geen verduidelijkingsvragen voordat je het eerste onderzoek hebt voltooid. Maak ontbrekende informatie en aannames expliciet.

## 1. Onderzoeksvraag

Welke problemen waarvoor momenteel vaak grote generatieve LLMs of agentloops worden ingezet, kunnen we betrouwbaar en substantieel efficiënter oplossen met combinaties van:

- onze eigen ACRE-runtime;
- Google EmbeddingGemma 2, met of zonder een aanvullende decision-route;
- onze getypeerde semantische graph met optionele embeddingrelaties;
- eventueel nieuwe kleine modellen, trainingsdoelen of architecturen?

We zoeken fundamentele onderzoekskansen én verdedigbare producten. Beperk je niet tot UI-generatie, chatbots, RAG, eenvoudige classificatie of het combineren van bestaande libraries. Onderzoek waar een nieuwe representatie, leerdoelstelling, beslisprocedure of koppeling tussen waarnemen en uitvoeren echt meerwaarde kan hebben. Een degelijke bestaande techniek die het probleem al oplost is ook een waardevolle uitkomst. Forceer geen nieuwheid.

## 2. Wat we daadwerkelijk hebben gebouwd

**ACRE — onze eigen verified control runtime voor AI-applicaties.** Dit is projectcontext, niet automatisch een bestaande publicatie met hetzelfde acroniem. De runtime krijgt een doel, bekende toestand en geregistreerde capabilities. Hij kan observeren, informatie vragen, uitvoeren, effecten verifiëren, begrensd herstellen en stoppen. Capabilities hebben getypeerde argumenten, uitvoerders, side-effectinformatie en eventueel een aparte verificatiecapability. Er zijn managed executors en klant-eigen uitvoerders. Expliciete argumentbinding en databewerkingen kunnen deterministisch gebeuren.

Een Run voert een begrensde taak uit. De huidige architectuur kent ook Goals die een doel over tijd onderhouden via gewone child Runs; een Goal voert niet zelf rechtstreeks capabilities uit. De runtime heeft traces, idempotency-mechanismen, versiecontroles en uitvoeringspolicies. NO_MODEL is een expliciete route die ontbrekend semantisch werk niet stilzwijgend mag raden; LOCAL_ONLY begrenst modelrouting tot lokaal.

Lokale demo’s tonen echte SQLite-writes, aparte readback, herstel na een gecontroleerde onterechte succesmelding, hergebruik van een run bij dezelfde idempotency key en blokkeren van een stale write na een versieconflict. Dit bewijst alleen de geteste uitvoeringscontracten. Readback bewijst geen algemene inhoudelijke waarheid, intentiecorrectheid of foutloosheid van alle capabilities.

**EmbeddingGemma 2 en meerdere selectieroutes.** Er is een gedeelde lokale embeddingprovider met rolbewuste QUERY-/DOCUMENT-embeddings, batching en een exacte cache met namespaces. In een extractieproef worden 256-dimensionale representaties gebruikt voor taak-, schema- en patroonbeschrijvingen en voor begrensde kandidaat-/broncontext.

Er zijn afzonderlijke experimentele routes voor retrieval/ranking, een Python-keuzelaag op embeddings en de echte MediaPipe Decision Maker met een lokaal LiteRT-modelasset. Verifieer zelfstandig welke officiële modelversies, assets, modaliteiten, licenties en trainingmogelijkheden momenteel bestaan. Verwar EmbeddingGemma 2 niet met de eerste EmbeddingGemma-generatie.

Met ‘met/zonder decisions’ bedoelen we een onderzoeksas: alleen representaties en retrieval, versus een expliciete keuzelaag voor taak/component/capability, onzekerheid en abstention. Onderscheid gewone similarity-ranking, onze Python-keuzeroute, MediaPipe Decision Maker en de centrale ACRE-beslisengine. Het zijn geen uitwisselbare termen. Genormaliseerde similarities zijn niet vanzelf gekalibreerde kansen. Een prediction set op basis van cumulatieve modelmassa heeft niet vanzelf een empirische of formele dekkingsgarantie.

**Getypeerde semantische graph met optionele embeddings.** Nodes kunnen bronnen, exacte bronfragmenten, taken, schema’s, velden, kandidaten, menselijke correcties, reviewacties en UI-patronen voorstellen. Relaties omvatten USES_SCHEMA, HAS_ATTRIBUTE, HAS_VALUE, SUPPORTED_BY, SELECTS, CORRECTS en RENDERED_AS. Aanvullend zijn er experimentele SEMANTICALLY_SIMILAR-relaties tussen embedded nodes.

Deze graph is nog geen getrainde GNN, graph transformer of volwaardig GraphRAG-systeem. Een gecontroleerde tekstpositie bewijst een verbatim verbinding met een bron, niet de waarheid van de bron. Een similarity-edge is geen bewijs, causaliteit of identiteit. De centrale ACRE-beslisengine kan op basis van veldtoestanden een toegestane review-interactie kiezen.

**Bestaande applicaties en proeven.** We hebben tekst-/HTML-extractie, bronvergelijking, gestructureerde databinding, een React/shadcn-renderer met geregistreerde componenten, begrensde UI-specificaties en gerichte patches op bestaande componentinstanties. Dataplannen gebruiken een getypeerde AST met toegestane datasets, kolommen, filters en aggregaties; modellen hoeven geen uitvoerbare code of numerieke feiten te produceren.

Er zijn experimentele GLiNER-extractie-/classificatieroutes, Gemma-routes en lokale llama.cpp-proeven met een Gemma E4B-chatmodel. Een andere showcase gebruikt bewust bronregels en conditionele componenten. Niet alle onderdelen gebruiken dus machine learning. Er zijn nog geen nieuw getrainde eigen decision-heads, graphdecoders, transformerprobes of algemene intentmodellen. Lokale tests en kleine ontwikkelbenchmarks zijn geen onafhankelijke SOTA-evaluaties.

## 3. Randvoorwaarden en ambitie

- Lage latency, lokaal/offline en zo veel mogelijk op gewone CPU’s en consumenthardware. ‘Edge’ betekent niet automatisch volledig in de browser of op een telefoon; specificeer het doelapparaat.
- Beschikbaar voor experimenten: 32 GB DDR5 RAM en een RTX 5070 Ti. Exacte GPU-variant/VRAM is niet vastgesteld. Geef geheugenafhankelijke trainingsopties en meetplannen; beloof geen fit op basis van RAM of quantized gewichten alleen.
- Geen eigen pretrainingbudget op foundationschaal. Bevroren features, kleine heads, distillatie, contrastief leren en eventueel LoRA/QLoRA zijn realistische onderzoeksopties; beoordeel per model of ondersteuning en geheugen toereikend zijn.
- Onzekerheid moet kunnen leiden tot doorvragen, menselijke review, stoppen of een grotere LLM. Voorkom stilzwijgende degradatie.
- Toepassingen moeten buiten GenUI bruikbaar kunnen zijn: scraping, extractie, documentverwerking, multimodale waarneming, procesbesturing, data-integratie, computerinteractie of andere door jou gevonden gebieden.
- Mogelijke distributie: integratie in LocalLM Hub en een zelfstandig SDK/API/product.

## 4. Wat je expliciet moet onderzoeken

1. **Probleemherformulering:** welke schijnbaar generatieve taken zijn eigenlijk ranking, span-/relatievoorspelling, set prediction, constraint solving, state estimation, planning of transitievoorspelling? Waar blijft vrije generatie noodzakelijk?
2. **Architectuurvarianten:** frozen embeddings plus heads; taakgerichte encoders; GLiNER/spanmodellen; crossencoders; contrastief leren met moeilijke negatives; graphmodellen; compacte set-/patchdecoders; latente of predictieve modellen. Onderzoek JEPA-/world-modelachtige ideeën alleen waar taak, supervisie en meetbare meerwaarde duidelijk zijn. Vergelijk ook oplossingen zonder embeddings en zonder nieuw model.
3. **Actie en leren:** kan ACRE’s waarneming → actie → verificatie leerbare informatie opleveren voor routing, next-action prediction, effect prediction, foutdiagnose of herstel? Scheid geverifieerde toestand van semantische ground truth. Onderzoek confounding, selectiebias en onvolledige feedback.
4. **Multimodaliteit:** beeld, screenshot, DOM, tekst, audio of video naar bruikbare representaties en acties. Onderscheid retrieval van OCR, geometrie, relaties en werkelijk taakbegrip. Geef concrete failure cases.
5. **LLM-koppeling:** beslissen op input, gesprekscontext, gedeeltelijke output, tool-events of interne modelrepresentaties. Wanneer hooken? Wat winnen we met streaming, en welke extra fout- en stabiliteitsproblemen introduceren we? Vergelijk dit met expliciete toolcalling en gewone structured output. Neem model- en runtimecompatibiliteit mee.
6. **Onzekerheid en constraints:** calibration, selective prediction, OOD-detectie, conformal technieken en escalatie. Benoem de aannames waaronder garanties gelden. Een modelscore mag autorisatie, precondities of effectcontrole niet vervangen.

Behandel deze lijst als zoekruimte, niet als verplichte ingrediëntenlijst. Identificeer ook kansrijke richtingen die wij missen.

## 5. Gevraagde onderzoeksoutput

**A. Kritische stand van zaken.** Wat is al bestaand onderzoek, wat is systeemintegratie en waar zou een eigen wetenschappelijke bijdrage mogelijk zijn? Gebruik primaire bronnen, publicatiedata en directe links. Scheid peer-reviewed werk, preprints, officiële documentatie en leveranciersclaims. Controleer ook resultaten die onze hypothesen tegenspreken. Verzin geen benchmarks of ontbrekende details.

**B. Tien tot vijftien concrete onderzoekshypothesen.** Geef per hypothese: gebruikersprobleem; waarom een zware LLM nu wordt gebruikt; exacte voorgestelde methode; taak en leerdoel; benodigd labeltype; rol van ACRE, embeddings, decisions en graph; sterkste bestaande baseline; mogelijke nieuwheid; risico’s; en welk resultaat de hypothese zou falsificeren. Maak duidelijk wat je uit bronnen afleidt en wat je zelf voorstelt.

**C. Werk de beste drie technisch uit.** Beschrijf input/outputcontracten, modelcomponenten, trainingsprocedure, losses, dataverzameling, negatieve voorbeelden, inferencepad, escalatie en verificatie. Maak een architectuurdiagram. Onderzoek of ze publiceerbaar, productiseerbaar of beide zijn; leg uit waarom.

**D. Eerlijke evaluatie en ablations.** Vergelijk regels, eenvoudige klassieke ML, retrieval, kleine getrainde modellen, GLiNER en een sterke LLM met passende toolcalling/structured output, waar relevant. Isoleer de bijdragen van ACRE, keuzelaag en graph. Vergelijk symbolische graph, embeddingindex en hun combinatie. Gebruik dezelfde informatie en capabilities; houd encoder, renderer en uitvoerders gelijk waar mogelijk. Rapporteer ook compute-/geheugenoverhead van controle en verificatie.

Gebruik echte openbare datasets met directe bron- en licentielinks en beschrijf welke labels ontbreken. Vul ze gericht aan met eigen data. Splits op bron, site, gebruiker, template, workflow of tijd, zodat parafrases en verwante cases niet lekken. Houd train, development, calibration en onaangeraakte test gescheiden. Synthetische LLM-labels en gebruikerskeuzes zijn geen onafhankelijk bewijs van juistheid.

Meet taaksucces, span-/relatie-/bindingskwaliteit, foutieve acceptatie, risk–coverage, abstention, OOD-gedrag, herstelkwaliteit, onbedoelde side effects, LLM-fallbackpercentage, p50/p95-latency, warm/cold starts, CPU/GPU, piek-RAM/VRAM en waar haalbaar energie. Scheid modelinference, serverprojectie, volledige beurt en browserpaint. Geef geen algemene snelheidsclaims op basis van een kleine warme demo.

**E. Uitvoerbaar experimentplan.** Stel drie eerste experimenten voor met kleine, informatieve MVP’s, stop/go-criteria, databehoefte en benodigde hardware. Geef daarna een gefaseerd plan voor circa acht weken. Maak onderscheid tussen een klein eigen model trainen, bestaande modellen aanpassen en een werkelijk nieuwe architectuur onderzoeken. Benoem wanneer extra data belangrijker zijn dan een ander model.

**F. Productkeuze.** Rangschik maximaal vijf toepassingen op probleemernst, betalende gebruiker, meetbare waarde, concurrentie, integratiekosten, privacyvoordeel, distributie en verdedigbaarheid. Waarom is dit beter dan een bestaand compact model plus gewone applicatielogica? Welke eigen data of technologie kunnen een blijvend voordeel opleveren?

Sluit af met één beargumenteerde aanbeveling: wat moeten we als eerste onderzoeken, wat juist niet, en welke resultaten zijn nodig voordat we woorden als ‘baanbrekend’ of ‘SOTA’ mogen gebruiken?

## 6. Startpunten voor bronnenonderzoek

Verifieer deze startpunten en zoek nadrukkelijk verder naar recenter, sterker of tegensprekend werk:

- EmbeddingGemma: https://ai.google.dev/gemma/docs/embeddinggemma
- MediaPipe Decision Maker: https://ai.google.dev/edge/mediapipe/solutions/decision/decision_maker
- GLiNER2: https://github.com/fastino-ai/GLiNER2
- UI-JEPA: https://machinelearning.apple.com/research/ui-intent
- SetFit: https://huggingface.co/docs/setfit
- RouteLLM: https://arxiv.org/abs/2406.18665
- OpenUI als componentcontractreferentie: https://github.com/thesysdev/openui

Neem geen model-, benchmark- of productclaim uit deze context kritiekloos over. Gebruik de beschrijving van onze implementatie als uitgangspunt; toets externe technologie en voorgestelde voordelen aan bronnen en experimenten.
