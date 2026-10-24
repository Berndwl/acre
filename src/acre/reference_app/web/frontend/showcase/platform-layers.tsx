import React, {useEffect, useState} from 'react';
import {ArrowUpRight, Check, ChevronDown, FileText, Fingerprint, Layers3, LoaderCircle, MessageSquare, ShieldCheck} from 'lucide-react';
import type {Layer, SourceProof, Workspace} from './types';

const layerIcons = {extract: FileText, genui: Layers3, acre: ShieldCheck, replay: MessageSquare};
const layerNames = {extract: 'Extractie', genui: 'GenUI', acre: 'ACRE', replay: 'Chat & replay'};

export function activeLayer(view: string, pending: Layer | null, workspace: Workspace | null): Layer {
  if (pending) return pending;
  if (view === 'replay') return 'replay';
  if (view === 'execution') return 'acre';
  if (view === 'catalog' || workspace?.review) return 'genui';
  return 'extract';
}

export function LayerAnnotation({layer, children, onInspect}: {layer: Layer; children: React.ReactNode; onInspect: (layer: Layer) => void}) {
  const Icon = layerIcons[layer];
  return <aside className={`sc-layer-annotation sc-layer-${layer}`} aria-label={`${layerNames[layer]} toelichting`}>
    <Icon size={14}/><div><strong>{layerNames[layer]}</strong><p>{children}</p></div><button onClick={() => onInspect(layer)} aria-label={`Bekijk ${layerNames[layer]} bewijs`}><ArrowUpRight size={13}/></button>
  </aside>;
}

export function SourceLines({text, proof}: {text: string; proof: SourceProof | null}) {
  let offset = 0;
  const verified = proof && text.slice(proof.start, proof.end) === proof.quote ? proof : null;
  return <div className="sc-source-lines">{text.split('\n').map((line, index) => {
    const start = offset; offset += line.length + 1;
    const a = verified ? Math.max(0, verified.start - start) : 0;
    const b = verified ? Math.min(line.length, verified.end - start) : 0;
    return <div key={index} className={`${line.startsWith('Prijs') ? 'sc-price-line' : ''} ${b > a ? 'sc-evidence-line' : ''}`}>
      <span>{String(index + 1).padStart(2, '0')}</span><code>{b > a ? <>{line.slice(0, a)}<mark>{line.slice(a, b)}</mark>{line.slice(b)}</> : line}</code>{b > a && <Fingerprint size={12}/>}</div>;
  })}</div>;
}

export function PlatformLayers({workspace, view, pending, inspected, onInspect, onEvidence}: {
  workspace: Workspace | null; view: string; pending: Layer | null; inspected: Layer | null;
  onInspect: (layer: Layer) => void; onEvidence: (proof: SourceProof) => void;
}) {
  const current = activeLayer(view, pending, workspace);
  const layer = inspected || current;
  const [proofOpen, setProofOpen] = useState(false);
  useEffect(() => {setProofOpen(false);}, [layer]);
  const review = workspace?.review;
  const price = review?.fields.find(f => f.id === 'price');
  const found = review?.fields.filter(f => f.candidates.length).length || 0;
  const candidates = price?.candidates.length || 0;
  const clarify = review?.patterns.find(p => p.component === 'ClarifyChoice');
  const run = workspace?.run;
  const writes = workspace?.write_count || 0;
  const status: Record<Layer, string> = {
    extract: pending === 'extract' ? 'Bron uitlezen…' : review ? `${found} velden gevonden` : 'Nog niet gestart',
    genui: pending === 'genui' ? 'Keuze verwerken…' : view === 'catalog' ? 'Vast catalogusscherm' : workspace?.status === 'ready' || workspace?.status === 'completed' ? 'Keuze bevestigd' : clarify ? 'Keuze nodig' : review ? 'Controlevoorstel klaar' : 'Bouwstenen gereed',
    acre: pending === 'acre' ? 'Uitvoering loopt…' : run?.verified ? run.repaired ? 'Geverifieerd na herstel' : 'Resultaat geverifieerd' : run ? 'Niet geverifieerd' : 'Wacht op bevestiging',
    replay: pending === 'replay' ? 'Opdracht verwerken…' : view === 'replay' ? 'Opname · alleen lezen' : workspace?.stages.length ? 'Historie beschikbaar' : 'Taakassistent gereed',
  };
  const titles: Record<Layer, string> = {
    extract: review ? 'Hier vond automatische extractie plaats.' : 'Hier begint de automatische extractie.',
    genui: view === 'catalog' ? 'Dit catalogusscherm is vooraf ontworpen.' : clarify ? 'Een onduidelijk veld krijgt een passende interactie.' : review ? 'De reviewpatronen volgen de actuele veldtoestand.' : 'GenUI gebruikt een bibliotheek van bestaande componenten.',
    acre: run?.verified ? 'De opgeslagen toestand is teruggelezen en gecontroleerd.' : 'Een bevestigde keuze wordt een gecontroleerde actie.',
    replay: view === 'replay' ? 'Je bekijkt opgeslagen gebeurtenissen.' : 'Een opdracht opent de juiste taak of weergave.',
  };
  const descriptions: Record<Layer, string> = {
    extract: review ? `De extractor vond bronvoorstellen voor ${found} van ${review.fields.length} velden, waaronder ${candidates} prijskandida${candidates === 1 ? 'at' : 'ten'}. De bronregels bewaren voor elk voorstel de exacte tekstpositie.` : 'Na Controleer leveranciersupdate leest de bestaande extractor de tekst en zoekt productvelden. Deze stap gebruikt bronregels; de catalogus blijft daarbij ongewijzigd.',
    genui: view === 'catalog' ? 'Deze React-weergave toont actuele catalogusrecords. Ze wordt door navigatie geopend en wordt niet door een model gegenereerd.' : clarify ? `De graph en ACRE-beslissing stellen ClarifyChoice voor bij ${review?.fields.find(f => f.id === clarify.field_id)?.label.toLowerCase() || 'een onduidelijk veld'}. De prijskeuzebediening zelf is een vooraf gebouwde component.` : review ? `De pipeline geeft nu ${review.patterns.map(p => p.component).join(' + ')} terug. De geselecteerde prijs blijft zichtbaar in de vooraf ontworpen werkapp; een compleet nieuw scherm wordt niet gegenereerd.` : 'Automatisch is het voorstellen van reviewpatronen op basis van de graph. Layout, catalogus en componentcode zijn vooraf ontworpen. Er is hier geen vrije LLM- of Gemma-generatie.',
    acre: run ? `${run.repaired ? 'De eerste succesmelding bleek onterecht. ACRE herstelde de ontbrekende wijziging en controleerde opnieuw. ' : ''}${run.verified ? 'Prijs en recordversie zijn gecontroleerd via een aparte readback.' : 'De uitvoering is niet geverifieerd. Bekijk de runtime-events voor de gevonden afwijking.'} In deze werkruimte ${writes === 1 ? 'is' : 'zijn'} ${writes} cataloguswijziging${writes === 1 ? '' : 'en'} opgeslagen.` : 'Na Bijwerken en controleren voert de native runtime geregistreerde capabilities uit. Een aparte catalogusreadback toetst prijs en recordversie; een review afronden is nog geen bewijs van een cataloguswijziging.',
    replay: view === 'replay' ? 'De speler leest de oorspronkelijke bron-, keuze- en runtime-events. Afspelen en verspringen roepen geen write-capability aan.' : 'De taakassistent herkent begrensde opdrachten met intentregels. Een opdracht kan extractie starten of een weergave openen; een cataloguswijziging vereist daarna jouw expliciete bevestiging.',
  };
  const Icon = layerIcons[layer];
  return <section className="sc-layer-guide" aria-label="Platformlagen in deze demo">
    <div className="sc-layer-guide-heading"><span><Layers3 size={13}/> ZO WERKT HET PLATFORM</span><small>Gebaseerd op de huidige taaktoestand</small></div>
    <div className="sc-layer-track">{(['extract', 'genui', 'acre', 'replay'] as Layer[]).map((key, index) => {
      const Symbol = layerIcons[key];
      return <button key={key} className={`${current === key ? 'is-active' : ''} ${layer === key ? 'is-inspected' : ''}`} onClick={() => onInspect(key)} aria-pressed={layer === key} aria-current={current === key ? 'step' : undefined}>
        <span className="sc-layer-number">{pending === key ? <LoaderCircle size={13} className="sc-spin"/> : <Symbol size={15}/>}</span><div><strong>{layerNames[key]}</strong><small>{status[key]}</small></div>{current === key && <span className="sc-layer-current">Hier</span>}
      </button>;
    })}</div>
    <div className="sc-layer-detail" aria-live="polite"><div className="sc-layer-detail-title"><Icon size={16}/><strong>{titles[layer]}</strong><button className="sc-layer-proof-toggle" aria-expanded={proofOpen} onClick={() => setProofOpen(!proofOpen)}>Bekijk bewijs <ChevronDown size={12}/></button></div><p>{descriptions[layer]}</p>
      {proofOpen && <div className="sc-layer-proof" role="region" aria-label={`${layerNames[layer]} bewijs`}>
        {layer === 'extract' && (review ? <><p><code>{review.diagnostics?.extractor_version || 'bronregels'}</code> · Exacte bronfragmenten onderbouwen een tekstverbinding, niet de waarheid van de leverancier.</p><div className="sc-proof-fields">{review.fields.map(field => <div key={field.id}><strong>{field.label}</strong><span>{field.candidates.length} voorstel{field.candidates.length !== 1 ? 'len' : ''}</span>{field.candidates.map(candidate => candidate.evidence.map((e, i) => <button key={`${candidate.id}-${i}`} disabled={review.source.text.slice(e.start, e.end) !== e.quote} onClick={() => onEvidence({...e, field: field.label})}><Fingerprint size={12}/><span>“{e.quote}”</span><ArrowUpRight size={11}/></button>))}</div>)}</div></> : <p>Er zijn nog geen extractieresultaten. Start eerst de leverancierscontrole om echte voorstellen en bronposities te bekijken.</p>)}
        {layer === 'genui' && (review ? <><p>Actuele patroonvoorstellen uit de review-pipeline:</p><div className="sc-proof-patterns">{review.patterns.map(pattern => <div key={pattern.component}><code>{pattern.component}</code><span>{pattern.question || 'Controle van de geëxtraheerde velden'}</span></div>)}</div><p>ACRE-beslissing: <code>{review.acre_decision?.selected || 'niet beschikbaar'}</code>. De catalogus en de zichtbare prijscomponent zijn vooraf ontworpen.</p>{price?.candidates.map(candidate => candidate.evidence.slice(0, 1).map(e => <button className="sc-proof-source-link" key={candidate.id} onClick={() => onEvidence({...e, field: price.label})}><Fingerprint size={12}/> Bron van {candidate.value}<ArrowUpRight size={11}/></button>))}</> : <p>Na extractie verschijnen hier de echte patroon-ID’s en de geselecteerde review-interactie. Het catalogusscherm is altijd een vaste weergave.</p>)}
        {layer === 'acre' && (run ? <><div className="sc-proof-run"><code>{run.id}</code><span>{run.status}</span></div><p>Prijs: {run.before.price_cents} → {run.after.price_cents} cent · recordversie: {run.before.version} → {run.after.version} · {writes} opgeslagen wijziging{writes === 1 ? '' : 'en'}.</p><ol>{run.events.filter(e => ['VERIFICATION_STARTED', 'VERIFICATION_FAILED', 'EFFECT_VERIFIED', 'REPAIR_EXECUTED'].includes(e.type)).map(e => <li key={e.sequence}><code>{e.type}</code><span>{e.data.effect?.path ? `${e.data.effect.path}: ${e.data.actual}` : e.data.action_id || ''}</span></li>)}</ol></> : <p>Er is nog geen catalogusrun. Een afgeronde bronreview krijgt een eigen status; de uitvoeringsrun ontstaat pas na Bijwerken en controleren.</p>)}
        {layer === 'replay' && <><p>{workspace?.messages.filter(m => m.role === 'user').length || 0} getypte opdracht{workspace?.messages.filter(m => m.role === 'user').length === 1 ? '' : 'en'} · {workspace?.stages.length || 0} opgeslagen taakstappen · {run?.events.length || 0} runtime-events.</p><p><code>GET /replay</code> levert de opname met <code>read_only: true</code>. De assistent gebruikt taakregels, geen vrije LLM-chat. Navigeren en replay veranderen het aantal cataloguswrites niet.</p></>}
      </div>}
    </div><p className="sc-layer-boundary"><Check size={12}/> Automatisch: extractie en reviewpatroonkeuze. Vooraf ontworpen: componenten en schermindeling. Cataloguswrites: pas na jouw bevestiging.</p>
  </section>;
}
