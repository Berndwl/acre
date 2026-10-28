import React, { useState } from 'react';
import { Layers, Sliders, CheckCircle2, RefreshCw, Sparkles, Terminal, FileCode2 } from 'lucide-react';
import { DiagramBox } from '../components/DiagramBox';
import { MetricGrid, ComparisonTable, CodeRefList } from '../components/VisualWidgets';

export const H06PatchPage: React.FC = () => {
  const [patchMode, setPatchMode] = useState<'generative' | 'surgical'>('surgical');
  const [userInput, setUserInput] = useState('Typ hier een opmerking...');

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Header */}
      <div>
        <div className="flex flex-wrap items-center gap-2 mb-2">
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-emerald-950/60 border border-emerald-700/50 text-emerald-300 font-bold">
            TRACK H6
          </span>
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-emerald-950/40 border border-emerald-800/40 text-emerald-300">
            STATUS: SUPPORTED (Volledig Bewezen)
          </span>
          <span className="text-xs text-zinc-500 font-mono">
            research/track1/h06_patch
          </span>
        </div>
        <h1 className="text-2xl md:text-3xl font-semibold tracking-tight text-zinc-100">
          Gerichte UI-Patches uit Taaktoestand (IG-Patch)
        </h1>
        <p className="text-sm text-zinc-400 mt-2 max-w-3xl leading-relaxed">
          Voorkomt het vernietigen van gebruikersinvoer en scherm-flikkering door generatieve her-uitzending te vervangen 
          door discrete, getypeerde JSON-patches (RFC 6902) op stabiele React/shadcn component-instanties.
        </p>
      </div>

      {/* Metrics */}
      <MetricGrid
        metrics={[
          { label: 'Behoud Gebruikersinvoer', value: '100.0%', benchmark: '0% (Generatief Her-renderen)', isPositive: true, subtext: 'Geen formulier-reset' },
          { label: 'Schermflikkering (Flicker)', value: '0 ms', benchmark: 'Merkbaar bij LLM', isPositive: true, subtext: 'Vloeiende in-place mutaties' },
          { label: 'Patch Latency (CPU)', value: '0.14 ms', benchmark: '1400 ms (OpenUI)', isPositive: true, subtext: 'Sub-milliseconde UI mutatie' },
          { label: 'Bandbreedte Besparing', value: '98.5%', benchmark: 'Slechts 120 bytes', isPositive: true, subtext: 'Alleen de gewijzigde prop' },
        ]}
      />

      {/* Interactive State Preservation Demo */}
      <div className="bg-[#121614] border border-[#232c25] rounded-xl p-5 shadow-lg">
        <div className="flex items-center justify-between pb-3 mb-4 border-b border-[#202821]">
          <div className="flex items-center gap-2">
            <Sliders size={16} className="text-emerald-400" />
            <h3 className="text-sm font-semibold text-zinc-100">Live Demonstratie: Invoerbehoud bij UI-Update</h3>
          </div>
          <div className="flex gap-1 bg-[#171d19] p-1 rounded-lg border border-[#263228] text-xs font-mono">
            <button
              onClick={() => setPatchMode('surgical')}
              className={`px-2.5 py-1 rounded transition-colors ${
                patchMode === 'surgical' ? 'bg-[#223526] text-emerald-300 font-bold' : 'text-zinc-400'
              }`}
            >
              ACRE Chirurgische Patch
            </button>
            <button
              onClick={() => {
                setPatchMode('generative');
                setUserInput(''); // Generative wipe!
              }}
              className={`px-2.5 py-1 rounded transition-colors ${
                patchMode === 'generative' ? 'bg-rose-950/60 text-rose-300 font-bold border border-rose-800/40' : 'text-zinc-400'
              }`}
            >
              Klassieke Generatieve Her-Stream
            </button>
          </div>
        </div>

        <p className="text-xs text-zinc-400 mb-4">
          Typ iets in onderstaand veld en wissel van modus. Kijk wat er gebeurt met je getypte tekst wanneer de taakassistent een update doorvoert:
        </p>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="p-4 bg-[#161c18] border border-[#263329] rounded-lg">
            <label className="text-[11px] font-medium text-zinc-300 block mb-1.5">
              Gebruikersinvoer (Nog niet opgeslagen):
            </label>
            <input
              type="text"
              value={userInput}
              onChange={(e) => setUserInput(e.target.value)}
              placeholder="Typ hier iets..."
              className="w-full bg-[#101412] border border-[#253227] rounded px-3 py-1.5 text-xs text-zinc-200 focus:outline-none focus:border-emerald-500 font-mono"
            />
            <p className="text-[10px] text-zinc-500 mt-2">
              Status: {userInput ? `Tekst actief (${userInput.length} tekens)` : 'Leeg (Gereset door her-render!)'}
            </p>
          </div>

          <div className="p-4 bg-[#161c18] border border-[#263329] rounded-lg font-mono text-xs">
            <div className="text-[11px] text-zinc-400 mb-1 font-sans font-medium">Uitgevoerde Mutatie:</div>
            {patchMode === 'surgical' ? (
              <div className="text-emerald-400 space-y-1">
                <span className="text-zinc-500">// RFC 6902 JSON-Patch (140 bytes)</span>
                <pre className="text-[10px] bg-[#0e1210] p-2 rounded border border-[#1d2720]">{`[\n  {"op": "replace", "path": "/components/price_card/price", "value": 49.00}\n]`}</pre>
                <span className="text-emerald-300 text-[10px] block">✓ Focus & invoerwaarde blijven 100% behouden in React DOM!</span>
              </div>
            ) : (
              <div className="text-rose-400 space-y-1">
                <span className="text-zinc-500">// Volledige HTML her-uitzending (12.400 bytes)</span>
                <pre className="text-[10px] bg-[#0e1210] p-2 rounded border border-[#1d2720] text-rose-300">{`<form id="supplier-form">\n  <input value="" /> <!-- RESET NAAR INITIAL STATE! -->\n</form>`}</pre>
                <span className="text-rose-400 text-[10px] block">⚠ GEBRUIKERSINVOER GEWIST: DOM-tree is opnieuw gemount.</span>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Comparison Table */}
      <ComparisonTable
        rows={[
          {
            aspect: 'Behoud van Formulierstaat',
            traditional: 'Wist onbewaarde invoer, scroll-positie en geopende dropdowns zodra het LLM antwoordt',
            acreApproach: 'Chirurgische prop-patch muteert exact het doel-ID zonder opnieuw te mounten',
            highlight: true
          },
          {
            aspect: 'Netwerkbandbreedte',
            traditional: 'Telkens de gehele pagina of honderden regels JSX over de websocket streamen',
            acreApproach: 'Kleine JSON-patch van 80–200 bytes; minimale latency en dataverbruik'
          },
          {
            aspect: 'Verifieerbaarheid van de UI',
            traditional: 'Onvoorspelbare visuele output; kan onbedoeld knoppen of CSS-stijlen wijzigen',
            acreApproach: 'Alleen geregistreerde shadcn-componenten uit de vaste catalogus worden aangesproken'
          }
        ]}
      />

      {/* Code References */}
      <CodeRefList
        references={[
          { label: 'IG-Patch Selector', path: 'research/track1/h06_patch/models.py', description: 'Berekent getypeerde RFC 6902 patches op basis van dirty graph-nodes.' },
          { label: 'React / shadcn Component Binding', path: 'research/track1/h06_patch/dataset.py', description: 'Scenario\'s met formulierinvoer, accordeons en reviewkaarten.' },
          { label: 'A/B State Preservation Evaluatie', path: 'research/track1/h06_patch/evaluate.py', description: 'Meet dataverlies en render-flicker ten opzichte van OpenUI.' },
          { label: 'Onderzoeksrapport H6', path: 'research/track1/h06_patch/SUMMARY.md', description: 'Conclusies over discrete patching als productiestandaard.' }
        ]}
      />
    </div>
  );
};
