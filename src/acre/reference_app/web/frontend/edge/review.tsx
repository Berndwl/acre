import React, { useEffect, useRef, useState } from 'react';
import { ArrowRight, Check, CheckCheck, FileSearch, FileText, History, Link, RotateCcw, Upload, Zap } from 'lucide-react';
import { Button } from './ui/button';
import { Badge } from './ui/badge';
import { Card, CardContent, CardHeader, CardTitle } from './ui/card';
import { Input } from './ui/input';
import { Textarea } from './ui/textarea';
import { Label } from './ui/label';
import { Alert, AlertDescription } from './ui/alert';
import { RadioGroup, RadioGroupItem } from './ui/radio-group';
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetDescription, SheetTrigger } from './ui/sheet';
import { ResizablePanelGroup, ResizablePanel, ResizableHandle } from './ui/resizable';
import { ReviewIntegration } from './review-integration';
import type { Candidate, Evidence, FieldId, RecentReview, ReviewAction, ReviewCatalog, ReviewDocument, ReviewField, ReviewPattern } from './review-types';

const API = '/api/genui/v2/review';
const STATUS = { missing: 'Ontbreekt', proposed: 'Voorstel', ambiguous: 'Keuze nodig', confirmed: 'Bevestigd', corrected: 'Gecorrigeerd', skipped: 'Overgeslagen' };
const RESOLVED = new Set(['confirmed', 'corrected', 'skipped']);
async function request(path: string, body?: unknown): Promise<any> {
  const response = await fetch(API + path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {});
  const data = await response.json();
  if (!response.ok) { const error = new Error(typeof data.detail === 'string' ? data.detail : data.detail?.message || data.error?.message || 'De opdracht kon niet worden verwerkt'); (error as any).status = response.status; throw error; }
  return data;
}

function ClarifyChoice({ pattern, field, busy, act, locate, edit }: { pattern: Extract<ReviewPattern, { component: 'ClarifyChoice' }>; field: ReviewField; busy: boolean; act: (action: ReviewAction) => void; locate: (evidence: Evidence) => void; edit: (field: ReviewField) => void }) {
  const [choice, setChoice] = useState('');
  const candidates = field.candidates.filter(candidate => pattern.candidate_ids.includes(candidate.id));
  return <Card className="review-clarify" data-component="ClarifyChoice"><CardHeader><div className="review-eyebrow">EEN GERICHTE VRAAG</div><CardTitle>{pattern.question}</CardTitle></CardHeader><CardContent>
    {candidates.length ? <><p>Er staan meerdere waarden in de bron. Jij bepaalt welke je voor deze controle wilt gebruiken.</p><RadioGroup aria-label={`Kies ${field.label.toLowerCase()}`} value={choice} onValueChange={setChoice} disabled={busy}>{candidates.map(candidate => <div className="review-choice" key={candidate.id}><RadioGroupItem id={`choice-${candidate.id}`} value={candidate.id} /><Label htmlFor={`choice-${candidate.id}`}>{candidate.value}</Label><Button variant="ghost" size="sm" onClick={() => locate(candidate.evidence[0])}>Bron</Button></div>)}</RadioGroup><Button disabled={busy || !choice} onClick={() => act({ type: 'accept_candidate', field_id: field.id, candidate_id: choice })}>Gebruik deze waarde <ArrowRight size={14} /></Button></> : <p>Dit veld staat niet herkenbaar in de bron. Vul het zelf in of markeer het als ontbrekend.</p>}
    <div className="review-inline-actions">{pattern.allow_manual && <Button variant="ghost" size="sm" disabled={busy} onClick={() => edit(field)}>Zelf invullen</Button>}{pattern.allow_skip && <Button variant="ghost" size="sm" disabled={busy} onClick={() => act({ type: 'skip_field', field_id: field.id })}>Veld overslaan</Button>}</div>
  </CardContent></Card>;
}

function CandidateEvidence({ candidate, locate }: { candidate: Candidate; locate: (evidence: Evidence) => void }) {
  const modelSupport = candidate.support?.find(item => item.method === 'gliner');
  return <div className="review-evidence"><button onClick={() => locate(candidate.evidence[0])}><FileSearch size={12} />{candidate.evidence[0].quote}</button><small>{candidate.method === 'gliner' ? `GLiNER · score ${candidate.score?.toFixed(3)} (niet gekalibreerd)` : (candidate.method === 'jsonld' ? 'JSON-LD uit aangeleverde HTML' : candidate.method === 'html_h1' ? 'H1-kop uit aangeleverde HTML' : 'Bronregel') + (modelSupport ? ` + GLiNER ${modelSupport.score?.toFixed(3)} (niet gekalibreerd)` : '')}</small></div>;
}

export function ExtractionWorkbench() {
  const [catalog, setCatalog] = useState<ReviewCatalog | null>(null);
  const [recent, setRecent] = useState<RecentReview[]>([]);
  const [kind, setKind] = useState<'text' | 'html' | 'url'>('text');
  const [content, setContent] = useState('');
  const [backend, setBackend] = useState('rules');
  const [routing, setRouting] = useState('gemma');
  const [schemaId, setSchemaId] = useState('');
  const [instruction, setInstruction] = useState('Haal de relevante gegevens uit deze bron en laat mij ze controleren.');
  const [doc, setDoc] = useState<ReviewDocument | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState('');
  const [active, setActive] = useState<Evidence | null>(null);
  const [editing, setEditing] = useState<ReviewField | null>(null);
  const [value, setValue] = useState('');
  const [trace, setTrace] = useState(false);
  const [newSource, setNewSource] = useState(false);
  const mark = useRef<HTMLElement>(null);
  const mounted = useRef(true);
  // An uncertain network response can be retried with the exact same idempotency key.
  const pending = useRef<{ session: string; body: { action_id: string; expected_revision: number; action: ReviewAction } } | null>(null);
  const [canRetry, setCanRetry] = useState(false);

  function update(document: ReviewDocument) {
    if (!mounted.current) return;
    setDoc(current => current?.id === document.id && current.revision > document.revision ? current : document);
    setActive(null); setNewSource(false);
    localStorage.setItem('acre.review.last', document.id);
  }
  async function refreshRecent() { const rows = await request('/sessions'); if (mounted.current) setRecent(rows); }
  useEffect(() => {
    mounted.current = true;
    Promise.all([request('/catalog'), request('/sessions')]).then(async ([data, rows]) => {
      if (!mounted.current) return;
      setCatalog(data); setRecent(rows);
      const last = localStorage.getItem('acre.review.last');
      if (last && rows.some((row: RecentReview) => row.id === last)) update(await request(`/sessions/${last}`));
    }).catch(e => { if (mounted.current) setError(e.message); }).finally(() => { if (mounted.current) setBusy(false); });
    return () => { mounted.current = false; };
  }, []);
  useEffect(() => { if (active) mark.current?.scrollIntoView({ behavior: 'smooth', block: 'center' }); }, [active]);

  async function create() {
    setBusy(true); setError(''); pending.current = null; setCanRetry(false);
    try { update(await request('/sessions', { kind, content, backend, routing, schema_id: schemaId || null, instruction })); await refreshRecent(); }
    catch (e) { if (mounted.current) setError(e.message); }
    finally { if (mounted.current) setBusy(false); }
  }
  async function sendCommand(command: NonNullable<typeof pending.current>) {
    setBusy(true); setError(''); setCanRetry(false);
    try {
      update(await request(`/sessions/${command.session}/actions`, command.body));
      pending.current = null; setEditing(null); await refreshRecent();
    } catch (e) {
      if (e.status === 409) { pending.current = null; update(await request(`/sessions/${command.session}`)); }
      else if (!e.status) setCanRetry(true);
      else pending.current = null;
      setError(e.message);
    } finally { if (mounted.current) setBusy(false); }
  }
  function act(action: ReviewAction) {
    if (!doc || busy || canRetry) return;
    const command = { session: doc.id, body: { action_id: crypto.randomUUID(), expected_revision: doc.revision, action } };
    pending.current = command; void sendCommand(command);
  }
  async function resume(id: string) {
    setBusy(true); setError(''); setCanRetry(false); pending.current = null;
    try { update(await request(`/sessions/${id}`)); } catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  function edit(field: ReviewField) { setEditing(field); setValue(field.value || (field.candidates.length === 1 ? field.candidates[0].value : '')); }
  function example(missing = false) { setInstruction('Haal productgegevens op en laat mij de juiste prijs kiezen.'); setSchemaId(''); setContent(missing ? 'Product: ACRE Desk Light\nMerk: Northwind Design\nPrijs per stuk: EUR 49.00' : catalog?.example || ''); setKind('text'); setNewSource(true); setError(''); }
  async function file(file?: File) {
    if (!file) return;
    if (!/\.(txt|html?)$/i.test(file.name) || file.size > 200_000) { setError('Kies een .txt-, .html- of .htm-bestand tot 200 kB'); return; }
    setContent(await file.text()); setKind(/\.html?$/i.test(file.name) ? 'html' : 'text'); setNewSource(true);
  }
  const locked = busy || canRetry;
  const resolved = doc?.fields.filter(field => RESOLVED.has(field.status)).length || 0;
  const sourceChars = Array.from(doc?.source.text || '');
  const reviewPattern = doc?.patterns.find(p => p.component === 'ReviewExtraction');
  const fields = reviewPattern?.component === 'ReviewExtraction' ? doc!.fields.filter(f => reviewPattern.field_ids.includes(f.id)) : [];
  const sourceView = doc && <section className="review-source-panel"><div className="review-panel-heading"><div><FileText size={16} /><strong>Brondocument</strong></div><Badge variant="outline">{doc.source.kind.toUpperCase()}</Badge></div>{doc.source.url && <p className="review-source-url">{doc.source.url}</p>}<p className="review-panel-hint">Klik op een bronfragment om het hier terug te vinden.</p><pre className="review-source-text" aria-label="Brontekst">{active ? <>{sourceChars.slice(0, active.start).join('')}<mark ref={mark}>{sourceChars.slice(active.start, active.end).join('')}</mark>{sourceChars.slice(active.end).join('')}</> : doc.source.text}</pre><div className="review-source-hash">SHA-256 {doc.source.sha256.slice(0, 16)}… · onveranderlijke bron</div></section>;
  const reviewView = doc && <section className="review-fields-panel" data-component="ReviewExtraction"><div className="review-panel-heading"><div><CheckCheck size={16} /><strong>Gegevens controleren</strong></div><Badge variant="outline">{resolved} / {doc.fields.length}</Badge></div>
    <div className="review-field-list">{fields.map(field => <div className={`review-field is-${field.status}`} key={field.id} data-field={field.id}><div className="review-field-heading"><Label>{field.label}</Label><Badge variant="outline">{STATUS[field.status]}</Badge></div><strong className="review-field-value">{field.value || (field.candidates.length === 1 ? field.candidates[0].value : field.candidates.length ? `${field.candidates.length} mogelijke waarden` : 'Nog geen waarde')}</strong>
      {field.status === 'corrected' && <small className="review-human-note">Handmatig ingevuld; geen nieuw bronbewijs.</small>}
      {(field.selected_id ? field.candidates.filter(c => c.id === field.selected_id) : field.candidates.slice(0, 2)).map(candidate => <CandidateEvidence key={candidate.id} candidate={candidate} locate={setActive} />)}
      {doc.status === 'reviewing' && <div className="review-inline-actions">{field.status === 'proposed' && <Button size="sm" variant="outline" disabled={locked} onClick={() => act({ type: 'accept_candidate', field_id: field.id, candidate_id: field.candidates[0].id })}><Check size={13} /> Bevestig</Button>}<Button size="sm" variant="ghost" disabled={locked} aria-label={`Bewerk ${field.label.toLowerCase()}`} onClick={() => edit(field)}>Bewerken</Button>{!RESOLVED.has(field.status) && <Button size="sm" variant="ghost" disabled={locked} aria-label={`Sla ${field.label.toLowerCase()} over`} onClick={() => act({ type: 'skip_field', field_id: field.id })}>Overslaan</Button>}</div>}
    </div>)}</div></section>;

  return <div className="review-workbench"><div className="review-heading"><div><div className="review-eyebrow">EVIDENCE → KEUZE → CONTROLE</div><h1>Van bron naar zekere gegevens.</h1><p>Haal gegevens uit tekst of HTML met Gemma, een semantische graph en ACRE. Controleer de bron en beslis zelf bij twijfel.</p></div><Sheet open={trace} onOpenChange={setTrace}><SheetTrigger asChild><Button variant="outline" size="sm"><History size={14} /> Historie & techniek</Button></SheetTrigger><SheetContent className="review-sheet"><SheetHeader><SheetTitle>Controlehistorie</SheetTitle><SheetDescription>Opgeslagen op deze lokale hub. Voorstellen en menselijke acties blijven apart.</SheetDescription></SheetHeader><div className="review-sheet-body"><h3>Recente controles</h3>{recent.length ? recent.map(row => <button className="review-recent" key={row.id} disabled={locked} onClick={() => { void resume(row.id); setTrace(false); }}><strong>{row.title}</strong><small>{row.status === 'finalized' ? 'Afgerond' : 'In controle'} · revisie {row.revision}</small></button>) : <p>Nog geen controles.</p>}{doc && <><h3>Gemeten extractie</h3><dl className="review-diagnostics"><dt>Route</dt><dd>{doc.diagnostics.backend}</dd><dt>Tijd incl. import/model laden</dt><dd>{doc.diagnostics.total_ms} ms</dd><dt>LLM-calls</dt><dd>{doc.diagnostics.llm_calls}</dd><dt>Afgewezen modelspans</dt><dd>{doc.diagnostics.rejected_spans}</dd></dl><h3>Acties · revisie {doc.revision}</h3>{doc.events.map(event => <div className="review-event" key={event.action_id}><strong>{event.revision}. {event.action.type}</strong><small>{new Date(event.at).toLocaleString('nl-NL')}</small></div>)}<details><summary>Getypeerde patronen</summary><pre>{JSON.stringify(doc.patterns, null, 2)}</pre></details></>}</div></SheetContent></Sheet></div>

    {(!doc || newSource) && <Card className="review-import"><CardContent><div className="review-import-heading"><h2>1. Kies je bron</h2><div className="review-input-tabs" role="group" aria-label="Brontype">{(['text', 'html', 'url'] as const).map(type => <Button size="sm" key={type} variant={kind === type ? 'secondary' : 'ghost'} aria-pressed={kind === type} disabled={locked} onClick={() => setKind(type)}>{type === 'text' ? 'Tekst' : type === 'html' ? 'HTML' : <><Link size={13} /> URL</>}</Button>)}</div></div><div className="review-task-config"><Label htmlFor="review-instruction">Wat wil je uit de bron halen?</Label><Input id="review-instruction" value={instruction} maxLength={1000} disabled={locked} onChange={e => setInstruction(e.target.value)} /><div><label>Taak- en schemaselectie<select aria-label="Taak- en schemaselectie" value={routing} disabled={locked} onChange={e => setRouting(e.target.value)}><option value="gemma">EmbeddingGemma 2 · gedeelde pipeline</option><option value="rules">Bronregels · zonder embeddings</option></select></label><label>Schema<select aria-label="Extractieschema" value={schemaId} disabled={locked} onChange={e => setSchemaId(e.target.value)}><option value="">Automatisch selecteren</option>{catalog?.schemas.map(schema => <option key={schema.id} value={schema.id}>{schema.label}</option>)}</select></label></div></div><Label htmlFor="review-source">{kind === 'url' ? 'Openbare pagina' : kind === 'html' ? 'HTML van één record' : 'Brontekst'}</Label>{kind === 'url' ? <Input id="review-source" type="url" value={content} disabled={locked} placeholder="https://voorbeeld.nl/product" onChange={e => setContent(e.target.value)} /> : <Textarea id="review-source" value={content} disabled={locked} maxLength={200000} placeholder="Product: …\nMerk: …\nPrijs per stuk: EUR 19.95" onChange={e => setContent(e.target.value)} rows={7} />}
      <div className="review-example-row"><span>Voorbeeldbron:</span><button disabled={locked || !catalog} onClick={() => example()}>Twee prijzen</button><button disabled={locked || !catalog} onClick={() => example(true)}>Ontbrekende velden</button><button disabled={locked || !catalog} onClick={() => { const item = catalog?.examples.find(item => item.title === 'Visitekaartje'); if (item) { setContent(item.content); setInstruction(item.instruction); setKind('text'); setSchemaId(''); setNewSource(true); } }}>Visitekaartje</button><Label className="review-upload"><Upload size={12} /> Bestand<input aria-label="Importeer tekst of HTML" type="file" accept=".txt,.html,.htm" disabled={locked} onChange={e => { void file(e.target.files?.[0]); e.target.value = ''; }} /></Label></div>
      <div className="review-import-footer"><label>Extractieroute<select aria-label="Extractieroute" value={backend} disabled={locked} onChange={e => setBackend(e.target.value)}>{(catalog?.backends || [{ id: 'rules', label: 'Bronregels + JSON-LD', available: true }]).map(route => <option value={route.id} disabled={!route.available} key={route.id}>{route.label}{!route.available ? ' · niet geïnstalleerd' : ''}</option>)}</select></label><Button disabled={locked || !content.trim()} onClick={() => void create()}>{busy ? 'Bron analyseren…' : 'Analyseer bron'}<ArrowRight size={14} /></Button></div><p className="review-panel-hint">Eén product of contact per bron · tekst/HTML tot 60.000 tekens · URL haalt server-HTML op · beeld en PDF volgen later.</p></CardContent></Card>}
    {error && <Alert variant="destructive" className="review-error"><AlertDescription>{error}{canRetry && <Button variant="outline" size="sm" disabled={busy} onClick={() => pending.current && void sendCommand(pending.current)}>Actie veilig opnieuw proberen</Button>}</AlertDescription></Alert>}
    {doc && !newSource && <><ReviewIntegration doc={doc} busy={locked} act={act} locate={setActive} resume={id => void resume(id)} /><div className="review-session-bar"><div><Badge data-review-status={doc.status} variant={doc.status === 'finalized' ? 'default' : 'secondary'}>{doc.status === 'finalized' ? 'Controle afgerond' : doc.status === 'cancelled' ? 'Geannuleerd' : 'In controle'}</Badge><span>Revisie {doc.revision}</span><span><Zap size={12} />{doc.diagnostics.pipeline_ms ?? doc.diagnostics.total_ms} ms · {doc.diagnostics.backend}</span></div><div><Button variant="ghost" size="sm" disabled={locked} onClick={() => { setContent(''); setNewSource(true); setActive(null); }}>Nieuwe bron</Button>{doc.status === 'reviewing' && <Button variant="outline" size="sm" disabled={locked || !doc.fields.some(f => f.status === 'proposed')} onClick={() => act({ type: 'confirm_singles' })}>Bevestig enkelvoudige voorstellen</Button>}</div></div>
      {doc.patterns.filter(p => p.component === 'ClarifyChoice').map(pattern => pattern.component === 'ClarifyChoice' && <ClarifyChoice key={`${doc.id}-${pattern.field_id}`} pattern={pattern} field={doc.fields.find(f => f.id === pattern.field_id)!} busy={locked} act={act} locate={setActive} edit={edit} />)}
      <ResizablePanelGroup orientation="horizontal" className="review-panels"><ResizablePanel defaultSize="45%" minSize="25%">{sourceView}</ResizablePanel><ResizableHandle withHandle className="review-resize" /><ResizablePanel defaultSize="55%" minSize="35%">{reviewView}</ResizablePanel></ResizablePanelGroup>
      <div className="review-finish"><div><strong>{doc.status === 'finalized' ? 'Klaar om te gebruiken' : doc.status === 'cancelled' ? 'Controle geannuleerd' : `${resolved} van ${doc.fields.length} velden gecontroleerd`}</strong><p>{doc.status === 'cancelled' ? 'Deze ACRE-run is gestopt. Start een nieuwe broncontrole om opnieuw te beginnen.' : doc.status === 'finalized' ? 'Download de gegevens met bronbewijs, of een apart record met menselijke labels voor latere training.' : 'Bevestig, corrigeer of sla ieder veld over. Ontbrekend blijft expliciet ontbrekend.'}</p></div>{doc.status === 'cancelled' ? <Badge variant="outline">ACRE · CANCELLED</Badge> : doc.status === 'finalized' ? <div className="review-inline-actions"><Button variant="ghost" disabled={locked} onClick={() => act({ type: 'reopen' })}><RotateCcw size={13} /> Heropen</Button><Button variant="outline" asChild><a href={`${API}/sessions/${doc.id}/export?training=true`}>Trainingsrecord</a></Button><Button asChild><a href={`${API}/sessions/${doc.id}/export`}>Download resultaat</a></Button></div> : <Button disabled={locked || resolved !== doc.fields.length} onClick={() => act({ type: 'finalize' })}><CheckCheck size={15} /> Controle afronden</Button>}</div>
      <p className="review-footnote">Bron en correcties worden lokaal bewaard. Dit zijn menselijke reviewlabels; er wordt nog geen model automatisch getraind.</p>
    </>}
    <Sheet open={!!editing} onOpenChange={open => { if (!open && !busy) setEditing(null); }}><SheetContent className="review-sheet"><SheetHeader><SheetTitle>{editing?.label} bewerken</SheetTitle><SheetDescription>Een handmatige waarde wordt apart opgeslagen van de bron en het oorspronkelijke voorstel.</SheetDescription></SheetHeader><div className="review-sheet-body"><Label htmlFor="review-correction">Nieuwe waarde</Label><Input id="review-correction" value={value} maxLength={500} disabled={locked} onChange={e => setValue(e.target.value)} />{editing?.id === 'price' && <p>Gebruik een valuta en één bedrag, bijvoorbeeld EUR 19.95 per stuk.</p>}<Button disabled={locked || !value.trim()} onClick={() => editing && act({ type: 'correct_field', field_id: editing.id, value })}>Correctie opslaan</Button>{error && <p role="alert">{error}</p>}{canRetry && <Button disabled={busy} variant="outline" onClick={() => pending.current && void sendCommand(pending.current)}>Actie veilig opnieuw proberen</Button>}</div></SheetContent></Sheet>
  </div>;
}
