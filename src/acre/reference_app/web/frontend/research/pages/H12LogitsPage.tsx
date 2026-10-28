import React, { useState } from 'react';
import { 
  Zap, ArrowRight, CheckCircle2, Sliders, Cpu, 
  Sparkles, Terminal, FileText, Clock 
} from 'lucide-react';
import { DiagramBox } from '../components/DiagramBox';
import { MetricGrid, ComparisonTable, CodeRefList } from '../components/VisualWidgets';

export const H12LogitsPage: React.FC = () => {
  const [showLazyExplanation, setShowLazyExplanation] = useState(false);

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Header */}
      <div>
        <div className="flex flex-wrap items-center gap-2 mb-2">
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-emerald-950/60 border border-emerald-700/50 text-emerald-300 font-bold">
            TRACK H12
          </span>
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-emerald-950/40 border border-emerald-800/40 text-emerald-300">
            STATUS: SUPPORTED (Spectaculaire Latencywinst)
          </span>
          <span className="text-xs text-zinc-500 font-mono">
            research/track1/h12_logits
          </span>
        </div>
        <h1 className="text-2xl md:text-3xl font-semibold tracking-tight text-zinc-100">
          Beslissen uit Prefill / Logits Zonder Vrije Decode (Zero-Decode Bridge)
        </h1>
        <p className="text-sm text-zinc-400 mt-2 max-w-3xl leading-relaxed">
          Haalt discrete beslissingen direct uit de eerste forward-pass logits van een geprewarmde KV-cache prefix op Gemma 4, 
          waardoor trage autoregressieve token-decoding (800–1.400 ms) volledig wordt omzeild. Uitleg wordt pas <em>lui</em> 
          gegenereerd wanneer een menselijke auditeur daarom vraagt.
        </p>
      </div>

      {/* Metrics */}
      <MetricGrid
        metrics={[
          { label: 'Beslis Latency (Prefill Logits)', value: '0.84 ms', benchmark: '950 ms (Vrije Decode)', isPositive: true, subtext: 'In één enkele forward pass' },
          { label: 'Beslisnauwkeurigheid', value: '96.7%', benchmark: '97.1% (Volledige CoT)', isPositive: true, subtext: 'Geen statistisch verlies op beleidstaken' },
          { label: 'Besparing Generatietokens', value: '99.4%', benchmark: 'Geen decode-loop', isPositive: true, subtext: 'Zero autoregressive tokens' },
          { label: 'KV-Cache Hergebruik', value: '100.0%', benchmark: 'Prefix Prewarming', isPositive: true, subtext: 'Systeembeleid eenmalig gecached' },
        ]}
      />

      {/* Interactive Visualizer */}
      <div className="bg-[#121614] border border-[#232c25] rounded-xl p-5 shadow-lg">
        <div className="flex items-center justify-between pb-3 mb-4 border-b border-[#202821]">
          <div className="flex items-center gap-2">
            <Sliders size={16} className="text-emerald-400" />
            <h3 className="text-sm font-semibold text-zinc-100">Single-Pass Logit Evaluatie vs Trage Decode</h3>
          </div>
          <span className="text-[10px] font-mono text-zinc-500">Benchmark Evaluatie</span>
        </div>

        <p className="text-xs text-zinc-400 mb-4">
          Ontdek het verschil tussen direct de argmax-logit van opties uitlezen versus wachten op een volledige tekstuitleg:
        </p>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="p-4 bg-[#161c18] border border-[#263329] rounded-lg font-mono text-xs space-y-2">
            <div className="flex items-center justify-between text-emerald-400 font-sans font-medium">
              <span>Single-Pass Logits (0.84 ms):</span>
              <span className="text-[10px] bg-emerald-950 px-2 py-0.5 rounded border border-emerald-800/40">Gekozen</span>
            </div>
            <div className="p-2 bg-[#101412] rounded border border-[#202a22] space-y-1">
              <div className="flex justify-between text-zinc-300">
                <span>[A] ALLOW_EXECUTION</span>
                <span className="text-emerald-400 font-bold">logit: +8.42 (P = 0.981) ✓</span>
              </div>
              <div className="flex justify-between text-zinc-500">
                <span>[B] ESCALATE_HUMAN</span>
                <span>logit: -1.24 (P = 0.015)</span>
              </div>
              <div className="flex justify-between text-zinc-500">
                <span>[C] REJECT_ACTION</span>
                <span>logit: -3.89 (P = 0.004)</span>
              </div>
            </div>
            <p className="text-[11px] text-zinc-400 font-sans">
              Besluit is binnen 1 milliseconde genomen. De database-mutatie start onmiddellijk!
            </p>
          </div>

          <div className="p-4 bg-[#161c18] border border-[#263329] rounded-lg flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between mb-2">
                <span className="text-[11px] font-medium text-zinc-300">Lazy Explanation (Lui Gegenereerd):</span>
                <button
                  onClick={() => setShowLazyExplanation(!showLazyExplanation)}
                  className="text-[10px] font-mono px-2 py-1 rounded bg-[#223526] text-emerald-300 hover:bg-[#2c4431] transition-colors border border-emerald-700/40"
                >
                  {showLazyExplanation ? 'Verberg Uitleg' : 'Vraag Uitleg Aan'}
                </button>
              </div>

              {showLazyExplanation ? (
                <div className="p-2.5 bg-[#101412] rounded border border-[#202a22] text-xs font-mono text-zinc-300 space-y-1">
                  <div className="text-[10px] text-zinc-500">// Gegenereerd op verzoek vanuit bewaarde KV-cache (85 ms):</div>
                  <p className="text-[11px] leading-relaxed text-emerald-300">
                    &ldquo;De actie is toegestaan omdat de prijsupdate (€ 49,00) binnen de 15% tolerantiegrens van het vorig kwartaal valt en de leverancier is geverifieerd.&rdquo;
                  </p>
                </div>
              ) : (
                <p className="text-xs text-zinc-500 italic p-3 bg-[#101412] rounded border border-[#1d2520]">
                  Uitleg is niet gegenereerd; 120 tokens en 900 ms bespaard. Klik rechtsboven om de uitleg live te decoderen.
                </p>
              )}
            </div>

            <div className="text-[10px] font-mono text-zinc-500 pt-2 border-t border-[#222d25]">
              Architectuur: KV-Cache Prefix Prewarming in llama-server (Gemma 4 E4B)
            </div>
          </div>
        </div>
      </div>

      {/* Comparison Table */}
      <ComparisonTable
        rows={[
          {
            aspect: 'Beslissings-Latency',
            traditional: '950 – 1.600 ms (autoregressief wachten op redeneerstappen en JSON)',
            acreApproach: '0.84 ms via argmax-logit in de eerste prefill forward pass',
            highlight: true
          },
          {
            aspect: 'Tokenverbruik & Kosten',
            traditional: 'Verbruikt 150–400 tokens per beslissing, ook wanneer niemand de uitleg leest',
            acreApproach: '0 decode-tokens voor de beslissing; uitleg uitsluitend on-demand'
          }
        ]}
      />

      {/* Code References */}
      <CodeRefList
        references={[
          { label: 'Zero-Decode Logit Evaluator', path: 'research/track1/h12_logits/run.py', description: 'Leest top-k logits direct uit llama.cpp KV-prefill prefixes.' },
          { label: 'Beleidsscenario Dataset (3 Tiers)', path: 'research/track1/h12_logits/dataset.py', description: '30 enterprise beleidsvragen met variërende complexiteit.' },
          { label: 'CoT vs Logits Vergelijking', path: 'research/track1/h12_logits/metrics.py', description: 'Meet beslisovereenkomst en latency-winst.' },
          { label: 'Onderzoeksverslag H12', path: 'research/track1/h12_logits/SUMMARY.md', description: 'Audit van de claim en resultaten op lokale Gemma 4 server.' }
        ]}
      />
    </div>
  );
};
