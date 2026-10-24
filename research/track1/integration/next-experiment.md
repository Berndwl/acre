# Vervolgproef: DOM-grounding met tekst en geometrie

Doel: vaststellen of de H5-geometrywinst overeind blijft op onafhankelijke bronnen, zonder beeldcrops of een nieuwe zware modelroute toe te voegen.

1. Verzamel lokaal beschikbare of expliciet toegestane pagina's; leg herkomst, licentie, datum en hashes vast. Gebruik minimaal 20 onafhankelijke template-/websitegroepen, niet twintig varianten van hetzelfde ontwerp. Bepaal de uiteindelijke steekproefgrootte vooraf via poweranalyse voor het gewenste gepaarde verschil.
2. Splits op website, template en alle afgeleide CSS/DOM-mutaties. Freeze train/dev/calibration/testmanifest vóór tuning. Maak lange teksten, herhaalde labels, valuta/eenheden, verborgen elementen en meerkolomsformulieren expliciete strata.
3. Annoteer label-waardekoppelingen met exacte spans en eenheden. Houd kandidaatrecall apart van ranking en volledige taakcorrectheid. Laat een tweede annotator een vooraf bepaald deel onafhankelijk controleren.
4. Vergelijk identieke kandidaten: sterke deterministische DOM-/nabijheidsregels, tekstembedding, geometrie-only en Text+Geometry. Houd modelrevision, dtype, threads, cachetoestand en candidatebudget gelijk. Pas de getrainde gewichten uitsluitend op train/dev aan.
5. Meet gepaarde complete-koppelingaccuracy en exacte span-F1 per brongroep. Rapporteer onzekerheid via resampling op website-/templateniveau. Meet volledige p50/p95-pipeline afzonderlijk van alleen ranking, warm en koud, met een compute-lease.
6. Go: minimaal 5 procentpunt kwaliteitswinst boven de beste eenvoudige baseline, met een 95%-interval dat 0 uitsluit, zonder regressie in kandidaatrecall of gerapporteerde latencybudgetten. Anders behoud de eenvoudigste baseline. Stel het latencybudget vóór uitvoering vast uit producteisen; neem geen getal uit het Gemini-rapport over als meting.

Potentiële latere integratie: bounding-boxprovenance vanuit `src/acre/reference_app/edge/review_sources.py`, een optionele kandidaat-reranker naast de bestaande route in `review_engine.py`, plus behoud van onafhankelijke semantische review. Voeg een versieerbaar provenancecontract toe met documenthash, node-ID, bbox, viewport en annotatiebron. Geen wijziging aan autorisatie/OCC of automatische uitvoering op basis van een rankingscore.

Migratie: nieuwe ruimtelijke velden optioneel, bestaande records blijven leesbaar. Rollback: featureflag uit en bestaande DOM-route gebruiken. Regressies: CSS-reordering, duplicaatlabels, verborgen nodes, ongeldige bbox, bronversieverschillen, ontbrekende geometrie, candidatefiltering en behoud van reviewstate. Bouw deze productkoppeling pas na de onafhankelijke proef; deze audit wijzigt geen productiecode.
