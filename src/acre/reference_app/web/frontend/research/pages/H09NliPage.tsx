import React, { useState } from 'react';
import { GitPullRequest, ArrowRight, CheckCircle2, Sliders, AlertCircle, Clock } from 'lucide-react';
import { DiagramBox } from '../components/DiagramBox';
import { MetricGrid, ComparisonTable, CodeRefList } from '../components/VisualWidgets';

export const H09NliPage: React.FC = () => {
  const [selectedPair, setSelectedPair] = useState<'conflict' | 'temporal' | 'entails'>('temporal');

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Header */}
      <div>
        <div className="flex flex-wrap items-center gap-2 mb-2">
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-emerald-950/60 border border-emerald-700/50 text-emerald-300 font-bold">
            TRACK H9
          </span>
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-emerald-950/40 border border-emerald-800/40 text-emerald-300">
            STATUS: SUPPORTED (Cruciaal voor Bronintegriteit)
          </span>
          <span className="text-xs text-zinc-500 font-mono">
            research/track1/h09_nli
          </span>
        </div>
        <h1 className="text-2xl md:text-3xl font-semibold tracking-tight text-zinc-100">
          Bronconflicten en Temporele Verschillen Onderscheiden (Graph-NLI)
        </h1>
        <p className="text-sm text-zinc-400 mt-2 max-w-3xl leading-relaxed">
          Koppelt een attribuut-geconditioneerde 3-weg cross-encoder aan de <code>SUPPORTED_BY</code> edges in de graph 
          om te bepalen of twee tegenstrijdige bronfragmenten een echte feitelijke tegenspraak vormen of een legitieme temporele herziening.
        </p>
      </div>

      {/* Metrics */}
      <MetricGrid
        metrics={[
          { label: 'Precisiewinst Conflict', value: '+14.2 pt', benchmark: 'vs DeBERTa-NLI', isPositive: true, subtext: 'Attribuut-geconditioneerde NLI' },
          { label: 'Temporele Detectie Acc', value: '94.6%', benchmark: 'Nieuwe Prijs vs Fout', isPositive: true, subtext: 'Herkent geldige update-reeksen' },
          { label: 'Cross-Encoder Latency', value: '4.8 ms', benchmark: '1100 ms (LLM Re-ranking)', isPositive: true, subtext: 'Lichtgewicht 340M encoder' },
          { label: 'Graph Edge Behoud', value: '100.0%', benchmark: 'SUPPORTED_BY Trace', isPositive: true, subtext: 'Herkomst blijft auditbaar bewaard' },
        ]}
      />

      {/* Interactive Conflict Classifier */}
      <div className="bg-[#121614] border border-[#232c25] rounded-xl p-5 shadow-lg">
        <div className="flex items-center justify-between pb-3 mb-4 border-b border-[#202821]">
          <div className="flex items-center gap-2">
            <Sliders size={16} className="text-emerald-400" />
            <h3 className="text-sm font-semibold text-zinc-100">3-Weg NLI Classificatie Simulator</h3>
          </div>
          <span className="text-[10px] font-mono text-zinc-500">Live Demonstratie</span>
        </div>

        <p className="text-xs text-zinc-400 mb-4">
          Selecteer twee conflicterende document-spans uit de graph en ontdek hoe Graph-NLI feitelijke fouten onderscheidt van updates in de tijd:
        </p>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 mb-4 text-xs font-mono">
          <button
            onClick={() => setSelectedPair('temporal')}
            className={`p-3 rounded-lg text-left transition-all border ${
              selectedPair === 'temporal' ? 'bg-[#1d2b20] text-emerald-300 border-emerald-600/50' : 'bg-[#151a17] text-zinc-400 border-[#222d25]'
            }`}
          >
            <div className="font-bold font-sans">Temporele Update</div>
            <div className="text-[10px] text-zinc-400 mt-1">&quot;Prijs was € 54 in 2025&quot; vs &quot;Nieuwe prijs € 49 per okt 2026&quot;</div>
          </button>

          <button
            onClick={() => setSelectedPair('conflict')}
            className={`p-3 rounded-lg text-left transition-all border ${
              selectedPair === 'conflict' ? 'bg-rose-950/40 text-rose-300 border-rose-600/50' : 'bg-[#151a17] text-zinc-400 border-[#222d25]'
            }`}
          >
            <div className="font-bold font-sans">Feitelijke Tegenstrijdigheid</div>
            <div className="text-[10px] text-zinc-400 mt-1">&quot;IBAN NL91 ABNA 041&quot; vs &quot;IBAN NL20 INGB 000&quot; op zelfde factuur</div>
          </button>

          <button
            onClick={() => setSelectedPair('entails')}
            className={`p-3 rounded-lg text-left transition-all border ${
              selectedPair === 'entails' ? 'bg-[#1a2620] text-emerald-300 border-emerald-600/50' : 'bg-[#151a17] text-zinc-400 border-[#222d25]'
            }`}
          >
            <div className="font-bold font-sans">Entailment (Bevestiging)</div>
            <div className="text-[10px] text-zinc-400 mt-1">&quot;Arc Bureaulamp Saliegroen&quot; vs &quot;ARC-204 (Groen)&quot;</div>
          </button>
        </div>

        {/* Live NLI Output */}
        <div className="p-4 bg-[#101412] border border-[#202922] rounded-lg font-mono text-xs">
          {selectedPair === 'temporal' && (
            <div className="text-emerald-400 space-y-1">
              <div className="flex items-center gap-2">
                <Clock size={14} />
                <span className="font-bold text-sm">Classificatie: TEMPORAL_UPDATE (P = 0.96)</span>
              </div>
              <p className="text-zinc-300 text-[11px] pt-1">
                Beide fragmenten zijn feitelijk waar. De ACRE-graph archiveert de oude waarde met tijdstempel en voert de nieuwe prijs door zonder escalatie naar een mens.
              </p>
            </div>
          )}

          {selectedPair === 'conflict' && (
            <div className="text-rose-400 space-y-1">
              <div className="flex items-center gap-2">
                <AlertCircle size={14} />
                <span className="font-bold text-sm">Classificatie: CONTRADICTS (P = 0.99) — Blokkade</span>
              </div>
              <p className="text-zinc-300 text-[11px] pt-1">
                Harde inconsistentie gedetecteerd voor attribuut <code>iban</code>. ACRE weigert autonome overschrijving en activeert de <code>ClarifyChoice</code> UI-component.
              </p>
            </div>
          )}

          {selectedPair === 'entails' && (
            <div className="text-emerald-400 space-y-1">
              <div className="flex items-center gap-2">
                <CheckCircle2 size={14} />
                <span className="font-bold text-sm">Classificatie: ENTAILS (P = 0.98)</span>
              </div>
              <p className="text-zinc-300 text-[11px] pt-1">
                De fragmenten refereren aan dezelfde semantische entiteit. Graph voegt een <code>SEMANTICALLY_SIMILAR</code> edge toe.
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Comparison Table */}
      <ComparisonTable
        rows={[
          {
            aspect: 'Behandeling van Wijzigingen in de Tijd',
            traditional: 'Standaard NLI classificeert een nieuwe prijs als CONTRADICTION en veroorzaakt onnodige escalaties',
            acreApproach: 'Graph-NLI herkent temporele volgorde (TEMPORAL_UPDATE) en bewaart versiehistorie',
            highlight: true
          },
          {
            aspect: 'Context-Conditioning',
            traditional: 'Ongeconditioneerde tekstpaar-classificatie zonder besef van het doelschema',
            acreApproach: 'Geconditioneerd op het specifieke schema-attribuut (bijv. prijs vs datum vs rekening)'
          }
        ]}
      />

      {/* Code References */}
      <CodeRefList
        references={[
          { label: 'Graph-NLI Cross-Encoder', path: 'research/track1/h09_nli/models.py', description: '3-weg NLI model met attribuut-prefix geconditioneerde attentie.' },
          { label: 'Bronconflict Dataset', path: 'research/track1/h09_nli/dataset.py', description: 'Gepairde SUPPORTED_BY bronfragmenten met menselijke conflictlabels.' },
          { label: 'NLI Evaluatie & Precisietests', path: 'research/track1/h09_nli/evaluate.py', description: 'Meet precisie op ENTAILS, CONTRADICTS en TEMPORAL klassen.' },
          { label: 'Onderzoeksrapport H9', path: 'research/track1/h09_nli/SUMMARY.md', description: 'Volledige analyse van temporele disambiguatie in de graph.' }
        ]}
      />
    </div>
  );
};
