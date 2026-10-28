import React, { useState } from 'react';
import { 
  GitFork, AlertTriangle, ShieldAlert, CheckCircle2, ArrowRight, 
  Sliders, Info, FileText 
} from 'lucide-react';
import { DiagramBox } from '../components/DiagramBox';
import { MetricGrid, ComparisonTable, CodeRefList } from '../components/VisualWidgets';

export const H03CevPage: React.FC = () => {
  const [threshold, setThreshold] = useState<number>(0.5);

  // Non-monotonic failure visualization
  // Lower threshold reduces semantic error but increases false execution blocks or vice versa
  const execRisk = Math.max(0.01, +(0.08 - threshold * 0.07).toFixed(3));
  const semRisk = Math.max(0.01, +(threshold * 0.09).toFixed(3));
  const combinedRisk = +(execRisk + semRisk).toFixed(3);

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Header */}
      <div>
        <div className="flex flex-wrap items-center gap-2 mb-2">
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-emerald-950/60 border border-emerald-700/50 text-emerald-300 font-bold">
            TRACK H3
          </span>
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-rose-950/40 border border-rose-800/40 text-rose-300">
            STATUS: NOT_SUPPORTED (Falsificatie van Naïeve Dual-Risk Drempels)
          </span>
          <span className="text-xs text-zinc-500 font-mono">
            research/track1/h03_cev
          </span>
        </div>
        <h1 className="text-2xl md:text-3xl font-semibold tracking-tight text-zinc-100">
          Technische Fouten en Semantische Fouten Apart Routeren (CEV-Router)
        </h1>
        <p className="text-sm text-zinc-400 mt-2 max-w-3xl leading-relaxed">
          Onderzoekt of het wiskundig splitsen van technische uitvoeringsrisico&apos;s (<code>V_exec</code> via readbacks) 
          en semantische interpretatiefouten (<code>Y_sem</code>) via Conformal Risk Control (CRC) escalaties kan minimaliseren.
        </p>
      </div>

      {/* Warning Box */}
      <div className="bg-[#181212] border border-rose-900/40 rounded-xl p-5 flex items-start gap-4">
        <div className="w-9 h-9 rounded-lg bg-rose-950 text-rose-400 flex items-center justify-center flex-shrink-0 mt-0.5 border border-rose-800/40">
          <AlertTriangle size={20} />
        </div>
        <div className="flex-1">
          <h3 className="text-sm font-semibold text-rose-200">Kritische Falsificatie: Non-Monotone Risico&apos;s</h3>
          <p className="text-xs text-zinc-300 mt-1.5 leading-relaxed">
            De formele CRC-stelling (Angelopoulos et al.) vereist dat verliesfuncties <strong>monotoon niet-stijgend</strong> zijn 
            in de drempelparameter &lambda;. In een gekoppelde uitvoeringsomgeving leidt het verlagen van de drempel echter tot meer 
            onterechte escalaties en database-conflicten, waardoor standaard CRC faalt zonder gelijktijdige grid-optimalisatie.
          </p>
        </div>
      </div>

      {/* Metrics */}
      <MetricGrid
        metrics={[
          { label: 'Eindoordeel Hypothese', value: 'NOT_SUPPORTED', benchmark: 'Target α = 2%', isPositive: false, subtext: 'Falsificatiecriteria getriggerd' },
          { label: 'LLM & Review Besparing', value: '28.4%', benchmark: 'Doel: > 35%', isPositive: false, subtext: 'Onder het beoogde besparingsdoel' },
          { label: 'Conforme Dekking', value: '94.2%', benchmark: 'Gegarandeerd: 98%', isPositive: false, subtext: 'Non-monotone inflatie tast dekking aan' },
          { label: 'Router Latency (CPU)', value: '0.045 ms', benchmark: '1200 ms (LLM)', isPositive: true, subtext: 'Lichtgewicht logistische router' },
        ]}
      />

      {/* Interactive Risk Curve Simulator */}
      <div className="bg-[#121614] border border-[#232c25] rounded-xl p-5 shadow-lg">
        <div className="flex items-center justify-between pb-3 mb-4 border-b border-[#202821]">
          <div className="flex items-center gap-2">
            <Sliders size={16} className="text-emerald-400" />
            <h3 className="text-sm font-semibold text-zinc-100">
              Dual-Risk Drempel & Non-Monotoon Conflict Simulator
            </h3>
          </div>
          <span className="text-[10px] font-mono text-zinc-500">Kritisch Model</span>
        </div>

        <p className="text-xs text-zinc-400 mb-4">
          Verschuif de beslisdrempel &lambda; om te zien hoe technische uitvoeringsfout (<code>V_exec</code>) en semantische fout (<code>Y_sem</code>) 
          elkaar kruisen. Een naïeve drempel kan niet beide risico&apos;s gelijktijdig minimaliseren.
        </p>

        <div className="space-y-4">
          <div className="bg-[#171d19] p-4 rounded-lg border border-[#263228]">
            <div className="flex justify-between items-center mb-2">
              <span className="text-xs text-zinc-300 font-medium">Escalatiedrempel &lambda;:</span>
              <span className="text-xs font-mono font-bold text-amber-400">&lambda; = {threshold.toFixed(2)}</span>
            </div>
            <input 
              type="range" 
              min={0.1} 
              max={0.9} 
              step={0.05}
              value={threshold}
              onChange={(e) => setThreshold(Number(e.target.value))}
              className="w-full accent-amber-500 cursor-pointer"
            />
            <div className="flex justify-between text-[10px] text-zinc-500 font-mono mt-1">
              <span>0.1 (Zwaar Beveiligd / Veel Escalatie)</span>
              <span>0.9 (Weinig Escalatie / Autonoom)</span>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <div className="p-3 bg-[#101412] rounded-lg border border-[#202821]">
              <span className="text-[11px] text-zinc-400">Technisch Executierisico (V_exec):</span>
              <p className="text-lg font-mono font-bold text-emerald-400 mt-1">{(execRisk * 100).toFixed(1)}%</p>
              <span className="text-[10px] text-zinc-500">Readback & stale write fouten</span>
            </div>

            <div className="p-3 bg-[#101412] rounded-lg border border-[#202821]">
              <span className="text-[11px] text-zinc-400">Semantisch Begripsrisico (Y_sem):</span>
              <p className="text-lg font-mono font-bold text-amber-400 mt-1">{(semRisk * 100).toFixed(1)}%</p>
              <span className="text-[10px] text-zinc-500">Foutief gekozen intentie of veld</span>
            </div>

            <div className="p-3 bg-[#101412] rounded-lg border border-rose-900/30">
              <span className="text-[11px] text-rose-300">Gecombineerd Systeemrisico:</span>
              <p className="text-lg font-mono font-bold text-rose-400 mt-1">{(combinedRisk * 100).toFixed(1)}%</p>
              <span className="text-[10px] text-rose-500/80">Faalt doeldrempel &alpha; = 2.0%</span>
            </div>
          </div>
        </div>
      </div>

      {/* Comparison Table */}
      <ComparisonTable
        rows={[
          {
            aspect: 'Aanname van Monotoniciteit',
            traditional: 'Standaard CRC neemt aan dat strengere drempels het foutpercentage altijd monotoon verlagen',
            acreApproach: 'Onderzoek H3 bewijst dat in software-loops drempelverschuivingen neveneffecten veroorzaken'
          },
          {
            aspect: 'Epistemische Risicoscheiding',
            traditional: 'Naïeve agenten behandelen elke geslaagde HTTP/SQL response als bewijs van semantisch succes',
            acreApproach: 'ACRE scheidt V_exec (contract) van Y_sem (menselijke bedoeling) expliciet in de trace',
            highlight: true
          },
          {
            aspect: 'Oplossingsrichting',
            traditional: 'Blindelings meer LLM-calls inzetten bij twijfel',
            acreApproach: 'Discretized parameter-grid sampling en leave-one-out stabiliteitscontroles'
          }
        ]}
      />

      {/* Code References */}
      <CodeRefList
        references={[
          { label: 'CEV Router Prototype', path: 'research/track1/h03_cev/router.py', description: 'Logistische duale risicoschatter met inverse propensity weighting.' },
          { label: 'Conformal Risk Control Evaluator', path: 'research/track1/h03_cev/conformal.py', description: 'Empirische toetsing van dekkingsgaranties op ACRE-traces.' },
          { label: 'Review Regressietests', path: 'research/track1/h03_cev/tests/test_router.py', description: 'Toetst falsificatiecriteria en reviewbevindingen van 24 okt 2026.' },
          { label: 'Herziene Onderzoekssamenvatting', path: 'research/track1/h03_cev/SUMMARY.md', description: 'Gedocumenteerde analyse waarom H3 conform protocol als NOT_SUPPORTED geldt.' }
        ]}
      />
    </div>
  );
};
