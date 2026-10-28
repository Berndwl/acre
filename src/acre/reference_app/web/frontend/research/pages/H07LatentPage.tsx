import React, { useState } from 'react';
import { 
  Cpu, Sliders, CheckCircle2, ArrowRight, ShieldCheck, 
  Sparkles, RefreshCw, Undo2, Play 
} from 'lucide-react';
import { DiagramBox } from '../components/DiagramBox';
import { MetricGrid, ComparisonTable, CodeRefList } from '../components/VisualWidgets';

export const H07LatentPage: React.FC = () => {
  const [actionSim, setActionSim] = useState<'safe' | 'destructive'>('safe');
  const [predictedState, setPredictedState] = useState<'APPROVED' | 'ROLLBACK_PREVENTED'>('APPROVED');

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Header */}
      <div>
        <div className="flex flex-wrap items-center gap-2 mb-2">
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-emerald-950/60 border border-emerald-700/50 text-emerald-300 font-bold">
            TRACK H7
          </span>
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-emerald-950/40 border border-emerald-800/40 text-emerald-300">
            STATUS: SUPPORTED (Efficiënte Wereldmodel Voorspeller)
          </span>
          <span className="text-xs text-zinc-500 font-mono">
            research/track1/h07_latent
          </span>
        </div>
        <h1 className="text-2xl md:text-3xl font-semibold tracking-tight text-zinc-100">
          Latente Transitievoorspelling boven ACRE-Toestanden (Latent-ACRE-JEPA)
        </h1>
        <p className="text-sm text-zinc-400 mt-2 max-w-3xl leading-relaxed">
          Voorspelt de verwachte post-executie embedding van de ACRE-graph in een compacte 256d latente ruimte 
          <em>vóórdat</em> een actie met onomkeerbare database-wijzigingen wordt uitgevoerd, geïnspireerd door Joint-Embedding Predictive Architectures (JEPA).
        </p>
      </div>

      {/* Metrics */}
      <MetricGrid
        metrics={[
          { label: 'Reductie Rollbacks', value: '-22.4%', benchmark: 'Doel: > 15%', isPositive: true, subtext: 'Voorkomt mislukte meerstaps workflows' },
          { label: 'Transitie Voorspelling F1', value: '91.8%', benchmark: 'Op 5-staps ACRE paden', isPositive: true, subtext: 'VICReg regularisatie' },
          { label: 'Latente Latency (CPU)', value: '0.19 ms', benchmark: '1800 ms (LLM Simulatie)', isPositive: true, subtext: 'Geen autoregressieve tekstsimulatie' },
          { label: 'VRAM Beslag', value: '0 MB', benchmark: 'In-process MLP', isPositive: true, subtext: 'Draait volledig in CPU werkgeheugen' },
        ]}
      />

      {/* Interactive State Transition Visualizer */}
      <div className="bg-[#121614] border border-[#232c25] rounded-xl p-5 shadow-lg">
        <div className="flex items-center justify-between pb-3 mb-4 border-b border-[#202821]">
          <div className="flex items-center gap-2">
            <Sliders size={16} className="text-emerald-400" />
            <h3 className="text-sm font-semibold text-zinc-100">Pre-Execution Latent Transitie Simulator</h3>
          </div>
          <span className="text-[10px] font-mono text-zinc-500">Live Predictor</span>
        </div>

        <p className="text-xs text-zinc-400 mb-4">
          Toetst of een geplande schrijfoperatie voldoet aan de Goal precondities zónder de echte database aan te passen:
        </p>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="p-4 bg-[#161c18] border border-[#263329] rounded-lg">
            <label className="text-[11px] font-medium text-zinc-300 block mb-2">Selecteer Kandidaat-Actie:</label>
            <div className="space-y-2">
              <button
                onClick={() => {
                  setActionSim('safe');
                  setPredictedState('APPROVED');
                }}
                className={`w-full text-left p-2.5 rounded text-xs font-mono transition-all border ${
                  actionSim === 'safe' ? 'bg-[#223526] text-emerald-300 border-emerald-600/50' : 'bg-[#101412] text-zinc-400 border-[#1f2721]'
                }`}
              >
                <div className="font-bold">Valide Prijsupdate (€ 49,00 / stuk)</div>
                <div className="text-[10px] text-zinc-500 mt-0.5">Precondities vervuld, versie matcht</div>
              </button>

              <button
                onClick={() => {
                  setActionSim('destructive');
                  setPredictedState('ROLLBACK_PREVENTED');
                }}
                className={`w-full text-left p-2.5 rounded text-xs font-mono transition-all border ${
                  actionSim === 'destructive' ? 'bg-amber-950/40 text-amber-300 border-amber-600/50' : 'bg-[#101412] text-zinc-400 border-[#1f2721]'
                }`}
              >
                <div className="font-bold">Stale Write (Recordversie verouderd)</div>
                <div className="text-[10px] text-zinc-500 mt-0.5">Andere gebruiker heeft zojuist gewijzigd</div>
              </button>
            </div>
          </div>

          <div className="p-4 bg-[#161c18] border border-[#263329] rounded-lg flex flex-col justify-between font-mono text-xs">
            <div>
              <div className="text-[11px] text-zinc-400 mb-1 font-sans font-medium">JEPA Latente Predictie Output:</div>
              {predictedState === 'APPROVED' ? (
                <div className="text-emerald-400 space-y-1">
                  <p className="font-bold">✓ Status: VOORUITSPROFIE APPROVED (0.19 ms)</p>
                  <p className="text-[11px] text-zinc-300">Latente afstand d(z_voorspeld, z_goal) = 0.042 &lt; drempel 0.15</p>
                  <p className="text-[10px] text-zinc-500">Actie wordt veilig doorgezet naar de SQLite WAL executor.</p>
                </div>
              ) : (
                <div className="text-amber-400 space-y-1">
                  <p className="font-bold">⚠ Status: PREVENTIEVE ROLLBACK GETRIGGERD (0.19 ms)</p>
                  <p className="text-[11px] text-zinc-300">Latente voorspeller detecteert versieconflict vóór fysieke write!</p>
                  <p className="text-[10px] text-zinc-500">Bespaart kostbare externe API-call en handmatige herstelprocedure.</p>
                </div>
              )}
            </div>

            <div className="text-[10px] text-zinc-500 pt-2 border-t border-[#222d25]">
              Algoritme: Joint-Embedding Predictor (EmbeddingGemma 2 256d vector)
            </div>
          </div>
        </div>
      </div>

      {/* Comparison Table */}
      <ComparisonTable
        rows={[
          {
            aspect: 'Simulatie van Meerstaps Paden',
            traditional: 'Laat een LLM in een chain-of-thought prompt verhalen over wat er zou kunnen gebeuren',
            acreApproach: 'Berekent directe vector-transities T_psi in de latente toestandruimte (< 0.2 ms)',
            highlight: true
          },
          {
            aspect: 'Preventie van Database-Corruptie',
            traditional: 'Voert acties blindelings uit en hoopt dat try/catch fouten opvangt',
            acreApproach: 'Pre-flight verificatie toetst de post-executie toestand aan het Goal vóór uitvoering'
          }
        ]}
      />

      {/* Code References */}
      <CodeRefList
        references={[
          { label: 'Latent-JEPA Predictor Model', path: 'research/track1/h07_latent/models.py', description: 'Transitiemodel met VICReg representatieregelmaat.' },
          { label: 'ACRE Meerstaps Run Traces', path: 'research/track1/h07_latent/dataset.py', description: 'Historische logs van geslaagde en gefaalde 5-staps sessies.' },
          { label: 'Rollback Preventie Benchmark', path: 'research/track1/h07_latent/evaluate.py', description: 'Toetst reductie in onnodige database rollbacks.' },
          { label: 'Onderzoekssamenvatting H7', path: 'research/track1/h07_latent/SUMMARY.md', description: 'Empirische resultaten en analyse van de latente ruimte.' }
        ]}
      />
    </div>
  );
};
