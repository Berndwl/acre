# H7 v2 — latente voorspelling pas na leerbaarheidscontrole

Voer deze onderzoeksopdracht uit. Lees en volg eerst `docs/research-track1/v2/COMMON.md`.

Track-ID: `h07_latent_v2`. Schrijfmappen: `research/track1_v2/h07_latent_v2/` en `.cache/research-track1/h07_latent_v2/`.

## Vraag

Voegt een geleerd transitiemodel planningkwaliteit of lagere zoekkosten toe boven symbolische guards en lookahead? Een slecht geleerd prototype weerlegt niet alle latente modellen. Een model dat alle acties weigert bewijst geen veiligheid.

## Diagnose vóór hoofdtoets

Onderzoek waarom in de oude proef meerdere geleerde planners 0% taaksucces haalden. Controleer training-/plannerrepresentatie, doelvector, normalisatie, feature-indexen, actiesemantiek, horizon, terminale toestanden en teacher coverage. Voer een kleine overfitproef en een one-step voorspellingstest uit. Laat een model op eenvoudige bekende trajecten slagen voordat je plannerkwaliteit beoordeelt. Train-/dev-transitiefouten, collapse en doelafstanden moeten inzichtelijk zijn.

Gebruik echte bevroren representaties alleen als werkelijk uitgevoerd. Een willekeurige projectie van simulatorfeatures heet random projection, geen EmbeddingGemma-ruimte. Voor iedere latente variant moet de goal in dezelfde aangeleerde/vaste representatie staan als de voorspelde toestand. Veronderstel niet dat lage embeddingafstand discrete doelvoorwaarden vervult.

## Eerlijke vergelijking

Splits op workflowfamilie en sessie, met aparte in-domain en ongeziene familien. Bouw een bevroren replaydataset met pre_state, action, readback en onafhankelijke semantische doelstatus. Een simulator is toegestaan als expliciete prototypeproef; toon de beperkingen tegenover echte logs.

Vergelijk sterke reactieve regels, symbolische lookahead, supervised statepredictor, latente predictor en symbolische guards+latente ranking. Gebruik hetzelfde horizon-/beam-/expansiebudget. Maak toegang tot de exacte transitiesimulator expliciet: is die beschikbaar voor de symbolische planner, rapporteer hem als oracle/exact-modelbaseline naast een realistische gedeeltelijke-modelbaseline. Laat geleerde routes dezelfde harde guards gebruiken; een onbeschermde variant is uitsluitend een aparte ablatie.

Test quota, OCC, locks, noodzakelijke tijdelijke omwegen, dead-ends en irreversibele acties. Voeg een geval toe waarin eerst verder van de doelvector bewegen noodzakelijk is. Gold-poststate en toekomstige readbacks zijn niet beschikbaar tijdens keuze.

## Meting en criteria

Meet volledig geverifieerd én semantisch correct taaksucces, progress/coverage, ongeldige voorstellen, geblokkeerde acties, rollbacks, dead-ends, expansies en volledige p95. Een voorgestelde fout en een uitgevoerde fout zijn verschillende metrics.

De nuttigheidsclaim vereist minimaal +5 procentpunt succes boven de sterkste realistische symbolische baseline bij gelijk zoekbudget, of non-inferieure kwaliteit binnen 2 punten met minimaal 2x lagere p95. Gebruik gepaarde 95%-intervallen. De hybride route mag harde guards nooit overrulen; toets dit deterministisch. Voor risicoclaims rapporteer aparte acceptatienoemers en onzekerheidsgrenzen. Een geldige negatieve hoofdtoets geldt voor het geteste model/dataregime; onleerbare of kapotte plannerintegratie leidt tot INCONCLUSIVE.

Lees `research/track1/h07_latent/` en runtime-/graphtransitiecontracten. Adviseer het model alleen voor ranking als veiligheidsmeerwaarde niet aantoonbaar is.
