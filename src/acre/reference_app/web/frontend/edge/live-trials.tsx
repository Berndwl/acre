import React, {useEffect, useRef, useState} from 'react';
import {Button} from './ui/button';
import {Badge} from './ui/badge';
import {Card, CardContent, CardHeader, CardTitle} from './ui/card';
import {Textarea} from './ui/textarea';
import {Input} from './ui/input';
import {Label} from './ui/label';
import {Alert, AlertDescription} from './ui/alert';
import {Table, TableBody, TableCell, TableHead, TableHeader, TableRow} from './ui/table';
import {UIRenderer} from './renderer';
import type {Spec} from './types';

type UI = {kind: 'data' | 'clarify'; spec?: Spec; question?: string};
type Turn = {text_provenance?: string; acre?: {run_id?: string; status: string; reused_source?: boolean}; index: number; prompt: string; status: string; text: string; ui: UI | null; ui_mode?: string; model_calls: number; extra_model_calls: number; first_ui_at_ms?: number | null; first_text_at_ms?: number | null; elapsed_ms?: number; ui_updates: number; trigger?: string; observer_abstained?: boolean; source?: {available: boolean; source_id: string}; tokens?: {prompt_tokens: number; completion_tokens: number}; token_usage_available?: boolean; error?: string; events: Record<string, any>[]; checks: Record<string, any>[]};
type Trial = {id: string; revision: number; status: string; observer_backend: string; order_seed?: number; prompts: string[]; note: string; results: {variant: string; status: string; turns: Turn[]}[]; annotations: {variant: string; turn_index: number; rating: string; reviewer_kind: string}[]};
type Catalog = {routes: {id: string; title: string; description: string}[]; components: string[]; profiles: {id: string; title: string}[]; examples: {id: string; title: string; category: string; prompts: string[]; expected: string[][]}[]};
type Assessment = {matched: boolean; note: string; case_id?: string; results?: {variant: string; matched: number; total: number; turns: {index: number; matches_development_expectation: boolean; values_match_raw_snapshot: boolean | null; source_matches: boolean | null}[]}[]};

async function api(path: string, body?: unknown) {
  const response = await fetch(`/api/genui/v2/chat/live-trials/${path}`, body === undefined ? {} : {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  const value = await response.json();
  if (!response.ok) throw new Error(typeof value.detail === 'string' ? value.detail : value.error?.message || 'Aanvraag mislukt.');
  return value;
}
const ms = (value?: number | null) => value == null ? '—' : `${Math.round(value)} ms`;

function SourcePreview({catalog}: {catalog: Catalog}) {
  const [profile, setProfile] = useState('monthly'), [year, setYear] = useState('2011'), [view, setView] = useState('dashboard');
  const [value, setValue] = useState<{ui: UI; source: {title: string; source_id: string}; wall_ms: number; values_match_raw_snapshot: boolean} | null>(null);
  const [pending, setPending] = useState(false), [error, setError] = useState('');
  return <details className="chat-lab-inspection"><summary>Componenten los testen · zonder E4B</summary><div className="live-benchmark">
    <p className="chat-lab-note">Deze preview toont geverifieerde bronwaarden met jouw handmatige componentkeuze. Geen modelselectie, geen kwaliteitsbenchmark.</p>
    <div className="chat-lab-controls"><label>Bronprofiel<select aria-label="Preview bronprofiel" value={profile} disabled={pending} onChange={e => setProfile(e.target.value)}>{catalog.profiles.map(p => <option key={p.id} value={p.id}>{p.title}</option>)}</select></label><label>Componentcompositie<select aria-label="Preview compositie" value={view} disabled={pending} onChange={e => setView(e.target.value)}>{[['chart','Staafgrafiek'],['line','Lijngrafiek'],['table','Tabel'],['both','Grafiek + tabel'],['metrics','Kerncijfers'],['summary','Samenvattingskaart'],['dashboard','Dashboard']].map(([id, title]) => <option key={id} value={id}>{title}</option>)}</select></label><label>Jaar<select aria-label="Preview jaar" value={year} disabled={pending} onChange={e => setYear(e.target.value)}><option>2011</option><option>2012</option></select></label></div>
    <Button disabled={pending} onClick={async () => {setPending(true); setError(''); setValue(null); try {setValue(await api('preview', {year: Number(year), profile, view}));} catch(e) {setError(e.message);} finally {setPending(false);}}}>{pending ? 'Bron berekenen…' : 'Toon bronpreview'}</Button>
    {error && <p role="alert" className="experiment-error">{error}</p>}{value && <div aria-label="Bronpreview"><p className="chat-lab-note">{value.source.title} · 0 modelcalls · {ms(value.wall_ms)} · waardencontrole: {value.values_match_raw_snapshot ? 'correct' : 'afwijkend'}.</p>{value.ui.spec && <UIRenderer spec={value.ui.spec} wireframe={false} onChange={() => {}} />}</div>}
  </div></details>;
}

export function LiveTrials() {
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [trial, setTrial] = useState<Trial | null>(null);
  const [backend, setBackend] = useState('rules');
  const [prompt, setPrompt] = useState('Toon de fietsverhuur per maand in 2011 als grafiek.');
  const [selected, setSelected] = useState(0);
  const [busy, setBusy] = useState(false);
  const [ready, setReady] = useState(false);
  const [batching, setBatching] = useState(false);
  const [assessment, setAssessment] = useState<Assessment | null>(null);
  const [error, setError] = useState('');
  const [recent, setRecent] = useState<{id: string; prompt: string; status: string}[]>([]);
  const [note, setNote] = useState('');
  const [testReview, setTestReview] = useState(false);
  const [success, setSuccess] = useState('unknown');
  const [seconds, setSeconds] = useState('');
  const [example, setExample] = useState('analysis');
  const [routeMode, setRouteMode] = useState('all');
  const abort = useRef<AbortController | null>(null);
  const alive = useRef(true);
  const pending = useRef<{key: string; body: any} | null>(null);
  const pendingRating = useRef<{key: string; body: any} | null>(null);
  const sending = useRef(false);
  const stopBatch = useRef(false);
  const locked = busy || batching || !ready;

  async function load(id: string) {
    const value: Trial = await api(`runs/${id}`);
    if (alive.current) {setTrial(value); setAssessment(null); setBackend(value.observer_backend); setRouteMode(value.results.length === 1 && value.results[0].variant === 'acre' ? 'acre' : value.results.length === 3 ? 'legacy' : 'all'); setSelected(value.prompts.length - 1); localStorage.setItem('acre-live-trial', id);}
  }
  useEffect(() => {
    alive.current = true;
    const last = localStorage.getItem('acre-live-trial');
    Promise.all([
      api('catalog').then(value => {if (alive.current) setCatalog(value);}),
      api('runs').then(value => {if (alive.current) setRecent(value);}),
      last ? load(last).catch(() => {}) : Promise.resolve(),
    ]).catch(e => {if (alive.current) setError(e.message);}).finally(() => {if (alive.current) setReady(true);});
    return () => {alive.current = false; abort.current?.abort();};
  }, []);

  async function send(text = prompt, base = trial): Promise<Trial | null> {
    if (sending.current || !text.trim()) return null;
    sending.current = true;
    const body = {prompt: text, observer_backend: backend, order_seed: base?.order_seed || 0, routes: base ? base.results.map(r => r.variant) : routeMode === 'acre' ? ['acre'] : routeMode === 'legacy' ? ['explicit', 'observer', 'adaptive'] : ['explicit', 'observer', 'adaptive', 'acre'], ...(base ? {trial_id: base.id, expected_revision: base.revision} : {})};
    const key = JSON.stringify(body);
    if (pending.current?.key !== key) pending.current = {key, body: {...body, action_id: crypto.randomUUID()}};
    setBusy(true); setError(''); setAssessment(null); setPrompt(text);
    const controller = new AbortController(); abort.current = controller;
    let complete = false;
    let completedTrial: Trial | null = null;
    try {
      const response = await fetch('/api/genui/v2/chat/live-trials/stream', {method: 'POST', signal: controller.signal, headers: {'Content-Type': 'application/json'}, body: JSON.stringify(pending.current.body)});
      if (!response.ok) {const value = await response.json(); throw new Error(typeof value.detail === 'string' ? value.detail : 'Live proef starten mislukt.');}
      if (!response.body) throw new Error('Streaming wordt niet ondersteund.');
      const reader = response.body.getReader(), decoder = new TextDecoder(); let buffer = '';
      function consume(line: string) {
        if (!line.trim()) return;
        const event = JSON.parse(line);
        if (!alive.current) return;
        if (event.type === 'start' || event.type === 'done') {
          setTrial(event.trial); setSelected(event.trial.prompts.length - 1); localStorage.setItem('acre-live-trial', event.trial.id);
          if (event.type === 'done') {complete = true; completedTrial = event.trial; pending.current = null; setPrompt('');}
          return;
        }
        setTrial(current => current ? {...current, results: current.results.map(result => result.variant !== event.variant ? result : {...result, turns: result.turns.map(turn => {
          if (turn.index !== event.turn_index) return turn;
          if (event.type === 'turn.done') return event.turn;
          const next = {...turn, events: [...turn.events, event]};
          if (event.type === 'route.start') {next.status = 'running'; next.source = event.source;}
          if (event.type === 'model.start' || event.type === 'fallback.start') {next.model_calls = event.model_calls; next.extra_model_calls = event.extra_model_calls;}
          if (event.type === 'acre.completed') next.acre = {run_id: event.run_id, status: event.status, reused_source: event.reused_source};
          if (event.type === 'text.delta') {next.text += event.text; if (next.first_text_at_ms == null) next.first_text_at_ms = event.at_ms;}
          if (event.type === 'ui.upsert') {next.ui = event.ui; next.ui_mode = event.ui_mode; next.trigger = event.trigger; next.source = event.source; next.ui_updates += 1; if (event.ui && next.first_ui_at_ms == null) next.first_ui_at_ms = event.at_ms;}
          if (event.type === 'route.error') {next.status = 'error'; next.error = event.message;}
          return next;
        })})} : current);
      }
      while (true) {const chunk = await reader.read(); buffer += decoder.decode(chunk.value, {stream: !chunk.done}); const lines = buffer.split('\n'); buffer = lines.pop() || ''; lines.forEach(consume); if (chunk.done) break;}
      if (buffer.trim()) consume(buffer);
      if (!complete) throw new Error('Stream onderbroken. Herlaad de opgeslagen proef voor de definitieve status.');
    } catch (e) {
      if (alive.current) setError(e.name === 'AbortError' ? 'Proef gestopt. Herlaad de proef om de opgeslagen status te zien.' : e.message);
    } finally {
      if (alive.current) {setBusy(false); api('runs').then(setRecent).catch(() => {});}
      abort.current = null;
      sending.current = false;
    }
    return completedTrial;
  }

  async function rate(variant: string, rating: string) {
    if (!trial || locked) return;
    const body = {expected_revision: trial.revision, variant, turn_index: selected, rating, note, reviewer_kind: testReview ? 'agent_test' : 'human', task_success: success === 'unknown' ? null : success === 'yes', task_seconds: seconds.trim() ? Number(seconds) : null};
    const key = JSON.stringify(body);
    if (pendingRating.current?.key !== key) pendingRating.current = {key, body: {...body, action_id: crypto.randomUUID()}};
    setBusy(true); setError('');
    try {setTrial(await api(`runs/${trial.id}/ratings`, pendingRating.current.body)); pendingRating.current = null;}
    catch (e) {setError(e.message);} finally {setBusy(false);}
  }

  function reset() {setTrial(null); setAssessment(null); setSelected(0); setError(''); pending.current = null; localStorage.removeItem('acre-live-trial');}
  const sequence = catalog?.examples.find(value => value.id === example);

  async function runScenario() {
    if (!sequence || locked) return;
    reset(); setBatching(true); stopBatch.current = false;
    let current: Trial | null = null;
    try {
      for (const text of sequence.prompts) {
        if (stopBatch.current || !alive.current) break;
        current = await send(text, current);
        if (!current) break;
      }
      if (current && alive.current && !stopBatch.current) setAssessment(await api(`runs/${current.id}/assessment?case_id=${encodeURIComponent(sequence.id)}`));
    } catch (e) {if (alive.current) setError(e.message);}
    finally {if (alive.current) setBatching(false);}
  }

  return <section className="live-trials" aria-label="Live E4B-routeproef">
    <h2>ACRE en GenUI. Vier routes vergelijken.</h2>
    <p className="chat-lab-note">De ACRE-route haalt data op en controleert die vóór de chat. E4B kiest een uitlegvariant; feiten worden uit de bron ingevuld. De UI kan al eerder verschijnen. Vergelijk met drie routes waarin E4B de datatool kiest, of test alleen ACRE. Dit is een lokale ontwikkelproef; gebruikswaarde vraagt nog om beoordeling.</p>
    {catalog && <p className="chat-lab-note">{catalog.examples.length} scenario’s · {catalog.components.length} componenttypen · {catalog.profiles.length} bronprofielen uit de echte UCI-dataset.</p>}
    {catalog && <SourcePreview catalog={catalog} />}
    <div className="chat-lab-controls">
      <label>Testgesprek<select aria-label="Live proef voorbeeld" value={example} disabled={locked} onChange={e => setExample(e.target.value)}>{[...new Set(catalog?.examples.map(value => value.category))].map(category => <optgroup key={category} label={category}>{catalog?.examples.filter(value => value.category === category).map(value => <option key={value.id} value={value.id}>{value.title}</option>)}</optgroup>)}</select></label>
      <label>Routes<select aria-label="Live proef routes" value={routeMode} disabled={locked || !!trial} onChange={e => setRouteMode(e.target.value)}><option value="all">Alle vier vergelijken</option><option value="acre">Alleen ACRE + GenUI</option><option value="legacy">Drie eerdere routes</option></select></label>
      <label>Observer<select aria-label="Live proef observer" value={backend} disabled={locked || !!trial} onChange={e => setBackend(e.target.value)}><option value="rules">Regels met expliciete onthouding</option><option value="gemma">Gemma-ranking · experimentele margedrempel</option></select></label>
    </div>
    {backend === 'gemma' && <p className="chat-lab-note">Gemma kiest werkelijk mee. De cosine-marge van 0,05 is een ongekalibreerde onderzoeksinstelling; geen kans op correctheid.</p>}
    <div className="chat-lab-examples"><Button variant="outline" disabled={locked} onClick={reset}>Nieuw routegesprek</Button><Button disabled={locked || !sequence} onClick={() => void runScenario()}>Voer volledig scenario uit</Button>{batching && <Button variant="outline" onClick={() => {stopBatch.current = true; abort.current?.abort();}}>Stop scenarioserie</Button>}{sequence?.prompts.map((text, index) => <Button key={text} variant="ghost" disabled={locked} onClick={() => setPrompt(text)}>Stap {index + 1}: {text}</Button>)}</div>
    <form className="chat-lab-composer" onSubmit={e => {e.preventDefault(); if (!locked) void send();}}>
      <Label htmlFor="live-trial-prompt">Vraag of vervolg voor de gekozen routes</Label><Textarea id="live-trial-prompt" value={prompt} onChange={e => setPrompt(e.target.value)} disabled={locked} maxLength={2000} />
      <div><span>{trial ? `Vervolg op ${trial.prompts.length} opgeslagen beurt(en).` : 'Start met lege context.'} Maximaal acht beurten per proef.</span>{busy && abort.current ? <Button type="button" onClick={() => {stopBatch.current = true; abort.current?.abort();}}>Stop routeproef</Button> : <Button type="submit" disabled={locked || !prompt.trim() || trial?.status === 'running'}>{locked ? 'Verwerken…' : 'Verstuur naar gekozen routes'}</Button>}</div>
    </form>
    {trial && <div className="live-trial-results" role="region" aria-label="Live routeresultaten">
      <div className="experiment-result-heading"><h3>{trial.prompts[selected]}</h3><a href={`/api/genui/v2/chat/live-trials/runs/${trial.id}/export`} download>Download gesprek + beoordelingen</a></div>
      <div className="live-trial-navigation"><Label htmlFor="live-trial-turn">Bekijk beurt</Label><select id="live-trial-turn" value={selected} onChange={e => setSelected(Number(e.target.value))}>{trial.prompts.map((text, index) => <option key={index} value={index}>{index + 1}: {text}</option>)}</select><Badge variant="outline">{trial.status}</Badge><Button variant="ghost" disabled={locked} onClick={() => void load(trial.id).catch(e => setError(e.message))}>Herlaad proef</Button><Button variant="outline" disabled={locked || trial.status === 'running'} onClick={async () => {try {setAssessment(await api(`runs/${trial.id}/assessment`));} catch (e) {setError(e.message);}}}>Controleer scenario</Button></div>
      {assessment && <section className="live-benchmark" aria-label="Scenario-beoordeling"><h4>{assessment.matched ? `Ontwikkelbenchmark · ${assessment.case_id}` : 'Geen ontwikkellabel beschikbaar'}</h4><p className="chat-lab-note">{assessment.note}</p>{assessment.matched && <a className="chat-lab-note" href={`/api/genui/v2/chat/live-trials/runs/${trial.id}/assessment?case_id=${encodeURIComponent(assessment.case_id!)}`} download={`genui-assessment-${trial.id}.json`}>Download scenario-toets</a>}{assessment.results && <Table><TableHeader><TableRow><TableHead>Route</TableHead><TableHead>Passende beurten</TableHead><TableHead>Waardencontrole</TableHead><TableHead>Broncontrole</TableHead></TableRow></TableHeader><TableBody>{assessment.results.map(result => <TableRow key={result.variant}><TableCell>{catalog?.routes.find(r => r.id === result.variant)?.title}</TableCell><TableCell>{result.matched} / {result.total}</TableCell><TableCell>{result.turns.some(t => t.values_match_raw_snapshot !== null) ? `${result.turns.filter(t => t.values_match_raw_snapshot === true).length} correct · ${result.turns.filter(t => t.values_match_raw_snapshot === false).length} fout` : 'Geen data-UI'}</TableCell><TableCell>{result.turns.filter(t => t.source_matches === false).length} afwijkend</TableCell></TableRow>)}</TableBody></Table>}</section>}
      <Table><TableHeader><TableRow><TableHead>Route</TableHead><TableHead>UI</TableHead><TableHead>Eerste UI</TableHead><TableHead>Eerste tekst</TableHead><TableHead>Totaal</TableHead><TableHead>LLM-calls / extra</TableHead><TableHead>UI-wijzigingen</TableHead></TableRow></TableHeader><TableBody>{trial.results.map(result => {const turn = result.turns[selected]; return <TableRow key={result.variant}><TableCell>{catalog?.routes.find(r => r.id === result.variant)?.title || result.variant}</TableCell><TableCell>{turn?.status === 'pending' ? 'Wacht…' : turn?.ui_mode || 'text'}</TableCell><TableCell>{ms(turn?.first_ui_at_ms)}</TableCell><TableCell>{ms(turn?.first_text_at_ms)}</TableCell><TableCell>{ms(turn?.elapsed_ms)}</TableCell><TableCell>{turn?.model_calls ?? '—'} / {turn?.extra_model_calls ?? '—'}</TableCell><TableCell>{turn?.ui_updates ?? 0}</TableCell></TableRow>;})}</TableBody></Table>
      <p className="chat-lab-note">{trial.note} Eerste UI is serverprojectie, geen gemeten browserpaint. Observerwerk tijdens de stream telt mee in de totale vertraging.</p>
      <div className="live-trial-reviews"><Label htmlFor="live-trial-note">Notitie bij deze beurt</Label><Textarea id="live-trial-note" value={note} onChange={e => setNote(e.target.value)} maxLength={1000} disabled={locked} /><div className="chat-lab-controls"><label>Taak gelukt? · eigen beoordeling<select aria-label="Taak gelukt" value={success} onChange={e => setSuccess(e.target.value)} disabled={locked}><option value="unknown">Niet beoordeeld</option><option value="yes">Ja</option><option value="no">Nee</option></select></label><label>Taakduur in seconden · optioneel<Input type="number" aria-label="Taakduur in seconden" min={0} max={86400} step="any" value={seconds} onChange={e => setSeconds(e.target.value)} disabled={locked} /></label></div><label className="experiment-test-rating"><input type="checkbox" checked={testReview} onChange={e => setTestReview(e.target.checked)} disabled={locked} />Markeer als testbeoordeling · geen menselijk trainingslabel</label></div>
      <div className="live-trial-cards">{trial.results.map(result => {const turn = result.turns[selected]; if (!turn) return null; const route = catalog?.routes.find(r => r.id === result.variant); const annotation = [...trial.annotations].reverse().find(a => a.variant === result.variant && a.turn_index === selected); return <Card key={`${result.variant}-${selected}`} data-live-route={result.variant}><CardHeader><CardTitle>{route?.title || result.variant}</CardTitle><p className="chat-lab-note">{route?.description}</p><Badge variant="outline">{turn.status} · {turn.ui_mode || 'text'}</Badge></CardHeader><CardContent>
        {turn.text && <p className="assistant-text">{turn.text}</p>}{turn.status === 'running' && <p role="status">{result.variant === 'acre' ? 'ACRE verwerkt de bron; daarna volgt de toelichting…' : 'E4B verwerkt deze route…'}</p>}
        {turn.error && <p className="experiment-error" role="alert">{turn.error}</p>}
        {turn.ui?.kind === 'data' && turn.ui.spec && <details className="experiment-preview" open><summary>Gekozen interface</summary><UIRenderer spec={turn.ui.spec} wireframe={false} onChange={() => {}} /></details>}
        {turn.ui?.kind === 'clarify' && <div className="experiment-question"><strong>{turn.ui.question}</strong><p>Beantwoord via het gezamenlijke vervolgveld bovenaan; elke route houdt eigen context.</p></div>}
        {turn.status === 'ok' && !turn.ui && <p className="chat-lab-note">Deze beurt toont geen interface.{turn.observer_abstained ? ' De observer onthield zich.' : ''}</p>}
        {turn.source?.available && <p className="chat-lab-note">Geverifieerde bron: <code>{turn.source.source_id.slice(0, 12)}</code> · trigger: {turn.trigger || 'geen UI'}</p>}
        {(turn.source?.available || turn.status === 'ok') && <p className="chat-lab-note">{turn.source?.available ? turn.text_provenance === 'SOURCE_BOUND_NARRATIVE' ? 'Componenten en toelichting gebruiken gecontroleerde bronwaarden. E4B kiest alleen een uitlegvariant.' : 'Componentwaarden zijn aan de bron gebonden. De toelichting van E4B is niet apart op feiten gecontroleerd.' : 'Geen geverifieerde databron voor deze beurt. Modeltekst levert geen componentwaarden.'}</p>}
        {turn.acre && <p className="chat-lab-note">ACRE: {turn.acre.status}{turn.acre.reused_source ? " · bron hergebruikt en opnieuw gecontroleerd" : ""}{turn.acre.run_id ? ` · ${turn.acre.run_id}` : ""}. De volledige runtime-trace staat hieronder.</p>}
        {turn.tokens && <p className="chat-lab-note">Tokens: {turn.tokens.prompt_tokens} in / {turn.tokens.completion_tokens} uit{turn.token_usage_available ? '' : ' · onvolledige gebruiksmeting'}.</p>}
        <div className="experiment-rating">{[['helpful', 'Nuttig'], ['unnecessary', 'Overbodig'], ['wrong', 'Verkeerd']].map(([rating, label]) => <Button key={rating} size="sm" variant={annotation?.rating === rating ? 'secondary' : 'outline'} aria-pressed={annotation?.rating === rating} disabled={locked || turn.status !== 'ok'} onClick={() => void rate(result.variant, rating)}>{label}</Button>)}</div>
        {annotation && <p role="status" className="chat-lab-note">Beoordeling opgeslagen: {annotation.rating} · {annotation.reviewer_kind === 'agent_test' ? 'testbeoordeling' : 'menselijke review'}.</p>}
        <details className="chat-lab-inspection"><summary>Stream, bron, observer & ACRE</summary><pre>{JSON.stringify(turn, null, 2)}</pre></details>
      </CardContent></Card>;})}</div>
    </div>}
    {error && <Alert variant="destructive" role="alert"><AlertDescription>{error}</AlertDescription></Alert>}
    {!!recent.length && <details className="chat-lab-inspection"><summary>Opgeslagen live proeven</summary>{recent.map(value => <Button key={value.id} variant="ghost" disabled={locked} onClick={() => void load(value.id).catch(e => setError(e.message))}>{value.prompt} · {value.status}</Button>)}</details>}
  </section>;
}
