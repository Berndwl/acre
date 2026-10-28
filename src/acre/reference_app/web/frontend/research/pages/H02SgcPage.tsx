import React, { useState } from 'react';
import { 
  History, Sliders, CheckCircle2, AlertTriangle, ArrowRight, 
  ShieldCheck, Database, Layers, Sparkles 
} from 'lucide-react';
import { DiagramBox } from '../components/DiagramBox';
import { MetricGrid, ComparisonTable, CodeRefList } from '../components/VisualWidgets';

export const H02SgcPage: React.FC = () => {
  const [supportK, setSupportK] = useState<number>(1);
  const [corruptReviewer, setCorruptReviewer] = useState<boolean>(false);

  // Simulation logic based on H2 benchmark:
  // K=0: 0% accuracy
  // K>=1: 100% accuracy without corruption
  // With corruption (1 noisy out of 3):
  // flat knn drops to 60%, SGC-Bind with anomaly gate stays 100%
  const flatKnnAcc = supportK === 0 ? 0 : corruptReviewer ? 60 : 100;
  const sgcBindAcc = supportK === 0 ? 0 : 100;

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Header */}
      <div>
        <div className="flex flex-wrap items-center gap-2 mb-2">
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-emerald-950/60 border border-emerald-700/50 text-emerald-300 font-bold">
            TRACK H2
          </span>
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-emerald-950/40 border border-emerald-800/40 text-emerald-300">
            STATUS: SUPPORTED (Groot Empirisch Succes)
          </span>
          <span className="text-xs text-zinc-500 font-mono">
            research/track1/h02_sgc
          </span>
        </div>
        <h1 className="text-2xl md:text-3xl font-semibold tracking-tight text-zinc-100">
          Extractie die Eerdere Correcties Benut (SGC-Bind)
        </h1>
        <p className="text-sm text-zinc-400 mt-2 max-w-3xl leading-relaxed">
          Benut eerdere menselijke correcties (<code>CORRECTS</code>- en <code>SELECTS</code>-edges) in de semantische graph 
          om span-kandidaten op nieuwe leveranciersbronnen te reranken, zonder de zware encoder (GLiNER 2.5) te hoeven hertrainen.
        </p>
      </div>

      {/* Key Metrics */}
      <MetricGrid
        metrics={[
          { label: 'Winst met 1 Correctie (K=1)', value: '+100.0%', benchmark: '0.0% (Statisch)', isPositive: true, subtext: 'Van 0% naar 100% accuraat' },
          { label: 'Ruisresistentie bij Fout', value: '100.0%', benchmark: '60.0% (Flat kNN)', isPositive: true, subtext: 'Anomaly-gating filtert menselijke fout' },
          { label: 'Multi-Tenant Datalekken', value: '0 records', benchmark: 'Strikt Geïsoleerd', isPositive: true, subtext: 'Geen cross-tenant prototype lekkage' },
          { label: 'Reranker Latency (CPU)', value: '0.030 ms', benchmark: '1200 ms (LLM)', isPositive: true, subtext: 'In-process bilineaire reranking' },
        ]}
      />

      {/* Interactive Simulator */}
      <div className="bg-[#121614] border border-[#232c25] rounded-xl p-5 shadow-lg">
        <div className="flex items-center justify-between pb-3 mb-4 border-b border-[#202821]">
          <div className="flex items-center gap-2">
            <Sliders size={16} className="text-emerald-400" />
            <h3 className="text-sm font-semibold text-zinc-100">
              Interactieve Support Budget (K) & Anomaly Gating Simulator
            </h3>
          </div>
          <span className="text-[10px] font-mono text-zinc-500">Live Demonstratie</span>
        </div>

        <p className="text-xs text-zinc-400 mb-4">
          Ontdek hoe het aantal eerdere review-correcties ($K$) de extractie van de juiste stukprijs beïnvloedt 
          op dubbelzinnige facturen (stukprijs vs doosprijs vs verzendkosten), en hoe anomaly gating beschermt tegen foutieve menselijke clicks.
        </p>

        {/* Controls */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
          <div className="bg-[#171d19] p-3.5 rounded-lg border border-[#263228]">
            <div className="flex items-center justify-between mb-2">
              <label className="text-xs font-medium text-zinc-300">Support Budget K (Aantal Eerdere Correcties):</label>
              <span className="text-xs font-mono font-bold text-emerald-400">K = {supportK}</span>
            </div>
            <input 
              type="range" 
              min={0} 
              max={5} 
              step={1}
              value={supportK} 
              onChange={(e) => setSupportK(Number(e.target.value))}
              className="w-full accent-emerald-500 cursor-pointer"
            />
            <div className="flex justify-between text-[10px] text-zinc-500 font-mono mt-1">
              <span>0 (Zero-shot)</span>
              <span>1</span>
              <span>2</span>
              <span>3</span>
              <span>4</span>
              <span>5</span>
            </div>
            <p className="text-[11px] text-zinc-400 mt-2">
              Bij K=0 kiest de bare extractor blindelings de eerste grote doosprijs of adviesprijs (0% target accuracy). 
              Bij K=1 leert het prototype direct de stukprijs-conventie.
            </p>
          </div>

          <div className="bg-[#171d19] p-3.5 rounded-lg border border-[#263228] flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-medium text-zinc-300">Simuleer Menselijke Reviewfout:</span>
                <button
                  onClick={() => setCorruptReviewer(!corruptReviewer)}
                  className={`px-2.5 py-1 rounded text-xs font-mono font-medium transition-colors ${
                    corruptReviewer ? 'bg-rose-950 text-rose-300 border border-rose-700' : 'bg-zinc-800 text-zinc-300'
                  }`}
                >
                  {corruptReviewer ? 'RUIS ACTIEF (1/3 FOUT)' : 'SCHONE HISTORIE'}
                </button>
              </div>
              <p className="text-[11px] text-zinc-400 leading-relaxed">
                Een menselijke reviewer klikt per ongeluk op &ldquo;Verzendkosten: € 15,00&rdquo; i.p.v. stukprijs. 
                Flat kNN neemt deze fout over; SGC-Bind detecteert de statistische afwijking (score &ge; 0.65) en negeert de foute edge.
              </p>
            </div>

            <div className="text-[10px] font-mono text-zinc-500 mt-2">
              Anomaly Detector: {corruptReviewer ? 'Ruis gedetecteerd & genegeerd' : 'Geen afwijkingen'}
            </div>
          </div>
        </div>

        {/* Live Comparison Gauge */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-3 border-t border-[#1f2821]">
          <div className="bg-[#101412] p-3 rounded-lg border border-[#202922]">
            <span className="text-[11px] text-zinc-400 block mb-1">Standaard Flat kNN-NER Retrieval:</span>
            <div className="flex items-baseline gap-2">
              <span className={`text-2xl font-bold font-mono ${flatKnnAcc === 100 ? 'text-emerald-400' : flatKnnAcc === 0 ? 'text-zinc-500' : 'text-rose-400'}`}>
                {flatKnnAcc}%
              </span>
              <span className="text-[10px] text-zinc-500 font-mono">nauwkeurigheid</span>
            </div>
            {corruptReviewer && supportK > 0 && (
              <span className="text-[10px] text-rose-400 mt-1 block font-mono">
                ⚠ -40% Degradatie: foute review vergiftigt de retrieval!
              </span>
            )}
          </div>

          <div className="bg-[#101412] p-3 rounded-lg border border-emerald-900/40">
            <span className="text-[11px] text-emerald-400 block mb-1">SGC-Bind (Graph Memory + Anomaly Gate):</span>
            <div className="flex items-baseline gap-2">
              <span className={`text-2xl font-bold font-mono ${sgcBindAcc === 100 ? 'text-emerald-300' : 'text-zinc-500'}`}>
                {sgcBindAcc}%
              </span>
              <span className="text-[10px] text-emerald-500 font-mono">nauwkeurigheid</span>
            </div>
            {corruptReviewer && supportK > 0 && (
              <span className="text-[10px] text-emerald-400 mt-1 block font-mono">
                ✓ 100% Stabiel: Anomaly Gate (score 0.72 &ge; 0.65) blokkeert de foute node!
              </span>
            )}
          </div>
        </div>
      </div>

      {/* Visual Pipeline */}
      <DiagramBox
        title="SGC-Bind Reranking Cyclus"
        subtitle="Hoe in-situ graph-geheugen kandidaatspans herweegt zonder modelhertraining"
        steps={[
          {
            number: '1',
            title: 'GLiNER 2.5 Extractie',
            description: 'Vindt alle mogelijke numerieke en monetaire spans (100% candidate recall).',
            technology: 'GLiNER 2.5 Multi',
            latency: '18 ms'
          },
          {
            number: '2',
            title: 'Graph Memory Retrieval',
            description: 'Haalt eerdere CORRECTS/SELECTS edges op voor dezelfde leveranciers-namespace.',
            technology: 'SQLite Property Graph',
            latency: '0.01 ms'
          },
          {
            number: '3',
            title: 'Anomaly Gating',
            description: 'Toetst prototype-afstand; sluit menselijke foutieve keuzes (> 0.65) direct uit.',
            technology: 'Mahalanobis / Centroid Gate',
            latency: '0.01 ms'
          },
          {
            number: '4',
            title: 'Bilineaire Reranking',
            description: 'Scoort kandidaten tegen schone veldprototypes en selecteert de ware stukprijs.',
            technology: 'Bilinear Metric Head',
            latency: '0.01 ms'
          }
        ]}
      />

      {/* Comparison Table */}
      <ComparisonTable
        rows={[
          {
            aspect: 'Aanpassing aan Nieuw Leveranciersformaat',
            traditional: 'Volledige document-prompts met few-shot voorbeelden naar een dure cloud-LLM sturen',
            acreApproach: '1 menselijke correctie in de graph bewaart het prototype; 100% accuraat op volgende documenten',
            highlight: true
          },
          {
            aspect: 'Weerbaarheid tegen Menselijke Fouten',
            traditional: 'Een fout voorbeeld in de context leidt direct tot docenthallucinatie en foute extractie',
            acreApproach: 'Graph Anomaly Gating detecteert uitschieters en handhaaft 100% extractiekwaliteit'
          },
          {
            aspect: 'Multi-Tenant Veiligheid',
            traditional: 'Risico op privacy- en gegevenslekken tussen klanten in gedeelde prompts',
            acreApproach: 'Strikte tenant-isolatie op database-niveau (0 cross-tenant records)'
          }
        ]}
      />

      {/* Code References */}
      <CodeRefList
        references={[
          { label: 'SGC-Bind Reranker Implementatie', path: 'research/track1/h02_sgc/models.py', description: 'Beheert prototype-aggregatie, bilineaire score en anomaly-gating.' },
          { label: 'Factuur & Offerte Benchmark Dataset', path: 'research/track1/h02_sgc/dataset.py', description: 'Multi-prijs documenten met stukprijzen, doosprijzen en verzendkosten.' },
          { label: 'Support Budget Evaluator', path: 'research/track1/h02_sgc/evaluate.py', description: 'Meet K=0,1,3,5 leercurves en robuustheid tegen corrupte reviewers.' },
          { label: 'Volledig Onderzoeksrapport', path: 'research/track1/h02_sgc/SUMMARY.md', description: 'Uitgebreid verslag met alle empirische tabellen en API-audit.' }
        ]}
      />
    </div>
  );
};
