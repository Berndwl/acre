# H11 v2 — chronologische distillatie met gecontroleerde gates

Voer deze onderzoeksopdracht uit. Lees en volg eerst `docs/research-track1/v2/COMMON.md`.

Track-ID: `h11_distill_v2`. Schrijfmappen: `research/track1_v2/h11_distill_v2/` en `.cache/research-track1/h11_distill_v2/`.

## Vraag

Vergroot geverifieerde lokale adaptatie de correcte autonome taakdekking boven retrieval en statische training bij gelijk selectief risico, supportbudget en namespacebeleid? Toets gating, supportselectie, replay en parameteradaptatie als afzonderlijke oorzaken.

## Echte chronologische uitvoering

Gebruik een bevroren lokaal teacher-/escalatielog met onafhankelijke semantische audit waar beschikbaar. Geen nieuwe cloudcalls. De docent doet voorstellen; readback bewijst uitvoering, niet juiste intentie. Een synthetische docent blijft een expliciete mechanismeproef zonder positief echt-distillatieverdict.

Implementeer predict-then-observe-then-update per event: voorspellen met alleen verleden, vervolgens teacher/review ontvangen met expliciete beschikbaarheidstijd, pas daarna updaten. Selecteer niet achteraf uit de volledige toekomstige stroom. Houd toekomstige correcties, kalibratie en tests buiten eerdere beslissingen. Meet adaptatie op latere sessies en nieuwe bronfamilies, plus legacytaken.

## Gates en baselines

Construeer afzonderlijke technische en semantische foutgevallen, waaronder semantisch correcte maar technisch onuitvoerbare acties en technisch geldige maar inhoudelijk verkeerde acties. De eerdere SemanticOnly/DualGate-sets waren identiek; controleer support-ID's expliciet. Als sets identiek zijn, mogen verschillen niet aan de gate worden toegeschreven.

Vergelijk NoGate, TechnicalOnly, SemanticOnly en DualGate met gepaarde seeds/initialisatie. Rapporteer zowel een gelijk totaal label-/reviewbudget als een gelijk aantal geaccepteerde trainingsvoorbeelden; een strengere gate krijgt niet gratis meer audits. Maak semantische validatorfouten expliciet in aparte stressproeven.

Vergelijk geen adaptatie, statische hertraining met hetzelfde verleden, sterke tenant-/field-scoped kNN en incrementele head. Alle routes delen dezelfde kandidaatlabels, guards en namespacefilters. Gebruik werkelijk gescheiden tenantweights of expliciete tenantcontext; test identieke queries met conflicterende tenantlabels en toegang tot opgeslagen voorbeelden. Lage tenantaccuracy alleen is geen bewijs van datalek.

Toets random versus uncertainty met dezelfde seeds en supportbudgetten. Ablateer replay met gepaarde initialisatie; meet vergeten in beide armen. Verwar meer confidence niet met meer correcte dekking.

## Metrics en criteria

Primaire metric: correcte autonome dekking bij maximaal 2% selectief risico met passende 95%-bovengrens. Vereis minimaal +5 procentpunt boven de beste baseline, gepaard 95%-interval boven 0, en legacyverlies niet groter dan 2 punt. Rapporteer studentfouten, exact overgenomen teacherfouten en geaccepteerde verkeerde trainingslabels apart.

Meet N=4/8/16/32/64 als vooraf bepaalde learning curve. “32 voorbeelden/3 seconden” is alleen een aparte voorwaardelijke toets: volledige voorbereiding, encoding, selectie, optimizerupdate en validatie meetellen; timing van alleen warme headtraining mag apart. Meet retrieval en head onder gelijke cachetoestand. Voeg exporttests toe: mock/ontbrekende data mag nooit SUPPORTED opleveren.

Lees `research/track1/h11_distill/`, review-/chatstorecontracten en beslisruntime. Rapporteer bij ontbrekende echte logs PARTIAL/INCONCLUSIVE en een exact vereist teacher-logcontract.
