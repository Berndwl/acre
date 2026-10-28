import React from 'react';
import { Layers3, ShieldCheck, Cpu, ArrowRight, Database, Split, AlertCircle, FileText, CheckCircle2 } from 'lucide-react';
import { DiagramBox } from '../components/DiagramBox';

export const ArchitecturePage: React.FC = () => {
  return (
    <div className="space-y-8 animate-fadeIn">
      {/* Title */}
      <div>
        <span className="text-xs font-mono text-emerald-400 uppercase tracking-wider bg-emerald-950/40 border border-emerald-800/30 px-2.5 py-1 rounded-full">
          Architecturaal Kader & Systeemfundering
        </span>
        <h1 className="text-2xl md:text-3xl font-semibold tracking-tight text-zinc-100 mt-2">
          De Neuro-Symbolische Controle-Stack
        </h1>
        <p className="text-sm text-zinc-400 mt-2 max-w-3xl leading-relaxed">
          Waarom vrije autoregressieve taalmodellen fundamenteel ongeschikt zijn als centrale beslislaag voor software-executie, 
          en hoe getypeerde wiskundige representaties 60–90% van alle agent-taken met formele garanties oplossen.
        </p>
      </div>

      {/* Visual Pipeline Stack */}
      <DiagramBox
        title="Van Natuurlijke Taal naar Geverifieerde Database-Wijziging"
        subtitle="End-to-end gegevensstroom zonder ongecontroleerde token-generatie in het kritische pad"
        typeBadge="Volledige Runtime Pipeline"
        steps={[
          {
            number: '1',
            title: 'Multimodale Perceptie',
            description: 'Brontekst, screenshots en audio worden ge-embed via EmbeddingGemma 2 (256d MRL) & GLiNER 2.5 span boundaries.',
            technology: 'EmbeddingGemma 2 / GLiNER 2.5',
            latency: '15–35 ms'
          },
          {
            number: '2',
            title: 'Conforme Beslislaag',
            description: 'MediaPipe Decision Maker + TypeConstrained Pointer Network selecteert AST-template en bindt argumenten uit de graph.',
            technology: 'Decision Maker + Pointer Head',
            latency: '0.17 ms'
          },
          {
            number: '3',
            title: 'Native ACRE Uitvoering',
            description: 'Deterministische state-mutatie in SQLite WAL property-graph met optimistische concurrency control (OCC).',
            technology: 'ACRE Runtime Core',
            latency: '1.2 ms'
          },
          {
            number: '4',
            title: 'Onafhankelijke Readback',
            description: 'Verificatiecapability leest de fysieke toestand terug en toetst contracteisen. Alleen bij afwijking volgt herstel.',
            technology: 'Readback Verifier',
            latency: '0.8 ms'
          }
        ]}
      />

      {/* 7 Non-generative problem classes */}
      <div className="bg-[#121614] border border-[#232c25] rounded-xl p-6">
        <h3 className="text-base font-semibold text-zinc-100 mb-2">
          De 7 Niet-Generatieve Probleemklassen in Software-Aansturing
        </h3>
        <p className="text-xs text-zinc-400 mb-4 leading-relaxed">
          Wanneer we de computationele structuur van agent-taken ontleden, blijkt dat het overgrote deel wiskundig compacter 
          en betrouwbaarder kan worden geformuleerd als een discrete beslissing of bipartiete toewijzing:
        </p>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
          {[
            {
              title: '1. Tool Selection & Intent Routing',
              problem: 'Gekalibreerde Ranking over eindige capability-set Y = {c1..cK} ∪ {NO_MODEL}',
              why: 'Geregistreerde functies staan vast vóór runtime; er hoeven geen functienamen gehallucineerd te worden.'
            },
            {
              title: '2. JSON Extractie & Slot Filling',
              problem: 'Span Boundary Prediction P(start=i, end=j | x, sk)',
              why: 'Waarden (datums, IBAN, bedragen) staan letterlijk in de bron; kopiëren via offsets garandeert bewijskracht (SUPPORTED_BY).'
            },
            {
              title: '3. Schema Matching & Integratie',
              problem: 'Bipartiete Graph Matching / Sinkhorn toewijzing Π ∈ {0,1}^(MxN)',
              why: 'Vereist het scoren van paarsgewijze affiniteit onder 1-op-1 constraints via Hungarian algoritme, geen tekstgeneratie.'
            },
            {
              title: '4. Query- & Data-Plan Synthese',
              problem: 'Boom-geconditioneerde AST-Selectie van operatoren (σ, π, γ)',
              why: 'Omdat ACRE getypeerde data-plans hanteert, reduceert generatie tot het voorspellen van geldige kanten in de graph.'
            },
            {
              title: '5. UI-Generatie & Schermmutaties',
              problem: 'State-Conditioned JSON Patch Ranking op bestaande component-IDs',
              why: 'UIs bestaan uit een register van vaste shadcn-componenten; discrete patches voorkomen het flikkeren en wissen van invoer.'
            },
            {
              title: '6. Foutdiagnose & Herstelplanning',
              problem: 'Discrete State Estimation zt ∈ Zerr en selectie van herstelactie',
              why: 'Herstelpaden in ACRE zijn begrensd door beleid (retry, rollback, andere executor); vrije reflectie voegt latency toe zonder garantie.'
            },
            {
              title: '7. Workflow-voortzetting',
              problem: 'Temporele Graph-Transitie P(at+1 | Gt, h<=t)',
              why: 'De volgende actie volgt deterministisch uit onvervulde precondities van de Goal en actuele veldtoestanden.'
            }
          ].map((item, i) => (
            <div key={i} className="bg-[#171c19] border border-[#263228] rounded-lg p-3.5 flex flex-col justify-between">
              <div>
                <h4 className="font-semibold text-zinc-200 mb-1">{item.title}</h4>
                <p className="text-[11px] font-mono text-emerald-400 mb-2">{item.problem}</p>
                <p className="text-[11px] text-zinc-400 leading-relaxed">{item.why}</p>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* 4 Situations where Generative LLMs are actually needed */}
      <div className="bg-[#161715] border border-amber-900/30 rounded-xl p-5">
        <div className="flex items-center gap-2 mb-3">
          <AlertCircle size={16} className="text-amber-400" />
          <h3 className="text-sm font-semibold text-zinc-200">
            Wanneer is een Generatieve LLM Decoder Wél Onmisbaar?
          </h3>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs text-zinc-300">
          <div className="p-3 bg-[#1c1d1a] rounded-lg border border-amber-900/20">
            <strong className="text-amber-300 block mb-1">1. Redactionele Synthese & Delexicalisatie</strong>
            Wanneer uit meerdere tegenstrijdige bronnen een geheel nieuwe samenvattende tekst voor een menselijke lezer moet worden opgesteld.
          </div>
          <div className="p-3 bg-[#1c1d1a] rounded-lg border border-amber-900/20">
            <strong className="text-amber-300 block mb-1">2. Open Verduidelijkingsvragen</strong>
            Wanneer een vereist argument ontbreekt en geen geregistreerde UI-reviewcomponent (zoals ClarifyChoice) volstaat.
          </div>
          <div className="p-3 bg-[#1c1d1a] rounded-lg border border-amber-900/20">
            <strong className="text-amber-300 block mb-1">3. Impliciete Niet-Canonieke Transformaties</strong>
            Wanneer beschrijvingen niet als sub-span in de brontekst voorkomen en geen deterministische normalisator bestaat.
          </div>
          <div className="p-3 bg-[#1c1d1a] rounded-lg border border-amber-900/20">
            <strong className="text-amber-300 block mb-1">4. Open Creatie Buiten Geregistreerde Schema&apos;s</strong>
            Wanneer de gebruiker vraagt om vrije code, creatieve teksten of componenten die niet in het vaste register voorkomen.
          </div>
        </div>
      </div>

      {/* Epistemic Separation: V_exec vs Y_sem */}
      <div className="bg-[#111613] border border-[#213024] rounded-xl p-6">
        <h3 className="text-base font-semibold text-zinc-100 mb-2">
          Epistemische Scheiding: V<sub>exec</sub> vs Y<sub>sem</sub>
        </h3>
        <p className="text-xs text-zinc-400 mb-4 leading-relaxed">
          Een cruciaal wetenschappelijk principe in de ACRE-filosofie: technische verificatie van uitvoering is niet identiek aan semantische juistheid.
        </p>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
          <div className="p-4 rounded-lg bg-[#161f19] border border-[#2a3c2e]">
            <div className="flex items-center gap-2 mb-2 text-emerald-400 font-mono font-bold">
              <ShieldCheck size={16} />
              <span>V_exec: Uitvoeringsintegriteit</span>
            </div>
            <p className="text-zinc-300 leading-relaxed mb-2">
              Bewijst via een synchrone readback dat rij <em>r</em> met recordversie <em>v+1</em> exact de geschreven waarde bevat.
            </p>
            <div className="text-[11px] text-zinc-400 border-t border-[#233526] pt-2 font-mono">
              Resultaat: V_exec = 1 sluit bugs in connectors, database-storingen en stale writes uit.
            </div>
          </div>

          <div className="p-4 rounded-lg bg-[#181a17] border border-[#363228]">
            <div className="flex items-center gap-2 mb-2 text-amber-400 font-mono font-bold">
              <CheckCircle2 size={16} />
              <span>Y_sem: Semantische Ground Truth</span>
            </div>
            <p className="text-zinc-300 leading-relaxed mb-2">
              Bepaalt of de geschreven waarde ook de *inhoudelijk juiste* waarde was volgens de intentie van de menselijke gebruiker.
            </p>
            <div className="text-[11px] text-zinc-400 border-t border-[#2c2b23] pt-2 font-mono">
              Waarschuwing: Bevestiging vereist menselijke review (SELECTS/CORRECTS) of formele conformele dekkingsgaranties.
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
