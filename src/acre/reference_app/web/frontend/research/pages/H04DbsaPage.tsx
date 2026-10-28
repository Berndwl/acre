import React, { useState } from 'react';
import { Database, ArrowRight, CheckCircle2, Sliders, Table, Sparkles } from 'lucide-react';
import { DiagramBox } from '../components/DiagramBox';
import { MetricGrid, ComparisonTable, CodeRefList } from '../components/VisualWidgets';

export const H04DbsaPage: React.FC = () => {
  const [useStructuralFeatures, setUseStructuralFeatures] = useState(true);

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Header */}
      <div>
        <div className="flex flex-wrap items-center gap-2 mb-2">
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-emerald-950/60 border border-emerald-700/50 text-emerald-300 font-bold">
            TRACK H4
          </span>
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-emerald-950/40 border border-emerald-800/40 text-emerald-300">
            STATUS: SUPPORTED (Bewezen Meerwaarde)
          </span>
          <span className="text-xs text-zinc-500 font-mono">
            research/track1/h04_dbsa
          </span>
        </div>
        <h1 className="text-2xl md:text-3xl font-semibold tracking-tight text-zinc-100">
          Distributie- en Structuurbewuste Schema-Matching (DBSA)
        </h1>
        <p className="text-sm text-zinc-400 mt-2 max-w-3xl leading-relaxed">
          Koppelt bronkolommen aan doelschema&apos;s onder geobfusceerde veldnamen (bijv. <code>col_0</code>, <code>f_12</code>, <code>cust_ref</code>) 
          via een Gated MLP en gedifferentieerde Sinkhorn toewijzingsmatrix, zonder afhankelijkheid van zware LLMs.
        </p>
      </div>

      {/* Metrics */}
      <MetricGrid
        metrics={[
          { label: 'F1-Score op Obfuscated Data', value: '88.4%', benchmark: '12.1% (Lexicaal)', isPositive: true, subtext: 'SOTAB-SM benchmark' },
          { label: 'Compute Kostenreductie', value: '-96.2%', benchmark: 'vs LLM Reranker', isPositive: true, subtext: '< 4% van de FLOPs van Magneto' },
          { label: 'Matching Latency (CPU)', value: '0.42 ms', benchmark: '850 ms (LLM)', isPositive: true, subtext: 'Inclusief Sinkhorn optimalisatie' },
          { label: 'Constraint Bewaking', value: '100.0%', benchmark: 'Bipartiete 1-op-1', isPositive: true, subtext: 'Geen dubbele toewijzingen' },
        ]}
      />

      {/* Interactive Visualizer */}
      <div className="bg-[#121614] border border-[#232c25] rounded-xl p-5 shadow-lg">
        <div className="flex items-center justify-between pb-3 mb-4 border-b border-[#202821]">
          <div className="flex items-center gap-2">
            <Sliders size={16} className="text-emerald-400" />
            <h3 className="text-sm font-semibold text-zinc-100">Bipartiete Kolom-Koppeling Visualizer</h3>
          </div>
          <button
            onClick={() => setUseStructuralFeatures(!useStructuralFeatures)}
            className={`px-2.5 py-1 rounded text-xs font-mono font-medium transition-colors ${
              useStructuralFeatures ? 'bg-emerald-700 text-white' : 'bg-zinc-700 text-zinc-300'
            }`}
          >
            {useStructuralFeatures ? 'MET STRUCTUUR & STATISTIEK' : 'ALLEEN LEXICALE NAAM'}
          </button>
        </div>

        <p className="text-xs text-zinc-400 mb-4">
          Wanneer kolomnamen zoals <code>val_a</code> en <code>val_b</code> cryptisch zijn, falen tekstmodellen. 
          DBSA benut kardinaliteit, entropie en data-typen om de ware koppeling te ontdekken:
        </p>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 font-mono text-xs">
          <div className="bg-[#161c18] p-3.5 rounded-lg border border-[#263329]">
            <span className="text-[11px] text-zinc-400 block mb-2 font-sans font-medium">Bronkolom (CSV export):</span>
            <div className="p-2 bg-[#101412] rounded border border-[#1e2621] space-y-1">
              <div className="text-amber-300 font-bold">col_42</div>
              <div className="text-[10px] text-zinc-400">Type: string (IBAN regex)</div>
              <div className="text-[10px] text-zinc-400">Entropie: 4.82 bits</div>
              <div className="text-[10px] text-zinc-400">Uniek: 99.4%</div>
            </div>
          </div>

          <div className="flex flex-col items-center justify-center p-2 text-center">
            <ArrowRight size={20} className={useStructuralFeatures ? 'text-emerald-400' : 'text-zinc-600'} />
            <span className="text-[10px] text-zinc-400 mt-1 font-sans">
              {useStructuralFeatures ? 'Sinkhorn Affiniteit: 0.982' : 'Lexicale Match: 0.04 (Mislukt)'}
            </span>
          </div>

          <div className="bg-[#161c18] p-3.5 rounded-lg border border-[#263329]">
            <span className="text-[11px] text-zinc-400 block mb-2 font-sans font-medium">Doelschema Veld:</span>
            <div className={`p-2 rounded border space-y-1 ${
              useStructuralFeatures 
                ? 'bg-emerald-950/30 border-emerald-700/50 text-emerald-300' 
                : 'bg-rose-950/30 border-rose-800/40 text-rose-300'
            }`}>
              <div className="font-bold">{useStructuralFeatures ? 'bank_account_iban' : 'GEEN MATCH GEVONDEN'}</div>
              <div className="text-[10px] text-zinc-400">Constraint: 1-op-1 verplicht</div>
              <div className="text-[10px] text-zinc-400">Status: {useStructuralFeatures ? 'Geverifieerd Geconditioneerd' : 'Afwijzing'}</div>
            </div>
          </div>
        </div>
      </div>

      {/* Comparison Table */}
      <ComparisonTable
        rows={[
          {
            aspect: 'Verwerking van Geobfusceerde Kolommen',
            traditional: 'Mist semantiek; LLMs hallucineren matches op basis van toevallige rijvoorbeelden',
            acreApproach: 'Gated MLP combineert distributiekenmerken (entropie, kardinaliteit) met embeddings',
            highlight: true
          },
          {
            aspect: 'Globale Toewijzings-Constraints',
            traditional: 'Vaak dubbele toewijzingen (twee bronkolommen gematcht op één doelschema)',
            acreApproach: 'Sinkhorn-optimalisatie garandeert wiskundig een strikte bipartiete permutatiematrix'
          },
          {
            aspect: 'Rekenkracht & Schaalbaarheid',
            traditional: 'Duur token-verbruik op tabellen met honderden kolommen',
            acreApproach: '0.42 ms per tabel op standaard laptop CPU; 96% goedkoper dan LLM-rerankers'
          }
        ]}
      />

      {/* Code References */}
      <CodeRefList
        references={[
          { label: 'DBSA Matcher Implementatie', path: 'research/track1/h04_dbsa/models.py', description: 'Gated MLP architectuur met Sinkhorn optimalisatielaag.' },
          { label: 'Feature Extractie Kolomstatistieken', path: 'research/track1/h04_dbsa/features.py', description: 'Berekent entropie, null-rates, regex matchers en embedding centroïden.' },
          { label: 'SOTAB-SM Evaluatie Benchmark', path: 'research/track1/h04_dbsa/evaluate.py', description: 'Toetst precisie, recall en bipartiete constraint-integriteit.' },
          { label: 'Onderzoekssamenvatting H4', path: 'research/track1/h04_dbsa/SUMMARY.md', description: 'Uitgebreide resultatenmatrix op 12 geobfusceerde tabellen.' }
        ]}
      />
    </div>
  );
};
