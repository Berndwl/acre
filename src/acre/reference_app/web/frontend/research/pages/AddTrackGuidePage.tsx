import React, { useState } from 'react';
import { PlusCircle, FileCode, Check, Copy, Sparkles, BookOpen, Layers } from 'lucide-react';

export const AddTrackGuidePage: React.FC = () => {
  const [trackId, setTrackId] = useState('h13_memory');
  const [hypothesis, setHypothesis] = useState('H13');
  const [title, setTitle] = useState('Episodisch Geheugen via Hierarchische Graph Clustering');
  const [category, setCategory] = useState('Geheugen & Toestand');
  const [status, setStatus] = useState<'SUPPORTED' | 'INCONCLUSIVE' | 'NOT_SUPPORTED'>('SUPPORTED');
  const [latency, setLatency] = useState('0.25');
  const [copied, setCopied] = useState(false);

  const generatedCode = `// 1. Voeg toe aan src/acre/reference_app/web/frontend/research/registry.ts:
{
  id: '${trackId}',
  hypothesis: '${hypothesis}',
  trackNumber: 13,
  title: '${title}',
  shortTitle: '${hypothesis}: ${title.split(' ')[0]}',
  category: '${category}',
  status: '${status}',
  statusLabel: '${status === 'SUPPORTED' ? 'Ondersteund' : status === 'INCONCLUSIVE' ? 'Partieel' : 'Niet Ondersteund'}',
  verdictDetail: 'Empirisch getoetst op lokale ACRE benchmarks.',
  summary: 'Korte toelichting van de onderzoeksvraag en behaalde resultaten.',
  researchQuestion: 'Kan de nieuwe methode traditionele LLMs overtreffen?',
  coreInsight: 'Kerninzicht uit het experimentele onderzoek.',
  baseline: 'Bestaande state-of-the-art baseline.',
  falsificationCriterion: 'Kwantitatieve drempel voor falsificatie.',
  latencyMs: ${parseFloat(latency) || 0.5},
  accuracyLabel: '98.5%',
  vramFootprint: '0 MB (CPU)',
  keyMetrics: [
    { label: 'Nauwkeurigheid', value: '98.5%', benchmark: '82.0%', isPositive: true },
    { label: 'Latency (CPU)', value: '${latency} ms', benchmark: '1200 ms', isPositive: true }
  ],
  comparisonTable: [
    { aspect: 'Latency', traditional: '1200 ms (LLM)', acreApproach: '${latency} ms (In-process)', highlight: true }
  ],
  pipelineSteps: [
    { number: '1', title: 'Input', description: 'Ontvangt toestand', technology: 'ACRE Runtime' },
    { number: '2', title: 'Evaluatie', description: 'Berekent uitkomst', technology: 'Geleerde Head' }
  ],
  codeReferences: [
    { label: 'Implementatie', path: 'research/track1/${trackId}/run.py', description: 'Benchmark script' }
  ],
  pitfalls: ['Beschrijf hier bekende valkuilen of randgevallen.'],
  component: ${hypothesis}Page
}`;

  const copyToClipboard = () => {
    navigator.clipboard.writeText(generatedCode);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Header */}
      <div>
        <span className="text-xs font-mono text-emerald-400 uppercase tracking-wider bg-emerald-950/40 border border-emerald-800/30 px-2.5 py-1 rounded-full">
          Ontwikkelaarshandleiding & Extensibiliteit
        </span>
        <h1 className="text-2xl md:text-3xl font-semibold tracking-tight text-zinc-100 mt-2">
          Hoe Voeg Je Nieuwe Research Tracks Toe?
        </h1>
        <p className="text-sm text-zinc-400 mt-2 max-w-3xl leading-relaxed">
          De Research Explorer is 100% modulair ontworpen. Je kunt eenvoudig nieuwe hypothesen (bijv. H13, H14) 
          of een compleet nieuw programma (bijv. <strong>Track 2: Multi-Agent Orchestratie</strong>) toevoegen 
          in 3 eenvoudige stappen.
        </p>
      </div>

      {/* 3 Simple Steps */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-[#141916] border border-[#232f26] rounded-xl p-5">
          <div className="w-7 h-7 rounded-full bg-[#203628] text-emerald-300 font-mono text-xs flex items-center justify-center font-bold mb-3">
            1
          </div>
          <h3 className="text-sm font-semibold text-zinc-200 mb-1">Maak een Pagina Component</h3>
          <p className="text-xs text-zinc-400 leading-relaxed">
            Maak een nieuw bestand aan in <code>pages/</code> (bijv. <code>H13MemoryPage.tsx</code>) met je visualisaties, 
            diagrammen en interactieve simulator.
          </p>
        </div>

        <div className="bg-[#141916] border border-[#232f26] rounded-xl p-5">
          <div className="w-7 h-7 rounded-full bg-[#203628] text-emerald-300 font-mono text-xs flex items-center justify-center font-bold mb-3">
            2
          </div>
          <h3 className="text-sm font-semibold text-zinc-200 mb-1">Registreer in Registry</h3>
          <p className="text-xs text-zinc-400 leading-relaxed">
            Voeg het track-object toe aan de array in <code>registry.ts</code>. De linker navbar, zoekbalk en het dashboard 
            werken zichzelf automatisch bij!
          </p>
        </div>

        <div className="bg-[#141916] border border-[#232f26] rounded-xl p-5">
          <div className="w-7 h-7 rounded-full bg-[#203628] text-emerald-300 font-mono text-xs flex items-center justify-center font-bold mb-3">
            3
          </div>
          <h3 className="text-sm font-semibold text-zinc-200 mb-1">Herbouw de Bundle</h3>
          <p className="text-xs text-zinc-400 leading-relaxed">
            Voer <code>npm run build:research</code> uit in <code>src/acre/reference_app/web/frontend</code>. 
            De nieuwe pagina is direct live beschikbaar in de webapp.
          </p>
        </div>
      </div>

      {/* Interactive Code Generator */}
      <div className="bg-[#121614] border border-[#232c25] rounded-xl p-6 shadow-lg">
        <div className="flex items-center gap-2 mb-4 pb-3 border-b border-[#202821]">
          <Sparkles size={16} className="text-emerald-400" />
          <h3 className="text-sm font-semibold text-zinc-100">Interactieve Track Code Generator</h3>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-5 text-xs">
          <div>
            <label className="text-zinc-400 block mb-1">Track ID (unieke slug):</label>
            <input 
              type="text" 
              value={trackId} 
              onChange={(e) => setTrackId(e.target.value)}
              className="w-full bg-[#171d19] border border-[#263329] rounded px-3 py-1.5 text-zinc-200 font-mono"
            />
          </div>

          <div>
            <label className="text-zinc-400 block mb-1">Hypothese Label:</label>
            <input 
              type="text" 
              value={hypothesis} 
              onChange={(e) => setHypothesis(e.target.value)}
              className="w-full bg-[#171d19] border border-[#263329] rounded px-3 py-1.5 text-zinc-200 font-mono"
            />
          </div>

          <div>
            <label className="text-zinc-400 block mb-1">Titel van het Onderzoek:</label>
            <input 
              type="text" 
              value={title} 
              onChange={(e) => setTitle(e.target.value)}
              className="w-full bg-[#171d19] border border-[#263329] rounded px-3 py-1.5 text-zinc-200"
            />
          </div>

          <div>
            <label className="text-zinc-400 block mb-1">Categorie / Pijler:</label>
            <input 
              type="text" 
              value={category} 
              onChange={(e) => setCategory(e.target.value)}
              className="w-full bg-[#171d19] border border-[#263329] rounded px-3 py-1.5 text-zinc-200"
            />
          </div>

          <div>
            <label className="text-zinc-400 block mb-1">Empirische Status:</label>
            <select
              value={status}
              onChange={(e) => setStatus(e.target.value as any)}
              className="w-full bg-[#171d19] border border-[#263329] rounded px-3 py-1.5 text-zinc-200 font-mono"
            >
              <option value="SUPPORTED">SUPPORTED (Ondersteund)</option>
              <option value="INCONCLUSIVE">INCONCLUSIVE (Partieel)</option>
              <option value="NOT_SUPPORTED">NOT_SUPPORTED (Falsificatie)</option>
            </select>
          </div>

          <div>
            <label className="text-zinc-400 block mb-1">Gemeten Latency (ms):</label>
            <input 
              type="text" 
              value={latency} 
              onChange={(e) => setLatency(e.target.value)}
              className="w-full bg-[#171d19] border border-[#263329] rounded px-3 py-1.5 text-zinc-200 font-mono"
            />
          </div>
        </div>

        {/* Code Box Output */}
        <div className="relative">
          <div className="flex items-center justify-between pb-2 mb-2 text-zinc-400 text-xs font-mono">
            <span>Genereerde TypeScript Code voor registry.ts:</span>
            <button
              onClick={copyToClipboard}
              className="flex items-center gap-1.5 px-3 py-1 rounded bg-[#223526] hover:bg-[#2b4430] text-emerald-300 transition-colors text-xs font-sans font-medium"
            >
              {copied ? <Check size={13} /> : <Copy size={13} />}
              <span>{copied ? 'Gekopieerd!' : 'Kopieer Snippet'}</span>
            </button>
          </div>

          <pre className="p-4 bg-[#0d110f] border border-[#1f2821] rounded-lg text-[11px] font-mono text-zinc-300 overflow-x-auto max-h-80 leading-relaxed">
            {generatedCode}
          </pre>
        </div>
      </div>
    </div>
  );
};
