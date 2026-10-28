import React, { useState, useEffect } from 'react';
import { createRoot } from 'react-dom/client';
import { 
  Menu, X, ChevronRight, ArrowLeft, ArrowRight, Share2, Check, 
  ExternalLink, Compass, Layers3, BookOpen, Sparkles
} from 'lucide-react';
import { RESEARCH_TRACKS, RESEARCH_CATEGORIES, getTrackById } from './registry';
import { SidebarNav } from './components/SidebarNav';
import { OverviewPage } from './pages/OverviewPage';
import { ArchitecturePage } from './pages/ArchitecturePage';
import { AddTrackGuidePage } from './pages/AddTrackGuidePage';

function App() {
  const [currentView, setCurrentView] = useState<string>(() => {
    const hash = window.location.hash.replace('#/', '').replace('#', '');
    if (hash.startsWith('track/')) return hash.replace('track/', '');
    if (['overview', 'architecture', 'add-track'].includes(hash)) return hash;
    return 'overview';
  });

  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [copiedLink, setCopiedLink] = useState(false);

  // Synchronize with URL hash
  const navigateTo = (viewId: string) => {
    setCurrentView(viewId);
    if (['overview', 'architecture', 'add-track'].includes(viewId)) {
      window.location.hash = `#/${viewId}`;
    } else {
      window.location.hash = `#/track/${viewId}`;
    }
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  useEffect(() => {
    const handleHashChange = () => {
      const hash = window.location.hash.replace('#/', '').replace('#', '');
      if (hash.startsWith('track/')) {
        setCurrentView(hash.replace('track/', ''));
      } else if (['overview', 'architecture', 'add-track'].includes(hash)) {
        setCurrentView(hash);
      }
    };

    window.addEventListener('hashchange', handleHashChange);
    return () => window.removeEventListener('hashchange', handleHashChange);
  }, []);

  const activeTrack = getTrackById(currentView);

  // Prev / Next track navigation
  const trackIndex = RESEARCH_TRACKS.findIndex(t => t.id === currentView);
  const prevTrack = trackIndex > 0 ? RESEARCH_TRACKS[trackIndex - 1] : null;
  const nextTrack = trackIndex >= 0 && trackIndex < RESEARCH_TRACKS.length - 1 ? RESEARCH_TRACKS[trackIndex + 1] : null;

  const copyPageLink = () => {
    navigator.clipboard.writeText(window.location.href);
    setCopiedLink(true);
    setTimeout(() => setCopiedLink(false), 2000);
  };

  return (
    <div className="min-h-screen bg-[#0a0d0c] text-zinc-100 flex font-sans antialiased">
      {/* Left Navigation Bar */}
      <SidebarNav
        tracks={RESEARCH_TRACKS}
        categories={RESEARCH_CATEGORIES}
        currentTrackId={currentView}
        onSelectTrack={navigateTo}
        isOpenMobile={mobileNavOpen}
        onCloseMobile={() => setMobileNavOpen(false)}
      />

      {/* Main Content Area */}
      <div className="flex-1 lg:pl-72 md:lg:pl-80 flex flex-col min-w-0 min-h-screen">
        {/* Top Header Bar */}
        <header className="sticky top-0 z-30 h-14 bg-[#0e1210]/90 backdrop-blur-md border-b border-[#1f2822] px-4 md:px-8 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileNavOpen(true)}
              className="lg:hidden p-1.5 rounded-md text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800"
              aria-label="Open navigatie"
            >
              <Menu size={18} />
            </button>

            {/* Breadcrumb Navigation */}
            <nav className="flex items-center gap-1.5 text-xs text-zinc-400 font-mono">
              <button 
                onClick={() => navigateTo('overview')}
                className="hover:text-emerald-400 transition-colors"
              >
                Research
              </button>
              <ChevronRight size={12} className="text-zinc-600" />
              <span>Track 1</span>
              {activeTrack && (
                <>
                  <ChevronRight size={12} className="text-zinc-600" />
                  <span className="text-emerald-300 font-bold truncate max-w-[140px] md:max-w-xs">
                    {activeTrack.hypothesis}: {activeTrack.shortTitle.split(':')[1] || activeTrack.shortTitle}
                  </span>
                </>
              )}
              {currentView === 'overview' && (
                <>
                  <ChevronRight size={12} className="text-zinc-600" />
                  <span className="text-emerald-300 font-bold">Dashboard & Matrix</span>
                </>
              )}
              {currentView === 'architecture' && (
                <>
                  <ChevronRight size={12} className="text-zinc-600" />
                  <span className="text-emerald-300 font-bold">Systeemarchitectuur</span>
                </>
              )}
              {currentView === 'add-track' && (
                <>
                  <ChevronRight size={12} className="text-zinc-600" />
                  <span className="text-emerald-300 font-bold">Track Toevoegen</span>
                </>
              )}
            </nav>
          </div>

          {/* Quick Actions */}
          <div className="flex items-center gap-2">
            <button
              onClick={copyPageLink}
              title="Kopieer directe link naar deze pagina"
              className="p-1.5 rounded-md text-zinc-400 hover:text-zinc-200 hover:bg-[#19211c] transition-colors border border-transparent hover:border-[#263329] text-xs flex items-center gap-1.5"
            >
              {copiedLink ? <Check size={14} className="text-emerald-400" /> : <Share2 size={14} />}
              <span className="hidden sm:inline text-[11px] font-mono">
                {copiedLink ? 'Gekopieerd' : 'Delen'}
              </span>
            </button>

            <a
              href="/showcase"
              className="px-2.5 py-1 rounded-md bg-[#16221a] hover:bg-[#1e2f24] text-emerald-300 border border-emerald-800/40 text-xs font-mono transition-colors flex items-center gap-1"
            >
              <span>Productdemo</span>
              <ExternalLink size={11} />
            </a>
          </div>
        </header>

        {/* Dynamic View Page Body */}
        <main className="flex-1 p-4 md:p-8 max-w-6xl w-full mx-auto">
          {currentView === 'overview' && (
            <OverviewPage tracks={RESEARCH_TRACKS} onSelectTrack={navigateTo} />
          )}

          {currentView === 'architecture' && (
            <ArchitecturePage />
          )}

          {currentView === 'add-track' && (
            <AddTrackGuidePage />
          )}

          {activeTrack && (
            <activeTrack.component />
          )}

          {/* Bottom Pagination (Prev / Next track buttons) */}
          {activeTrack && (
            <div className="mt-12 pt-6 border-t border-[#1f2821] flex flex-wrap items-center justify-between gap-4 font-mono text-xs">
              {prevTrack ? (
                <button
                  onClick={() => navigateTo(prevTrack.id)}
                  className="flex items-center gap-2 px-3 py-2 rounded-lg bg-[#141916] hover:bg-[#1b231f] border border-[#232f26] text-zinc-300 hover:text-white transition-all group"
                >
                  <ArrowLeft size={14} className="group-hover:-translate-x-1 transition-transform" />
                  <div className="text-left">
                    <span className="text-[10px] text-zinc-500 block">Vorige Hypothese</span>
                    <span className="font-semibold text-emerald-400">{prevTrack.hypothesis}: {prevTrack.shortTitle.split(':')[1] || prevTrack.shortTitle}</span>
                  </div>
                </button>
              ) : (
                <button
                  onClick={() => navigateTo('overview')}
                  className="flex items-center gap-2 px-3 py-2 rounded-lg bg-[#141916] hover:bg-[#1b231f] border border-[#232f26] text-zinc-300 hover:text-white transition-all"
                >
                  <ArrowLeft size={14} />
                  <span>← Naar Dashboard Overzicht</span>
                </button>
              )}

              {nextTrack ? (
                <button
                  onClick={() => navigateTo(nextTrack.id)}
                  className="flex items-center gap-2 px-3 py-2 rounded-lg bg-[#141916] hover:bg-[#1b231f] border border-[#232f26] text-zinc-300 hover:text-white transition-all ml-auto group"
                >
                  <div className="text-right">
                    <span className="text-[10px] text-zinc-500 block">Volgende Hypothese</span>
                    <span className="font-semibold text-emerald-400">{nextTrack.hypothesis}: {nextTrack.shortTitle.split(':')[1] || nextTrack.shortTitle}</span>
                  </div>
                  <ArrowRight size={14} className="group-hover:translate-x-1 transition-transform" />
                </button>
              ) : (
                <button
                  onClick={() => navigateTo('add-track')}
                  className="flex items-center gap-2 px-3 py-2 rounded-lg bg-[#1b2c20] hover:bg-[#233829] border border-emerald-700/50 text-emerald-300 transition-all ml-auto"
                >
                  <span>Nieuwe Track Toevoegen →</span>
                </button>
              )}
            </div>
          )}
        </main>

        {/* Global Footer */}
        <footer className="mt-auto border-t border-[#18201b] py-6 px-4 md:px-8 text-center text-xs text-zinc-500 font-mono">
          <div className="flex flex-wrap items-center justify-center gap-4">
            <span>ACRE Verified Control Runtime</span>
            <span>•</span>
            <span>Research Track 1: Neuro-Symbolische Architecturen</span>
            <span>•</span>
            <a href="/docs" className="text-zinc-400 hover:text-emerald-400 transition-colors">
              Developers API
            </a>
          </div>
        </footer>
      </div>
    </div>
  );
}

const container = document.getElementById('root');
if (container) {
  const root = createRoot(container);
  root.render(<App />);
}
