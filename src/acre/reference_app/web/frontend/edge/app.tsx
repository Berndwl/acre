import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { ArrowUp, ArrowUpRight, Plus, Layers3, MessageSquare, SlidersHorizontal, PanelRightClose, ChevronRight, Zap, Square, Check, Box, LayoutDashboard, FileInput, ListTodo, CreditCard, Code2, RotateCcw, Menu, X } from 'lucide-react';
import { Button } from './ui/button';
import { Badge } from './ui/badge';
import { Textarea } from './ui/textarea';
import { Tabs, TabsContent, TabsList, TabsTrigger } from './ui/tabs';
import { Switch } from './ui/switch';
import { Label } from './ui/label';
import { Alert, AlertDescription } from './ui/alert';
import { UIRenderer } from './renderer';
import { ExtractionWorkbench } from './review';
import { ChatLab } from './chat-lab';
import type { Backend, DataFilter, Dataset, Example, Message, Spec } from './types';

const EMPTY: Spec = { version: 'acre.ui/2', layout: 'stack', blocks: [] };
const icons = [LayoutDashboard, FileInput, ListTodo, CreditCard];

function Inspector({ message, close }: { message?: Message; close: () => void }) {
  const d = message?.diagnostics;
  return <aside className="inspector"><div className="inspector-heading"><span><SlidersHorizontal size={15} /> Onder de motorkap</span><Button variant="ghost" size="icon-sm" aria-label="Sluit inspector" onClick={close}><PanelRightClose /></Button></div>
    <Tabs defaultValue="pipeline"><TabsList><TabsTrigger value="pipeline">Pipeline</TabsTrigger><TabsTrigger value="spec">UI-structuur</TabsTrigger></TabsList>
      <TabsContent value="pipeline"><div className="pipeline-steps">{['Tekst & gesprekscontext', 'Componentretrieval', 'Getypeerd wireframe', 'shadcn-renderer'].map((step, i) => <div key={step}><span>{i + 1}</span><p>{step}<small>{['Huidige vraag + vorige UI', d?.mode === 'hybrid' ? 'Gemma + lexicale signalen' : 'Lexicale signalen', 'Gevalideerd met Pydantic', 'Alleen geregistreerde componenten'][i]}</small></p><Check size={12} /></div>)}</div>
        <div className="inspector-section"><h3>Deze generatie</h3>{d ? <dl className="telemetry"><div><dt>Retrieval</dt><dd>{d.mode}</dd></div><div><dt>Pipeline totaal</dt><dd>{d.total_ms} ms</dd></div><div><dt>Retrievaltijd</dt><dd>{d.retrieval_ms} ms</dd></div><div><dt>LLM-calls</dt><dd>{d.llm_calls}</dd></div><div><dt>Querycache</dt><dd>{d.cache_hit ? 'Hit' : 'Miss'}</dd></div><div><dt>Uitvoering</dt><dd>Lokale service</dd></div></dl> : <p>Stel een vraag om de gemeten stappen te bekijken.</p>}
          {d?.model && <p className="model-label">{d.model}</p>}{d?.fallback && <Alert><AlertDescription>Gemma niet beschikbaar ({d.fallback}). Deze generatie gebruikt lexicale retrieval.</AlertDescription></Alert>}</div>
        {d && <div className="inspector-section"><h3>Beslissing & wijziging</h3><p>Route: {d.inference} · {d.status}</p><pre>{JSON.stringify({ plan:d.plan, decisions:d.decisions, extraction:d.extraction, error:d.backend_error }, null, 2)}</pre><small className="score-note">Scores en afkapregels zijn nog niet lokaal gekalibreerd. GLiNER-spans zijn experimenteel; het getypeerde dataplan bepaalt de berekening.</small></div>}
        {d?.candidates.map((candidate, i) => <div className="inspector-section" key={i}><h3>{d.inference === 'retrieval' ? 'Componentselectie' : 'Lexicale referentie'}</h3><p className="candidate-clause">“{candidate.clause}”</p>{candidate.top.map((item, j) => <div className="candidate" key={item.component}><span>{j + 1}</span><strong>{item.component}<small>{item.matches.join(' · ') || 'Semantische match'}</small></strong><code>{item.score.toFixed(3)}</code></div>)}<small className="score-note">Rankingscores; geen kansschattingen.</small></div>)}
      </TabsContent><TabsContent value="spec"><p className="spec-note">Data die de renderer ontvangt. Er wordt geen code uitgevoerd uit het gesprek.</p><pre>{JSON.stringify(message?.spec || EMPTY, null, 2)}</pre></TabsContent></Tabs>
    <div className="inspector-footer"><Code2 size={14} /><span>acre.ui/2 · gecontroleerde rendering</span></div></aside>;
}

function App() {
  const [workspace, setWorkspace] = useState(['review', 'chatlab'].includes(new URLSearchParams(location.search).get('mode') || '') ? new URLSearchParams(location.search).get('mode')! : 'chat');
  const [examples, setExamples] = useState<Example[]>([]);
  const [dataExamples, setDataExamples] = useState<Example[]>([]);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [backends, setBackends] = useState<Backend[]>([]);
  const [datasetId, setDatasetId] = useState('');
  const [inference, setInference] = useState<Backend['id']>('retrieval');
  const [catalogSize, setCatalogSize] = useState(0);
  const [messages, setMessages] = useState<Message[]>([]);
  const [prompt, setPrompt] = useState('');
  const [busy, setBusy] = useState(false);
  const [wireframe, setWireframe] = useState(false);
  const [inspector, setInspector] = useState(false);
  const [mobileMenu, setMobileMenu] = useState(false);
  const [mode, setMode] = useState<'hybrid' | 'lexical'>('hybrid');
  const [error, setError] = useState('');
  const [followup, setFollowup] = useState('');
  const controller = useRef<AbortController | null>(null);
  const serial = useRef(0);
  const end = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const last = [...messages].reverse().find(message => message.role === 'assistant' && message.diagnostics);

  useEffect(() => {
    const abort = new AbortController();
    Promise.all(['catalog', 'datasets', 'backends'].map(path => fetch(`/api/genui/v2/${path}`, { signal: abort.signal }).then(r => { if (!r.ok) throw new Error('Playground laden mislukt'); return r.json(); }))).then(([catalog, data, routes]) => { setExamples(catalog.examples); setDataExamples(catalog.data_examples); setCatalogSize(catalog.components.length); setDatasets(data); setBackends(routes); }).catch(e => { if (e.name !== 'AbortError') setError(e.message); });
    return () => { abort.abort(); controller.current?.abort(); };
  }, []);
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }); }, [messages.length, busy]);

  function changeSpec(id: number, spec: Spec) { setMessages(current => current.map(message => message.id === id ? { ...message, spec } : message)); }
  async function rebind(id: number, spec: Spec, blockId: string, filters: DataFilter[]) {
    const response = await fetch('/api/genui/v2/rebind', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ spec, block_id: blockId, filters }) });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || 'Filter toepassen mislukt');
    const updatedSpec: Spec = result.spec;
    const updates = new Map<string, Spec['blocks'][number]>(updatedSpec.blocks.filter(block => result.updated_ids.includes(block.id)).map(block => [block.id, block]));
    // Merge only bound blocks: preserve task/form state changed while the request was in flight.
    setMessages(current => current.map(message => message.id === id && message.spec ? { ...message, spec: { ...message.spec, blocks: message.spec.blocks.map(block => updates.get(block.id) || block) } } : message));
  }
  async function send(text: string, dataSource = datasetId) {
    if (!text.trim() || busy) return;
    const previous = last?.spec || null;
    const userId = ++serial.current;
    const id = ++serial.current;
    setMessages(current => [...current, { id: userId, role: 'user', text: text.trim() }, { id, role: 'assistant', text: '', spec: { ...EMPTY, blocks: [] }, streaming: true }]);
    setPrompt(''); setBusy(true); setError(''); setMobileMenu(false);
    const abort = new AbortController(); controller.current = abort;
    const patch = (value: Partial<Message>) => setMessages(current => current.map(message => message.id === id ? { ...message, ...value } : message));
    try {
      const response = await fetch('/api/genui/v2/stream', { method: 'POST', signal: abort.signal, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ prompt: text.trim(), previous, retrieval: mode, inference, dataset_id: dataSource || null }) });
      if (!response.ok) { const body = await response.json(); throw new Error(body.error?.message || body.detail || 'Genereren mislukt'); }
      if (!response.body) throw new Error('Deze browser ondersteunt geen streaming');
      const reader = response.body.getReader(); const decoder = new TextDecoder();
      let buffer = ''; let currentSpec: Spec = { ...EMPTY, blocks: [] }; let complete = false;
      function event(line: string) {
        if (!line.trim()) return;
        const data = JSON.parse(line);
        if (data.type === 'message') patch({ text: data.text });
        if (data.type === 'layout') currentSpec = { ...currentSpec, layout: data.layout };
        if (data.type === 'block') { currentSpec = { ...currentSpec, blocks: [...currentSpec.blocks, data.block] }; patch({ spec: currentSpec }); }
        if (data.type === 'done') { complete = true; patch({ text: data.message, spec: data.spec, diagnostics: data.diagnostics, streaming: false }); }
      }
      while (true) { const chunk = await reader.read(); buffer += decoder.decode(chunk.value, { stream: !chunk.done }); const lines = buffer.split('\n'); buffer = lines.pop() || ''; lines.forEach(event); if (chunk.done) break; }
      if (buffer.trim()) event(buffer);
      if (!complete) throw new Error('De stream is onderbroken. Probeer opnieuw.');
    } catch (e) {
      if (e.name === 'AbortError') patch({ text: 'Generatie gestopt.', streaming: false });
      else { setError(e.message || 'Verbinding mislukt'); patch({ text: 'Deze generatie is niet afgerond.', streaming: false }); }
    } finally { if (controller.current === abort) { setBusy(false); controller.current = null; } }
  }
  function navigateWorkspace(value: string) { setWorkspace(value); setInspector(false); setMobileMenu(false); const url = new URL(location.href); if (value !== 'chat') url.searchParams.set('mode', value); else url.searchParams.delete('mode'); history.replaceState(null, '', url); }
  function reset() { navigateWorkspace('chat'); controller.current?.abort(); setMessages([]); setPrompt(''); setError(''); setFollowup(''); setMobileMenu(false); input.current?.focus(); }
  function choose(example: Example) { navigateWorkspace('chat'); const source = example.dataset_id || ''; setDatasetId(source); setFollowup(example.followup); void send(example.prompt, source); }

  return <div className={`app-shell ${inspector ? 'with-inspector' : ''}`}>
    <aside className={`sidebar ${mobileMenu ? 'mobile-open' : ''}`}><a className="wordmark" href="/genui/v2"><span className="brand-symbol"><Layers3 size={19} /></span>acre<span className="wordmark-suffix">/ playground</span></a>
      <Button className="new-chat" variant="outline" onClick={reset} disabled={busy}><Plus size={15} /> Nieuw gesprek <span>↗</span></Button>
      <div className="sidebar-label">WERKRUIMTE</div><button className="review-nav review-back" aria-pressed={workspace === 'chat'} disabled={busy} onClick={() => navigateWorkspace('chat')}><MessageSquare size={15} /> GenUI Edge <Badge variant="secondary">v2</Badge></button><button className="review-nav" aria-pressed={workspace === 'review'} disabled={busy} onClick={() => navigateWorkspace('review')}><FileInput size={15} /> Extractiewerkbank</button>
      <button className="review-nav" aria-pressed={workspace === 'chatlab'} disabled={busy} onClick={() => navigateWorkspace('chatlab')}><MessageSquare size={15} /> Chat & replay</button>
      <div className="sidebar-label examples-label">PROBEER EEN VOORBEELD</div><div className="sidebar-examples">{examples.map((example, i) => { const Icon = icons[i % icons.length]; return <button key={example.title} disabled={busy} onClick={() => choose(example)}><Icon size={15} />{example.title}<ChevronRight size={13} /></button>; })}</div>
      <div className="sidebar-note"><Box size={18} /><h3>Kleine bouwstenen.<br />Meer mogelijkheden.</h3><p>Je vraag wordt een interface die je meteen kunt gebruiken.</p><a href="https://ui.shadcn.com/docs/components" target="_blank" rel="noreferrer">Gebouwd met shadcn/ui <ArrowUpRight size={12} /></a></div>
      <div className="sidebar-bottom"><span className="status-dot" /><span>Lokale UI-pipeline</span><small>{catalogSize} patronen</small></div></aside>
    {mobileMenu && <button className="menu-scrim" aria-label="Sluit menu" onClick={() => setMobileMenu(false)} />}
    <main><header className="topbar"><div className="breadcrumb"><Button variant="ghost" size="icon-sm" className="mobile-toggle" aria-label="Open menu" onClick={() => setMobileMenu(!mobileMenu)}><Menu /></Button><span>Playground</span><ChevronRight size={13} /><strong>{workspace === 'review' ? 'Extractiewerkbank' : workspace === 'chatlab' ? 'Chat & replay' : 'GenUI Edge'}</strong><Badge variant="outline">Experimenteel</Badge></div>{workspace === 'chat' && <Button variant={inspector ? 'secondary' : 'ghost'} size="sm" aria-pressed={inspector} onClick={() => setInspector(!inspector)}><SlidersHorizontal size={14} /><span className="inspect-label">Inspector</span></Button>}</header>
      {workspace === 'review' ? <ExtractionWorkbench /> : workspace === 'chatlab' ? <ChatLab /> : <><div className="chat-scroll"><div className={`conversation ${messages.length ? 'has-messages' : ''}`}>
        {!messages.length ? <section className="welcome"><div className="welcome-eyebrow"><span /><span>GENERATIVE UI, DICHTBIJ</span></div><h1>Een vraag.<br /><span>Een interface.</span></h1><p>Beschrijf wat je nodig hebt. Krijg interactieve<br className="desktop-break" /> componenten, direct in je gesprek.</p>
          <div className="example-grid">{examples.map((example, i) => { const Icon = icons[i % icons.length]; return <button className="example-card" key={example.title} disabled={busy} onClick={() => choose(example)}><div><span className={`example-icon icon-${i}`}><Icon size={19} /></span><ArrowUpRight size={15} /></div><h2>{example.title}</h2><p>{example.description}</p><span className="example-prompt">{example.prompt}</span></button>; })}</div>
          <div className="data-examples"><h2>Probeer echte brondata</h2>{dataExamples.map(example => <button key={example.title} disabled={busy} onClick={() => choose(example)}><strong>{example.title} <ArrowUpRight size={13} /></strong><span>{example.description}</span></button>)}</div>
          <div className="welcome-footnote"><Zap size={13} /> UI zonder generatieve LLM-call <span>·</span> {catalogSize} shadcn-patronen</div>
        </section> : <div className="messages">{messages.map(message => message.role === 'user' ? <div className="user-message" key={message.id}><span>{message.text}</span><div className="user-avatar">JIJ</div></div> : <article className="assistant-message" key={message.id}><div className="assistant-heading"><span className="assistant-mark"><Layers3 size={14} /></span><strong>acre</strong><span>UI assistant</span>{message.diagnostics && <Badge variant="outline"><Zap size={10} />{message.diagnostics.total_ms} ms</Badge>}</div>
          {message.streaming && !message.text && <div className="thinking" role="status"><span /><span /><span /><p>Componenten zoeken…</p></div>}
          {message.text && <p className="assistant-text">{message.text}</p>}
          {message.spec && <UIRenderer spec={message.spec} wireframe={wireframe} onChange={spec => changeSpec(message.id, spec)} onRebind={(blockId, filters) => rebind(message.id, message.spec!, blockId, filters)} />}
          {message.diagnostics?.fallback && <p className="fallback-notice">Gemma is niet beschikbaar; dit antwoord gebruikt lexicale componentselectie. Details in de inspector.</p>}
        </article>)}</div>}
        {error && <Alert variant="destructive" className="connection-error"><AlertDescription>{error}</AlertDescription></Alert>}
        {!!messages.length && !busy && followup && <button className="followup" onClick={() => { void send(followup); setFollowup(''); }}><Plus size={13} />{followup}<ArrowUpRight size={12} /></button>}
        <div ref={end} />
      </div></div>
      <div className="composer-wrap"><div className="view-options"><div><Switch id="wireframe-mode" size="sm" checked={wireframe} onCheckedChange={setWireframe} /><Label htmlFor="wireframe-mode">Wireframe</Label></div><div className="retrieval-toggle"><button disabled={busy || inference !== 'retrieval'} aria-pressed={mode === 'hybrid'} onClick={() => setMode('hybrid')}>Gemma + lexicaal</button><button disabled={busy || inference !== 'retrieval'} aria-pressed={mode === 'lexical'} onClick={() => setMode('lexical')}>Alleen lexicaal</button></div></div>
        <div className="pipeline-options"><label>UI-selectie<select aria-label="Modelroute" value={inference} onChange={e => setInference(e.target.value as Backend['id'])} disabled={busy}>{backends.map(backend => <option key={backend.id} value={backend.id} disabled={!backend.available}>{backend.label}{!backend.available ? ' · niet geïnstalleerd' : ''}</option>)}</select></label><label>Databron<select aria-label="Databron" value={datasetId} onChange={e => setDatasetId(e.target.value)} disabled={busy}><option value="">Eigen invoer / voorbeelddata</option>{datasets.map(dataset => <option key={dataset.id} value={dataset.id}>{dataset.title}</option>)}</select></label></div>
        <form className="composer" onSubmit={e => { e.preventDefault(); void send(prompt); }}><Textarea ref={input} aria-label="Beschrijf je interface" placeholder={messages.length ? 'Voeg iets toe, of pas je interface aan…' : 'Wat wil je zien? Beschrijf je interface…'} value={prompt} maxLength={8000} onChange={e => setPrompt(e.target.value)} onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); void send(prompt); } }} /><div className="composer-bottom"><span><Box size={13} /> shadcn/ui <span className="composer-divider">/</span> {inference === 'retrieval' ? (mode === 'hybrid' ? 'Lokale retrieval' : 'Lexicale selectie') : backends.find(b => b.id === inference)?.label}</span>{busy ? <Button type="button" size="icon-sm" aria-label="Stop generatie" onClick={() => controller.current?.abort()}><Square size={13} /></Button> : <Button type="submit" size="icon-sm" aria-label="Genereer interface" disabled={!prompt.trim()}><ArrowUp size={16} /></Button>}</div></form>
        <p className="composer-caption">Voorbeelddata is gemarkeerd. Interacties blijven in deze browsersessie.<span>Enter ↵ <span>·</span> Shift + Enter voor een nieuwe regel</span></p>
      </div>
    </>}
    </main>
    {inspector && <Inspector message={last} close={() => setInspector(false)} />}
  </div>;
}

createRoot(document.getElementById('root')!).render(<App />);
