# H8 v2 — echte audio, geen antwoordgeconditioneerde simulatie

Voer deze onderzoeksopdracht uit. Lees en volg eerst `docs/research-track1/v2/COMMON.md`.

Track-ID: `h08_audio_v2`. Schrijfmappen: `research/track1_v2/h08_audio_v2/` en `.cache/research-track1/h08_audio_v2/`.

## Vraag

Kan een werkelijk beschikbare audio-naar-tekst-embeddingroute korte spraak direct naar een eindige capability-/enumset routeren met voldoende kwaliteit en lagere end-to-end latency dan een echte ASR-pijplijn? Exacte getallen/namen zijn een aparte extractietaak.

## Harde uitvoerbaarheidspoort

Inspecteer de lokale modelassets en officiële processor-/inference-API. Bewijs met een kleine lokale waveform dat de beoogde audio-encoder daadwerkelijk wordt aangeroepen. De predict-signatuur krijgt alleen waveform, sample rate, toegestane context en kandidaatset. Geen transcript, target_capability, target_enum, gold exact-flag of labelmetadata. Maak dat onmogelijk via aparte dataclasses voor inference en evaluator.

Controleer de oude targetinitialisatie: 18 gedeclareerde keys hadden slechts 6 vectors. Elke toegestane kandidaat moet exact één geldige representatie hebben. Test goldmetadata-invariantie, waveformgevoeligheid, stilte/OOD, sample-rateconversie en negatieminimaalparen. Het aanpassen van een goldlabel bij dezelfde audio mag de voorspelling niet veranderen.

Ontbreekt de echte audiobackend of ontbreken bruikbare opnames: lever contracten, tests, een asset-/databehoefte en PARTIAL/INCONCLUSIVE. Maak geen pseudo-audioresultaat uit goldvectoren, transcriptcorrupties, sinustonen of vaste modeltijden. TTS-data kunnen een expliciete pilot zijn, maar bewijzen geen menselijk spraakgebruik.

## Data en methoden

Gebruik toegestane echte spraak met onafhankelijke intent-/enumlabels, NL/EN, meerdere sprekers, negaties, jargon, numerieke argumenten en OOD. Splits op spreker, opnamesessie en instructietemplate; alle ruisvarianten van een opname blijven samen. Definieer ruisbron, mengprocedure en SNR. Geen gold- of transcriptinformatie naar de directe route.

Vergelijk directe audio-embedding, echte lokale ASR+sterke lexicale router en dezelfde ASR+tekstembedding/kleine head. Context en kandidaatsets zijn gelijk. Voor vrije argumenten escaleert elke route naar dezelfde beschikbare extractor of abstention; geef niet één route een goldflag. Score afzonderlijk correcte routing en volledig correcte argumenten.

## Meting en criteria

Rapporteer balanced intent-/enumaccuracy, volledige taakaccuracy, selective risk/coverage, negatie- en numeriekstrata, en OOD-abstention. Meet audio-preprocessing, echte encoder/ASR, routing en eventuele extractie; noteer real-time factor en p95 naast cold start.

Primaire claim: kwaliteit binnen 3 procentpunt van de beste echte ASR-baseline met een gepaard 95%-interval dat de non-inferioriteitsmarge respecteert, én minimaal 25% lagere volledige p95 voor gesloten-keuzetaken. Negaties mogen niet meer dan 3 punt slechter worden en selectief risico moet bij dezelfde gekozen grens worden vergeleken. Exacte-vrije-extractieclaims vereisen eigen bewijs. Een ontbrekende echte route is geen negatief modelresultaat.

Lees `research/track1/h08_audio/` als foutdiagnose, niet als modelbaseline. Eindig met een echte reproduceerbare audioproef of een concreet ontbrekend asset-/datacontract.
