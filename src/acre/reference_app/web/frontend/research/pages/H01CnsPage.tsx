import React, { useState } from 'react';
import { 
  Cpu, CheckCircle2, AlertTriangle, ArrowRight, ShieldCheck, 
  Layers, Sliders, RefreshCw, Terminal, Check, X 
} from 'lucide-react';
import { DiagramBox } from '../components/DiagramBox';
import { MetricGrid, ComparisonTable, CodeRefList } from '../components/VisualWidgets';

export const H01CnsPage: React.FC = () => {
  const [useTypeConstraints, setUseTypeConstraints] = useState(true);
  const [selectedCandidate, setSelectedCandidate] = useState<'valid' | 'ambiguous' | 'unseen'>('valid');

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Header */}
      <div>
        <div className="flex flex-wrap items-center gap-2 mb-2">
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-emerald-950/60 border border-emerald-700/50 text-emerald-300 font-bold">
            TRACK H1
          </span>
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-amber-950/40 border border-amber-800/40 text-amber-300">
            STATUS: INCONCLUSIVE (Partieel Ondersteund)
          </span>
          <span className="text-xs text-zinc-500 font-mono">
            research/track1/h01_cns
          </span>
        </div>
        <h1 className="text-2xl md:text-3xl font-semibold tracking-tight text-zinc-100">
          Capability- en Argumentselectie Zonder Vrije Generatie (CNS Compiler)
        </h1>
        <p className="text-sm text-zinc-400 mt-2 max-w-3xl leading-relaxed">
          Vervangt onvoorspelbare autoregressieve LLM tool-calling door een 2-traps neuro-symbolische compiler:
          eerst template-ranking op bevroren 256d EmbeddingGemma 2-features, daarna argument-binding via een 
          type-gemaskeerd bilineair pointer-netwerk.
        </p>
      </div>

      {/* Metrics */}
      <MetricGrid
        metrics={[
          { label: 'Capability Nauwkeurigheid', value: '100.0%', benchmark: '63.4% (Regels)', isPositive: true, subtext: '2-laags MLP op 256d' },
          { label: 'Volledige Taakmatch (Joint)', value: '77.5%', benchmark: '26.8% (Regels)', isPositive: true, subtext: 'Template + Slot + Decision' },
          { label: 'Type Invalidity Schendingen', value: '0.0%', benchmark: '15.4% (Zonder Constraints)', isPositive: true, subtext: 'Strikte JSON-schema maskering' },
          { label: 'Inferentietijd (CPU)', value: '0.17 ms', benchmark: '1200 ms (LLM)', isPositive: true, subtext: 'Direct in Python/C++ proces' },
        ]}
      />

      {/* Interactive Visual Simulator */}
      <div className="bg-[#121614] border border-[#232c25] rounded-xl p-5 shadow-lg">
        <div className="flex items-center justify-between pb-3 mb-4 border-b border-[#202821]">
          <div className="flex items-center gap-2">
            <Sliders size={16} className="text-emerald-400" />
            <h3 className="text-sm font-semibold text-zinc-100">Interactieve Pointer-Network & Type-Masking Simulator</h3>
          </div>
          <span className="text-[10px] font-mono text-zinc-500">Live Demonstratie</span>
        </div>

        <p className="text-xs text-zinc-400 mb-4">
          Test hoe type-masking in de pointer-decoder syntax-fouten en foute datatype-bindingen voorkomt 
          in vergelijking met een ongeconditioneerde pointer.
        </p>

        {/* Controls */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
          <div className="bg-[#171d19] p-3.5 rounded-lg border border-[#263228]">
            <label className="text-[11px] font-medium text-zinc-300 block mb-2">Selecteer Test Invoer:</label>
            <div className="space-y-1.5 text-xs font-mono">
              <button
                onClick={() => setSelectedCandidate('valid')}
                className={`w-full text-left px-2.5 py-1.5 rounded transition-all flex items-center justify-between ${
                  selectedCandidate === 'valid' ? 'bg-[#223526] text-emerald-300 border border-emerald-600/50' : 'bg-[#121614] text-zinc-400'
                }`}
              >
                <span>&quot;Update order 9482 naar status shipped&quot;</span>
                <span className="text-[10px] text-zinc-500">Valid</span>
              </button>
              <button
                onClick={() => setSelectedCandidate('ambiguous')}
                className={`w-full text-left px-2.5 py-1.5 rounded transition-all flex items-center justify-between ${
                  selectedCandidate === 'ambiguous' ? 'bg-[#223526] text-emerald-300 border border-emerald-600/50' : 'bg-[#121614] text-zinc-400'
                }`}
              >
                <span>&quot;Zet bestelling Jan de Vries over op spoed&quot;</span>
                <span className="text-[10px] text-amber-500">Ambigu (Tekst ipv Int)</span>
              </button>
              <button
                onClick={() => setSelectedCandidate('unseen')}
                className={`w-full text-left px-2.5 py-1.5 rounded transition-all flex items-center justify-between ${
                  selectedCandidate === 'unseen' ? 'bg-[#223526] text-emerald-300 border border-emerald-600/50' : 'bg-[#121614] text-zinc-400'
                }`}
              >
                <span>&quot;Exporteer compliance rapport 2026 als PDF&quot;</span>
                <span className="text-[10px] text-sky-400">Ongeziene Capability</span>
              </button>
            </div>
          </div>

          <div className="bg-[#171d19] p-3.5 rounded-lg border border-[#263228] flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between mb-2">
                <span className="text-[11px] font-medium text-zinc-300">Type-Masked Pointer Constraints:</span>
                <button
                  onClick={() => setUseTypeConstraints(!useTypeConstraints)}
                  className={`px-2.5 py-1 rounded text-xs font-mono font-medium transition-colors ${
                    useTypeConstraints ? 'bg-emerald-700 text-white' : 'bg-zinc-700 text-zinc-300'
                  }`}
                >
                  {useTypeConstraints ? 'INGESCHAKELD' : 'UITGESCHAKELD'}
                </button>
              </div>
              <p className="text-[11px] text-zinc-400 leading-relaxed">
                Wanneer ingeschakeld, worden argument-slots (zoals <code>integer</code> voor <code>order_id</code>) gemaskerd met 
                harde booleans. Tekst-spans zonder valide integer-parsability krijgen logits = -inf.
              </p>
            </div>

            <div className="text-[10px] font-mono text-zinc-500 mt-2">
              Resultaat: {useTypeConstraints ? '0% schema invalidity' : '15.4% type invalidity'}
            </div>
          </div>
        </div>

        {/* Visual Outcome Output */}
        <div className="bg-[#0f1311] border border-[#1f2721] rounded-lg p-4 font-mono text-xs">
          <div className="flex items-center justify-between pb-2 mb-2 border-b border-[#1b221d] text-zinc-500 text-[11px]">
            <span>Gegeneerde AST / Binding Output:</span>
            <span>Inferentie: 0.17 ms</span>
          </div>

          {selectedCandidate === 'valid' && (
            <div className="text-emerald-400">
              <span className="text-zinc-500">// Capability: update_order_status</span><br />
              {`{\n  "action": "orders.update_status",\n  "template_id": "T_ORDER_STATUS_01",\n  "slots": {\n    "order_id": 9482, // integer (gematcht via pointer op bron)\n    "new_status": "shipped"\n  },\n  "decision": "EXECUTE",\n  "validity": "STRICT_VALID"\n}`}
            </div>
          )}

          {selectedCandidate === 'ambiguous' && (
            <div>
              {useTypeConstraints ? (
                <div className="text-amber-400">
                  <span className="text-zinc-500">// Type-constraint voorkomt toewijzing van string &apos;Jan de Vries&apos; aan integer order_id</span><br />
                  {`{\n  "action": "orders.update_status",\n  "slots": {\n    "order_id": null // GEEN compatibele integer entiteit gevonden\n  },\n  "decision": "CLARIFY",\n  "clarify_reason": "Missing integer slot: order_id",\n  "prevented_runtime_error": true\n}`}
                </div>
              ) : (
                <div className="text-rose-400">
                  <span className="text-zinc-500">// FOUT ZONDER TYPE-CONSTRAINTS: Ongeconditioneerde pointer bindt string aan integer slot</span><br />
                  {`{\n  "action": "orders.update_status",\n  "slots": {\n    "order_id": "Jan de Vries" // SCHEMA SHOCK: Schema verwacht integer!\n  },\n  "decision": "EXECUTE", // Stille executiefout in database connector!\n  "error": "ValidationError: 'Jan de Vries' is not of type 'integer'"\n}`}
                </div>
              )}
            </div>
          )}

          {selectedCandidate === 'unseen' && (
            <div className="text-sky-400">
              <span className="text-zinc-500">// Geleerde MLP-head generaliseert niet naar ongeziene klasses, maar zero-shot cosine wel</span><br />
              {`{\n  "mlp_prediction": "UNKNOWN_CAPABILITY (confidence: 0.12)",\n  "fallback_route": "ZERO_SHOT_COSINE_RETRIEVAL",\n  "retrieved_capability": "compliance.export_pdf (100% recall op holdout)",\n  "decision": "LOCAL_ONLY"\n}`}
            </div>
          )}
        </div>
      </div>

      {/* Visual Pipeline Flow */}
      <DiagramBox
        title="CNS Compiler Architectuurstappen"
        subtitle="Van natuurlijke tekst naar bindbare AST zonder vrije token-decoding"
        steps={[
          {
            number: '1',
            title: '256d Bi-Encoder',
            description: 'EmbeddingGemma 2 berekent MRL-vector van gebruikersvraag met gecachte templates.',
            technology: 'EmbeddingGemma 2 (256d)',
            latency: '0.03 ms'
          },
          {
            number: '2',
            title: 'Template Ranking Head',
            description: '2-laags MLP met InfoNCE ranking selecteert de top-k geldige AST-templates.',
            technology: 'MLP Classifier Head',
            latency: '0.14 ms'
          },
          {
            number: '3',
            title: 'Type-Masked Pointer',
            description: 'Bilineaire pointer maskeert spans met strikte JSON-schema type-predicaten.',
            technology: 'Pointer Network + Schema',
            latency: '0.03 ms'
          },
          {
            number: '4',
            title: 'ACRE Goal Binding',
            description: 'Gevalideerde AST wordt direct aangeboden aan de ACRE Goal runtime engine.',
            technology: 'ACRE AST Validator',
            latency: '0.01 ms'
          }
        ]}
      />

      {/* Comparison Table */}
      <ComparisonTable
        rows={[
          {
            aspect: 'Inferentietijd (Latency)',
            traditional: '800 – 1.800 ms (autoregressieve token decoding via LLM)',
            acreApproach: '0.17 ms op CPU (in-process 2-laags MLP head)',
            highlight: true
          },
          {
            aspect: 'Typeveiligheid',
            traditional: 'Gevoelig voor hallucinaties en ongeldige slot-typen ondanks grammar decoding',
            acreApproach: '100% typeveilig door harde symbolische maskering in pointer logits'
          },
          {
            aspect: 'VRAM Beslag',
            traditional: '4 GB tot 16 GB VRAM voor lokaal 4B/8B model',
            acreApproach: '0 MB extra GPU VRAM (draait direct op CPU bi-encoder)'
          },
          {
            aspect: 'Generalisatie naar Nieuwe Taken',
            traditional: 'Kan in prompt nieuwe functies zero-shot begrijpen',
            acreApproach: 'Vereist zero-shot cosine fallback (100% recall) of lichte head update'
          }
        ]}
      />

      {/* Code References */}
      <CodeRefList
        references={[
          { label: 'CNS Compiler Implementatie', path: 'research/track1/h01_cns/models.py', description: 'Beheert de MLP-head, Zero-shot cosine baseline en TypeConstrainedSlotBinder.' },
          { label: 'AST Dataset & Synthetische Splits', path: 'research/track1/h01_cns/dataset.py', description: '36 ACRE capabilities met ambiguïteit-, type-conflict en holdout-scenario\'s.' },
          { label: 'Empirische Benchmark Evaluator', path: 'research/track1/h01_cns/evaluate.py', description: 'Berekent Capability Acc, Slot Acc, Joint Match en Type Invalidity.' },
          { label: 'Onderzoeksrapport & Conclusies', path: 'research/track1/h01_cns/SUMMARY.md', description: 'Gedetailleerde analyse van prestaties en valkuilen.' }
        ]}
      />
    </div>
  );
};
