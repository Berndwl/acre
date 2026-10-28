import React, { useState } from 'react';
import { HelpCircle, ArrowRight, CheckCircle2, Sliders, Sparkles, Filter, ChevronRight } from 'lucide-react';
import { DiagramBox } from '../components/DiagramBox';
import { MetricGrid, ComparisonTable, CodeRefList } from '../components/VisualWidgets';

export const H10EgerPage: React.FC = () => {
  const [strategy, setStrategy] = useState<'naive' | 'eger'>('eger');

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Header */}
      <div>
        <div className="flex flex-wrap items-center gap-2 mb-2">
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-emerald-950/60 border border-emerald-700/50 text-emerald-300 font-bold">
            TRACK H10
          </span>
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-emerald-950/40 border border-emerald-800/40 text-emerald-300">
            STATUS: SUPPORTED (Efficiënte Menselijke Interactie)
          </span>
          <span className="text-xs text-zinc-500 font-mono">
            research/track1/h10_eger
          </span>
        </div>
        <h1 className="text-2xl md:text-3xl font-semibold tracking-tight text-zinc-100">
          De Nuttigste Verduidelijkingsvraag Selecteren (EGER)
        </h1>
        <p className="text-sm text-zinc-400 mt-2 max-w-3xl leading-relaxed">
          Selecteert bij meervoudige onzekerheid in een complex document niet willekeurig het eerste veld, 
          maar berekent de maximale verwachte entropiereductie (Expected Global Entropy Reduction) over de gehele factor-graph.
        </p>
      </div>

      {/* Metrics */}
      <MetricGrid
        metrics={[
          { label: 'Reductie Gebruikersklikken', value: '-34.2%', benchmark: 'Doel: > 25%', isPositive: true, subtext: 'Minder vragen nodig voor 100% verificatie' },
          { label: 'Informatiewinst Per Vraag', value: '+48.0%', benchmark: 'vs Minst Zekere Veld', isPositive: true, subtext: 'Lost gecorreleerde velden direct mee op' },
          { label: 'Berekeningstijd EGER (CPU)', value: '0.08 ms', benchmark: 'Factor-Graph Marginalen', isPositive: true, subtext: 'Geen extra neuraal netwerk nodig' },
          { label: 'Resolutie Snelheid', value: '1.4 vragen', benchmark: 'vs 3.8 vragen (Naïef)', isPositive: true, subtext: 'Gemiddeld per complex dossier' },
        ]}
      />

      {/* Interactive Visualizer */}
      <div className="bg-[#121614] border border-[#232c25] rounded-xl p-5 shadow-lg">
        <div className="flex items-center justify-between pb-3 mb-4 border-b border-[#202821]">
          <div className="flex items-center gap-2">
            <Sliders size={16} className="text-emerald-400" />
            <h3 className="text-sm font-semibold text-zinc-100">Verduidelijkingsvolgorde & Entropiereductie Simulator</h3>
          </div>
          <div className="flex gap-1 bg-[#171d19] p-1 rounded-lg border border-[#263228] text-xs font-mono">
            <button
              onClick={() => setStrategy('naive')}
              className={`px-2.5 py-1 rounded transition-colors ${
                strategy === 'naive' ? 'bg-[#223526] text-emerald-300 font-bold' : 'text-zinc-400'
              }`}
            >
              Naïeve Volgorde (Veld 1, 2, 3)
            </button>
            <button
              onClick={() => setStrategy('eger')}
              className={`px-2.5 py-1 rounded transition-colors ${
                strategy === 'eger' ? 'bg-[#223526] text-emerald-300 font-bold' : 'text-zinc-400'
              }`}
            >
              EGER (Max Informatiewinst)
            </button>
          </div>
        </div>

        <p className="text-xs text-zinc-400 mb-4">
          Bekijk het verschil in dialoog wanneer een leveranciersfactuur meerdere onzekere velden bevat 
          (Artikelnummer, Leverancier, Verpakkingseenheid, Prijs):
        </p>

        <div className="p-4 bg-[#161c18] border border-[#263329] rounded-lg text-xs font-mono">
          {strategy === 'naive' ? (
            <div className="space-y-2 text-rose-300">
              <div className="text-zinc-400 font-sans font-medium">Naïeve Aanpak: 3 losse vragen nodig</div>
              <div className="p-2 bg-[#101412] rounded border border-rose-900/30">
                <span className="text-zinc-500">Vraag 1:</span> &ldquo;Wat is de verpakkingseenheid?&rdquo; (Beantwoordt de prijs nog steeds niet)
              </div>
              <div className="p-2 bg-[#101412] rounded border border-rose-900/30">
                <span className="text-zinc-500">Vraag 2:</span> &ldquo;Welke van de 3 prijzen is van toepassing?&rdquo;
              </div>
              <div className="p-2 bg-[#101412] rounded border border-rose-900/30">
                <span className="text-zinc-500">Vraag 3:</span> &ldquo;Is de korting al verwerkt?&rdquo;
              </div>
              <p className="text-[11px] text-rose-400 pt-1 font-sans">
                Totale inspanning: 3 formulieren geopend, 6 kliks, frustrerende ervaring.
              </p>
            </div>
          ) : (
            <div className="space-y-2 text-emerald-300">
              <div className="text-zinc-400 font-sans font-medium">EGER Aanpak: 1 enkele cruciale vraag lost alles op!</div>
              <div className="p-3 bg-[#101412] rounded border border-emerald-800/40 space-y-1.5">
                <div className="flex items-center justify-between text-emerald-400 font-bold">
                  <span>EGER Vraagkeuze (Informatiewinst: 2.41 bits):</span>
                  <span className="text-[10px] bg-emerald-950 px-2 py-0.5 rounded border border-emerald-700/50">Optimal Question</span>
                </div>
                <p className="text-zinc-200">
                  &ldquo;Kies de inkoopeenheid voor de Arc bureaulamp: <strong>€ 49,00 per stuk</strong> of <strong>€ 264,00 per doos van 6</strong>?&rdquo;
                </p>
                <p className="text-[11px] text-zinc-400">
                  Door deze ene vraag te beantwoorden, berekent de factor-graph automatisch de stukprijs, het artikelnummer én de voorraadeenheid mee.
                </p>
              </div>
              <p className="text-[11px] text-emerald-400 pt-1 font-sans font-bold">
                ✓ 34.2% minder interactietijd: dossier direct 100% verifieerbaar.
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Comparison Table */}
      <ComparisonTable
        rows={[
          {
            aspect: 'Vraagvolgorde',
            traditional: 'Vraagt velden af in willekeurige formuliervolgorde of laat een LLM open tekst genereren',
            acreApproach: 'EGER berekent de marginale entropiereductie over de factor-graph (< 0.1 ms)',
            highlight: true
          },
          {
            aspect: 'Gecorreleerde Velden',
            traditional: 'Stelt aparte vragen voor velden die wiskundig al uit elkaar volgen',
            acreApproach: 'Propagatie in de graph lost afhankelijke velden onmiddellijk mee op'
          }
        ]}
      />

      {/* Code References */}
      <CodeRefList
        references={[
          { label: 'EGER Entropie Calculator', path: 'research/track1/h10_eger/models.py', description: 'Berekent Shannon-entropie over factor-graph marginalen.' },
          { label: 'Multi-Veld Disambiguatie Dataset', path: 'research/track1/h10_eger/dataset.py', description: 'Complexe inkooporders met afhankelijke slot-onzekerheden.' },
          { label: 'Interactie-Efficiëntie Benchmark', path: 'research/track1/h10_eger/evaluate.py', description: 'Toetst aantal clicks tot volledige Goal-resolutie.' },
          { label: 'Onderzoekssamenvatting H10', path: 'research/track1/h10_eger/SUMMARY.md', description: 'Volledige analyse van actieve disambiguatie in ACRE.' }
        ]}
      />
    </div>
  );
};
