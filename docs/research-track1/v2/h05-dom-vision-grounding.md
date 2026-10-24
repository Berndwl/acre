# H5 v2 — geometrie en pixels afzonderlijk bewijzen

Voer deze onderzoeksopdracht uit. Lees en volg eerst `docs/research-track1/v2/COMMON.md`.

Track-ID: `h05_dom_v2`. Schrijfmappen: `research/track1_v2/h05_dom_v2/` en `.cache/research-track1/h05_dom_v2/`.

## Vraag

Helpt geometrie bij label-waardekoppeling op nieuwe websites, en voegen echte beeldcrops daar nog kwaliteit aan toe? Houd deze twee claims strikt apart. De oude DOM-VG-route was slechter dan Text+Geometry; onderzoek waarom zonder een positief cropresultaat af te dwingen.

## Ontwerp

Lees ook `research/track1/integration/next-experiment.md`. Gebruik onafhankelijke pagina's met bron-/templategroepering; alle CSS-/DOM-mutaties en pagina's uit dezelfde template blijven in één split. Streef naar minimaal twintig onafhankelijke website-/templategroepen voor de pilot; kies finale n via precisieplanning. Gebruik lokale toegestane bronnen, geen ongeautoriseerde crawl of externe upload.

Annotaties bevatten exacte label-waarde-associatie, karaktergrenzen, eenheid, zichtbaarheid en nodeprovenance. Gold node-ID's, veldnamen in HTML-attributen en templategeneratorlabels mogen niet als rankingfeature lekken. Neem herhaalde labels, kolommen, flex-order, verborgen nodes, valuta-/eenheidafleiders, lange waarden en layoutverschuivingen op. Test kandidaatrecall vóór ranking.

## Methoden en diagnose

Vergelijk sterke DOM-/nabijheidsregels, tekst-only, geometry-only, Text+Geometry, crop+tekst en volledige fusion. Geef alle routes dezelfde kandidaten en leg filteringverlies vast. Laat de volledige variant dezelfde geometrische features gebruiken als de sterke geometriebaseline. Controleer cropping, tekst-/beeldpreprocessing, featurevolgorde, train/eval-modus en modellading vóór trainen. Een ontbrekende imagebackend wordt geen tekstfallback met multimodaal label.

Gebruik getrainde fusion alleen met train/dev. Leg modelrevision, cropschaal en viewport vast. Doe een pixelablatie: maskeer/verwissel pixels bij vaste tekst en geometrie, en voer de omgekeerde ablatie uit. Zo moet echte visuele afhankelijkheid aantoonbaar zijn.

## Meting en criteria

Primaire metric: complete label-waardecorrectheid en exact span-F1 op nieuwe bronfamilies. Rapporteer gepaarde 95%-intervallen per website/template, candidate recall en foutstrata. Meet renderen, candidatefiltering, crops, embedding en ranking afzonderlijk en end-to-end; definieer het productlatencybudget vooraf.

Geometrieclaim: minimaal +5 procentpunt boven de beste eenvoudige baseline, 95%-interval boven 0. Pixelclaim: minimaal +3 punt boven de beste methode zonder pixels op het vooraf vastgelegde visueel ambigue stratum, geen meer dan 1 punt totaalverlies, en binnen het vooraf vastgelegde latencybudget. Verbetering boven tekst alleen is onvoldoende voor pixelmeerwaarde. Alleen onafhankelijk echte brondata kunnen de hoofdclaim ondersteunen; gerenderde fixtures blijven een gecontroleerde deelproef.

Lees `research/track1/h05_dom/`, `review_sources.py` en `review_engine.py`. Adviseer geometrie zonder crops als dat de eerlijke winnaar is.
