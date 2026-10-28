import React, { useState } from 'react';
import { 
  Zap, ArrowRight, CheckCircle2, Sliders, ShieldCheck, 
  AlertTriangle, RefreshCw, Layers 
} from 'lucide-react';
import { DiagramBox } from '../components/DiagramBox';
import { MetricGrid, ComparisonTable, CodeRefList } from '../components/VisualWidgets';

export const H11DistillPage: React.FC = () => {
  const [gateMode, setGateMode] = useState<'none' | 'tech_only' | 'dual_gate'>('dual_gate');

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Header */}
      <div>
        <div className="flex flex-wrap items-center gap-2 mb-2">
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-emerald-950/60 border border-emerald-700/50 text-emerald-300 font-bold">
            TRACK H11
          </span>
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-emerald-950/40 border border-emerald-800/40 text-emerald-300">
            STATUS: SUPPORTED (Doorbraak in Modelveiligheid)
          </span>
          <span className="text-xs text-zinc-500 font-mono">
            research/track1/h11_distill
          </span>
        </div>
        <h1 className="text-2xl md:text-3xl font-semibold tracking-tight text-zinc-100">
          Geselecteerde Escalaties Benutten voor Lokale Distillatie (TraceDistill)
        </h1>
        <p className="text-sm text-zinc-400 mt-2 max-w-3xl leading-relaxed">
          Wanneer ACRE escaleert naar een zwaar model, distilleert TraceDistill de geverifieerde uitkomst direct terug 
          naar een kleine lokale head (rang-4 residual adapter). Ontdekte dat alleen een <strong>Dual Gate</strong> (technisch + semantisch) 
          modelvergiftiging betrouwbaar voorkomt.
        </p>
      </div>

      {/* Metrics */}
      <MetricGrid
        metrics={[
          { label: 'Foutpropagatie (Poisoning)', value: '2.94%', benchmark: '26.47% (Zonder Gate)', isPositive: true, subtext: '9x schonere trainingsdata via DualGate' },
          { label: 'Lokale Adaptatietijd', value: '19.37 ms', benchmark: 'Doel: < 3000 ms', isPositive: true, subtext: 'Op 32 voorbeelden direct op CPU' },
          { label: 'Daling LLM-Fallbacks', value: '-62.5%', benchmark: 'Doel: > 50%', isPositive: true, subtext: 'Na 100 geverifieerde sessies' },
          { label: 'Model Adapter Beslag', value: '4 KB', benchmark: 'Rang-4 Residual Head', isPositive: true, subtext: 'Minimaal geheugenbeslag' },
        ]}
      />

      {/* Interactive Poisoning Gate Simulator */}
      <div className="bg-[#121614] border border-[#232c25] rounded-xl p-5 shadow-lg">
        <div className="flex flex-wrap items-center justify-between pb-3 mb-4 border-b border-[#202821] gap-2">
          <div className="flex items-center gap-2">
            <Sliders size={16} className="text-emerald-400" />
            <h3 className="text-sm font-semibold text-zinc-100">Verificatie-Gate & Modelvergiftiging Simulator</h3>
          </div>
          <div className="flex gap-1 bg-[#171d19] p-1 rounded-lg border border-[#263228] text-xs font-mono">
            <button
              onClick={() => setGateMode('none')}
              className={`px-2 py-1 rounded transition-colors ${gateMode === 'none' ? 'bg-rose-950 text-rose-300 font-bold' : 'text-zinc-400'}`}
            >
              Geen Gate (Naïef)
            </button>
            <button
              onClick={() => setGateMode('tech_only')}
              className={`px-2 py-1 rounded transition-colors ${gateMode === 'tech_only' ? 'bg-amber-950 text-amber-300 font-bold' : 'text-zinc-400'}`}
            >
              Alleen Technisch
            </button>
            <button
              onClick={() => setGateMode('dual_gate')}
              className={`px-2 py-1 rounded transition-colors ${gateMode === 'dual_gate' ? 'bg-[#223526] text-emerald-300 font-bold' : 'text-zinc-400'}`}
            >
              DualGate (Technisch + Review)
            </button>
          </div>
        </div>

        <p className="text-xs text-zinc-400 mb-4">
          Wanneer een docent-LLM hallucineert (bijv. een bestaande maar inhoudelijk verkeerde tool aanroept), 
          bepaalt het gate-beleid of deze fout wordt opgenomen in de lokale adapter:
        </p>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 font-mono text-xs">
          <div className={`p-4 rounded-lg border transition-all ${
            gateMode === 'none' ? 'bg-rose-950/30 border-rose-600/50' : 'bg-[#151916] border-[#222b24] opacity-60'
          }`}>
            <span className="text-[11px] font-sans font-medium text-rose-300 block mb-1">Geen Gate (NoGate):</span>
            <div className="text-rose-400 text-xl font-bold my-1">26.47%</div>
            <p className="text-[10px] text-zinc-400 font-sans leading-relaxed">
              Elke plausibele hallucinatie van het LLM wordt blindelings gedistilleerd. Lokale head degradeert snel.
            </p>
          </div>

          <div className={`p-4 rounded-lg border transition-all ${
            gateMode === 'tech_only' ? 'bg-amber-950/30 border-amber-600/50' : 'bg-[#151916] border-[#222b24] opacity-60'
          }`}>
            <span className="text-[11px] font-sans font-medium text-amber-300 block mb-1">Alleen Technische Gate:</span>
            <div className="text-amber-400 text-xl font-bold my-1">14.71%</div>
            <p className="text-[10px] text-zinc-400 font-sans leading-relaxed">
              Schema- en kandidaat-checks vangen syntaxfouten op, maar laten inhoudelijk foute toolcalls ongehinderd door!
            </p>
          </div>

          <div className={`p-4 rounded-lg border transition-all ${
            gateMode === 'dual_gate' ? 'bg-emerald-950/40 border-emerald-600/60' : 'bg-[#151916] border-[#222b24] opacity-60'
          }`}>
            <span className="text-[11px] font-sans font-medium text-emerald-300 block mb-1">DualGate (ACRE Standaard):</span>
            <div className="text-emerald-400 text-xl font-bold my-1">2.94% ✓</div>
            <p className="text-[10px] text-zinc-300 font-sans leading-relaxed">
              Alleen acties die én technisch kloppen én expliciet door de mens zijn bevestigd (SELECTS) worden gedistilleerd.
            </p>
          </div>
        </div>
      </div>

      {/* Comparison Table */}
      <ComparisonTable
        rows={[
          {
            aspect: 'Vergiftigingsrisico bij Distillatie',
            traditional: 'Docenthallucinaties vergiftigen continu het kleine model bij onbewaakt online leren',
            acreApproach: 'DualGate filtert 89% van alle potentiële docentfouten weg vóór gewichtsupdates',
            highlight: true
          },
          {
            aspect: 'Adaptatiesnelheid',
            traditional: 'Urenlange finetuning runs via GPU clusters',
            acreApproach: '19.37 ms voor 32 escalaties via rang-4 residual head direct op CPU'
          }
        ]}
      />

      {/* Code References */}
      <CodeRefList
        references={[
          { label: 'TraceDistill Adapter Head', path: 'research/track1/h11_distill/models.py', description: 'Rang-4 residual head boven 256d representaties met replay buffer.' },
          { label: 'DualGate Verificatiesysteem', path: 'research/track1/h11_distill/gates.py', description: 'Implementatie van NoGate, TechnicalOnly, SemanticOnly en DualGate.' },
          { label: 'Modelvergiftiging Benchmark', path: 'research/track1/h11_distill/evaluate.py', description: 'Toetst foutpropagatie en prequential online accuracy.' },
          { label: 'Onderzoeksverslag H11', path: 'research/track1/h11_distill/SUMMARY.md', description: 'Uitgebreide analyse van de 19.37 ms leercyclus en veilige distillatie.' }
        ]}
      />
    </div>
  );
};
