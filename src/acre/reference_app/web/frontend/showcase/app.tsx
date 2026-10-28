import React, {useEffect, useRef, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {ArrowUpRight, ArrowRight, ArrowUp, Check, ChevronRight, CircleCheck, FileText, Layers3, ShieldCheck, MessageSquare, RotateCcw, Play, Pause, Download, Package, LayoutGrid, ListChecks, Clock3, Plus, LoaderCircle, Search, X, AlertTriangle, Fingerprint, Cable, Braces, ChevronDown, Sparkles} from 'lucide-react';
import {Button} from '../edge/ui/button';
import {Badge} from '../edge/ui/badge';
import {Tabs, TabsList, TabsTrigger} from '../edge/ui/tabs';
import {Input} from '../edge/ui/input';
import {Textarea} from '../edge/ui/textarea';
import {Switch} from '../edge/ui/switch';

import type {Layer, SourceProof, Workspace, Recording, Event} from './types';
import {PlatformLayers, LayerAnnotation, SourceLines} from './platform-layers';
import {DemoPicker, WorkflowDemo, demoOptions} from './workflow-demo';
import {CapabilityPlayground} from './capability-playground';

const euro = (cents: number) => new Intl.NumberFormat('nl-NL', {style: 'currency', currency: 'EUR'}).format(cents / 100);
const time = (value: string) => new Date(value).toLocaleTimeString('nl-NL', {hour: '2-digit', minute: '2-digit', second: '2-digit'});
const labels: Record<string, string> = {inbox: 'Werkvoorraad', review: 'Broncontrole', catalog: 'Catalogus', execution: 'Uitvoering', replay: 'Replay'};
const major = new Set(['ACTION_PREPARED', 'STATE_OBSERVED', 'ACTION_EXECUTION_COMPLETED', 'VERIFICATION_STARTED', 'VERIFICATION_FAILED', 'EFFECT_VERIFIED', 'REPAIR_PLANNED', 'REPAIR_EXECUTED', 'RUN_COMPLETED', 'RUN_FAILED']);
const eventLabel = (event: Event) => ({ACTION_PREPARED: event.data.purpose === 'REPAIR' ? 'Herstelactie voorbereid' : 'Actie voorbereid', STATE_OBSERVED: 'Catalogus opnieuw uitgelezen', ACTION_EXECUTION_COMPLETED: 'Connector heeft geantwoord', VERIFICATION_STARTED: 'Resultaat teruglezen', VERIFICATION_FAILED: 'Afwijking gevonden', EFFECT_VERIFIED: 'Opgeslagen waarde gecontroleerd', REPAIR_PLANNED: 'Gericht herstel gepland', REPAIR_EXECUTED: 'Herstel uitgevoerd', RUN_COMPLETED: 'Uitvoering afgerond', RUN_FAILED: 'Uitvoering gestopt'}[event.type] || event.type);

async function api(path: string, body?: unknown) {
  const response = await fetch(`/api/showcase/${path}`, body === undefined ? {} : {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  const value = await response.json();
  if (!response.ok) throw Object.assign(new Error(value.error?.message || (typeof value.detail === 'string' ? value.detail : 'De opdracht kon niet worden verwerkt.')), {status: response.status});
  return value;
}

function Brand({small = false}: {small?: boolean}) {
  return <span className={`sc-brand ${small ? 'sc-brand-small' : ''}`}><svg viewBox="0 0 28 28" fill="none" aria-hidden="true"><path d="M4 22 14 4l10 18M8 15h12M11 22l3-6 3 6" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round"/></svg>acre</span>;
}

function ProductArt({kind = 'ARC-204', color = 'sage', large = false}: {kind?: string; color?: string; large?: boolean}) {
  return <div className={`sc-product-art sc-art-${color} ${large ? 'sc-art-large' : ''}`}><svg viewBox="0 0 240 180" fill="none" role="img" aria-label={kind === 'ARC-204' ? 'Illustratie van een Arc bureaulamp' : kind === 'HAL-110' ? 'Illustratie van een Halo pendel' : 'Illustratie van een Fold stoel'}>
    <ellipse cx="123" cy="154" rx="62" ry="8" fill="#000" opacity=".07"/>
    {kind === 'ARC-204' ? <><path d="m104 132 30-66" stroke="#344d45" strokeWidth="7"/><path d="M104 135c-25 0-41 9-41 16h83c0-7-17-16-42-16Z" fill="#3e5c50"/><path d="M104 45c19-15 46-9 58 9l16 22-69 28-8-26c-4-13-4-25 3-33Z" fill="#6f8c77"/><path d="m109 103 69-27c-1 10-15 20-32 26s-32 7-37 1Z" fill="#d7dfbb"/><path d="M108 47c11-8 25-9 34-6" stroke="#a3b49c" strokeWidth="2" strokeLinecap="round"/></> : kind === 'HAL-110' ? <><path d="M120 8v52" stroke="#716252" strokeWidth="2"/><path d="M66 100c0-34 23-53 54-53s54 19 54 53H66Z" fill="#baaa91"/><ellipse cx="120" cy="100" rx="54" ry="9" fill="#e7d7b5"/><ellipse cx="120" cy="101" rx="16" ry="5" fill="#fff5d8"/></> : <><path d="m80 108-12 47m89-47 13 47m-72-50 5 50m35-50-4 50" stroke="#705348" strokeWidth="6"/><path d="m72 58 85-3 1 50-82 3-4-50Z" fill="#ae8671"/><path d="m77 101 81-3 21 17-89 5-13-19Z" fill="#97705d"/><path d="m80 64 70-3" stroke="#c8a18b" strokeWidth="2"/></>}
  </svg></div>;
}

function Empty({icon: Icon = ListChecks, title, children, action}: {icon?: typeof ListChecks; title: string; children: React.ReactNode; action?: React.ReactNode}) {
  return <div className="sc-empty"><span><Icon size={25}/></span><h3>{title}</h3><p>{children}</p>{action}</div>;
}

function App() {
  const [selectedDemo, setSelectedDemo] = useState(() => {const id = new URLSearchParams(location.search).get('demo'); return demoOptions.some(d => d.id === id) ? id! : 'capabilities';});
  const [capabilityPillar, setCapabilityPillar] = useState('extract');
  const [capabilityNavigation, setCapabilityNavigation] = useState(0);
  const [workflowBusy, setWorkflowBusy] = useState(false);
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [view, setView] = useState('inbox');
  const [busy, setBusy] = useState(false), [loading, setLoading] = useState(true), [error, setError] = useState('');
  const [fault, setFault] = useState(false), [editSource, setEditSource] = useState(false), [source, setSource] = useState('');
  const [message, setMessage] = useState(''), [query, setQuery] = useState('');
  const [recording, setRecording] = useState<Recording | null>(null), [position, setPosition] = useState(0), [playing, setPlaying] = useState(false);
  const [layersEnabled, setLayersEnabled] = useState(() => {try {return localStorage.getItem('acre-showcase-layers') === 'on';} catch {return false;}});
  const [pendingLayer, setPendingLayer] = useState<Layer | null>(null);
  const [inspectedLayer, setInspectedLayer] = useState<Layer | null>(null);
  const [sourceProof, setSourceProof] = useState<SourceProof | null>(null);
  const alive = useRef(true), sending = useRef(false);
  const initialKey = useRef(crypto.randomUUID());
  const demo = useRef<HTMLElement | null>(null);

  function accept(value: Workspace) {
    if (!alive.current) return;
    setWorkspace(value); setView(value.view); setSource(value.source);
    localStorage.setItem('acre-showcase-session', value.id);
  }

  async function boot(fresh = false) {
    if (sending.current) return;
    sending.current = true; setLoading(true); setError(''); setPlaying(false); setSourceProof(null); setInspectedLayer(null);
    try {
      const id = fresh ? null : localStorage.getItem('acre-showcase-session');
      if (fresh) initialKey.current = crypto.randomUUID();
      let value: Workspace;
      try {value = id ? await api(`sessions/${id}`) : await api('sessions', {action_id: initialKey.current});}
      catch (e) {if (e.status !== 404) throw e; value = await api('sessions', {action_id: initialKey.current});}
      accept(value); setRecording(null); setPosition(0); setFault(false); setEditSource(false);
    } catch (e) {if (alive.current) setError(e.message);}
    finally {sending.current = false; if (alive.current) setLoading(false);}
  }

  useEffect(() => {alive.current = true; void boot(); return () => {alive.current = false;};}, []);
  useEffect(() => {setInspectedLayer(null);}, [view]);

  async function act(type: string, extra: Record<string, unknown> = {}) {
    if (!workspace || sending.current) return;
    sending.current = true; setBusy(true); setError(''); setInspectedLayer(null);
    setPendingLayer(type === 'analyze' ? 'extract' : type === 'select' ? 'genui' : type === 'apply' ? 'acre' : 'replay');
    try {accept(await api(`sessions/${workspace.id}/actions`, {type, action_id: crypto.randomUUID(), expected_revision: workspace.revision, ...extra}));}
    catch (e) {
      if (alive.current) setError(e.message);
      try {accept(await api(`sessions/${workspace.id}`));} catch {}
    } finally {sending.current = false; if (alive.current) {setBusy(false); setPendingLayer(null);}}
  }

  useEffect(() => {
    if (view !== 'replay' || !workspace) return;
    let cancelled = false;
    api(`sessions/${workspace.id}/replay`).then(value => {if (!cancelled) {setRecording(value); setPosition(0); setPlaying(false);}}).catch(e => {if (!cancelled) setError(e.message);});
    return () => {cancelled = true;};
  }, [view, workspace?.run?.id, workspace?.revision]);

  const replayEvents = [...(recording?.stages.filter(s => s.type !== 'execute').map(s => ({title: s.title, at: s.at, detail: s.detail, type: s.type})) || []), ...(recording?.run?.events.filter(e => major.has(e.type)).map(e => ({title: eventLabel(e), at: e.timestamp, detail: e.type, type: e.type})) || [])];
  useEffect(() => {
    if (!playing) return;
    const timer = setInterval(() => setPosition(current => {if (current >= replayEvents.length - 1) {setPlaying(false); return current;} return current + 1;}), 650);
    return () => clearInterval(timer);
  }, [playing, replayEvents.length]);

  function openDemo(next = 'inbox') {if (busy || workflowBusy) return; const pillar = ({review: 'extract', catalog: 'genui', execution: 'acre', replay: 'chat'} as Record<string, string>)[next] || 'extract'; if (selectedDemo === 'capabilities' && (new URL(location.href).searchParams.get('pillar') || 'extract') === pillar) {demo.current?.scrollIntoView({behavior: 'smooth', block: 'start'}); return;} selectDemo('capabilities'); setCapabilityPillar(pillar); setCapabilityNavigation(n => n + 1); const url = new URL(location.href); url.searchParams.set('pillar', pillar); url.searchParams.delete('example'); url.searchParams.delete('record'); history.replaceState(null, '', url); requestAnimationFrame(() => demo.current?.scrollIntoView({behavior: 'smooth', block: 'start'}));}
  function selectDemo(id: string) {if (busy || workflowBusy) return; setSelectedDemo(id); const url = new URL(location.href); url.searchParams.set('demo', id); history.replaceState(null, '', url);}
  function setLayers(value: boolean) {setLayersEnabled(value); try {localStorage.setItem('acre-showcase-layers', value ? 'on' : 'off');} catch {}}
  const disabled = busy || loading || !!workspace?.busy;
  const price = workspace?.review?.fields.find(f => f.id === 'price');
  const selected = price?.candidates.find(c => c.id === price.selected_id);
  const arc = workspace?.catalog.find(p => p.id === 'ARC-204');
  const completed = workspace?.status === 'completed';
  const stagesDone = workspace?.run?.verified ? 4 : workspace?.status === 'ready' ? 2 : workspace?.review ? 1 : 0;
  const sourceText = workspace?.review?.source.text || source;
  const clarify = workspace?.review?.patterns.find(p => p.component === 'ClarifyChoice');
  function inspectLayer(layer: Layer) {
    setInspectedLayer(layer);
    requestAnimationFrame(() => document.getElementById('sc-platform-guide')?.scrollIntoView({behavior: 'smooth', block: 'nearest'}));
  }
  function showEvidence(proof: SourceProof) {
    if (sourceText.slice(proof.start, proof.end) !== proof.quote) return;
    setSourceProof(proof); setView('review');
    requestAnimationFrame(() => document.getElementById('sc-source-proof')?.scrollIntoView({behavior: 'smooth', block: 'center'}));
  }
  useEffect(() => {
    if (!layersEnabled) {setSourceProof(null); return;}
    const evidence = selected?.evidence[0];
    if (evidence && sourceText.slice(evidence.start, evidence.end) === evidence.quote) setSourceProof({...evidence, field: 'Prijs'});
  }, [selected?.id, workspace?.id, layersEnabled]);

  return <div className="sc-site">
    <header className="sc-nav"><a href="/showcase" aria-label="ACRE startpagina"><Brand/></a><div className="sc-nav-links"><a href="#demo">Productdemo</a><a href="#platform">Platform</a><a href="/research">Research Tracks <span style={{fontSize: '9px', padding: '2px 6px', borderRadius: '4px', background: '#233d2c', color: '#a8d79b', marginLeft: '2px', border: '1px solid #3d6046'}}>12 Tracks</span></a><a href="/docs">Developers <ArrowUpRight size={12}/></a></div><Button className="sc-nav-cta" onClick={() => openDemo()}>Probeer het zelf <ArrowUpRight size={14}/></Button></header>

    <main>
      <section className="sc-hero"><div className="sc-release"><span/> ACRE in actie <ChevronRight size={12}/> Van bron tot resultaat</div><div className="sc-hero-grid"><h1>Van informatie<br/>naar <span>afgerond werk.</span></h1><div className="sc-hero-copy"><p>AI die begrijpt wat er nodig is.<br/>Een interface die je verder helpt.<br/>En bewijs dat het werk is gedaan.</p><div className="sc-hero-actions"><Button className="sc-primary" onClick={() => document.getElementById('demo-keuze')?.scrollIntoView({behavior: 'smooth', block: 'start'})}>Ontdek de demo’s <ArrowRight size={16}/></Button><a href="#platform" className="sc-text-link">Ontdek het platform <ArrowUpRight size={14}/></a></div></div></div><div className="sc-hero-bottom"><span>VIER PIJLERS. VEEL MOGELIJKHEDEN.</span><div><span><ShieldCheck size={14}/> ACRE</span><span><Layers3 size={14}/> GenUI</span><span><FileText size={14}/> Extractie</span><span><MessageSquare size={14}/> Chat & replay</span></div></div></section>

      <div className="cp-experience-nav"><span>KIES HOE JE HET PLATFORM WILT ONTDEKKEN</span><div><button aria-pressed={selectedDemo === 'capabilities'} disabled={busy || workflowBusy} onClick={() => selectDemo('capabilities')}>Losse mogelijkheden <small>3 per pijler, 12 in totaal</small></button><button aria-pressed={selectedDemo !== 'capabilities'} disabled={busy || workflowBusy} onClick={() => selectDemo('catalog')}>Volledige bedrijfsflows <small>De vijf bestaande bedrijfsprocessen</small></button></div></div>
      {selectedDemo === 'capabilities' ? <section id="demo" ref={demo} className="sc-demo-section" aria-label="Losse platformvoorbeelden"><CapabilityPlayground key={capabilityNavigation} initialPillar={capabilityPillar} onBusy={setWorkflowBusy}/></section> : <><DemoPicker selected={selectedDemo} onSelect={selectDemo} disabled={busy || workflowBusy}/>
      {selectedDemo !== 'catalog' ? <section id="demo" ref={demo} className="sc-demo-section" aria-label="Interactieve bedrijfsdemo"><WorkflowDemo key={selectedDemo} scenario={selectedDemo} layersEnabled={layersEnabled} onLayersChange={setLayers} onBusy={setWorkflowBusy}/></section> : <section id="demo" ref={demo} className="sc-demo-section" aria-label="Interactieve Noordlicht-productdemo"><div className="sc-demo-caption"><div><span className="sc-live-dot"/> INTERACTIEVE BEDRIJFSDEMO</div><div className="sc-demo-controls"><p>Een fictief bedrijf. Een echte uitvoering.</p><div className="sc-platform-toggle"><Switch id="show-platform-layers" checked={layersEnabled} onCheckedChange={setLayers}/><label htmlFor="show-platform-layers">Toon platformlagen</label></div></div></div>
        <div className="sc-browser"><div className="sc-browser-bar"><div className="sc-window-dots"><i/><i/><i/></div><span><span className="sc-lock">▧</span> noordlicht.acre.local / werkruimte</span><span className="sc-browser-label">DEMO-OMGEVING</span></div>
          <div id="sc-platform-guide">{layersEnabled && <PlatformLayers workspace={workspace} view={view} pending={pendingLayer} inspected={inspectedLayer} onInspect={inspectLayer} onEvidence={showEvidence}/>}</div>
          <div className={`sc-workspace ${layersEnabled ? 'sc-layers-visible' : ''}`}>
            <aside className="sc-sidebar"><div className="sc-company"><span className="sc-company-mark">n<span>↗</span></span><div><strong>Noordlicht</strong><small>Supply & interiors</small></div><ChevronDown size={13}/></div><span className="sc-side-label">WERKRUIMTE</span><nav aria-label="Noordlicht navigatie">{[['inbox', 'Werkvoorraad', LayoutGrid], ['catalog', 'Catalogus', Package], ['execution', 'Uitvoering', ShieldCheck], ['replay', 'Historie & replay', Clock3]].map(([key, title, Icon]) => {const Symbol = Icon as typeof LayoutGrid; return <button key={String(key)} className={view === key || key === 'inbox' && view === 'review' ? 'active' : ''} onClick={() => setView(String(key))}><Symbol size={16}/>{String(title)}{key === 'inbox' && !completed && <span className="sc-count">1</span>}</button>;})}</nav><div className="sc-sidebar-note"><span className="sc-connected-dot"/><div><strong>{workspace ? 'Lokale werkruimte' : 'Verbinden…'}</strong><small>Gegevens blijven in deze demo</small></div></div><div className="sc-user"><span>RV</span><div><strong>Robin Visser</strong><small>Inkoop & assortiment · demorol</small></div></div></aside>

            <div className="sc-app"><header className="sc-app-header"><div><span>Noordlicht</span><ChevronRight size={12}/><strong>{labels[view]}</strong></div><Button className="sc-new-demo" variant="ghost" disabled={busy || loading} onClick={() => void boot(true)}><RotateCcw size={13}/> Nieuwe demo</Button></header>
              <Tabs value={view === 'review' ? 'inbox' : view} onValueChange={setView} className="sc-mobile-nav"><TabsList aria-label="Werkruimteweergave"><TabsTrigger value="inbox">Taak</TabsTrigger><TabsTrigger value="catalog">Catalogus</TabsTrigger><TabsTrigger value="execution">Uitvoering</TabsTrigger><TabsTrigger value="replay">Replay</TabsTrigger></TabsList></Tabs>
              <div className="sc-app-content" aria-live="polite">
                {loading ? <div className="sc-empty"><LoaderCircle className="sc-spin" size={24}/><h3>Je werkruimte wordt klaargezet.</h3></div> : !workspace ? <Empty title="Even geen verbinding" action={<Button onClick={() => void boot()}>Opnieuw proberen</Button>}>Controleer of de lokale ACRE-server bereikbaar is.</Empty> : <>
                  <div className="sc-task-heading"><div><span className="sc-eyebrow">{view === 'catalog' ? 'ASSORTIMENT' : view === 'replay' ? 'CONTROLEERBARE HISTORIE' : 'INKOOP · LEVERANCIERSUPDATE'}</span><h2>{view === 'catalog' ? 'Alles op zijn plek.' : view === 'replay' ? 'Elke stap heeft een verhaal.' : view === 'execution' ? workspace.run?.verified ? 'Bijgewerkt. En gecontroleerd.' : 'Van keuze naar resultaat.' : 'Een nieuwe prijs. De juiste keuze.'}</h2><p>{view === 'catalog' ? 'De actuele records van jouw Noordlicht-democatalogus.' : view === 'replay' ? 'Kijk terug zonder de handelingen opnieuw uit te voeren.' : view === 'execution' ? 'ACRE controleert het opgeslagen resultaat, ook als de connector succes meldt.' : 'Lumenwerk heeft een update gestuurd voor de Arc bureaulamp.'}</p></div><Badge className={`sc-state ${completed ? 'success' : ''}`}><span/>{completed ? 'Afgerond' : workspace.status === 'ready' ? 'Klaar voor uitvoering' : workspace.review ? 'Jouw keuze nodig' : '1 nieuwe taak'}</Badge></div>

                  <div className="sc-process" aria-label="Voortgang werkproces">{[['Bron begrijpen', FileText], ['Samen kiezen', Layers3], ['Werk uitvoeren', ShieldCheck], ['Resultaat bewijzen', Fingerprint]].map(([text, Icon], index) => {const Symbol = Icon as typeof FileText; return <div key={String(text)} className={index < stagesDone ? 'done' : index === stagesDone ? 'current' : ''}><span>{index < stagesDone ? <Check size={12}/> : <Symbol size={12}/>}</span>{String(text)}{index < 3 && <i/>}</div>;})}</div>

                  {(view === 'inbox' || view === 'review') && <div className="sc-review-grid"><article id="sc-source-proof" className="sc-source-card"><div className="sc-card-heading"><span><FileText size={14}/> Het leveranciersbericht</span><Badge variant="outline">Bron</Badge></div>{layersEnabled && <LayerAnnotation layer="extract" onInspect={inspectLayer}>{workspace.review ? `Automatisch uitgelezen: ${workspace.review.fields.filter(f => f.candidates.length).length} velden met bronvoorstellen en ${price?.candidates.length || 0} prijskandidaten.` : 'Deze bron wordt automatisch uitgelezen zodra je de leverancierscontrole start.'}</LayerAnnotation>}<div className="sc-mail-from"><span>L</span><div><strong>Lumenwerk</strong><small>Leverancier · fictieve voorbeeldbron</small></div></div><h3>Nieuwe inkoopprijzen · Arc</h3><p className="sc-mail-intro">Hoi Robin,<br/>Hierbij de actuele prijzen voor de Arc bureaulamp. Let op de verschillende verpakkingseenheden.</p>{editSource && !workspace.review ? <Textarea aria-label="Leveranciersbericht bewerken" value={source} onChange={e => setSource(e.target.value)} maxLength={12000} className="sc-source-editor"/> : <SourceLines text={sourceText} proof={layersEnabled ? sourceProof : null}/>}{layersEnabled && sourceProof && <p className="sc-proof-caption"><Fingerprint size={12}/> Gemarkeerd: {sourceProof.field} · positie {sourceProof.start}–{sourceProof.end}</p>}<div className="sc-source-footer"><span><Fingerprint size={12}/> Exacte bronfragmenten blijven bewaard</span>{!workspace.review && <button onClick={() => setEditSource(!editSource)}>{editSource ? 'Voorbeeld bekijken' : 'Bewerk bron'}</button>}</div></article>
                    <article className="sc-decision-card"><div className="sc-card-heading"><span><Layers3 size={15}/> {workspace.review ? 'De juiste prijs per stuk' : 'Van bericht naar bruikbare gegevens'}</span><span className="sc-small-brand">acre</span></div>
                      {layersEnabled && <LayerAnnotation layer="genui" onInspect={inspectLayer}>{clarify ? `Patroonvoorstel: ClarifyChoice voor ${workspace.review?.fields.find(f => f.id === clarify.field_id)?.label.toLowerCase() || 'een onduidelijk veld'}. De keuzecomponent is vooraf gebouwd.` : workspace.review ? 'Actuele reviewpatronen komen uit de pipeline. De zichtbare prijsbediening en layout zijn vooraf ontworpen.' : 'Na extractie stelt de pipeline een reviewpatroon voor. Componenten en layout zijn vooraf ontworpen.'}</LayerAnnotation>}
                      {!workspace.review ? <><div className="sc-product-spot"><ProductArt large/><div><span className="sc-mini-label">HUIDIGE CATALOGUS</span><h3>Arc bureaulamp</h3><span>ARC-204 · Saliegroen</span><strong>{euro(arc?.price_cents || 0)} <small>/ stuk</small></strong></div></div><p className="sc-decision-copy">Laat de bron uitlezen. Je controleert eerst de gegevens; daarna pas verandert de catalogus.</p><Button className="sc-action-primary" disabled={disabled || !source.trim()} onClick={() => void act('analyze', {source})}>{busy ? <LoaderCircle className="sc-spin" size={15}/> : <Sparkles size={15}/>} Controleer leveranciersupdate <ArrowRight size={15}/></Button><small className="sc-action-note">Bronverwijzingen · jouw keuze · daarna pas bijwerken</small></> : <><div className="sc-product-strip"><ProductArt/><div><strong>{workspace.review.fields.find(f => f.id === 'product_name')?.value || 'Product uit bron'}</strong><small>{workspace.review.fields.find(f => f.id === 'sku')?.value || 'Artikelnummer ontbreekt'}</small></div><Badge variant="outline">{workspace.review.fields.filter(f => f.status === 'confirmed').length} bevestigd</Badge></div><p className="sc-choice-question">{(price?.candidates.length || 0) > 1 ? `${price?.candidates.length} bedragen gevonden. Welke prijs hoort bij één artikel?` : price?.candidates.length === 1 ? 'Eén prijs gevonden. Bevestig dat deze prijs bij één artikel hoort.' : 'Geen prijsvoorstel gevonden in deze bron.'}</p><div className="sc-price-choices">{price?.candidates.map(candidate => <button key={candidate.id} className={price.selected_id === candidate.id ? 'selected' : ''} disabled={disabled || completed} onClick={() => void act('select', {candidate_id: candidate.id})} aria-pressed={price.selected_id === candidate.id}><span className="sc-radio">{price.selected_id === candidate.id && <span/>}</span><div><strong>{candidate.normalized?.currency === 'EUR' ? euro(Number(candidate.normalized.amount) * 100) : candidate.value}</strong><small>{candidate.normalized?.basis}</small><span>Bron: “{candidate.evidence[0]?.quote}”</span></div>{price.selected_id === candidate.id && <Check size={15}/>}</button>)}</div>
                        {selected && selected.normalized?.basis !== 'per stuk' && <p className="sc-inline-warning">De catalogus gebruikt een prijs per stuk. Kies de stukprijs; een doosprijs wordt niet automatisch omgerekend.</p>}{selected && <div className="sc-price-diff"><span>Catalogusprijs <s>{euro(arc?.price_cents || 0)}</s></span><ArrowRight size={13}/><strong>{euro(Number(selected.normalized?.amount || 0) * 100)} <small>/ {selected.normalized?.basis}</small></strong></div>}
                        {!price?.candidates.length && <p className="sc-inline-warning">Geen prijs gevonden. Start een nieuwe demo met een bron die een artikelnummer en EUR-prijs per stuk bevat.</p>}
                        <div className="sc-fault-toggle"><Switch id="fault-mode" checked={fault} onCheckedChange={setFault} disabled={disabled || completed}/><label htmlFor="fault-mode">Test ook een onterechte succesmelding <small>Gecontroleerde storing in de democonnector</small></label></div><Button className="sc-action-primary" disabled={disabled || workspace.status !== 'ready' || selected?.normalized?.basis !== 'per stuk'} onClick={() => void act('apply', {mode: fault ? 'false_success' : 'normal'})}>{busy ? <LoaderCircle className="sc-spin" size={15}/> : <ShieldCheck size={15}/>} Bijwerken en controleren <ArrowRight size={15}/></Button><small className="sc-action-note">Alleen de lokale democatalogus wordt gewijzigd.</small>
                      </>}
                    </article></div>}

                  {view === 'catalog' && <div className="sc-catalog">{layersEnabled && <LayerAnnotation layer="genui" onInspect={inspectLayer}>Vooraf ontworpen catalogusscherm met actuele records. Deze layout is niet automatisch gegenereerd.</LayerAnnotation>}<div className="sc-catalog-toolbar"><span><Package size={15}/>{workspace.catalog.length} artikelen</span><div><Search size={13}/><Input aria-label="Zoek in catalogus" placeholder="Zoek een artikel…" value={query} onChange={e => setQuery(e.target.value)}/></div></div><div className="sc-catalog-grid">{workspace.catalog.filter(p => `${p.name} ${p.id}`.toLowerCase().includes(query.toLowerCase())).map(product => <article key={product.id}><ProductArt kind={product.id} color={product.color} large/><div><small>{product.category} · {product.id}</small><h3>{product.name}</h3><div className="sc-catalog-price"><strong>{euro(product.price_cents)}</strong><span>inkoop / stuk</span></div><div className="sc-stock"><span/><span>{product.stock} op voorraad</span><small>v{product.version}</small></div>{product.id === 'ARC-204' && <button onClick={() => setView(workspace.review ? 'review' : 'inbox')}>{completed ? 'Bekijk de broncontrole' : 'Bekijk leveranciersupdate'} <ArrowUpRight size={13}/></button>}</div></article>)}</div>{!workspace.catalog.some(p => `${p.name} ${p.id}`.toLowerCase().includes(query.toLowerCase())) && <p className="sc-no-results">Geen artikelen voor “{query}”.</p>}</div>}

                  {view === 'execution' && layersEnabled && <LayerAnnotation layer="acre" onInspect={inspectLayer}>{workspace.run?.verified ? 'ACRE heeft de opgeslagen prijs én recordversie teruggelezen en gecontroleerd. Bekijk de echte controle-events.' : 'Na jouw bevestiging voert de native runtime uit en leest het resultaat terug. Een afgeronde review is nog geen geverifieerde cataloguswijziging.'}</LayerAnnotation>}{view === 'execution' && workspace.status === 'interrupted' && <div className="sc-outcome failed"><AlertTriangle size={22}/><div><h3>De uitvoering is onderbroken.</h3><p>Bekijk de actuele catalogus. Deze actie wordt niet automatisch opnieuw uitgevoerd. Je kunt ook een nieuwe, geïsoleerde demo starten.</p></div><Button variant="outline" onClick={() => setView('catalog')}>Bekijk catalogus</Button></div>}{view === 'execution' && (workspace.run ? <div className="sc-execution"><div className={`sc-outcome ${workspace.run.verified ? '' : 'failed'}`}><span>{workspace.run.verified ? <CircleCheck size={26}/> : <AlertTriangle size={26}/>}</span><div><h3>{workspace.run.verified ? workspace.run.repaired ? 'Afwijking ontdekt. Gericht hersteld.' : 'De catalogus klopt met jouw keuze.' : 'Deze wijziging is niet geverifieerd.'}</h3><p>{workspace.run.repaired ? 'De eerste succesmelding bleek onterecht. ACRE las het record terug, herstelde de ontbrekende wijziging en controleerde opnieuw.' : workspace.run.verified ? 'De opgeslagen prijs én recordversie zijn teruggelezen uit de lokale catalogus.' : 'Bekijk de trace en de actuele catalogus voordat je verdergaat.'}</p></div><Badge>{workspace.run.verified ? 'Geverifieerd' : 'Gestopt'}</Badge></div><div className="sc-result-grid"><div className="sc-change-card"><span className="sc-mini-label">ARC-204 · INKOOPPRIJS PER STUK</span><div><s>{euro(workspace.run.before.price_cents)}</s><ArrowRight size={20}/><strong>{euro(workspace.run.after.price_cents)}</strong></div><p>Recordversie {workspace.run.before.version} → {workspace.run.after.version}</p><div><Badge variant="outline"><Check size={12}/>{workspace.write_count} opgeslagen wijziging</Badge></div><Button variant="outline" className="sc-result-button" onClick={() => setView('catalog')}>Bekijk de catalogus <ArrowUpRight size={14}/></Button><Button variant="ghost" className="sc-result-button" onClick={() => setView('replay')}><Play size={13}/> Bekijk de replay</Button></div><div className="sc-execution-log"><h3><ListChecks size={15}/> Wat er werkelijk gebeurde</h3>{workspace.run.events.filter(e => major.has(e.type)).map((event, i) => <div key={event.sequence} className={event.type === 'VERIFICATION_FAILED' ? 'warning' : ''}><span>{event.type === 'VERIFICATION_FAILED' ? <AlertTriangle size={12}/> : <Check size={12}/>}</span><p>{eventLabel(event)}<small>{event.type === 'EFFECT_VERIFIED' ? `${event.data.effect?.path}: ${event.data.actual}` : event.type === 'VERIFICATION_FAILED' ? `Waarde in catalogus: ${event.data.actual}` : ''}</small></p><time>{time(event.timestamp)}</time></div>)}</div></div></div> : <Empty icon={ShieldCheck} title="Eerst een gecontroleerde keuze." action={<Button className="sc-action-primary" onClick={() => setView(workspace.review ? 'review' : 'inbox')}>Open de leveranciersupdate <ArrowRight size={14}/></Button>}>Hier verschijnt de echte uitvoering nadat je de stukprijs hebt bevestigd.</Empty>)}

                  {view === 'replay' && <div className="sc-replay">{layersEnabled && <LayerAnnotation layer="replay" onInspect={inspectLayer}>Replay leest opgeslagen stappen. Afspelen en verspringen voeren geen nieuwe catalogusactie uit.</LayerAnnotation>}{replayEvents.length ? <><div className="sc-replay-header"><div><Badge variant="outline"><span className="sc-connected-dot"/> Opgeslagen uitvoering</Badge><h3>Een opname, geen nieuwe actie.</h3><p>Bron, keuze en controles blijven verbonden aan dezelfde taak.</p></div><a href={`/api/showcase/sessions/${workspace.id}/export`} className="sc-download"><Download size={14}/> Download bewijs</a></div><div className="sc-replay-player"><div className="sc-replay-visual"><div className="sc-replay-orbit"><Fingerprint size={37}/></div><span>STAP {position + 1} VAN {replayEvents.length}</span><h3>{replayEvents[position]?.title}</h3><p>{replayEvents[position]?.detail}</p><small>{replayEvents[position] && time(replayEvents[position].at)}</small></div><div className="sc-replay-controls"><Button aria-label={playing ? 'Pauzeer replay' : 'Speel replay af'} onClick={() => {if (position === replayEvents.length - 1) setPosition(0); setPlaying(!playing);}}>{playing ? <Pause size={15}/> : <Play size={15}/>}</Button><input type="range" aria-label="Stap in replay" min={0} max={replayEvents.length - 1} value={position} onChange={e => {setPlaying(false); setPosition(Number(e.target.value));}}/><span>{position + 1} / {replayEvents.length}</span></div></div><div className="sc-replay-foot"><ShieldCheck size={14}/> Alleen lezen · {workspace.write_count} cataloguswijziging in de oorspronkelijke uitvoering</div></> : <Empty icon={Clock3} title="Een historie begint met een taak." action={<Button className="sc-action-primary" onClick={() => setView('inbox')}>Controleer de leveranciersupdate <ArrowRight size={14}/></Button>}>Zodra je de bron analyseert, verschijnen hier de opgeslagen stappen.</Empty>}</div>}

                  <details className="sc-inspector"><summary><Braces size={13}/> Onder de motorkap <ChevronDown size={12}/></summary><div><p>Fictieve bedrijfsdata · echte bronextractie, review, SQLite-catalogus en native ACRE-uitvoering. Taakgerichte chat gebruikt expliciete intentregels; deze demo gebruikt geen LLM of embeddings.</p><div className="sc-inspector-links"><a href="/genui/v2?mode=review" target="_blank" rel="noreferrer">Extractiewerkbank <ArrowUpRight size={12}/></a><a href="/genui/v2?mode=chatlab&lab=live-trial" target="_blank" rel="noreferrer">Chat & evaluatie <ArrowUpRight size={12}/></a><a href="/docs" target="_blank" rel="noreferrer">Runtime API <ArrowUpRight size={12}/></a></div><pre>{JSON.stringify({session: workspace.id, review_run: workspace.review?.acre, genui_patterns: workspace.review?.patterns, execution: workspace.run}, null, 2)}</pre></div></details>
                </>}
              </div>
              {error && <div className="sc-error" role="alert"><AlertTriangle size={15}/><p>{error}</p><button aria-label="Sluit foutmelding" onClick={() => setError('')}><X size={15}/></button></div>}
              <div className="sc-assistant">{layersEnabled && <LayerAnnotation layer="replay" onInspect={inspectLayer}>Taakgerichte chat gebruikt intentregels om extractie te starten of een weergave te openen. Bijwerken vraagt een aparte bevestiging.</LayerAnnotation>}<div className="sc-assistant-message"><span className="sc-assistant-icon"><Brand small/></span><p>{workspace?.messages.slice(-1)[0]?.text || 'Er staat een leveranciersupdate klaar. Zullen we de nieuwe inkoopprijs controleren?'}</p></div><form onSubmit={e => {e.preventDefault(); if (message.trim()) {void act('chat', {text: message}); setMessage('');}}}><Input aria-label="Vraag de Noordlicht-taakassistent" placeholder="Vraag bijvoorbeeld: toon de catalogus…" value={message} onChange={e => setMessage(e.target.value)} disabled={disabled}/><Button type="submit" aria-label="Verstuur opdracht" disabled={disabled || !message.trim()}><ArrowUp size={17}/></Button></form><div className="sc-assistant-suggestions"><span>Probeer</span>{['Controleer de leveranciersupdate', 'Toon de catalogus', 'Wat is er gewijzigd?'].map(text => <button key={text} disabled={disabled} onClick={() => void act('chat', {text})}>{text}<ArrowUpRight size={10}/></button>)}</div></div>
            </div>
          </div>
        </div><p className="sc-demo-disclosure"><span><span className="sc-connected-dot"/>{workspace ? 'Verbonden met de lokale ACRE-runtime' : 'Lokale runtime verbinden…'}</span><span>Elke nieuwe demo heeft een eigen catalogus. Er worden geen externe systemen aangepast.</span></p>
      </section>}</>}

      <section id="platform" className="sc-platform"><div className="sc-section-heading"><span className="sc-section-label">HET PLATFORM</span><h2>Vier bouwstenen.<br/>Ook los inzetbaar.</h2><p>Gebruik één mogelijkheid of verbind er meerdere.<br/>Elke pijler heeft een eigen verantwoordelijkheid.</p></div><div className="sc-pillars">{[
        {number: '01', icon: FileText, title: 'Begrijp de bron.', name: 'EXTRACTIEWERKBANK', text: 'Van ongestructureerde informatie naar velden die je kunt controleren. Met bronfragmenten, alternatieven en jouw correcties.', action: 'Bekijk de broncontrole', view: 'review', mini: <div className="sc-mini-extract"><span>Prijs per stuk: € 49,00</span><ArrowDownIcon/><div><Check size={12}/> Prijs <strong>€ 49,00 / stuk</strong></div></div>},
        {number: '02', icon: Layers3, title: 'Geef de taak een vorm.', name: 'GENERATIVE UI', text: 'Een prijsverschil vraagt om een keuze. Een assortiment om een overzicht. De interface volgt de informatie en de volgende stap.', action: 'Verken GenUI', view: 'catalog', mini: <div className="sc-mini-catalog"><ProductArt/><div><strong>Arc bureaulamp</strong><span>ARC-204</span><b>€ 49,00</b></div><Check size={14}/></div>},
        {number: '03', icon: ShieldCheck, title: 'Controleer het effect.', name: 'ACRE RUNTIME', text: 'Een succesmelding is het begin van de controle. Lees de werkelijke toestand terug en herstel een ontbrekende wijziging gericht.', action: 'Bekijk de uitvoering', view: 'execution', mini: <div className="sc-mini-run"><span><Cable size={13}/> Connector meldt succes</span><i/><span><Fingerprint size={13}/> ACRE leest het record terug</span><i/><span><CircleCheck size={13}/> Resultaat gecontroleerd</span></div>},
        {number: '04', icon: MessageSquare, title: 'Werk verder. Kijk terug.', name: 'CHAT & REPLAY', text: 'Begin met een gewone opdracht. Maak de relevante keuze in de interface en kijk later terug wat er gebeurde, zonder opnieuw uit te voeren.', action: 'Open de replay', view: 'replay', mini: <div className="sc-mini-chat"><span>Wat is er gewijzigd?</span><div><Play size={13}/> Bron → keuze → bewijs</div></div>},
      ].map(pillar => <article key={pillar.number}><div className="sc-pillar-top"><span>{pillar.number} /</span><pillar.icon size={19}/></div><small>{pillar.name}</small><h3>{pillar.title}</h3><p>{pillar.text}</p><div className="sc-pillar-illustration" aria-hidden="true">{pillar.mini}</div><button onClick={() => openDemo(pillar.view)}>{pillar.action}<ArrowUpRight size={14}/></button></article>)}</div></section>

      <section className="sc-closing"><span className="sc-section-label">VAN DEMO NAAR JOUW WERKPROCES</span><h2>Jouw systemen.<br/>Een controleerbare volgende stap.</h2><div><p>Verbind bestaande bedrijfsfuncties met een runtime die uitvoert en controleert. Geef mensen de interface om uitzonderingen af te handelen.</p><a className="sc-developer-cta" href="/docs">Verken de API <ArrowUpRight size={17}/></a><a href="/examples" className="sc-text-link">Bekijk capability-voorbeelden <ArrowRight size={14}/></a></div></section>
    </main>
    <footer className="sc-footer"><Brand/><span>Intelligence, with a way to get things done.</span><div><a href="/genui/v2">Werkbank <ArrowUpRight size={12}/></a><a href="/docs">Documentatie <ArrowUpRight size={12}/></a><a href="#demo">Terug naar de demo ↑</a></div><small>Fictieve data. Twaalf losse platformvoorbeelden en vijf volledige bedrijfsflows.</small></footer>
  </div>;
}

function ArrowDownIcon() {return <svg width="14" height="20" viewBox="0 0 14 20" fill="none"><path d="M7 0v17m-4-4 4 4 4-4" stroke="currentColor"/></svg>;}

createRoot(document.getElementById('root')!).render(<App/>);
