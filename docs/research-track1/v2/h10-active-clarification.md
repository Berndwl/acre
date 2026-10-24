# H10 v2 — minder vragen bij gelijke oplossingskwaliteit

Voer deze onderzoeksopdracht uit. Lees en volg eerst `docs/research-track1/v2/COMMON.md`.

Track-ID: `h10_eger_v2`. Schrijfmappen: `research/track1_v2/h10_eger_v2/` en `.cache/research-track1/h10_eger_v2/`.

## Vraag

Verlaagt actieve vraagselectie gebruikersbelasting tegenover sterke dependency-aware vraagbaselines? Voegt gekalibreerde entropie iets toe boven distribution-free GBS of kostenbewuste symbolische selectie?

## Herstel evaluatie en export

Herbereken de oude gemiddelden: 2,06 vragen versus 2,78 formulierorde is 25,90% reductie; alfabetisch was 1,92. Corrigeer in eigen code de mismatch tussen `fixed_form`/`fixed_alpha` en geëxporteerde `fixed`-keys. Exports mogen ontbrekende metrics niet met 0 maskeren. Voeg tests toe die ruwe vragen-/kostentellers, alle baselineverschillen en aanbevelingstekst exact op elkaar aansluiten.

Verklaar de bron van elke kandidaatweight. Gebruik geen naam “calibrated” voor handgekozen gewichten. Een conformele set levert niet vanzelf een posterior. Toets uniform GBS, expliciet geleerde/held-out gekalibreerde kansen en kostenweging apart.

## Data en vergelijking

Gebruik bestaande geanonimiseerde lokale reviewsessies met onafhankelijke definitieve bindings waar beschikbaar. Splits op sessie, schema-/workflowfamilie en gebruiker/brontemplate. Bij counterfactual ontbrekende antwoorden mag je een simulator gebruiken met expliciete response-aannames; onderscheid dat van gemeten menselijke belasting.

Vergelijk formulierorde, alfabetische volgorde, sterke dependency-aware vaste volgorde, most-uncertain, GBS, gekalibreerde entropie en cost-aware VoI. Alle methoden kennen dezelfde constraints, kandidaatset, vraagkosten en budgetten. De oracle mag alleen de gestelde vraag beantwoorden en geen verborgen goldconfiguratie naar de selector lekken. Test coöperatieve, onzekere, inconsistente en antwoord-weigerende gebruikers.

## Metrics en criteria

Primaire analyse vergelijkt correcte oplossingsgraad en belasting gezamenlijk. Rapporteer alle sessies inclusief budgetoverschrijding, unresolved, verkeerde uitvoering en abstention. Alleen gemiddelde vragen over geslaagde sessies is selectiebias. Toon vragen/kosten per correct opgeloste taak en bij gelijke gewenste oplossingsgraad, plus verdelingen en gepaarde intervallen.

Claim A: minimaal 20% minder vooraf gewogen vraagbelasting dan de beste eenvoudige baseline bij niet-inferieure correcte oplossingsgraad binnen 2 procentpunt, 95%-interval passend bij beide criteria. Claim B: gekalibreerde entropie moet boven GBS een vooraf relevant effect halen: minimaal 10% minder belasting zonder kwaliteitsverlies. Kies die primaire vergelijking vooraf; wissel niet achteraf naar de zwakste formulierorde. Zonder echte sessie-/gebruiksdata blijft de claim over menselijke belasting INCONCLUSIVE, ook als simulatorwinst bestaat.

Meet vragen, user-costs en rekentijd afzonderlijk; simulatorgaranties zijn geen empirische productgaranties. Lees `research/track1/h10_eger/` en de ASK_USER-/reviewcontracten. Adviseer GBS of vaste dependency-aware volgorde als entropie geen meerwaarde geeft.
