import React, { useState } from 'react';
import { 
  Compass, Layers, ShieldCheck, CheckCircle2, AlertTriangle, 
  Clock, Cpu, Database, ArrowRight, Zap, Filter, Award, Sparkles, ExternalLink
} from 'lucide-react';
import type { ResearchTrack } from '../types';

interface OverviewPageProps {
  tracks: ResearchTrack[];
  onSelectTrack: (trackId: string) => void;
}

export const OverviewPage: React.FC<OverviewPageProps> = ({ tracks, onSelectTrack }) => {
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [selectedCategory, setSelectedCategory] = useState<string>('ALL');

  const categories = Array.from(new Set(tracks.map(t => t.category)));

  const filtered = tracks.filter(t => {
    if (statusFilter !== 'ALL' && t.status !== statusFilter) return false;
    if (selectedCategory !== 'ALL' && t.category !== selectedCategory) return false;
    return true;
  });

  const supportedCount = tracks.filter(t => t.status === 'SUPPORTED').length;
  const inconclusiveCount = tracks.filter(t => t.status === 'INCONCLUSIVE').length;
  const notSupportedCount = tracks.filter(t => t.status === 'NOT_SUPPORTED').length;

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Hero Banner */}
      <div className="bg-gradient-to-br from-[#14231b] via-[#101713] to-[#0c0e0d] border border-[#233528] rounded-2xl p-6 md:p-8 shadow-xl">
        <div className="flex flex-wrap items-center justify-between gap-4 mb-4">
          <span className="text-xs font-mono text-emerald-400 px-3 py-1 rounded-full bg-emerald-950/70 border border-emerald-700/50 flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-emerald-400" />
            Programma-Audit Peildatum Oktober 2026
          </span>
          <div className="flex items-center gap-2 text-xs font-mono text-zinc-400">
            <span>SHA-256 Geverifieerd</span>
            <span className="text-zinc-600">|</span>
            <span>12 Hypothesen (H1 – H12)</span>
          </div>
        </div>

        <h1 className="text-2xl md:text-3xl lg:text-4xl font-normal tracking-tight text-zinc-100 max-w-3xl leading-snug">
          Neuro-Symbolische Controle-Architecturen op het Snijvlak van <span className="text-emerald-300 font-medium">Geverifieerde Uitvoering</span>
        </h1>

        <p className="text-sm md:text-base text-zinc-300 max-w-3xl mt-4 leading-relaxed font-normal">
          In plaats van onbegrensde autoregressieve LLMs te forceren in willekeurige tool-calling loops, 
          onderzoekt dit programma hoe algebraïsch begrensde runtimes (ACRE), multimodale embeddings (EmbeddingGemma 2), 
          span-extractors (GLiNER 2.5) en getypeerde property-graphs discrete beslissingen wiskundig bewijsbaar, 
          veilig en met sub-milliseconde latency afhandelen.
        </p>

        {/* Top KPI Cards */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mt-6 pt-6 border-t border-[#202e24]">
          <div className="bg-[#121915]/80 p-3.5 rounded-xl border border-[#233327]">
            <span className="text-[11px] text-zinc-400">Totaal Hypothesen</span>
            <p className="text-2xl font-bold font-mono text-zinc-100 mt-1">12</p>
            <span className="text-[10px] text-zinc-500 font-mono">H1 t/m H12 getest</span>
          </div>

          <div className="bg-[#121915]/80 p-3.5 rounded-xl border border-emerald-900/40">
            <span className="text-[11px] text-emerald-400">Empirisch Ondersteund</span>
            <p className="text-2xl font-bold font-mono text-emerald-300 mt-1">{supportedCount}</p>
            <span className="text-[10px] text-emerald-500/80 font-mono">Significante winst vs LLM</span>
          </div>

          <div className="bg-[#121915]/80 p-3.5 rounded-xl border border-amber-900/40">
            <span className="text-[11px] text-amber-400">Inconclusive / Partieel</span>
            <p className="text-2xl font-bold font-mono text-amber-300 mt-1">{inconclusiveCount}</p>
            <span className="text-[10px] text-amber-500/80 font-mono">Vereist verdere validatie</span>
          </div>

          <div className="bg-[#121915]/80 p-3.5 rounded-xl border border-rose-900/40">
            <span className="text-[11px] text-rose-400">Falsificaties / Waarschuwing</span>
            <p className="text-2xl font-bold font-mono text-rose-300 mt-1">{notSupportedCount}</p>
            <span className="text-[10px] text-rose-500/80 font-mono">Hypothese niet houdbaar</span>
          </div>
        </div>
      </div>

      {/* Core Audit Finding Alert */}
      <div className="bg-[#181f1a] border border-[#2a3c2e] rounded-xl p-5 flex items-start gap-4">
        <div className="w-9 h-9 rounded-lg bg-emerald-950 text-emerald-400 flex items-center justify-center flex-shrink-0 mt-0.5 border border-emerald-800/40">
          <ShieldCheck size={20} />
        </div>
        <div className="flex-1">
          <h3 className="text-sm font-semibold text-zinc-100">Onafhankelijke Audit Conclusie: Wat Werkt Echt?</h3>
          <p className="text-xs text-zinc-300 mt-1.5 leading-relaxed">
            De onafhankelijke integratie-audit toont aan dat <strong>eenvoudige, deterministische architecturen</strong> structureel superieur zijn aan zware neurale constructies:
            gewone getypeerde correctieretrieval (<strong>H2: +100% met 1 correctie</strong>), 
            ruimtelijke geometrische DOM-features (<strong>H5: +58.3pt F1</strong>), 
            discrete UI-patches (<strong>H6: 0 state-verlies</strong>) en 
            dubbele verificatiegates (<strong>H11: van 26.5% naar 2.9% foutpropagatie</strong>) bieden de hoogste stabiliteit in productie.
          </p>
        </div>
      </div>

      {/* Filterable Track Matrix */}
      <div className="bg-[#111513] border border-[#212b23] rounded-xl p-5">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
          <div>
            <h3 className="text-base font-semibold text-zinc-100">Research Track Matrix</h3>
            <p className="text-xs text-zinc-400 mt-0.5">Overzicht van alle getoetste hypothesen en kwantitatieve resultaten</p>
          </div>

          {/* Filters */}
          <div className="flex flex-wrap items-center gap-2">
            <div className="flex items-center gap-1 bg-[#171d19] p-1 rounded-lg border border-[#263228] text-xs font-mono">
              {['ALL', 'SUPPORTED', 'INCONCLUSIVE', 'NOT_SUPPORTED'].map((st) => (
                <button
                  key={st}
                  onClick={() => setStatusFilter(st)}
                  className={`px-2 py-1 rounded transition-colors ${
                    statusFilter === st 
                      ? 'bg-[#223526] text-emerald-300 font-bold' 
                      : 'text-zinc-400 hover:text-zinc-200'
                  }`}
                >
                  {st === 'ALL' ? 'Alle Statussen' : st === 'SUPPORTED' ? 'Ondersteund' : st === 'INCONCLUSIVE' ? 'Inconclusive' : 'Gefalsifieerd'}
                </button>
              ))}
            </div>

            <select
              value={selectedCategory}
              onChange={(e) => setSelectedCategory(e.target.value)}
              className="bg-[#171d19] border border-[#263228] text-xs text-zinc-300 rounded-lg px-2.5 py-1.5 focus:outline-none focus:border-emerald-600 font-mono"
            >
              <option value="ALL">Alle Pijlers</option>
              {categories.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </div>
        </div>

        {/* Matrix Table */}
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[#202a22] text-zinc-400 font-mono text-[11px] bg-[#141a16]">
                <th className="py-3 px-3 w-16">ID</th>
                <th className="py-3 px-3">Titel & Onderzoeksvraag</th>
                <th className="py-3 px-3 w-36">Pijler</th>
                <th className="py-3 px-3 w-28">Status</th>
                <th className="py-3 px-3 w-28">Latency</th>
                <th className="py-3 px-3 w-28">Nauwkeurigheid</th>
                <th className="py-3 px-3 w-20 text-right">Actie</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1b231d]">
              {filtered.map((track) => (
                <tr 
                  key={track.id}
                  onClick={() => onSelectTrack(track.id)}
                  className="hover:bg-[#161d18] cursor-pointer transition-colors group"
                >
                  <td className="py-3 px-3 font-mono font-bold text-emerald-400">
                    {track.hypothesis}
                  </td>
                  <td className="py-3 px-3">
                    <div className="font-medium text-zinc-200 group-hover:text-emerald-300 transition-colors">
                      {track.title}
                    </div>
                    <div className="text-[11px] text-zinc-400 line-clamp-1 mt-0.5">
                      {track.researchQuestion}
                    </div>
                  </td>
                  <td className="py-3 px-3 text-[11px] text-zinc-400 font-mono">
                    {track.category}
                  </td>
                  <td className="py-3 px-3">
                    <span className={`text-[10px] font-mono px-2 py-0.5 rounded border inline-block ${
                      track.status === 'SUPPORTED' 
                        ? 'bg-emerald-950/40 text-emerald-300 border-emerald-800/40' 
                        : track.status === 'INCONCLUSIVE'
                        ? 'bg-amber-950/40 text-amber-300 border-amber-800/40'
                        : 'bg-rose-950/40 text-rose-300 border-rose-800/40'
                    }`}>
                      {track.statusLabel}
                    </span>
                  </td>
                  <td className="py-3 px-3 font-mono text-[11px] text-zinc-300">
                    {track.latencyMs} ms
                  </td>
                  <td className="py-3 px-3 font-mono text-[11px] text-emerald-400">
                    {track.accuracyLabel}
                  </td>
                  <td className="py-3 px-3 text-right">
                    <span className="text-zinc-500 group-hover:text-emerald-400 inline-flex items-center gap-1 font-mono text-[11px]">
                      Details <ArrowRight size={12} />
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
