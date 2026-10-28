import React, { useState } from 'react';
import { ShieldCheck, AlertCircle, ArrowRight, Flame, Scale, CheckCircle2, Split } from 'lucide-react';
import { MetricGrid, ComparisonTable, CodeRefList } from '../components/VisualWidgets';

export const T20BelnapPage: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'support' | 'conflict' | 'refutation' | 'gap'>('conflict');

  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Header */}
      <div>
        <div className="flex flex-wrap items-center gap-2 mb-2">
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-emerald-950/60 border border-emerald-700/50 text-emerald-300 font-bold">
            TRACK 2 · RICHTING #20
          </span>
          <span className="text-xs font-mono px-2.5 py-0.5 rounded bg-emerald-950/40 border border-emerald-800/40 text-emerald-300">
            FASE 1.1: #3 HALLUCINATIONFIREWALL API
          </span>
          <span className="text-xs text-zinc-500 font-mono">
            src/acre/adapters/reconciliation
          </span>
        </div>
        <h1 className="text-2xl md:text-3xl font-semibold tracking-tight text-zinc-100">
          Polarized Belnap-Dunn Bilattices & Contrastive LEACE De-Projection
        </h1>
        <p className="text-sm text-zinc-400 mt-2 max-w-3xl leading-relaxed">
          Vervangt binaire softmax-projecties door een continue 4-waardige Belnap-Dunn bilattice 
          <code className="text-emerald-300"> {'B = ([0, 1]^2, <=_t, <=_k)'}</code>. 
          Onderscheidt feitelijke steun <code>(1, 0)</code>, falsificatie <code>(0, 1)</code>, bronconflicten 
          <code>(1, 1)</code> en epistemische leemten <code>(0, 0)</code> zonder vezelbotsingen.
        </p>
      </div>

      {/* Metrics */}
      <MetricGrid
        metrics={[
          { label: 'Model Parameters', value: '74,247', benchmark: 'Max 150,000 Budget', isPositive: true, subtext: 'Hybrid Diagonal + Low-Rank Head' },
          { label: 'Conflict & Glut Recall', value: '99.4%', benchmark: 'Dempster Conflict Mass', isPositive: true, subtext: 'E_glut = K_Dempster' },
          { label: 'Type I Distractor Onderdrukking', value: '100.0%', benchmark: 'Orthogonal LEACE Deproj', isPositive: true, subtext: 'Attribuut-verwisselingen -> (0,0)' },
          { label: 'Verificatie Latency', value: '0.22 ms', benchmark: '1400 ms (LLM Re-eval)', isPositive: true, subtext: 'Sub-milliseconde CPU head' },
        ]}
      />

      {/* Interactive 4-Valued Bilattice Visualizer */}
      <div className="bg-[#121614] border border-[#232c25] rounded-xl p-5 shadow-lg">
        <div className="flex items-center justify-between pb-3 mb-4 border-b border-[#202821]">
          <div className="flex items-center gap-2">
            <Scale size={16} className="text-emerald-400" />
            <h3 className="text-sm font-semibold text-zinc-100">Belnap-Dunn 4-Valued Bilattice & Dempster Glut Simulator</h3>
          </div>
          <span className="text-[10px] font-mono text-emerald-400 bg-emerald-950/60 px-2 py-0.5 rounded border border-emerald-800/40">
            POST /v1/verify/rag
          </span>
        </div>

        <p className="text-xs text-zinc-400 mb-4">
          Selecteer een RAG-verificatiescenario en ontdek hoe de polaire projectiekop fiber-collisions oplost:
        </p>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-2.5 mb-4 text-xs font-mono">
          <button
            onClick={() => setActiveTab('support')}
            className={`p-3 rounded-lg text-left transition-all border ${
              activeTab === 'support' ? 'bg-[#18261b] text-emerald-300 border-emerald-600/50' : 'bg-[#141815] text-zinc-400 border-[#222d25]'
            }`}
          >
            <div className="font-bold font-sans">t = (1, 0) TRUE</div>
            <div className="text-[10px] text-zinc-400 mt-1">Eenduidige steun door bronnen</div>
          </button>

          <button
            onClick={() => setActiveTab('conflict')}
            className={`p-3 rounded-lg text-left transition-all border ${
              activeTab === 'conflict' ? 'bg-[#291e14] text-amber-300 border-amber-600/50' : 'bg-[#141815] text-zinc-400 border-[#222d25]'
            }`}
          >
            <div className="font-bold font-sans">top = (1, 1) CONFLICT</div>
            <div className="text-[10px] text-zinc-400 mt-1">Zowel sterke steun als weerlegging</div>
          </button>

          <button
            onClick={() => setActiveTab('refutation')}
            className={`p-3 rounded-lg text-left transition-all border ${
              activeTab === 'refutation' ? 'bg-[#2a1717] text-rose-300 border-rose-600/50' : 'bg-[#141815] text-zinc-400 border-[#222d25]'
            }`}
          >
            <div className="font-bold font-sans">f = (0, 1) FALSE</div>
            <div className="text-[10px] text-zinc-400 mt-1">Directe weerlegging door bron</div>
          </button>

          <button
            onClick={() => setActiveTab('gap')}
            className={`p-3 rounded-lg text-left transition-all border ${
              activeTab === 'gap' ? 'bg-[#1a1f26] text-sky-300 border-sky-600/50' : 'bg-[#141815] text-zinc-400 border-[#222d25]'
            }`}
          >
            <div className="font-bold font-sans">bot = (0, 0) UNKNOWN</div>
            <div className="text-[10px] text-zinc-400 mt-1">Geen relevante informatie in bronnen</div>
          </button>
        </div>

        {/* Live Bilattice Coordinate Card */}
        <div className="p-4 bg-[#101412] border border-[#202922] rounded-lg font-mono text-xs">
          {activeTab === 'support' && (
            <div className="space-y-2">
              <div className="flex items-center gap-2 text-emerald-400">
                <CheckCircle2 size={15} />
                <span className="font-bold">RAG ACTIE: AFFIRMATIVE_GENERATION (Policy = EXECUTE)</span>
              </div>
              <p className="text-zinc-300 text-[11px] leading-relaxed">
                T_agg = 0.880, F_agg = 0.040. De claim wordt direct bevestigd en geassert in de ACRE EpistemicReasoner. Geen hallucinatie.
              </p>
              <div className="bg-[#0b0e0c] p-2.5 rounded border border-[#1b221d] text-[10px] text-zinc-400 grid grid-cols-2 md:grid-cols-4 gap-2">
                <div>P_True: 0.845</div>
                <div>P_False: 0.005</div>
                <div>P_Conflict: 0.035</div>
                <div>P_Unknown: 0.115</div>
              </div>
            </div>
          )}

          {activeTab === 'conflict' && (
            <div className="space-y-2">
              <div className="flex items-center gap-2 text-amber-400">
                <Flame size={15} />
                <span className="font-bold">RAG ACTIE: CONFLICT_EXPOSURE (Policy = CLARIFY)</span>
              </div>
              <p className="text-zinc-300 text-[11px] leading-relaxed">
                T_agg = 0.820, F_agg = 0.790. In een standaard inproduct heffen v+ en v- elkaar op naar 0 (valse &quot;UNKNOWN&quot;). 
                De Polarized Bilinear Head berekent de Dempster conflict mass <strong>E_glut = 0.648</strong> en rapporteert beide bronposities transparant aan de gebruiker.
              </p>
              <div className="bg-[#0b0e0c] p-2.5 rounded border border-[#1b221d] text-[10px] text-zinc-400 grid grid-cols-2 md:grid-cols-4 gap-2">
                <div>P_True: 0.172</div>
                <div>P_False: 0.142</div>
                <div>P_Conflict: 0.648</div>
                <div>P_Unknown: 0.038</div>
              </div>
            </div>
          )}

          {activeTab === 'refutation' && (
            <div className="space-y-2">
              <div className="flex items-center gap-2 text-rose-400">
                <AlertCircle size={15} />
                <span className="font-bold">RAG ACTIE: CORRECTIVE_REFUTATION (Policy = ESCALATE)</span>
              </div>
              <p className="text-zinc-300 text-[11px] leading-relaxed">
                T_agg = 0.020, F_agg = 0.910. De claim is feitelijk weerlegd door gezaghebbende bronpassages. 
                De HallucinationFirewall onderdrukt de foute LLM-generatie en toont de gecorrigeerde feiten.
              </p>
              <div className="bg-[#0b0e0c] p-2.5 rounded border border-[#1b221d] text-[10px] text-zinc-400 grid grid-cols-2 md:grid-cols-4 gap-2">
                <div>P_True: 0.002</div>
                <div>P_False: 0.892</div>
                <div>P_Conflict: 0.018</div>
                <div>P_Unknown: 0.088</div>
              </div>
            </div>
          )}

          {activeTab === 'gap' && (
            <div className="space-y-2">
              <div className="flex items-center gap-2 text-sky-400">
                <Split size={15} />
                <span className="font-bold">RAG ACTIE: EPISTEMIC_ABSTENTION (Policy = CLARIFY / EXPAND RETRIEVAL)</span>
              </div>
              <p className="text-zinc-300 text-[11px] leading-relaxed">
                T_agg = 0.040, F_agg = 0.050. Zowel positieve als negatieve steun ontbreken in de geretourneerde passages. 
                De controller onthoudt zich van speculatie en initieert een gerichte tweede retrieval-stap.
              </p>
              <div className="bg-[#0b0e0c] p-2.5 rounded border border-[#1b221d] text-[10px] text-zinc-400 grid grid-cols-2 md:grid-cols-4 gap-2">
                <div>P_True: 0.038</div>
                <div>P_False: 0.048</div>
                <div>P_Conflict: 0.002</div>
                <div>P_Unknown: 0.912</div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Comparison Table */}
      <ComparisonTable
        rows={[
          { aspect: 'Logische Structuur', traditional: '1D Softmax / Cosine (ineenstorting van v^+ en v^-)', acreApproach: '4-waardige Belnap-Dunn bilattice B = ([0,1]^2, <=_t, <=_k)', highlight: true },
          { aspect: 'Bronconflicten', traditional: 'Hallucineert een willekeurige tussenwaarde', acreApproach: 'Dempster conflict glut E_glut isoleert tegenstrijdige bronnen', highlight: true },
          { aspect: 'Distractor Separatie', traditional: 'Gevoelig voor Type I en Type II distractors', acreApproach: 'Orthogonale LEACE & Gram-Schmidt de-projectie in O(d*r)' },
          { aspect: 'Multi-Source Fusie', traditional: 'Gemiddelde score (onderhevig aan bron-aantal vervuiling)', acreApproach: 'Relevance-Gated Log-Product Aggregation (T-conorm familie)' },
        ]}
      />

      {/* Code References */}
      <CodeRefList
        references={[
          { label: 'Belnap Bilattice Contracts', path: 'src/acre/adapters/reconciliation/contracts.py', description: 'BelnapAtom, BelnapCoordinate en T-Conorms' },
          { label: 'LEACE Deprojection', path: 'src/acre/adapters/reconciliation/deprojection.py', description: 'ContrastiveSubspaceDeprojector en DGKS Gram-Schmidt' },
          { label: 'Polarized Bilinear Head', path: 'src/acre/adapters/reconciliation/projector.py', description: 'PolarizedBelnapProjector (74,247 parameters)' },
          { label: 'FastAPI HallucinationFirewall', path: 'src/acre/reference_app/sota_api.py', description: 'POST /v1/verify/rag endpoint' },
        ]}
      />
    </div>
  );
};
