import React, { useState } from 'react';
import { 
  Search, X, Compass, Layers3, ShieldCheck, CheckCircle2, 
  AlertCircle, HelpCircle, ChevronRight, PlusCircle, Sparkles, BookOpen, GitFork
} from 'lucide-react';
import type { ResearchTrack, ResearchCategory } from '../types';

interface SidebarNavProps {
  tracks: ResearchTrack[];
  categories: ResearchCategory[];
  currentTrackId: string;
  onSelectTrack: (trackId: string) => void;
  isOpenMobile: boolean;
  onCloseMobile: () => void;
}

const statusColor = (status: ResearchTrack['status']) => {
  switch (status) {
    case 'SUPPORTED': return 'bg-emerald-500/20 text-emerald-400 border-emerald-500/30';
    case 'INCONCLUSIVE': return 'bg-amber-500/20 text-amber-400 border-amber-500/30';
    case 'NOT_SUPPORTED': return 'bg-rose-500/20 text-rose-400 border-rose-500/30';
    case 'IN_PROGRESS': return 'bg-sky-500/20 text-sky-400 border-sky-500/30';
    default: return 'bg-zinc-500/20 text-zinc-400 border-zinc-500/30';
  }
};

const statusDot = (status: ResearchTrack['status']) => {
  switch (status) {
    case 'SUPPORTED': return 'bg-emerald-400';
    case 'INCONCLUSIVE': return 'bg-amber-400';
    case 'NOT_SUPPORTED': return 'bg-rose-400';
    case 'IN_PROGRESS': return 'bg-sky-400';
    default: return 'bg-zinc-400';
  }
};

export const SidebarNav: React.FC<SidebarNavProps> = ({
  tracks,
  categories,
  currentTrackId,
  onSelectTrack,
  isOpenMobile,
  onCloseMobile,
}) => {
  const [searchQuery, setSearchQuery] = useState('');

  const filteredTracks = tracks.filter(t => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return (
      t.title.toLowerCase().includes(q) ||
      t.hypothesis.toLowerCase().includes(q) ||
      t.shortTitle.toLowerCase().includes(q) ||
      t.category.toLowerCase().includes(q) ||
      t.summary.toLowerCase().includes(q)
    );
  });

  return (
    <>
      {/* Mobile backdrop */}
      {isOpenMobile && (
        <div 
          className="fixed inset-0 bg-black/60 backdrop-blur-sm z-40 lg:hidden"
          onClick={onCloseMobile}
        />
      )}

      <aside className={`
        fixed top-0 bottom-0 left-0 z-50 w-72 md:w-80 bg-[#0e1110] border-r border-[#222a24] 
        flex flex-col transition-transform duration-200 ease-in-out
        ${isOpenMobile ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}
      `}>
        {/* Header */}
        <div className="p-4 border-b border-[#222a24] flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-[#274e3c] text-emerald-300 flex items-center justify-center font-serif text-lg font-bold shadow-sm shadow-emerald-950">
              a
            </div>
            <div>
              <div className="flex items-center gap-1.5">
                <span className="font-semibold text-sm tracking-tight text-zinc-100">ACRE Research</span>
                <span className="text-[10px] px-1.5 py-0.5 rounded bg-emerald-950/60 text-emerald-400 border border-emerald-800/50 font-mono">
                  Track 1
                </span>
              </div>
              <p className="text-[11px] text-zinc-400">Verifieerbare Controle Architecturen</p>
            </div>
          </div>

          <button 
            onClick={onCloseMobile}
            className="lg:hidden p-1.5 text-zinc-400 hover:text-zinc-200 rounded-md hover:bg-zinc-800"
            aria-label="Sluit navigatie"
          >
            <X size={18} />
          </button>
        </div>

        {/* Global Hub Navigation */}
        <div className="px-3 pt-3 pb-2 space-y-1 border-b border-[#1b221d]">
          <button
            onClick={() => onSelectTrack('overview')}
            className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium transition-all ${
              currentTrackId === 'overview'
                ? 'bg-[#1b2d23] text-emerald-300 border border-emerald-700/40 shadow-sm'
                : 'text-zinc-300 hover:text-zinc-100 hover:bg-[#151a17]'
            }`}
          >
            <Compass size={15} className={currentTrackId === 'overview' ? 'text-emerald-400' : 'text-zinc-400'} />
            <span>Research Dashboard & Matrix</span>
          </button>

          <button
            onClick={() => onSelectTrack('architecture')}
            className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium transition-all ${
              currentTrackId === 'architecture'
                ? 'bg-[#1b2d23] text-emerald-300 border border-emerald-700/40 shadow-sm'
                : 'text-zinc-300 hover:text-zinc-100 hover:bg-[#151a17]'
            }`}
          >
            <Layers3 size={15} className={currentTrackId === 'architecture' ? 'text-emerald-400' : 'text-zinc-400'} />
            <span>Systeemarchitectuur Stack</span>
          </button>
        </div>

        {/* Search Bar */}
        <div className="p-3 border-b border-[#1b221d]">
          <div className="relative">
            <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-zinc-500" />
            <input
              type="text"
              placeholder="Zoek research track (bv. H1, DOM, latent)..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full bg-[#141816] border border-[#232d26] rounded-md pl-8 pr-7 py-1.5 text-xs text-zinc-200 placeholder-zinc-500 focus:outline-none focus:border-emerald-600 focus:ring-1 focus:ring-emerald-600"
            />
            {searchQuery && (
              <button 
                onClick={() => setSearchQuery('')}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-zinc-500 hover:text-zinc-300"
              >
                <X size={12} />
              </button>
            )}
          </div>
          <div className="flex items-center justify-between mt-2 px-1 text-[10px] text-zinc-500 font-mono">
            <span>{filteredTracks.length} tracks beschikbaar</span>
            <span>12 Hypothesen</span>
          </div>
        </div>

        {/* Track List (Scrollable) */}
        <div className="flex-1 overflow-y-auto p-3 space-y-4 custom-scrollbar">
          {categories.map((cat) => {
            const catTracks = filteredTracks.filter(t => cat.trackIds.includes(t.id));
            if (catTracks.length === 0) return null;

            return (
              <div key={cat.id} className="space-y-1">
                <div className="px-2 py-1 text-[10px] font-semibold tracking-wider uppercase text-zinc-400 flex items-center justify-between">
                  <span>{cat.title}</span>
                  <span className="text-zinc-600 font-mono font-normal">{catTracks.length}</span>
                </div>

                <div className="space-y-0.5">
                  {catTracks.map((track) => {
                    const isActive = currentTrackId === track.id;

                    return (
                      <button
                        key={track.id}
                        onClick={() => {
                          onSelectTrack(track.id);
                          onCloseMobile();
                        }}
                        className={`w-full group text-left px-2.5 py-2 rounded-md transition-all flex items-start gap-2.5 ${
                          isActive
                            ? 'bg-[#18291f] text-emerald-200 border border-emerald-600/40 shadow-sm'
                            : 'text-zinc-400 hover:text-zinc-200 hover:bg-[#141a16]'
                        }`}
                      >
                        <div className="mt-0.5 flex flex-col items-center">
                          <span className={`w-1.5 h-1.5 rounded-full ${statusDot(track.status)} mb-1`} />
                          <span className="text-[10px] font-mono px-1 py-0.2 rounded bg-zinc-800/80 text-zinc-400 group-hover:text-zinc-300">
                            {track.hypothesis}
                          </span>
                        </div>

                        <div className="flex-1 min-w-0">
                          <div className="flex items-center justify-between gap-1">
                            <span className="text-xs font-medium truncate group-hover:text-zinc-100">
                              {track.shortTitle}
                            </span>
                          </div>
                          <p className="text-[10px] text-zinc-500 line-clamp-1 group-hover:text-zinc-400 mt-0.5">
                            {track.title}
                          </p>
                        </div>

                        <span className={`text-[9px] px-1.5 py-0.5 rounded border self-center font-mono ${statusColor(track.status)}`}>
                          {track.status === 'SUPPORTED' ? 'PASS' : track.status === 'INCONCLUSIVE' ? 'INCON' : 'FAIL'}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>
            );
          })}

          {filteredTracks.length === 0 && (
            <div className="p-4 text-center text-xs text-zinc-500">
              Geen research tracks gevonden voor &ldquo;{searchQuery}&rdquo;.
            </div>
          )}
        </div>

        {/* Footer / Extensibility */}
        <div className="p-3 border-t border-[#1e2721] bg-[#0c0e0d] space-y-2">
          <button
            onClick={() => onSelectTrack('add-track')}
            className={`w-full flex items-center justify-between px-3 py-2 rounded-md text-xs font-medium border border-dashed transition-all ${
              currentTrackId === 'add-track'
                ? 'bg-emerald-950/40 border-emerald-600/60 text-emerald-300'
                : 'border-[#2d3a31] text-zinc-400 hover:text-zinc-200 hover:border-zinc-600 hover:bg-[#141a16]'
            }`}
          >
            <div className="flex items-center gap-2">
              <PlusCircle size={14} className="text-emerald-500" />
              <span>Nieuwe Track Toevoegen</span>
            </div>
            <span className="text-[10px] font-mono px-1.5 py-0.2 rounded bg-zinc-800 text-zinc-400">
              Modular
            </span>
          </button>

          <div className="flex items-center justify-between px-2 pt-1 text-[11px] text-zinc-500">
            <a 
              href="/showcase" 
              className="hover:text-emerald-400 flex items-center gap-1 transition-colors"
            >
              <span>← Naar Webapp</span>
            </a>
            <span className="font-mono text-[10px]">v1.0 (2026)</span>
          </div>
        </div>
      </aside>
    </>
  );
};
