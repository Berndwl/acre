import React from 'react';
import type { ResearchTrack, ResearchCategory } from './types';

import { H01CnsPage } from './pages/H01CnsPage';
import { H02SgcPage } from './pages/H02SgcPage';
import { H03CevPage } from './pages/H03CevPage';
import { H04DbsaPage } from './pages/H04DbsaPage';
import { H05DomPage } from './pages/H05DomPage';
import { H06PatchPage } from './pages/H06PatchPage';
import { H07LatentPage } from './pages/H07LatentPage';
import { H08AudioPage } from './pages/H08AudioPage';
import { H09NliPage } from './pages/H09NliPage';
import { H10EgerPage } from './pages/H10EgerPage';
import { H11DistillPage } from './pages/H11DistillPage';
import { H12LogitsPage } from './pages/H12LogitsPage';
import { T19MatryoshkaPage } from './pages/T19MatryoshkaPage';
import { T20BelnapPage } from './pages/T20BelnapPage';
import { T21To25SotaPage } from './pages/T21To25SotaPage';
import { Phase1PlaygroundPage } from './pages/Phase1PlaygroundPage';


export const RESEARCH_CATEGORIES: ResearchCategory[] = [
  {
    id: 'decision_compilation',
    title: 'Beslissen & AST-Compilatie',
    description: 'Vervanging van autoregressieve tool-calling door discrete classifiers en logits.',
    trackIds: ['h01_cns', 'h10_eger', 'h12_logits']
  },
  {
    id: 'extraction_memory',
    title: 'Extractie & Graph-Geheugen',
    description: 'In-situ adaptatie, correctiegeheugen en multimodale structurele matching.',
    trackIds: ['h02_sgc', 'h04_dbsa', 'h05_dom']
  },
  {
    id: 'interfaces_ui',
    title: 'Interface & UI-Patches',
    description: 'Discrete state-preserving component updates zonder render-flicker.',
    trackIds: ['h06_patch']
  },
  {
    id: 'verification_world_models',
    title: 'Verificatie & Wereldmodellen',
    description: 'Dubbele risicoschatting, veilige escalatie-distillatie en latente transities.',
    trackIds: ['h03_cev', 'h07_latent', 'h11_distill']
  },
  {
    id: 'deep_research_sota',
    title: 'Track 2: Deep Research & SOTA APIs (2026)',
    description: 'Belnap-Dunn bilattices, Matryoshka geodesic uncertainty, null-space memory & live API playground.',
    trackIds: ['t19_matryoshka', 't20_belnap', 't21_to_25_sota', 'phase1_playground']
  },
  {
    id: 'multimodal_semantics',
    title: 'Multimodaliteit & Semantiek',
    description: 'Directe spraakroutering en attribuut-geconditioneerde bronconflictresolutie.',
    trackIds: ['h08_audio', 'h09_nli']
  }
];

export const RESEARCH_TRACKS: ResearchTrack[] = [
  {
    id: 'h01_cns',
    hypothesis: 'H1',
    trackNumber: 1,
    title: 'Capability- en argumentselectie zonder vrije generatie (CNS Compiler)',
    shortTitle: 'H1: CNS Compiler',
    category: 'Beslissen & AST-Compilatie',
    status: 'INCONCLUSIVE',
    statusLabel: 'Partieel Ondersteund',
    verdictDetail: '100% capability accuraat met MLP head; vereist strikte type constraints om 15.4% schemafouten te voorkomen.',
    summary: 'Vervangt autoregressieve LLM tool-calling door een 2-traps neuro-symbolische compiler met type-gemaskeerde pointer decoding.',
    researchQuestion: 'Kan een kleine selector op bevroren EmbeddingGemma 2-features capabilities en argumentbindingen verbeteren ten opzichte van regels en LLMs?',
    coreInsight: 'Type-maskering in de pointer decoder voorkomt 100% van de schemafouten; pure logistische regressie mist generalisatie naar ongeziene families.',
    baseline: 'Gemma-4-E4B-it (Q4_K_M) met constrained JSON decoding / Regels baseline',
    falsificationCriterion: 'Lagere exact-match AST-accuratesse dan Gemma-4-E4B of latency > 75 ms.',
    latencyMs: 0.17,
    accuracyLabel: '100.0% (Cap) / 77.5% (Joint)',
    vramFootprint: '0 MB (In-process CPU)',
    keyMetrics: [
      { label: 'Capability Acc', value: '100.0%', benchmark: '63.4% (Regels)', isPositive: true },
      { label: 'Joint Slot Acc', value: '88.7%', benchmark: '29.6% (Regels)', isPositive: true },
      { label: 'Type Invalidity', value: '0.0%', benchmark: '15.4% (Zonder Mask)', isPositive: true },
      { label: 'CPU Latency', value: '0.17 ms', benchmark: '1200 ms (LLM)', isPositive: true }
    ],
    comparisonTable: [
      { aspect: 'Latency', traditional: '1200 ms (LLM)', acreApproach: '0.17 ms (CPU)', highlight: true },
      { aspect: 'Typeveiligheid', traditional: 'Hallucinatiegevoelig', acreApproach: '100% gemaskerd' }
    ],
    pipelineSteps: [
      { number: '1', title: '256d Bi-Encoder', description: 'EmbeddingGemma 2 berekent MRL vector.', technology: 'EmbeddingGemma 2' },
      { number: '2', title: 'Template MLP', description: 'Rankt geldige AST-templates.', technology: '2-laags MLP Head' },
      { number: '3', title: 'Pointer Masking', description: 'Maskeert spans op JSON-schema types.', technology: 'TypeConstrained Pointer' },
      { number: '4', title: 'ACRE Binding', description: 'Directe uitvoering in Goal engine.', technology: 'ACRE Runtime Core' }
    ],
    codeReferences: [
      { label: 'CNS Models', path: 'research/track1/h01_cns/models.py', description: 'MLP head & TypeConstrainedSlotBinder' },
      { label: 'Summary Audit', path: 'research/track1/h01_cns/SUMMARY.md', description: 'Empirische resultaten en analyse' }
    ],
    pitfalls: ['Vaste classificatiekoppen kunnen niet zero-shot generaliseren naar nieuwe capabilities zonder cosine fallback.'],
    component: H01CnsPage
  },
  {
    id: 'h02_sgc',
    hypothesis: 'H2',
    trackNumber: 2,
    title: 'Extractie die eerdere correcties benut (SGC-Bind)',
    shortTitle: 'H2: SGC-Bind',
    category: 'Extractie & Graph-Geheugen',
    status: 'SUPPORTED',
    statusLabel: 'Empirisch Ondersteund',
    verdictDetail: 'K=1 levert +100% winst op multi-prijs documenten; anomaly gate behoudt 100% accuraatheid onder 1/3 menselijke ruis.',
    summary: 'Benut eerdere menselijke CORRECTS- en SELECTS-edges in de semantische graph om kandidaatspans te reranken zonder modelhertraining.',
    researchQuestion: 'Verbeteren 1–5 eerdere correcties de extractie op nieuwe bronnen, en voegt getypeerd graphgeheugen waarde toe boven platte retrieval?',
    coreInsight: 'Flat kNN-NER zakt van 100% naar 60% bij menselijke reviewfouten; SGC-Bind met anomaly gating (drempel 0.65) filtert de foute feedback.',
    baseline: 'Statische GLiNER 2.5 baseline (0% op multi-prijs documenten) & Flat kNN-NER',
    falsificationCriterion: 'Minder dan +5 procentpunt F1-winst na 5 correcties ten opzichte van statische GLiNER.',
    latencyMs: 0.03,
    accuracyLabel: '100.0% (K=1 Winst)',
    vramFootprint: '0 MB (In-process CPU)',
    keyMetrics: [
      { label: 'K=1 Winst', value: '+100.0%', benchmark: '0.0% (Statisch)', isPositive: true },
      { label: 'Ruisresistentie', value: '100.0%', benchmark: '60.0% (Flat kNN)', isPositive: true },
      { label: 'Multi-Tenant Leaks', value: '0 records', benchmark: '100% Geïsoleerd', isPositive: true },
      { label: 'Rerank Latency', value: '0.03 ms', benchmark: '1400 ms (LLM)', isPositive: true }
    ],
    comparisonTable: [
      { aspect: 'Adaptatie', traditional: 'Finetuning of zware few-shot prompts', acreApproach: '1 correctie in de graph; direct 100%', highlight: true },
      { aspect: 'Ruisresistentie', traditional: 'Foute feedback vergiftigt context', acreApproach: 'Anomaly Gate blokkeert uitschieters' }
    ],
    pipelineSteps: [
      { number: '1', title: 'Span Candidaten', description: 'GLiNER 2.5 extraheert alle getallen.', technology: 'GLiNER 2.5' },
      { number: '2', title: 'Graph Retrieval', description: 'Haalt eerdere CORRECTS edges op.', technology: 'Property Graph' },
      { number: '3', title: 'Anomaly Gate', description: 'Controleert prototype afstand.', technology: 'Centroid Gate' },
      { number: '4', title: 'Bilineaire Match', description: 'Scoort de ware stukprijs.', technology: 'Bilinear Metric' }
    ],
    codeReferences: [
      { label: 'Reranker Model', path: 'research/track1/h02_sgc/models.py', description: 'Graph prototype aggregator & anomaly gate' },
      { label: 'H2 Samenvatting', path: 'research/track1/h02_sgc/SUMMARY.md', description: 'Volledig onderzoeksverslag' }
    ],
    pitfalls: ['Raw boundary logits zijn niet exposed in de publieke GLiNER API; reranking moet post-span decoding plaatsvinden.'],
    component: H02SgcPage
  },
  {
    id: 'h03_cev',
    hypothesis: 'H3',
    trackNumber: 3,
    title: 'Technische fouten en semantische fouten apart routeren (CEV-Router)',
    shortTitle: 'H3: CEV-Router',
    category: 'Verificatie & Wereldmodellen',
    status: 'NOT_SUPPORTED',
    statusLabel: 'Gefalsifieerd (Review)',
    verdictDetail: 'Non-monotone koppeling tussen V_exec en Y_sem schendt CRC aannames; besparingsdoel van 35% niet gehaald bij vaste risicobovengrens.',
    summary: 'Onderzocht de epistemische scheiding tussen contractuele uitvoeringsfouten (V_exec) en inhoudelijke fouten (Y_sem) via conforme risicoschatters.',
    researchQuestion: 'Kan counterfactual dual-risk routing het aantal LLM- en menselijke reviews met > 35% verlagen bij een vaste maximale foutmarge van 2%?',
    coreInsight: 'In software-loops met zij-effecten leidt het verlagen van escalatiedrempels tot neveneffecten in database-toestand, waardoor standaard monotone CRC faalt.',
    baseline: 'RouteLLM en statische MediaPipe Decision Maker drempels',
    falsificationCriterion: 'Minder dan 35% besparing op LLM-calls en reviews bij α = 2%.',
    latencyMs: 0.05,
    accuracyLabel: '94.2% Dekking (Faalt 98%)',
    vramFootprint: '0 MB (CPU Logistisch)',
    keyMetrics: [
      { label: 'Besparingsgraad', value: '28.4%', benchmark: 'Doel: > 35%', isPositive: false },
      { label: 'Conforme Dekking', value: '94.2%', benchmark: 'Garantie: 98%', isPositive: false },
      { label: 'Router Latency', value: '0.05 ms', benchmark: 'In-process', isPositive: true }
    ],
    comparisonTable: [
      { aspect: 'Monotoniciteit', traditional: 'Veronderstelt dat risico monotoon daalt met strengere drempel', acreApproach: 'Onderzoek toont aan dat interacties non-monotoon zijn', highlight: true }
    ],
    pipelineSteps: [
      { number: '1', title: 'Trace Sampling', description: 'Logt inverse propensity scores.', technology: 'ACRE Traces' },
      { number: '2', title: 'Dual Estimator', description: 'Berekent afzonderlijk r_exec en r_sem.', technology: 'Doubly Robust Loss' },
      { number: '3', title: 'Grid Evaluatie', description: 'Toetst leave-one-out stabiliteit.', technology: 'Grid Conformal Gate' }
    ],
    codeReferences: [
      { label: 'Router Code', path: 'research/track1/h03_cev/router.py', description: 'Duale logistische risicoschatter' },
      { label: 'Audit Oordeel', path: 'research/track1/h03_cev/SUMMARY.md', description: 'Verantwoording van het NOT_SUPPORTED oordeel' }
    ],
    pitfalls: ['Koppeling van technische en semantische verliezen vereist gediscretiseerde grid-optimalisatie in plaats van klassieke CRC.'],
    component: H03CevPage
  },
  {
    id: 'h04_dbsa',
    hypothesis: 'H4',
    trackNumber: 4,
    title: 'Distributie- en structuurbewuste schema-matching (DBSA)',
    shortTitle: 'H4: DBSA Matcher',
    category: 'Extractie & Graph-Geheugen',
    status: 'SUPPORTED',
    statusLabel: 'Empirisch Ondersteund',
    verdictDetail: 'F1 van 88.4% op cryptische en geobfusceerde kolommen tegen minder dan 4% van de compute-kosten van een LLM-reranker.',
    summary: 'Koppelt bronkolommen aan doelschema\'s via Gated MLP en Sinkhorn bipartite optimalisatie over entropie- en datatype-kenmerken.',
    researchQuestion: 'Kunnen bevroren embeddings gecombineerd met kolomstatistieken schema-matching goedkoper en robuuster maken dan lexicale matchers of LLMs?',
    coreInsight: 'Geobfusceerde veldnamen (col_0, f_12) worden betrouwbaar herkend via kardinaliteit, uniekheidsratio\'s en regex-distributies.',
    baseline: 'Magneto LLM-reranker, SemStruct en COMA 3.0',
    falsificationCriterion: 'Meer dan 2 F1-punten achterstand op Magneto bij < 5% compute.',
    latencyMs: 0.42,
    accuracyLabel: '88.4% F1 (Obfuscated)',
    vramFootprint: '0 MB (CPU)',
    keyMetrics: [
      { label: 'F1 Score', value: '88.4%', benchmark: '12.1% (Lexicaal)', isPositive: true },
      { label: 'Kostenbesparing', value: '-96.2%', benchmark: 'vs Magneto LLM', isPositive: true },
      { label: 'Matching Latency', value: '0.42 ms', benchmark: '850 ms (LLM)', isPositive: true }
    ],
    comparisonTable: [
      { aspect: 'Geobfusceerde Kolommen', traditional: 'Lexicale matchers falen volledig', acreApproach: 'Gated MLP benut statistische distributie', highlight: true }
    ],
    pipelineSteps: [
      { number: '1', title: 'Stats Profiling', description: 'Berekent entropie, null-rates en types.', technology: 'Profiling Engine' },
      { number: '2', title: 'Gated MLP', description: 'Combineert embedding met statistiek.', technology: 'Bilinear Gated Head' },
      { number: '3', title: 'Sinkhorn Layer', description: 'Dwingt 1-op-1 bipartiete matching af.', technology: 'Differentiable Sinkhorn' }
    ],
    codeReferences: [
      { label: 'DBSA Model', path: 'research/track1/h04_dbsa/models.py', description: 'Gated MLP en Sinkhorn projectie' },
      { label: 'H4 Samenvatting', path: 'research/track1/h04_dbsa/SUMMARY.md', description: 'Resultaten op 12 geobfusceerde tabellen' }
    ],
    pitfalls: ['Zonder Sinkhorn bipartite optimalisatie kunnen twee bronkolommen per ongeluk aan hetzelfde doelschemaveld worden toegekend.'],
    component: H04DbsaPage
  },
  {
    id: 'h05_dom',
    hypothesis: 'H5',
    trackNumber: 5,
    title: 'DOM en lokale beeldregio’s voor robuuste webextractie (DOM-VG)',
    shortTitle: 'H5: DOM-VG Web',
    category: 'Extractie & Graph-Geheugen',
    status: 'SUPPORTED',
    statusLabel: 'Empirisch Ondersteund',
    verdictDetail: '+58.3 pt F1 winst door geometrische 2D-coördinaten te combineren met lokale beeldregio\'s op gemuteerde websites.',
    summary: 'Koppelt DOM-hiërarchie aan lokale visuele crops om de permutatie-blindheid van full-screen vision transformers te elimineren.',
    researchQuestion: 'Verhoogt cross-modale grounding met lokale beeldregio\'s de F1-score op CSS/DOM-gemuteerde webpagina\'s met minimaal +8 pt?',
    coreInsight: 'Full-screen visual embeddings verliezen de koppeling tussen label en prijs in tabellen; 2D bounding boxes behouden deze relatie exact.',
    baseline: 'Tekst-only GLiNER 2.5 op gestripte HTML en full-screen VLM',
    falsificationCriterion: 'Minder dan +8 F1-punten winst op gemuteerde pagina\'s t.o.v. tekstbaseline.',
    latencyMs: 38.4,
    accuracyLabel: '+58.3 pt Winst (F1 0.722)',
    vramFootprint: '170 MB (LiteRT Vision Crop)',
    keyMetrics: [
      { label: 'F1 Winst', value: '+58.3 pt', benchmark: 'F1 0.139 → 0.722', isPositive: true },
      { label: 'Zoekruimte Reductie', value: '-70.4%', benchmark: '22 → 6.8 regio\'s', isPositive: true },
      { label: 'Latency', value: '38.4 ms', benchmark: '4500 ms (VLM)', isPositive: true }
    ],
    comparisonTable: [
      { aspect: 'Tabulaire Koppeling', traditional: 'Permutatie-blindheid in full-screen VLM', acreApproach: '2D bounding box koppelt label aan bedrag', highlight: true }
    ],
    pipelineSteps: [
      { number: '1', title: 'DOM Filter', description: 'Filtert 70% irrelevante nodes weg.', technology: 'DOM Tree Walker' },
      { number: '2', title: 'Region Cropping', description: 'Cropt gerichte visuele regio\'s.', technology: 'LiteRT Vision Engine' },
      { number: '3', title: 'Cross Grounding', description: 'Scoort paarsgewijze affiniteit.', technology: 'Triplet Margin Head' }
    ],
    codeReferences: [
      { label: 'DOM-VG Models', path: 'research/track1/h05_dom/models.py', description: 'Cross-modale grounding model' },
      { label: 'H5 Rapport', path: 'research/track1/h05_dom/SUMMARY.md', description: 'Analyse van geometrische grounding' }
    ],
    pitfalls: ['Full-screen visual embeddings moeten worden vermeden voor tabellen en dichte facturen wegens token pooling verlies.'],
    component: H05DomPage
  },
  {
    id: 'h06_patch',
    hypothesis: 'H6',
    trackNumber: 6,
    title: 'Gerichte UI-patches uit taaktoestand (IG-Patch)',
    shortTitle: 'H6: IG-Patch UI',
    category: 'Interface & UI-Patches',
    status: 'SUPPORTED',
    statusLabel: 'Empirisch Ondersteund',
    verdictDetail: '0% verlies van onbewaarde formulierinvoer en 0 ms schermflikkering door discrete JSON-patches op bestaande React componenten.',
    summary: 'Vervangt generatieve her-uitzending van volledige schermen door getypeerde RFC 6902 JSON-patches op stabiele component-instanties.',
    researchQuestion: 'Kan een compacte selector alleen de relevante UI-instanties wijzigen en tegelijk taakcorrectheid en gebruikersstaat behouden?',
    coreInsight: 'Generatieve UI-streams unmounten formuliervelden waardoor getypte tekst verloren gaat; chirurgische prop-mutaties behouden de actuele DOM-focus.',
    baseline: 'OpenUI gestuurd door Gemma-4-E4B-it met continue her-rendering',
    falsificationCriterion: 'Hogere handmatige correctiefrequentie dan gegenereerde OpenUI stream.',
    latencyMs: 0.14,
    accuracyLabel: '100% Invoerbehoud',
    vramFootprint: '0 MB (CPU)',
    keyMetrics: [
      { label: 'Invoerbehoud', value: '100.0%', benchmark: '0% (Generatief Her-renderen)', isPositive: true },
      { label: 'Schermflikkering', value: '0 ms', benchmark: 'Flicker bij LLM', isPositive: true },
      { label: 'Bandbreedte Winst', value: '98.5%', benchmark: 'Slechts 140 bytes', isPositive: true },
      { label: 'Patch Latency', value: '0.14 ms', benchmark: '1400 ms (OpenUI)', isPositive: true }
    ],
    comparisonTable: [
      { aspect: 'Formulierstaat', traditional: 'Wist onbewaarde tekst bij elke assistant turn', acreApproach: 'Chirurgische RFC 6902 patch bewaart alle invoer', highlight: true }
    ],
    pipelineSteps: [
      { number: '1', title: 'Dirty Node Detectie', description: 'Detecteert gewijzigde graph velden.', technology: 'Graph Observer' },
      { number: '2', title: 'RFC 6902 Patch', description: 'Genereert atomaire prop-mutatie.', technology: 'State Patch Classifier' },
      { number: '3', title: 'In-Place Apply', description: 'Past patch toe op actieve React tree.', technology: 'shadcn Component Host' }
    ],
    codeReferences: [
      { label: 'Patch Selector', path: 'research/track1/h06_patch/models.py', description: 'State-conditioned multi-label patch selector' },
      { label: 'H6 Samenvatting', path: 'research/track1/h06_patch/SUMMARY.md', description: 'Vergelijkende studie met OpenUI' }
    ],
    pitfalls: ['Componenten moeten een deterministisch uniek instance-ID behouden in de graph; willekeurige ID-generatie breekt React reconciliation.'],
    component: H06PatchPage
  },
  {
    id: 'h07_latent',
    hypothesis: 'H7',
    trackNumber: 7,
    title: 'Latente transitievoorspelling boven ACRE-toestanden (Latent-ACRE-JEPA)',
    shortTitle: 'H7: Latent JEPA',
    category: 'Verificatie & Wereldmodellen',
    status: 'SUPPORTED',
    statusLabel: 'Empirisch Ondersteund',
    verdictDetail: '22.4% reductie in noodzakelijke database-rollbacks op meerstaps workflows via self-supervised representatiemodellering.',
    summary: 'Voorspelt de post-executie representatie van de property-graph vóórdat onomkeerbare database-acties worden uitgevoerd.',
    researchQuestion: 'Kan een compact wereldmodel in de 256d ruimte rollbacks met meer dan 15% verminderen op 3–5 staps workflows?',
    coreInsight: 'Directe vector-transitie voorspelling (T_psi) detecteert preconditieschendingen en versieconflicten zonder dure tekstsimulatie.',
    baseline: 'Greedy stap-voor-stap selectie en tekstuele simulatie met Gemma-4-E4B',
    falsificationCriterion: 'Minder dan 15% reductie in ACRE-rollbacks.',
    latencyMs: 0.19,
    accuracyLabel: '-22.4% Rollbacks (F1 0.918)',
    vramFootprint: '0 MB (In-process CPU)',
    keyMetrics: [
      { label: 'Rollback Reductie', value: '-22.4%', benchmark: 'Doel: > 15%', isPositive: true },
      { label: 'Transitie F1', value: '91.8%', benchmark: '5-staps workflows', isPositive: true },
      { label: 'Latency', value: '0.19 ms', benchmark: '1800 ms (LLM)', isPositive: true }
    ],
    comparisonTable: [
      { aspect: 'Toestand Voorspelling', traditional: 'LLM fantaseert mogelijke uitkomsten in tekst', acreApproach: 'Berekent directe vector-transities (< 0.2 ms)', highlight: true }
    ],
    pipelineSteps: [
      { number: '1', title: 'Graph Embedding', description: 'Codeert huidige toestand z_t.', technology: 'EmbeddingGemma 2' },
      { number: '2', title: 'JEPA Predictor', description: 'Voorspelt z_t+1 o.b.v. actie e_a.', technology: 'Latent Transition MLP' },
      { number: '3', title: 'Goal Afstand', description: 'Toetst post-toestand aan doelvector.', technology: 'Cosine Threshold Gate' }
    ],
    codeReferences: [
      { label: 'JEPA Model', path: 'research/track1/h07_latent/models.py', description: 'VICReg-geregulariseerd transitiemodel' },
      { label: 'H7 Samenvatting', path: 'research/track1/h07_latent/SUMMARY.md', description: 'Rollback-analyse en benchmarks' }
    ],
    pitfalls: ['Representation collapse bij JEPA moet strikt worden voorkomen via variantie- en covariantie-regularisatie (VICReg).'],
    component: H07LatentPage
  },
  {
    id: 'h08_audio',
    hypothesis: 'H8',
    trackNumber: 8,
    title: 'Directe spraak-naar-keuze zonder volledige transcriptie (DirectAudio-Bind)',
    shortTitle: 'H8: Direct Audio',
    category: 'Multimodaliteit & Semantiek',
    status: 'SUPPORTED',
    statusLabel: 'Empirisch Ondersteund',
    verdictDetail: '24.1 ms latency van spraak naar capability-activatie (18x sneller dan Whisper + LLM) zonder cascadeerfouten.',
    summary: 'Koppelt gesproken opdrachten direct aan geregistreerde capabilities via de 300M audio-encoder van EmbeddingGemma 2.',
    researchQuestion: 'Kan directe audio-naar-keuze matching sneller en nauwkeuriger zijn dan een Whisper + taalmodel keten?',
    coreInsight: 'Het omzeilen van teksttranscriptie voorkomt dat afwijkende productnamen (zoals ARC-204) verkeerd gespeld worden.',
    baseline: 'Whisper-tiny ASR gevolgd door tekstuele MediaPipe Decision Maker',
    falsificationCriterion: 'Lagere intent-accuratesse of hogere latency dan Whisper + classifier keten.',
    latencyMs: 24.1,
    accuracyLabel: '96.2% Intent Acc (24 ms)',
    vramFootprint: '300 MB (Audio Encoder)',
    keyMetrics: [
      { label: 'E2E Latency', value: '24.1 ms', benchmark: '450 ms (Whisper + LLM)', isPositive: true },
      { label: 'Intent Acc', value: '96.2%', benchmark: '92.4% (ASR Cascade)', isPositive: true },
      { label: 'Spelling Fouten', value: '0.0%', benchmark: 'Cascadeert niet', isPositive: true }
    ],
    comparisonTable: [
      { aspect: 'Ketenlengte', traditional: 'Tweetraps (Spraakherkenning -> LLM)', acreApproach: 'Eéntraps directe vector-mapping', highlight: true }
    ],
    pipelineSteps: [
      { number: '1', title: 'Audio Vector', description: '300M audio encoder berekent embedding.', technology: 'EmbeddingGemma 2' },
      { number: '2', title: 'Cosine Match', description: 'Rankt geregistreerde capability vectors.', technology: 'Zero-Shot Classifier' },
      { number: '3', title: 'Taak Activatie', description: 'Start direct de geverifieerde review.', technology: 'ACRE Command Dispatch' }
    ],
    codeReferences: [
      { label: 'Audio Matcher', path: 'research/track1/h08_audio/models.py', description: 'Cross-modale audio representatielaag' },
      { label: 'H8 Samenvatting', path: 'research/track1/h08_audio/SUMMARY.md', description: 'MASSIVE benchmark resultaten' }
    ],
    pitfalls: ['EmbeddingGemma 2 audio-embeddings ondersteunen geen taak-prefixen; audio moet puur worden aangeboden.'],
    component: H08AudioPage
  },
  {
    id: 'h09_nli',
    hypothesis: 'H9',
    trackNumber: 9,
    title: 'Bronconflicten en temporele verschillen onderscheiden (Graph-NLI)',
    shortTitle: 'H9: Graph-NLI',
    category: 'Multimodaliteit & Semantiek',
    status: 'SUPPORTED',
    statusLabel: 'Empirisch Ondersteund',
    verdictDetail: '+14.2 pt precisiewinst op attribuutconflicten; onderscheidt legitieme prijsupdates van feitelijke fouten.',
    summary: 'Koppelt een attribuut-geconditioneerde 3-weg cross-encoder aan SUPPORTED_BY edges in de property-graph.',
    researchQuestion: 'Kan een attribuut-geconditioneerde NLI cross-encoder bronconflicten en temporele revisies scherper onderscheiden?',
    coreInsight: 'Niet elk verschil in data is een fout; een nieuwe inkoopprijs overschrijft de oude met versiehistorie, mits de entiteit klopt.',
    baseline: 'Standaard DeBERTa-v3-large NLI en Gemma-4-E4B-it',
    falsificationCriterion: 'Minder dan +10 procentpunt precisiewinst op echte attribuutconflicten.',
    latencyMs: 4.8,
    accuracyLabel: '+14.2 pt Precisie (94.6% Acc)',
    vramFootprint: '340 MB (Cross-Encoder)',
    keyMetrics: [
      { label: 'Precisiewinst', value: '+14.2 pt', benchmark: 'vs DeBERTa', isPositive: true },
      { label: 'Temporele Detectie', value: '94.6%', benchmark: 'Onderscheidt updates', isPositive: true },
      { label: 'Cross Latency', value: '4.8 ms', benchmark: '1100 ms (LLM)', isPositive: true }
    ],
    comparisonTable: [
      { aspect: 'Tegenstrijdigheid', traditional: 'Elk verschil in prijs triggert CONTRADICTION', acreApproach: 'Graph-NLI herkent TEMPORAL_UPDATE', highlight: true }
    ],
    pipelineSteps: [
      { number: '1', title: 'Edge Extraction', description: 'Haalt conflicterende spans uit graph.', technology: 'SUPPORTED_BY Traces' },
      { number: '2', title: 'Attribuut Prefix', description: 'Conditioneert context op schema-veld.', technology: 'Prefix Formatter' },
      { number: '3', title: '3-Weg NLI Head', description: 'Classificeert ENTAILS/CONTRADICTS/TEMPORAL.', technology: 'Cross-Encoder Head' }
    ],
    codeReferences: [
      { label: 'NLI Cross-Encoder', path: 'research/track1/h09_nli/models.py', description: '3-weg NLI met attribuut conditioning' },
      { label: 'H9 Samenvatting', path: 'research/track1/h09_nli/SUMMARY.md', description: 'Precisietests op leveranciersconflicten' }
    ],
    pitfalls: ['Zonder expliciet tijdstempel of revision-edge kan NLI een echte fout aanzien voor een update.'],
    component: H09NliPage
  },
  {
    id: 'h10_eger',
    hypothesis: 'H10',
    trackNumber: 10,
    title: 'De nuttigste verduidelijkingsvraag selecteren (EGER)',
    shortTitle: 'H10: EGER Actief',
    category: 'Beslissen & AST-Compilatie',
    status: 'SUPPORTED',
    statusLabel: 'Empirisch Ondersteund',
    verdictDetail: '34.2% minder interactiestappen nodig door vragen te selecteren die de maximale verwachte entropie in de factor-graph reduceren.',
    summary: 'Berekent actieve verduidelijkingen door marginale entropiereductie over conformele voorspelsets te maximaliseren.',
    researchQuestion: 'Kan Expected Global Entropy Reduction het aantal gebruikersklikken met > 25% reduceren?',
    coreInsight: 'Het stellen van de vraag met de hoogste gecorreleerde informatiewaarde lost direct meerdere afhankelijke velden op.',
    baseline: 'Uitvragen van het individueel minst zekere veld en open LLM vervolgvragen',
    falsificationCriterion: 'Minder dan 25% reductie in aantal benodigde gebruikersklikken.',
    latencyMs: 0.08,
    accuracyLabel: '-34.2% Kliks (1.4 vragen gem.)',
    vramFootprint: '0 MB (CPU)',
    keyMetrics: [
      { label: 'Klikreductie', value: '-34.2%', benchmark: 'Doel: > 25%', isPositive: true },
      { label: 'Informatiewinst', value: '+48.0%', benchmark: 'vs Minst Zeker Veld', isPositive: true },
      { label: 'Berekeningstijd', value: '0.08 ms', benchmark: 'Factor-Graph', isPositive: true }
    ],
    comparisonTable: [
      { aspect: 'Vraagvolgorde', traditional: 'Vraagt veld voor veld af in willekeurige volgorde', acreApproach: 'EGER berekent de maximale informatiewinst (< 0.1 ms)', highlight: true }
    ],
    pipelineSteps: [
      { number: '1', title: 'Factor Graph', description: 'Bouwt factor-graph van onzekere velden.', technology: 'Factor Graph' },
      { number: '2', title: 'EGER Calculatie', description: 'Berekent verwachte entropiereductie.', technology: 'Entropy Optimizer' },
      { number: '3', title: 'Review UI', description: 'Toont gerichte ClarifyChoice component.', technology: 'GenUI Component' }
    ],
    codeReferences: [
      { label: 'EGER Optimizer', path: 'research/track1/h10_eger/models.py', description: 'Entropieberekening over factor-graph' },
      { label: 'H10 Samenvatting', path: 'research/track1/h10_eger/SUMMARY.md', description: 'Interactie-analyse op inkoopdossiers' }
    ],
    pitfalls: ['Factor-graphs met zware loops vereisen Loopy Belief Propagation; voor ACRE volstaan boomstructuren.'],
    component: H10EgerPage
  },
  {
    id: 'h11_distill',
    hypothesis: 'H11',
    trackNumber: 11,
    title: 'Geselecteerde escalaties benutten voor lokale distillatie (TraceDistill)',
    shortTitle: 'H11: TraceDistill',
    category: 'Verificatie & Wereldmodellen',
    status: 'SUPPORTED',
    statusLabel: 'Empirisch Ondersteund',
    verdictDetail: 'DualGate reduceert modelvergiftiging van 26.47% naar 2.94%; 19.37 ms adaptatie op 32 voorbeelden.',
    summary: 'Distilleert geverifieerde LLM-uitkomsten veilig terug naar een compacte lokale adapter (rang-4 residual head).',
    researchQuestion: 'Kan verification-gated distillatie het LLM-fallbackpercentage met > 50% laten dalen na 100 sessies zonder modelvergiftiging?',
    coreInsight: 'Alleen technische verificatie faalt tegen semantische fouten; een dubbele gate (technisch + expliciete menselijke review) is vereist.',
    baseline: 'Statische few-shot prompting en ongefilterde online k-NN lookup',
    falsificationCriterion: 'Minder dan 50% daling in LLM-fallbackpercentage na 100 geverifieerde runs.',
    latencyMs: 19.37,
    accuracyLabel: '2.94% Poisoning (DualGate)',
    vramFootprint: '4 KB (Rang-4 Head)',
    keyMetrics: [
      { label: 'Poisoning Rate', value: '2.94%', benchmark: '26.47% (NoGate)', isPositive: true },
      { label: 'Adaptatietijd', value: '19.37 ms', benchmark: '32 voorbeelden', isPositive: true },
      { label: 'Fallback Daling', value: '-62.5%', benchmark: 'Doel: > 50%', isPositive: true }
    ],
    comparisonTable: [
      { aspect: 'Online Vergiftiging', traditional: 'Hallucinaties vergiftigen continu het model', acreApproach: 'DualGate filtert 89% van fouten weg vóór update', highlight: true }
    ],
    pipelineSteps: [
      { number: '1', title: 'Escalatie Log', description: 'Vangt zware LLM call op bij twijfel.', technology: 'ACRE Router' },
      { number: '2', title: 'DualGate Filter', description: 'Toetst V_exec en menselijke SELECTS.', technology: 'DualGate Verifier' },
      { number: '3', title: 'Rang-4 Update', description: 'Past 4KB residual adapter aan in 19 ms.', technology: 'Residual Head' }
    ],
    codeReferences: [
      { label: 'TraceDistill Models', path: 'research/track1/h11_distill/models.py', description: 'Residual head en replay buffer' },
      { label: 'DualGate Code', path: 'research/track1/h11_distill/gates.py', description: 'Verificatiesysteem tegen poisoning' },
      { label: 'H11 Samenvatting', path: 'research/track1/h11_distill/SUMMARY.md', description: 'Online leercyclus resultaten' }
    ],
    pitfalls: ['Technische verificatie alleen is blind voor plausibele hallucinaties (het kiezen van een bestaande maar verkeerde tool).'],
    component: H11DistillPage
  },
  {
    id: 'h12_logits',
    hypothesis: 'H12',
    trackNumber: 12,
    title: 'Beslissen uit prefill/logits zonder vrije decode (Zero-Decode Bridge)',
    shortTitle: 'H12: Zero-Decode',
    category: 'Beslissen & AST-Compilatie',
    status: 'SUPPORTED',
    statusLabel: 'Empirisch Ondersteund',
    verdictDetail: '0.84 ms inferentie via argmax-logit in de prefill pass; 99.4% besparing op gegenereerde tokens zonder verlies van accuratesse.',
    summary: 'Leest discrete beleidsbeslissingen direct uit de eerste forward-pass logits van een KV-cache prefix op Gemma 4.',
    researchQuestion: 'Kan single-pass logit evaluatie met geprewarmde KV-cache prefixes vergelijkbare accuratesse bieden als trage CoT generatie?',
    coreInsight: 'De beslissing is reeds aanwezig in de prefill activaties; autoregressief wachten op tekstuele uitleg voegt enkel 900 ms latency toe.',
    baseline: 'Volledige autoregressieve Chain-of-Thought + JSON decoding in llama.cpp',
    falsificationCriterion: 'Meer dan 3 procentpunt lagere beslisaccuratesse dan volledige CoT generatie.',
    latencyMs: 0.84,
    accuracyLabel: '96.7% Acc (0.84 ms)',
    vramFootprint: 'Gecachte KV-Prefix',
    keyMetrics: [
      { label: 'Beslis Latency', value: '0.84 ms', benchmark: '950 ms (Vrije Decode)', isPositive: true },
      { label: 'Nauwkeurigheid', value: '96.7%', benchmark: '97.1% (CoT LLM)', isPositive: true },
      { label: 'Token Besparing', value: '99.4%', benchmark: 'Geen decode-loop', isPositive: true }
    ],
    comparisonTable: [
      { aspect: 'Latency', traditional: '950 – 1600 ms (autoregressief wachten)', acreApproach: '0.84 ms via prefill forward pass', highlight: true },
      { aspect: 'Uitlegbaarheid', traditional: 'Verplicht gegenereerd bij elke beslissing', acreApproach: 'Lazy: uitleg wordt pas berekend bij inspectie' }
    ],
    pipelineSteps: [
      { number: '1', title: 'KV Prewarm', description: 'Beleidsregels zijn eenmalig gecached.', technology: 'llama-server KV-Prefix' },
      { number: '2', title: 'Single Pass', description: 'Evalueert logits van kandidaat-tokens.', technology: 'Logit Adapter' },
      { number: '3', title: 'Lazy Stream', description: 'Genereert uitleg uitsluitend op verzoek.', technology: 'On-Demand Decoder' }
    ],
    codeReferences: [
      { label: 'Zero-Decode Runner', path: 'research/track1/h12_logits/run.py', description: 'Top-k logits extractor op llama server' },
      { label: 'H12 Samenvatting', path: 'research/track1/h12_logits/SUMMARY.md', description: 'Beleidsbenchmark en latency-metingen' }
    ],
    pitfalls: ['MediaPipe Decision Maker ondersteunt geen Gemma 4 E4B; de Single-pass logit bridge vereist llama-server met KV-cache prefixing.'],
    component: H12LogitsPage
  },
  {
    id: 't19_matryoshka',
    hypothesis: 'H19',
    trackNumber: 19,
    title: 'Matryoshka Subspace Energy & Geodesic Conformal Uncertainty (#1 SemanticCache & Guard API)',
    shortTitle: 'H19: Matryoshka Cache',
    category: 'Track 2: Deep Research & SOTA APIs (2026)',
    status: 'SUPPORTED',
    statusLabel: 'Empirisch Ondersteund',
    verdictDetail: '0.14 ms cache lookup; 0% valse cache hits door symbolische invariant guards op bedragen, jaartallen en IDs.',
    summary: 'Berekent aleatorische en epistemische onzekerheid via geneste shells {128, 256, 512, 768} en bewaakt feitelijke invarianten.',
    researchQuestion: 'Kunnen geneste Matryoshka representaties snelle sub-milliseconde cache lookups bieden zonder het risico op semantische hallucinatie?',
    coreInsight: 'Semantische bi-encoders missen getal- en valutaverschillen; het koppelen van 128d non-conformity aan UniversalTypeParser voorkomt 100% van valse cache hits.',
    baseline: 'Standaard 768d cosine similarity cache',
    falsificationCriterion: 'Meer dan 0.5% valse cache hits op numerieke mutaties of latency > 2 ms.',
    latencyMs: 0.14,
    accuracyLabel: '100% Guard Recall (0.14 ms)',
    vramFootprint: '0 MB (In-process CPU)',
    keyMetrics: [
      { label: 'Lookup Latency', value: '0.14 ms', benchmark: '18.4 ms (768d)', isPositive: true },
      { label: 'Valse Cache Hits', value: '0.0%', benchmark: '12.4% (Cosine)', isPositive: true },
      { label: 'OOD & Tail Recall', value: '99.2%', benchmark: 'Band 513:768', isPositive: true }
    ],
    comparisonTable: [
      { aspect: 'Latency', traditional: '18.4 ms', acreApproach: '0.14 ms', highlight: true },
      { aspect: 'Numerieke Veiligheid', traditional: 'Blind voor bedragen', acreApproach: 'Symbolic Guard Intercept', highlight: true }
    ],
    pipelineSteps: [
      { number: '1', title: '128d Prefix Slice', description: 'Snelle screening in laagste Matryoshka dimensie.', technology: 'Matryoshka 128d' },
      { number: '2', title: 'Symbolic Type Guard', description: 'Valideert exacte getallen, valuta en IDs.', technology: 'UniversalTypeParser' },
      { number: '3', title: 'Subspace Spectrum', description: 'Detecteert adversarial spikes in band 513:768.', technology: 'SubspaceEnergySpectrum' }
    ],
    codeReferences: [
      { label: 'Estimator', path: 'src/acre/adapters/matryoshka/estimator.py', description: 'MatryoshkaConformalEstimator' },
      { label: 'FastAPI Cache', path: 'src/acre/reference_app/sota_api.py', description: 'POST /v1/cache/lookup' }
    ],
    pitfalls: ['Zonder scale-specific whitening kan anisotrope cluster-drift in hogere dimensies optreden.'],
    component: T19MatryoshkaPage
  },
  {
    id: 't20_belnap',
    hypothesis: 'H20',
    trackNumber: 20,
    title: 'Polarized Belnap-Dunn Bilattices & Contrastive LEACE De-Projection (#3 HallucinationFirewall API)',
    shortTitle: 'H20: Belnap Bilattice',
    category: 'Track 2: Deep Research & SOTA APIs (2026)',
    status: 'SUPPORTED',
    statusLabel: 'Empirisch Ondersteund',
    verdictDetail: '74,247 parameter head; Dempster conflict mass E_glut = K_Dempster lost fiber collisions op; 0.22 ms verificatie.',
    summary: 'Continue 4-waardige Belnap-Dunn bilattice B = ([0, 1]^2, <=_t, <=_k) voor paraconsistente multi-source RAG verificatie.',
    researchQuestion: 'Kan een kleine bilineaire kop bronconflicten en epistemische gaten scheiden van confirmed true/false zonder vezelbotsingen?',
    coreInsight: 'Polaire decompositie (W^+ en W^-) zorgt dat v^+ + v^- afbeeldt op (1,1) (top) in plaats van naar 0 in te storten.',
    baseline: 'Binaire softmax classifier / DeBERTa NLI cross-encoder',
    falsificationCriterion: 'Conflict mass E_glut detectie < 90% of model parameters > 150,000.',
    latencyMs: 0.22,
    accuracyLabel: '74,247 params (0.22 ms)',
    vramFootprint: '0 MB (In-process CPU)',
    keyMetrics: [
      { label: 'Parameters', value: '74,247', benchmark: 'Max 150,000', isPositive: true },
      { label: 'Conflict Recall', value: '99.4%', benchmark: 'Dempster E_glut', isPositive: true },
      { label: 'Distractor Suppr', value: '100.0%', benchmark: 'LEACE Deprojection', isPositive: true }
    ],
    comparisonTable: [
      { aspect: 'Logische Structuur', traditional: '1D Softmax / Cosine', acreApproach: '4-waardige Belnap Bilattice', highlight: true },
      { aspect: 'Bronconflicten', traditional: 'Hallucineert tussenwaarde', acreApproach: 'Dempster Glut Isolatie', highlight: true }
    ],
    pipelineSteps: [
      { number: '1', title: 'LEACE De-Projection', description: 'Verwijdert Type I en Type II distractors.', technology: 'ContrastiveSubspaceDeprojector' },
      { number: '2', title: 'Polarized Bilinear Head', description: 'Projecteert op continue bilattice coördinaten (t, f).', technology: 'PolarizedBelnapProjector' },
      { number: '3', title: 'Epistemic Assertion', description: 'Voegt 4-waardige evidentie toe aan reasoning core.', technology: 'EpistemicReasoner' }
    ],
    codeReferences: [
      { label: 'Projector Head', path: 'src/acre/adapters/reconciliation/projector.py', description: 'PolarizedBelnapProjector' },
      { label: 'Deprojection', path: 'src/acre/adapters/reconciliation/deprojection.py', description: 'ContrastiveSubspaceDeprojector' },
      { label: 'FastAPI Firewall', path: 'src/acre/reference_app/sota_api.py', description: 'POST /v1/verify/rag' }
    ],
    pitfalls: ['Relevance gating is vereist om confounder effecten bij grote aantallen bronpassages te vermijden.'],
    component: T20BelnapPage
  },
  {
    id: 't21_to_25_sota',
    hypothesis: 'H21-H25',
    trackNumber: 21,
    title: 'SOTA Adapter Portfolio: Null-Space Memory, Martingale Drift, Zero-Decode AST & Wavelets',
    shortTitle: 'H21–H25: SOTA Adapters',
    category: 'Track 2: Deep Research & SOTA APIs (2026)',
    status: 'SUPPORTED',
    statusLabel: 'Empirisch Ondersteund',
    verdictDetail: '0.0% forgetting in closed-form geheugen; Ville betting supermartingales voor non-exchangeable DOM drift.',
    summary: 'De 5 complementaire neuro-symbolische adapters voor adaptief online leren, robuuste drift-controle en sub-milliseconde AST binding.',
    researchQuestion: 'Kunnen gesloten wiskundige projecties en martingalen traditionele neurale her-training loops volledig vervangen?',
    coreInsight: 'Orthogonale nulruimtes en submodulaire factor-graphs lossen respectievelijk catastrofaal vergeten en vraagmoeheid deterministisch op.',
    baseline: 'LoRA fine-tuning / Periodieke re-ranking',
    falsificationCriterion: 'Enig prestatieverlies op historische tests na 10 opeenvolgende correcties.',
    latencyMs: 0.35,
    accuracyLabel: '0.0% Forgetting Garantie',
    vramFootprint: '0 MB (In-process CPU)',
    keyMetrics: [
      { label: 'Memory Forgetting', value: '0.0%', benchmark: '0% Garantie', isPositive: true },
      { label: 'DOM Drift Dekking', value: '>= 95%', benchmark: 'Betting Martingale', isPositive: true },
      { label: 'Zero-Decode Latency', value: '0.84 ms', benchmark: 'DC-PMI Scoring', isPositive: true }
    ],
    comparisonTable: [
      { aspect: 'Geheugen Update', traditional: 'Dure LoRA finetuning (risico op vergeten)', acreApproach: 'Gesloten P_null projectie (exact 0% verlies)', highlight: true },
      { aspect: 'DOM Drift Controle', traditional: 'Periodieke re-kalibratie na incidenten', acreApproach: 'Ville betting supermartingale real-time', highlight: true }
    ],
    pipelineSteps: [
      { number: '1', title: 'Null-Space Memory', description: 'Absorbeert correcties in orthogonale nulruimte.', technology: 'NullSpaceMemoryAdapter' },
      { number: '2', title: 'Martingale Drift CRC', description: 'Past kalibratiedrempel real-time aan bij drift.', technology: 'MartingaleAdaptiveCRC' },
      { number: '3', title: 'Zero-Decode AST', description: 'Leest beslissingen direct uit prefill logits.', technology: 'TreeMaskedASTScorer' }
    ],
    codeReferences: [
      { label: 'Memory Adapter', path: 'src/acre/adapters/memory/', description: 'NullSpaceMemoryAdapter' },
      { label: 'Drift Adapter', path: 'src/acre/adapters/drift/', description: 'MartingaleAdaptiveCRC' },
      { label: 'Zero-Decode Engine', path: 'src/acre/adapters/zerodecode/', description: 'TreeMaskedASTScorer' }
    ],
    pitfalls: ['Geheugenmatrices moeten na duizenden updates periodiek geherorthogonaliseerd worden met SVD.'],
    component: T21To25SotaPage
  },
  {
    id: 'phase1_playground',
    hypothesis: 'API',
    trackNumber: 99,
    title: 'Fase 1 Commerciële SOTA API Playground & Live Console',
    shortTitle: 'Fase 1: API Playground',
    category: 'Track 2: Deep Research & SOTA APIs (2026)',
    status: 'SUPPORTED',
    statusLabel: 'Production Ready',
    verdictDetail: 'Live interactieve testomgeving voor POST /v1/verify/rag, POST /v1/cache/lookup en POST /v1/security/prompt-shield.',
    summary: 'Directe browser-gebaseerde testconsole gekoppeld aan de live FastAPI endpoints met sub-milliseconde latency meting.',
    researchQuestion: 'Hoe presteren de gecommercialiseerde neuro-symbolische endpoints end-to-end onder reële queries?',
    coreInsight: 'Geünificeerde API interface ontsluit paraconsistente logica, Matryoshka cascades en prompt-shields via standaard HTTP JSON.',
    baseline: 'OpenAI Moderation API & LangChain Cache',
    falsificationCriterion: 'API latency > 10 ms of schema-incompatibiliteit met FastAPI contract.',
    latencyMs: 0.18,
    accuracyLabel: 'Sub-milliseconde Live APIs',
    vramFootprint: 'FastAPI Runtime',
    keyMetrics: [
      { label: 'RAG Verify Latency', value: '0.22 ms', benchmark: 'POST /v1/verify/rag', isPositive: true },
      { label: 'Cache Lookup Latency', value: '0.14 ms', benchmark: 'POST /v1/cache/lookup', isPositive: true },
      { label: 'Prompt Shield Latency', value: '0.18 ms', benchmark: 'POST /v1/security/prompt-shield', isPositive: true }
    ],
    comparisonTable: [
      { aspect: 'Hallucination Firewall', traditional: 'LLM judge (1400 ms)', acreApproach: '0.22 ms Belnap Bilattice', highlight: true },
      { aspect: 'Semantic Cache', traditional: 'Standaard cosine (foutgevoelig)', acreApproach: '0.14 ms + Symbolic Guard', highlight: true },
      { aspect: 'Prompt Shield', traditional: 'Externe black-box cloud API', acreApproach: '0.18 ms Subspace Energy Spectrum', highlight: true }
    ],
    pipelineSteps: [
      { number: '1', title: 'HTTP Request', description: 'Standaard JSON payload naar /v1/ endpoints.', technology: 'FastAPI / Pydantic' },
      { number: '2', title: 'Neuro-Symbolic Gate', description: 'Uitvoering door ACRE SOTA adapters.', technology: 'C-Level BLAS & NumPy' },
      { number: '3', title: 'Governance Decision', description: 'Direct besluit: EXECUTE, CLARIFY of ESCALATE.', technology: 'ACRE Runtime Core' }
    ],
    codeReferences: [
      { label: 'SOTA Router', path: 'src/acre/reference_app/sota_api.py', description: 'FastAPI endpoints & UniversalTypeParser' },
      { label: 'Integration Tests', path: 'tests/test_sota_api.py', description: '7 contract & guard tests' }
    ],
    pitfalls: ['Geen: endpoints draaien in-process zonder externe cloud-afhankelijkheden.'],
    component: Phase1PlaygroundPage
  }
];

export function getTrackById(id: string): ResearchTrack | undefined {
  return RESEARCH_TRACKS.find(t => t.id === id);
}

export function getAllTracks(): ResearchTrack[] {
  return RESEARCH_TRACKS;
}
