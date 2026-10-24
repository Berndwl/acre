"""Package the reviewed evidence without changing any original track output."""
from __future__ import annotations

import json
from pathlib import Path
import re

from audit import inventory, ROOT, CACHE

HERE = Path(__file__).resolve().parent


def anchor(path, needle):
    lines = (ROOT / path).read_text(encoding='utf-8-sig').splitlines()
    return {'path': path, 'line': next(i for i, line in enumerate(lines, 1) if needle in line)}


def main():
    records = [
        ('h01_cns', 'INCONCLUSIVE', 'PARTIAL', 'Capability-/AST-compilatie met typegebonden argumentselectie.',
         'MLP complete match 0.7746, capability accuracy 1.0, n=71; geen volledige referentietoets.',
         'synthetic_fixture_with_real_embedding',
         ['36/71 testqueryteksten staan ook in train; templates niet gegroepeerd.', 'Latentie sluit embeddings uit; slotmatch is geen volledige schema-validatie.'],
         [('dataset.py', 'def create_splits'), ('evaluate.py', 'gold_val = ex.gold_slots.get')]),
        ('h02_sgc', 'INCONCLUSIVE', 'PARTIAL', '1-5 correcties verbeteren bronextractie; graphgeheugen voegt iets toe boven retrieval.',
         'Flat retrieval en SGC beide 1.0 accuracy bij K=1/3/5; bij corrupte support retrieval 0.6 versus meerdere prototypevarianten 1.0.',
         'synthetic_fixture',
         ['Geen geïsoleerde graph-/outliermeerwaarde of sterke GLiNER-baseline.', 'Exact match gebruikt IoU>=0.25; latency gepoold; stille embeddingfallback.'],
         [('evaluator.py', 'return iou >= 0.25'), ('run.py', 'sgc_vs_flat >= 0.0'), ('models.py', 'from acre.reference_app.edge.engine import ENGINE')]),
        ('h03_cev', 'NOT_SUPPORTED', 'PARTIAL', 'Gescheiden uitvoerings-/semantisch risico reduceert LLM- en reviewlast bij vast risico.',
         'B3 fallback 0.2392, kosten 145.67 versus B1 88.95; B3 gemiddeld 0 autonome commits.',
         'controlled_sqlite_simulation',
         ['FAR=0 bij lege autonome noemer is niet meetbaar risico.', 'Review/LLM na REOBSERVE ontbreken in route_counts en kosten; geen bewezen totale callbesparing.'],
         [('cev_engine.py', 'route_counts[route] += 1'), ('cev_engine.py', 'elif refreshed_decision.route == "ASK_REVIEW"'), ('cev_engine.py', 'far_all =')]),
        ('h04_dbsa', 'INCONCLUSIVE', 'PARTIAL', 'Embeddings, distributies en structuur verbeteren schema-alignering.',
         'StatsOnly F1 0.9773; embedding/hybrid/structuur 0.9682; structurele variant 36.15 ms/probleem.',
         'synthetic_profile_matching',
         ['Targets kopiëren bronstatistieken en samplewaarden.', 'Geen winst boven StatsOnly, geen SOTAB-SM/Magneto-vergelijking of geleerde Gated MLP/Sinkhorn.'],
         [('dataset.py', 'sample_values=list(old_prof.sample_values)'), ('matchers.py', 'self.w_struct * s_struct')]),
        ('h05_dom', 'INCONCLUSIVE', 'PARTIAL', 'DOM/visie/geometrie verbeteren grounding onder DOM-/CSS-mutaties.',
         'Text F1 0.1389; Text+Geometry 0.7222; DOM-VG 0.2870; DOM-only 0.2593.',
         'offline_rendered_synthetic_pages',
         ['Geometrie geeft een positief lokaal signaal; volledige variant is 43.52 pp slechter.', 'Vergelijking met alleen tekst rechtvaardigt geen beeldcropmeerwaarde; onafhankelijke websites ontbreken.'],
         [('evaluate.py', 'criterion_met = (delta_f1_vs_text'), ('models.py', 'class TextGeometryScorer')]),
        ('h06_patch', 'INCONCLUSIVE', 'PARTIAL', 'Incrementele graphgeconditioneerde patches verbeteren UI-mutatie boven regeneratie.',
         'Compositor, trainbare selector en text-only trainbare ablatie alle 91.67% semantische patchaccuracy.',
         'synthetic_state_preservation_fixture',
         ['Geen graphwinst; DecisionRoute is heuristisch.', 'Volledige vervanging/stateverlies is ingebouwd in regeneratiebaseline; geen sterke generatieve vergelijking.'],
         [('patch_selectors.py', 'return UIPatch(op="replace"'), ('patch_selectors.py', 'Heuristic scoring simulating')]),
        ('h07_latent', 'NOT_SUPPORTED', 'PARTIAL', 'Latent transitiemodel geeft pre-executieveiligheid en betere planning.',
         'Symbolische planner 99% in-domain succes; latent prototype 0% met FAR 24.52%.',
         'learned_model_on_workflow_simulation',
         ['Negatief voor dit prototype; geen algemene onmogelijkheid bewezen.', 'Exacte simulator voor symbolische baseline; geen gemeten EmbeddingGemma-transitieruimte; aanbevelingslatenties verouderd.'],
         [('models.py', 'self.projection = rng.randn'), ('planner.py', 'env.simulate_transition(state, action)')]),
        ('h08_audio', 'INCONCLUSIVE', 'PARTIAL', 'Direct audio-naar-keuze zonder ASR verlaagt latency met voldoende taakcorrectheid.',
         'Uitsluitend simulatie; andere waveform geeft identieke embedding; gold wijzigen verandert embedding; 18 keys maar 6 vectors.',
         'label_conditioned_simulator_not_model_evidence',
         ['Goldlabels gebruikt in encoder; spectrale features ongebruikt.', 'ASR en modeltijden aangenomen; rapportclaim over negatiefouten/hallucinaties strijdig met eigen metrics.'],
         [('models.py', 'true_key = f"{utterance.target_capability}'), ('models.py', 'audio_encoder_latency_ms = 34.0'), ('models.py', 'class ASRSimulator')]),
        ('h09_nli', 'INCONCLUSIVE', 'PARTIAL', 'Attribuutgeconditioneerde neurale Graph-NLI detecteert conflicten submilliseconde.',
         'Rules macro-F1 .7962, GraphNLI .7428; GLiNER 84.38% gemiste conflicten, p50 236.18 ms.',
         'curated_local_cases_mixed_rules_and_real_model',
         ['CrossEncoderWithoutContext en GraphNLI zijn handgeschreven regels.', 'Neurale hoofdclaim niet positief getest; provenancecontract wel herbruikbaar.'],
         [('comparators.py', 'class CrossEncoderWithoutContext'), ('comparators.py', 'self.rules = NormalizedRuleComparator()')]),
        ('h10_eger', 'INCONCLUSIVE', 'PARTIAL', 'Entropiegestuurde vraagselectie verlaagt gebruikersinspanning boven sterke vraagbaselines.',
         '2.06 versus 2.78 formulierorde = 25.90% reductie; alfabetisch 1.92; GBS=EGER; kostenreductie 22.22%.',
         'synthetic_user_oracle',
         ['Geen >40% reductie of winst boven alfabetische baseline; oplossingsgraden verschillen.', 'Export leest oude metricnamen en zet reducties op 0; ongekalibreerde sets zijn geen posterior.'],
         [('run.py', 'turn_reduction_vs_fixed_form_pct'), ('run.py', '"turn_reduction_vs_fixed_pct": m.get')]),
        ('h11_distill', 'INCONCLUSIVE', 'PARTIAL', 'Gecontroleerde distillatie vergroot lokale dekking boven retrieval zonder foutpropagatie.',
         'Head dekking 40% versus retrieval 97.5%; DualGate poisoning 2.94%; beide semantische gates accepteren dezelfde 63 items.',
         'synthetic_teacher_batch_adaptation',
         ['Hardcoded positief verdict, geen prequential replay, trainingsrandomness niet vastgezet.', 'Warme/koude cachevergelijking; tenantconclusie en recommendation strijdig met ruwe outputs.'],
         [('run.py', '"verdict": "SUPPORTED"'), ('run.py', 'accepted_items.append(item)'), ('models.py', 'enforce_tenant_isolation: bool = True')]),
        ('h12_logits', 'INCONCLUSIVE', 'PARTIAL', 'Single-pass logits/KV-cachebrug biedt gekalibreerde beslissingen zonder decode.',
         '30/30 juiste letters met 1 decode-token; setcoverage 73.33%; CoT 30% bij gemiddeld 128/128 tokens.',
         'curated_synthetic_policy_real_local_inference_reported',
         ['90%-massasets missen conformele kalibratie; outputletter en priorgecorrigeerde score verschillende regels.', 'MiniLM/lexical baseline verkeerd gemanifesteerd; CoT-truncatie niet uitgesplitst; huidige reproductie vereist inactieve server.'],
         [('adapters.py', '"n_predict": 1'), ('adapters.py', 'if cum >= 0.90'), ('adapters.py', 'SentenceTransformer("all-MiniLM'), ('adapters.py', '"n_predict": 128')]),
    ]
    inv = inventory()
    tests = json.loads((CACHE / 'test-results.json').read_text())
    by_test = {x['track_id']: x for x in tests}
    rows = []
    for name, verdict, status, claim, fact, kind, limitations, anchors in records:
        original = next(x for x in inv['tracks'] if x['track_id'] == name)
        row = dict(original, audited_hypothesis_verdict=verdict,
                   suggested_execution_status_for_full_reference_hypothesis=status,
                   reference_claim=claim, measured_or_reported_fact=fact, evidence_type=kind,
                   audit_findings=limitations,
                   source_locations=[anchor(f'research/track1/{name}/{p}', needle) for p, needle in anchors],
                   test_replay=by_test[name])
        rows.append(row)
    totals = {'passed': 0, 'failed': 0, 'deselected': 0}
    for x in tests:
        for key in totals:
            hits = re.findall(r'(\d+) '+key, x['tail'])
            if hits:
                totals[key] += int(hits[-1])
    matrix = dict(format='acre.research.evidence-matrix/1', audit_date='2026-10-24',
                  reference_path=inv['reference_path'], reference_sha256=inv['reference_sha256'],
                  baseline_deviations=inv['baseline_deviations'], test_totals=totals,
                  metric_pooling=False, tracks=rows,
                  targeted_probes=json.loads((CACHE / 'probes.json').read_text()))
    (HERE / 'evidence-matrix.json').write_text(json.dumps(matrix, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    result = dict(
        format='acre.research.track-result/1', track_id='integration', hypothesis_id='H1-H12-audit',
        execution_status='COMPLETE', verdict='INCONCLUSIVE', reference_present=True,
        reference_sha256=inv['reference_sha256'], baseline_manifest='docs/research-track1/BASELINE.json',
        baseline_deviations=inv['baseline_deviations'],
        question='Dragen de opgeleverde H1-H12-resultaten de hypotheses uit research/research-track1.md?',
        implementation_paths=[str(p.relative_to(ROOT)).replace('\\','/') for p in sorted(HERE.iterdir()) if p.is_file()],
        commands=[
            '.venv/Scripts/python.exe scripts/research_track1/run_isolated.py --track integration --resource compute --timeout 1 -- .venv/Scripts/python.exe research/track1/integration/audit.py --tests',
            '.venv/Scripts/python.exe scripts/research_track1/run_isolated.py --track integration --resource compute --timeout 1 -- .venv/Scripts/python.exe research/track1/integration/probes.py',
            '.venv/Scripts/python.exe research/track1/integration/build_evidence.py',
        ], sources=[], datasets=[dict(name='local_H1_H12_artifact_snapshot', version='2026-10-24',
            license='local_workspace_audit', sha256=None, origin='local_artifact_audit',
            split_manifest='research/track1/integration/evidence-matrix.json')], models=[],
        comparisons=[dict(name='isolated_original_tests', evaluation_scope='implementation_test_replay',
            split='existing_tests', n=totals['passed']+totals['failed'], metrics=dict(totals,
                unit='test_cases', denominator='executed tests; deselected tests excluded'),
            measurement_context=dict(downloads=False, compute_lease=True, tests_run_in_separate_processes=True,
                model_inference_benchmarks_repeated=False,
                failure='H12 compatibility test requires active localhost:1237 model server'),
            artifacts=['.cache/research-track1/integration/test-results.json', 'research/track1/integration/evidence-matrix.json'])],
        limitations=['Audit completion is not completion of all twelve original research experiments.',
            'Original model-quality and latency benchmarks were inspected, not fully re-trained or replayed.',
            'Two embeddingmodel tests deselected; one environment-dependent compatibility test failed.',
            'External literature and current vendor capabilities not re-verified in this local evidence audit.',
            'No public benchmark comparison, pooled system score or production safety guarantee established.'],
        missing_dependencies=['Active local H12 server required to reproduce its compatibility test.',
            'Independent grouped holdouts and strong reference baselines required for the original hypotheses.'],
        integration_requests=[],
        recommendation='First investigate H5 Text+Geometry on independent website/template groups. Reuse deterministic guards and patch/provenance contracts; correct overstated verdicts before considering production integration.'
    )
    (HERE / 'result.json').write_text(json.dumps(result, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    print(json.dumps(dict(test_totals=totals, tracks=len(rows), baseline_deviations=len(inv['baseline_deviations'])), indent=2))


if __name__ == '__main__':
    main()
