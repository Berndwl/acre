# H9 v2 — echte NLI tegenover sterke normalisatieregels

Voer deze onderzoeksopdracht uit. Lees en volg eerst `docs/research-track1/v2/COMMON.md`.

Track-ID: `h09_nli_v2`. Schrijfmappen: `research/track1_v2/h09_nli_v2/` en `.cache/research-track1/h09_nli_v2/`.

## Vraag

Wanneer helpt een echte attribuut-/provenancegeconditioneerde NLI-route bij bronconflicten boven regels en ongeconditioneerde NLI? Toets de bronclaim over submilliseconde-inferentie afzonderlijk van de kwaliteitsclaim.

## Correcte modelnamen en labels

De oude CrossEncoderWithoutContext en GraphNLI waren regelcode. Gebruik die als rules-baselines, niet als neurale modellen. Controleer welke lokaal beschikbare modellen daadwerkelijk premise-hypothesis-classificatie ondersteunen. Een entity-/intent-extractor is geen NLI-model door de outputlabels anders te noemen. Leg labelmapping, modelrevision en echte inferentie vast. Geen stille fallback.

Definieer ENTAILS, CONTRADICTS, TEMPORAL_UPDATE, COMPLEMENTARY_UNIT en UNKNOWN met adjudicatieregels. Test ook onbekende context: verschillende valuta of datums bewijzen niet automatisch dat twee claims verenigbaar zijn. Onderscheid conflict over dezelfde tijdseenheid/entiteit van een echte update. Goldlabels mogen niet worden afgeleid uit de regels die ook voorspellen.

## Data en methoden

Gebruik onafhankelijk gelabelde bronparen met exacte bewijsfragmenten en bekende entiteits-/attribuutbinding. Splits op entiteit, documentfamilie, claimtemplate en bron. Houd minimale varianten van hetzelfde feit in dezelfde split. Neem ontkenning, scope, kwantoren, eenheden, verpakking, BTW, tijdsintervallen, modaliteit en ontbrekend bewijs op.

Vergelijk sterke genormaliseerde regels; embeddingcosine als retrievalbaseline; een echte compacte NLI-cross-encoder zonder context; exact dezelfde encoder met attribuut-/tijd-/eenheidcontext; guards+NLI-hybride. Gelijke evidence/candidate retrieval voor alle routes. Als een contextmodel extra bewezen informatie krijgt, isoleer de informatiewinst tegenover de architectuurwinst. Specialisatie/training gebruikt alleen train/dev.

## Meting en criteria

Meet macro-F1, per-klasseprecision/recall, conflict false-alarm en missed-conflict rates met expliciete noemers, UNKNOWN-dekking en end-to-end latency. Rapporteer retrievalrecall apart. Evalueer neurale latency werkelijk, met batchgrootte 1 en dezelfde cachecondities. Test de submillisecondeclaim rechtstreeks; als alleen regels die halen, schrijf dat.

Kwaliteitsclaim: minimaal +3 macro-F1-punt boven de sterkste eenvoudige baseline en boven dezelfde ongeconditioneerde NLI-route, met gepaarde 95%-intervallen boven 0. Voor een conflict-reviewtoepassing moet het vooraf gekozen false-alarmbudget ook worden gehaald; stel dit op basis van reviewkosten vóór tuning vast. Voor claims over minder gemiste conflicten vergelijk op gelijke false-alarm rate.

CONFLICTS_WITH blijft een versieerbaar machinevoorstel met evidence, scores, model-ID en tijd-/eenheidscontext; het wijzigt geen bronwaarheid. Lees `research/track1/h09_nli/` en de canonical-graph-/reviewcontracten. Een winnaar van regels rechtvaardigt geen positieve neurale hoofdclaim.
