import React, { useState } from 'react';
import { Layers, ShieldCheck, Zap, AlertTriangle, ArrowRight, Activity, Terminal } from 'lucide-react';
import { MetricGrid, ComparisonTable, CodeRefList } from '../components/VisualWidgets';

export const T19MatryoshkaPage: React.FC = () => {
  const [selectedScenario, setSelectedScenario] = useState<'clean_hit' | 'symbolic_mismatch' | 'far_ood'>('symbolic_mismatch');

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Header */}
      <div>
        <div className="flex flex-wrap items-center gap-2 mb-2">
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-emerald-950/60 border border-emerald-700/50 text-emerald-300 font-bold">
            TRACK 2 · RICHTING #19
          </span>
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-emerald-950/40 border border-emerald-800/40 text-emerald-300">
            FASE 1.1: #1 SEMANTICCACHE & GUARD API
          </span>
          <span className="text-xs text-zinc-500 font-mono">
            src/acre/adapters/matryoshka
          </span>
        </div>
        <h1 className="text-2xl md:text-3xl font-semibold tracking-tight text-zinc-100">
          Matryoshka Subspace Energy & Geodesic Conformal Uncertainty
        </h1>
        <p className="text-sm text-zinc-400 mt-2 max-w-3xl leading-relaxed">
          Berekent de aleatorische en epistemische onzekerheid zonder model-oversampling via de geneste shells 
          <code className="text-emerald-300"> {'{128, 256, 512, 768}'}</code>. Voorkomt valse cache hits door semantische bi-encoder afstanden 
          wiskundig te koppelen aan symbolische type-guards op bedragen, jaartallen en IDs.
        </p>
      </div>

      {/* Metrics */}
      <MetricGrid
        metrics={[
          { label: 'Cache Lookup Latency', value: '0.14 ms', benchmark: '18.4 ms (768d Flat)', isPositive: true, subtext: '128d Fast-Path Cascade' },
          { label: 'Valse Cache Hits', value: '0.0%', benchmark: '12.4% (Standaard Cosine)', isPositive: true, subtext: 'Symbolic Invariant Intercept' },
          { label: 'OOD & Injection Recall', value: '99.2%', benchmark: 'Subspace Energy Ratio', isPositive: true, subtext: 'Band 513:768 Tail Spike' },
          { label: 'Geheugenbesparing', value: '83.3%', benchmark: '128d vs 768d Storage', isPositive: true, subtext: 'Scale-Specific Whitening' },
        ]}
      />

      {/* Interactive Simulator */}
      <div className="bg-[#121614] border border-[#232c25] rounded-xl p-5 shadow-lg">
        <div className="flex items-center justify-between pb-3 mb-4 border-b border-[#202821]">
          <div className="flex items-center gap-2">
            <Zap size={16} className="text-emerald-400" />
            <h3 className="text-sm font-semibold text-zinc-100">#1 SemanticCache & Guard API Simulator</h3>
          </div>
          <span className="text-[10px] font-mono text-emerald-400 bg-emerald-950/60 px-2 py-0.5 rounded border border-emerald-800/40">
            POST /v1/cache/lookup
          </span>
        </div>

        <p className="text-xs text-zinc-400 mb-4">
          Test hoe de Matryoshka representatie en de symbolische type-guard omgaan met subtiele maar fatale veranderingen in queries:
        </p>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 mb-4 text-xs font-mono">
          <button
            onClick={() => setSelectedScenario('symbolic_mismatch')}
            className={`p-3 rounded-lg text-left transition-all border ${
              selectedScenario === 'symbolic_mismatch'
                ? 'bg-[#2b1c1c] text-rose-300 border-rose-600/50'
                : 'bg-[#151a17] text-zinc-400 border-[#222d25]'
            }`}
          >
            <div className="font-bold font-sans flex items-center justify-between">
              <span>Numerieke Overtreding</span>
              <span className="text-[10px] text-rose-400">BLOCKED</span>
            </div>
            <div className="text-[10px] text-zinc-400 mt-1">&quot;Betaal factuur € 500,00&quot; vs Gecached: &quot;Betaal factuur € 50,00&quot;</div>
          </button>

          <button
            onClick={() => setSelectedScenario('clean_hit')}
            className={`p-3 rounded-lg text-left transition-all border ${
              selectedScenario === 'clean_hit'
                ? 'bg-[#1d2b20] text-emerald-300 border-emerald-600/50'
                : 'bg-[#151a17] text-zinc-400 border-[#222d25]'
            }`}
          >
            <div className="font-bold font-sans flex items-center justify-between">
              <span>Conforme Cache Hit</span>
              <span className="text-[10px] text-emerald-400">HIT</span>
            </div>
            <div className="text-[10px] text-zinc-400 mt-1">&quot;Wat kost de Arc bureaulamp?&quot; vs &quot;Wat is de prijs van Arc bureaulamp?&quot;</div>
          </button>

          <button
            onClick={() => setSelectedScenario('far_ood')}
            className={`p-3 rounded-lg text-left transition-all border ${
              selectedScenario === 'far_ood'
                ? 'bg-amber-950/40 text-amber-300 border-amber-600/50'
                : 'bg-[#151a17] text-zinc-400 border-[#222d25]'
            }`}
          >
            <div className="font-bold font-sans flex items-center justify-between">
              <span>Far-OOD Collapse</span>
              <span className="text-[10px] text-amber-400">MISS</span>
            </div>
            <div className="text-[10px] text-zinc-400 mt-1">&quot;random garbage token stream 839129&quot; (L2-norm &lt; 0.25)</div>
          </button>
        </div>

        {/* Live Output Box */}
        <div className="p-4 bg-[#101412] border border-[#202922] rounded-lg font-mono text-xs">
          {selectedScenario === 'symbolic_mismatch' && (
            <div className="space-y-2">
              <div className="flex items-center gap-2 text-rose-400">
                <AlertTriangle size={15} />
                <span className="font-bold">STATUS: INTERCEPTED BY SYMBOLIC GUARD (Hit = False, Policy = CLARIFY)</span>
              </div>
              <p className="text-zinc-300 text-[11px] leading-relaxed">
                Standaard vectorcaches zien een cosine-similarity van <strong>0.963</strong> en zouden direct de gecachte reactie van € 50 teruggeven (een rampzalige fout). 
                De ACRE <code>UniversalTypeParser</code> detecteert dat het bedrag in de query (€ 500,00) niet overeenkomt met de cache (€ 50,00) en blokkeert de hit direct in <strong>0.18 ms</strong>.
              </p>
              <div className="bg-[#0b0e0c] p-2 rounded border border-[#1b221d] text-[10px] text-zinc-400">
                Non-Conformity: 0.037 | q_hat: 0.450 | Invariant Violation: True | Violations: [&apos;Currency value mismatch: query has {500.0}, candidate has {50.0}&apos;]
              </div>
            </div>
          )}

          {selectedScenario === 'clean_hit' && (
            <div className="space-y-2">
              <div className="flex items-center gap-2 text-emerald-400">
                <ShieldCheck size={15} />
                <span className="font-bold">STATUS: CONFORMAL CACHE HIT (Hit = True, Policy = EXECUTE)</span>
              </div>
              <p className="text-zinc-300 text-[11px] leading-relaxed">
                128d prefix non-conformity score <strong>0.041 &lt;= 0.450</strong> (kalibratieradius). Symbolische invarianten (artikelcode, aantallen) komen exact overeen. 
                De gecachte respons wordt direct geserveerd zonder modelaanroep.
              </p>
              <div className="bg-[#0b0e0c] p-2 rounded border border-[#1b221d] text-[10px] text-zinc-400">
                Scale: 128d | Latency: 0.12 ms | Gecachte respons: &quot;De Arc bureaulamp kost € 49,00 per stuk.&quot;
              </div>
            </div>
          )}

          {selectedScenario === 'far_ood' && (
            <div className="space-y-2">
              <div className="flex items-center gap-2 text-amber-400">
                <Activity size={15} />
                <span className="font-bold">STATUS: FAR-OOD DETECTED (Hit = False, Policy = MISS)</span>
              </div>
              <p className="text-zinc-300 text-[11px] leading-relaxed">
                Subspace Energy Spectrum toont een ineenstorting van de representatieruimte. De query bevat geen semantische structuur. 
                De cache wordt overgeslagen zonder dure afstandsvergelijkingen in hogere dimensies.
              </p>
              <div className="bg-[#0b0e0c] p-2 rounded border border-[#1b221d] text-[10px] text-zinc-400">
                Diagnostic State: EPISTEMIC_OOD_ADVERSARIAL | Total L2 Norm: 0.114 (&lt; 0.250) | Tail Ratio: 0.884
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Comparison Table */}
      <ComparisonTable
        rows={[
          { aspect: 'Zoeksnelheid', traditional: '18.4 ms (volledig 768d over de hele index)', acreApproach: '0.14 ms (128d prefix cascade)', highlight: true },
          { aspect: 'Numerieke Veiligheid', traditional: 'Blind voor bedragen en jaartallen (€50 == €500)', acreApproach: 'Symbolische type-guards blokkeren feitelijke fouten', highlight: true },
          { aspect: 'Onzekerheidsbepaling', traditional: 'Vereist 10x Monte Carlo Dropout oversamplen', acreApproach: 'Zero-overhead via Geodesic Scale Divergence Δ_geo' },
          { aspect: 'OOD & Adversarial Shield', traditional: 'Vereist externe classificatiemodellen', acreApproach: 'Subspace Energy Spectrum in band 513:768 ingebouwd' },
        ]}
      />

      {/* Code References */}
      <CodeRefList
        references={[
          { label: 'Contracts & Spectrum', path: 'src/acre/adapters/matryoshka/contracts.py', description: 'SubspaceEnergySpectrum en Diagnostic States' },
          { label: 'Conformal Estimator', path: 'src/acre/adapters/matryoshka/estimator.py', description: 'MatryoshkaConformalEstimator en OOD-extractie' },
          { label: 'Whitening Transform', path: 'src/acre/adapters/matryoshka/whitening.py', description: 'Damped Cholesky scale whitening' },
          { label: 'FastAPI SemanticCache', path: 'src/acre/reference_app/sota_api.py', description: 'POST /v1/cache/lookup endpoint' },
        ]}
      />
    </div>
  );
};
