import React, { useState } from 'react';
import { Layers, CheckCircle2, Sliders, Box, Eye, LayoutTemplate, Sparkles } from 'lucide-react';
import { DiagramBox } from '../components/DiagramBox';
import { MetricGrid, ComparisonTable, CodeRefList } from '../components/VisualWidgets';

export const H05DomPage: React.FC = () => {
  const [mode, setMode] = useState<'text' | 'vision_only' | 'dom_vg'>('dom_vg');

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Header */}
      <div>
        <div className="flex flex-wrap items-center gap-2 mb-2">
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-emerald-950/60 border border-emerald-700/50 text-emerald-300 font-bold">
            TRACK H5
          </span>
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-emerald-950/40 border border-emerald-800/40 text-emerald-300">
            STATUS: SUPPORTED (Doorbraak in Web-Extractie)
          </span>
          <span className="text-xs text-zinc-500 font-mono">
            research/track1/h05_dom
          </span>
        </div>
        <h1 className="text-2xl md:text-3xl font-semibold tracking-tight text-zinc-100">
          DOM en Lokale Beeldregio&apos;s voor Robuuste Web-Extractie (DOM-VG)
        </h1>
        <p className="text-sm text-zinc-400 mt-2 max-w-3xl leading-relaxed">
          Koppelt 2D-geometrische coördinaten en DOM-hiërarchie aan lokale visuele crops uit EmbeddingGemma 2. 
          Voorkomt de bekende &apos;permutatie-blindheid&apos; van full-screen vision transformers op tabellen en formulieren.
        </p>
      </div>

      {/* Metrics */}
      <MetricGrid
        metrics={[
          { label: 'Winst vs Tekst-Only Baseline', value: '+58.3 pt', benchmark: 'F1 0.139 → 0.722', isPositive: true, subtext: 'Op CSS-gemuteerde pagina\'s' },
          { label: 'Kandidaatregio Reductie', value: '-70.4%', benchmark: '22 → 6.8 nodes', isPositive: true, subtext: 'Gerichte region proposal filtering' },
          { label: 'Permutatie Robuustheid', value: '100.0%', benchmark: 'Volledig Opgelost', isPositive: true, subtext: 'Excl. vs Incl. BTW correct gescheiden' },
          { label: 'Extractie Latency', value: '38.4 ms', benchmark: '4500 ms (VLM API)', isPositive: true, subtext: 'Inclusief visuele cropping' },
        ]}
      />

      {/* Interactive Mode Simulator */}
      <div className="bg-[#121614] border border-[#232c25] rounded-xl p-5 shadow-lg">
        <div className="flex flex-wrap items-center justify-between pb-3 mb-4 border-b border-[#202821] gap-2">
          <div className="flex items-center gap-2">
            <LayoutTemplate size={16} className="text-emerald-400" />
            <h3 className="text-sm font-semibold text-zinc-100">Permutatie-Blindheid & Region Cropping Simulator</h3>
          </div>
          <div className="flex gap-1 bg-[#171d19] p-1 rounded-lg border border-[#263228] text-xs font-mono">
            <button
              onClick={() => setMode('text')}
              className={`px-2 py-1 rounded transition-colors ${mode === 'text' ? 'bg-[#223526] text-emerald-300 font-bold' : 'text-zinc-400'}`}
            >
              Tekst-Only (Gestripte HTML)
            </button>
            <button
              onClick={() => setMode('vision_only')}
              className={`px-2 py-1 rounded transition-colors ${mode === 'vision_only' ? 'bg-[#223526] text-emerald-300 font-bold' : 'text-zinc-400'}`}
            >
              Full-Screen VLM
            </button>
            <button
              onClick={() => setMode('dom_vg')}
              className={`px-2 py-1 rounded transition-colors ${mode === 'dom_vg' ? 'bg-[#223526] text-emerald-300 font-bold' : 'text-zinc-400'}`}
            >
              DOM-VG (Geometrie + Crop)
            </button>
          </div>
        </div>

        {/* Visual Simulated Web Element */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="p-4 bg-[#161c18] border border-[#263329] rounded-lg">
            <span className="text-[11px] font-medium text-zinc-300 block mb-2">Simulatie Factuurtabel (Visueel):</span>
            <div className="border border-[#2f3d32] rounded p-3 bg-[#0d120f] space-y-2 text-xs font-mono">
              <div className="flex justify-between border-b border-[#1f2821] pb-1 text-zinc-400">
                <span>Omschrijving</span>
                <span>Bedrag</span>
              </div>
              <div className="flex justify-between text-zinc-300">
                <span>Subtotaal Excl. BTW</span>
                <span className="text-emerald-400">€ 100,00</span>
              </div>
              <div className="flex justify-between text-zinc-300">
                <span>Totaal Incl. 21% BTW</span>
                <span className="text-amber-400">€ 121,00</span>
              </div>
            </div>
          </div>

          <div className="p-4 bg-[#161c18] border border-[#263329] rounded-lg flex flex-col justify-between">
            <div>
              <span className="text-[11px] font-medium text-zinc-300 block mb-1">Extractieresultaat voor &apos;Prijs Excl. BTW&apos;:</span>
              {mode === 'text' && (
                <div className="text-rose-400 text-xs font-mono space-y-1">
                  <p>F1 Score: 0.139 (Faalt bij gewijzigde div/CSS structuren)</p>
                  <p className="text-[11px] text-zinc-400">Gestripte tekst verliest relatie tussen label en bedrag in flexbox layout.</p>
                </div>
              )}
              {mode === 'vision_only' && (
                <div className="text-amber-400 text-xs font-mono space-y-1">
                  <p>Permutatie-Blindheid: Score 0.491</p>
                  <p className="text-[11px] text-zinc-400">Full-screen embedding comprimeert de hele pagina; kan de rijposities niet betrouwbaar scheiden.</p>
                </div>
              )}
              {mode === 'dom_vg' && (
                <div className="text-emerald-400 text-xs font-mono space-y-1">
                  <p>F1 Score: 0.722 (+58.3pt Winst) ✓</p>
                  <p className="text-[11px] text-zinc-300">DOM-VG cropt de bounding box [x:140, y:280, w:180, h:32] en groundt het bedrag exact aan het label.</p>
                </div>
              )}
            </div>

            <div className="text-[10px] font-mono text-zinc-500 pt-2 border-t border-[#222d25]">
              Methode: {mode === 'dom_vg' ? '2D Bounding Box + Local Crop + Cross-Encoder' : 'Globale representatie'}
            </div>
          </div>
        </div>
      </div>

      {/* Comparison Table */}
      <ComparisonTable
        rows={[
          {
            aspect: 'Robuustheid bij CSS/DOM Mutaties',
            traditional: 'Breekt zodra een webshop van class-names wisselt of divs nest in shadow DOM',
            acreApproach: 'DOM-VG koppelt ruimtelijke layout direct aan lokale beeldregio\'s (+58.3pt F1)',
            highlight: true
          },
          {
            aspect: 'Verwerking van Tabellen',
            traditional: 'Gevoelig voor kolomverwisselingen en permutatie-blindheid',
            acreApproach: 'Ruimtelijke bounding box (x, y, w, h) houdt labels en cellen onlosmakelijk verbonden'
          },
          {
            aspect: 'Invoergrootte & Tokens',
            traditional: 'Hele pagina als megapixel-afbeelding naar een zware multimodale cloud-API sturen',
            acreApproach: 'DOM tree filtert 70.4% van de ruis weg; alleen kandidaatregio\'s worden ge-embed'
          }
        ]}
      />

      {/* Code References */}
      <CodeRefList
        references={[
          { label: 'DOM-VG Grounding Model', path: 'research/track1/h05_dom/models.py', description: 'Cross-modale triplet margin loss over beeldregio\'s en DOM-nodes.' },
          { label: 'WebSRC / Factuur Scrape Benchmark', path: 'research/track1/h05_dom/dataset.py', description: 'Webpagina-snapshots met CSS-obfuscatie en dynamische templates.' },
          { label: 'Geometrische Feature Pipeline', path: 'research/track1/h05_dom/features.py', description: 'Berekent genormaliseerde 2D-coördinaten en DOM-pad relaties.' },
          { label: 'Volledig Eindrapport H5', path: 'research/track1/h05_dom/SUMMARY.md', description: 'Gedetailleerde analyse van de +58.3pt winst en grenzen van de visiemodule.' }
        ]}
      />
    </div>
  );
};
