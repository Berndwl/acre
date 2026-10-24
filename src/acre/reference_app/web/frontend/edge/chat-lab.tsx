import React, { useEffect, useRef, useState } from 'react';
import { ArrowUp, Square, RefreshCw, Play, MessageSquare, GitBranch } from 'lucide-react';
import { Button } from './ui/button';
import { Badge } from './ui/badge';
import { Card, CardContent, CardHeader, CardTitle } from './ui/card';
import { Input } from './ui/input';
import { Textarea } from './ui/textarea';
import { Label } from './ui/label';
import { Alert, AlertDescription } from './ui/alert';
import { Tabs, TabsContent, TabsList, TabsTrigger } from './ui/tabs';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from './ui/table';
import { UIRenderer } from './renderer';
import { PresentationExperiments } from './ui-experiments';
import { LiveTrials } from './live-trials';
import type { Spec } from './types';

type Hook = 'input' | 'output' | 'tools' | 'hybrid' | 'final';
type Routing = 'gemma' | 'rules';
type History = {role: 'user' | 'assistant'; content: string}[];
type UI = {id: string; kind: 'data' | 'clarify'; mode: string; spec?: Spec; question?: string; provenance: string};
type Turn = {id: string; revision: number; prompt: string; text: string; status: string; ui: UI | null; run_id?: string; model?: string; model_calls?: number; diagnostics?: Record<string, any>; elapsed_ms?: number; error?: string};
type Catalog = {provider: {available: boolean; model: string; endpoint: string; error?: string}; examples: {id: string; title: string; prompt: string; expected: string}[]};
type Replay = {source: string; timing_kind: string; expected: string | null; note: string; results: {hook: Hook; ui_mode: string; first_ui_at_ms: number | null; projection_compute_ms: number; matches_annotation: boolean | null; updates: number}[]};
const HOOKS: Record<Hook, string> = {input: 'Alleen input', output: 'Tekstblokken', tools: 'Tool-events', hybrid: 'Input + output + tools', final: 'Na volledig antwoord'};

function assistantCopy(turn: Turn) {
  const question = turn.ui?.kind === 'clarify' ? turn.ui.question : undefined;
  return question && turn.text.trimEnd().endsWith(question) ? turn.text.trimEnd().slice(0, -question.length).trimEnd() : turn.text;
}

async function jsonRequest(path: string, body?: unknown) {
  const response = await fetch(`/api/genui/v2/chat/${path}`, body === undefined ? {} : {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  const value = await response.json();
  if (!response.ok) throw new Error(value.error?.message || (typeof value.detail === 'string' ? value.detail : 'Aanvraag mislukt.'));
  return value;
}

function Followup({turn, busy, submit}: {turn: Turn; busy: boolean; submit: (turn: Turn, answer: string) => void}) {
  const [answer, setAnswer] = useState('');
  return <Card data-component="ChatClarify" className="chat-lab-question"><CardHeader><CardTitle>{turn.ui?.question}</CardTitle><Badge variant="outline">Vraag van het model</Badge></CardHeader><CardContent>
    <form onSubmit={event => {event.preventDefault(); submit(turn, answer);}}><Label htmlFor={`answer-${turn.id}`}>Jouw antwoord</Label><Input id={`answer-${turn.id}`} value={answer} onChange={event => setAnswer(event.target.value)} maxLength={400} disabled={busy || turn.status !== 'waiting_for_user'} required />
      <Button type="submit" disabled={busy || turn.status !== 'waiting_for_user' || !answer.trim()}>Beantwoord en ga verder</Button></form>
    {turn.status === 'answered' && <p role="status">Antwoord verwerkt.</p>}
  </CardContent></Card>;
}

export function ChatLab() {
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [tab, setTab] = useState(['experiments', 'live-trial'].includes(new URLSearchParams(location.search).get('lab') || '') ? new URLSearchParams(location.search).get('lab')! : 'live');
  const [hook, setHook] = useState<Hook>('hybrid');
  const [routing, setRouting] = useState<Routing>('gemma');
  const [prompt, setPrompt] = useState('');
  const [turns, setTurns] = useState<Turn[]>([]);
  const [recent, setRecent] = useState<{id: string; prompt: string; status: string}[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [log, setLog] = useState<{type: string; at_ms?: number; name?: string}[]>([]);
  const [caseId, setCaseId] = useState('chart');
  const [replayRouting, setReplayRouting] = useState<Routing>('rules');
  const [replay, setReplay] = useState<Replay | null>(null);
  const controller = useRef<AbortController | null>(null);
  const activeId = useRef<string | null>(null);
  const alive = useRef(true);
  const pendingAction = useRef<{turn: string; answer: string; body: unknown} | null>(null);

  async function refresh() {
    try { const [info, history] = await Promise.all([jsonRequest('catalog'), jsonRequest('turns')]); if (alive.current) {setCatalog(info); setRecent(history);} }
    catch (e) {if (alive.current) setError(e.message);}
  }
  useEffect(() => {
    alive.current = true;
    void refresh();
    const last = localStorage.getItem('acre-chatlab-turn');
    if (last) jsonRequest(`turns/${last}`).then(turn => {if (alive.current) setTurns([turn]);}).catch(() => {});
    return () => {alive.current = false; controller.current?.abort();};
  }, []);

  function patch(id: string, changes: Partial<Turn>) {setTurns(current => current.map(turn => turn.id === id ? {...turn, ...changes} : turn));}

  async function send(text: string, suppliedHistory?: History) {
    if (!text.trim() || busy) return;
    const history: History = suppliedHistory || turns.filter(turn => turn.status === 'completed' || turn.status === 'answered').slice(-3).flatMap(turn => [
      {role: 'user' as const, content: turn.prompt}, ...turn.text ? [{role: 'assistant' as const, content: turn.text.slice(0, 4000)}] : []]);
    while (history.length && history.reduce((n, m) => n + m.content.length, text.length) > 7000) history.shift();
    const temporaryId = crypto.randomUUID();
    let id = temporaryId;
    const abort = new AbortController();
    controller.current = abort; activeId.current = null;
    setTurns(current => [...current, {id, revision: 0, prompt: text, text: '', ui: null, status: 'running'}]);
    setPrompt(''); setBusy(true); setError(''); setLog([]);
    try {
      const response = await fetch('/api/genui/v2/chat/stream', {method: 'POST', signal: abort.signal, headers: {'Content-Type': 'application/json'}, body: JSON.stringify({prompt: text, history, hook, routing})});
      if (!response.ok) { const value = await response.json(); throw new Error(value.error?.message || 'Chat starten mislukt.'); }
      if (!response.body) throw new Error('Streaming wordt niet ondersteund.');
      const reader = response.body.getReader(); const decoder = new TextDecoder();
      let buffer = ''; let output = ''; let complete = false;
      function consume(line: string) {
        if (!line.trim()) return;
        const event = JSON.parse(line);
        if (!alive.current) return;
        setLog(current => [...current.slice(-199), {type: event.type, at_ms: event.at_ms, name: event.name}]);
        if (event.type === 'start') {
          const old = id; id = event.id; activeId.current = id; localStorage.setItem('acre-chatlab-turn', id);
          setTurns(current => current.map(turn => turn.id === old ? {...turn, id, run_id: event.run_id, model: event.model} : turn));
        }
        if (event.type === 'text.delta') {output += event.text; patch(id, {text: output});}
        if (event.type === 'ui.upsert') patch(id, {ui: event.ui});
        if (event.type === 'policy') patch(id, {diagnostics: event.diagnostics});
        if (event.type === 'error') setError(event.message);
        if (event.type === 'done') {complete = true; patch(id, event.turn);}
      }
      while (true) {const chunk = await reader.read(); buffer += decoder.decode(chunk.value, {stream: !chunk.done}); const lines = buffer.split('\n'); buffer = lines.pop() || ''; lines.forEach(consume); if (chunk.done) break;}
      if (buffer.trim()) consume(buffer);
      if (!complete) throw new Error('De stream is onderbroken; open de opgeslagen beurt om de status te controleren.');
    } catch (e) {
      if (alive.current) {if (e.name === 'AbortError') patch(id, {status: 'cancelled'}); else {setError(e.message); patch(id, {status: 'error'});}}
    } finally {if (alive.current) {setBusy(false); void refresh();} controller.current = null; activeId.current = null;}
  }

  async function stop() {
    const id = activeId.current;
    controller.current?.abort();
    if (id) {try {const turn = await jsonRequest(`turns/${id}/cancel`, {}); if (alive.current) patch(id, turn);} catch (e) {if (alive.current) setError(e.message);}}
  }

  async function answer(turn: Turn, text: string) {
    if (busy) return;
    setBusy(true); setError('');
    if (!pendingAction.current || pendingAction.current.turn !== turn.id || pendingAction.current.answer !== text) pendingAction.current = {turn: turn.id, answer: text, body: {action_id: crypto.randomUUID(), expected_revision: turn.revision, answer: text}};
    let result: {turn: Turn; prompt: string; history: History} | null = null;
    try {result = await jsonRequest(`turns/${turn.id}/actions`, pendingAction.current.body); patch(turn.id, result!.turn); pendingAction.current = null;}
    catch (e) {setError(e.message);} finally {setBusy(false);}
    // send reads this render's busy=false; this handler is called only while idle.
    if (result) void send(result.prompt, result.history);
  }

  async function compare(turnId?: string) {
    setBusy(true); setError(''); setTab('replay');
    try {setReplay(await jsonRequest('replay', {routing: replayRouting, ...turnId ? {turn_id: turnId} : {case_id: caseId}}));}
    catch (e) {setError(e.message);} finally {setBusy(false);}
  }

  return <div className="chat-lab">
    <section className="chat-lab-intro"><div className="welcome-eyebrow"><span /> CHAT × INTERACTIE</div><h1>Het juiste moment voor UI.</h1><p>Stream een lokaal taalmodel en bekijk wanneer Gemma, brondata en ACRE een interface laten verschijnen.</p>
      <div className="chat-lab-provider"><Badge variant={catalog?.provider.available ? 'secondary' : 'outline'}>{catalog?.provider.available ? 'Modelserver beschikbaar' : 'Modelserver niet verbonden'}</Badge><code>{catalog?.provider.model || 'genui-gemma-e4b'}</code><Button variant="ghost" size="sm" onClick={() => void refresh()} disabled={busy}><RefreshCw size={13} /> Controleer verbinding</Button></div>
    </section>
    <Tabs value={tab} onValueChange={value => {if (!busy) {setTab(value); const url = new URL(location.href); if (['experiments', 'live-trial'].includes(value)) url.searchParams.set('lab', value); else url.searchParams.delete('lab'); history.replaceState(null, '', url);}}}><TabsList><TabsTrigger value="live"><MessageSquare size={14} /> Live chat</TabsTrigger><TabsTrigger value="replay"><GitBranch size={14} /> Replay & vergelijking</TabsTrigger><TabsTrigger value="experiments">Vier UI-routes</TabsTrigger><TabsTrigger value="live-trial">Live routeproef</TabsTrigger></TabsList>
      <TabsContent value="live">
        <div className="chat-lab-controls"><label>Hookmoment<select aria-label="Chat hookmoment" value={hook} onChange={e => setHook(e.target.value as Hook)} disabled={busy}>{Object.entries(HOOKS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label><label>Interactievoorstel<select aria-label="Chat interactieroute" value={routing} onChange={e => setRouting(e.target.value as Routing)} disabled={busy}><option value="gemma">Gedeelde Gemma-embeddings</option><option value="rules">Bronregels · vergelijkingsbasis</option></select></label></div>
        <div className="chat-lab-examples"><Button variant="ghost" size="sm" disabled={busy} onClick={() => {setTurns([]); setLog([]); setError(''); setPrompt(''); localStorage.removeItem('acre-chatlab-turn');}}>Nieuw testgesprek</Button>{catalog?.examples.filter(e => ['knowledge', 'chart', 'table', 'missing'].includes(e.id)).map(example => <Button key={example.id} variant="outline" size="sm" disabled={busy || !catalog.provider.available} onClick={() => {setTurns([]); void send(example.prompt, []);}}>{example.title}</Button>)}</div>
        {!catalog?.provider.available && <Alert><AlertDescription>Start de lokale testserver met <code>powershell -File scripts/start_genui_chat.ps1</code> en controleer de verbinding. Replayvoorbeelden werken ook zonder chatmodel.</AlertDescription></Alert>}
        <div className="chat-lab-turns">{turns.map(turn => <article className="chat-lab-turn" key={turn.id}>
          <div className="user-message"><span>{turn.prompt}</span></div><div className="chat-lab-turn-heading"><strong>acre</strong><Badge variant="outline">{turn.status === 'running' ? 'Streamt…' : turn.status}</Badge>{turn.elapsed_ms !== undefined && <small>{Math.round(turn.elapsed_ms)} ms · {turn.model_calls} modelcalls</small>}</div>
          {assistantCopy(turn) && <p className="assistant-text">{assistantCopy(turn)}</p>}
          {turn.ui?.kind === 'data' && turn.ui.spec && <UIRenderer spec={turn.ui.spec} wireframe={false} onChange={spec => patch(turn.id, {ui: {...turn.ui!, spec}})} />}
          {turn.ui?.kind === 'clarify' && <Followup turn={turn} busy={busy} submit={(value, answerText) => void answer(value, answerText)} />}
          {turn.status === 'running' && !turn.text && !turn.ui && <p role="status">Model verwerkt de vraag…</p>}
          {turn.diagnostics && <details className="chat-lab-inspection"><summary>Gemma, graph & ACRE</summary><p>UI: {turn.diagnostics.ui_mode} · eerste UI: {turn.diagnostics.first_ui_at_ms ?? '—'} ms · ongekalibreerde selectie</p>{turn.run_id && <a href={`/v1/runs/${turn.run_id}`} target="_blank" rel="noreferrer">Open native ACRE-run</a>}<pre>{JSON.stringify(turn.diagnostics, null, 2)}</pre></details>}
          {['completed', 'waiting_for_user', 'answered'].includes(turn.status) && <Button variant="ghost" size="sm" disabled={busy} onClick={() => void compare(turn.id)}><Play size={13} /> Vergelijk deze beurt</Button>}
        </article>)}</div>
        <form className="chat-lab-composer" onSubmit={e => {e.preventDefault(); void send(prompt);}}><Label htmlFor="chatlab-prompt">Vraag aan het lokale model</Label><Textarea id="chatlab-prompt" placeholder="Toon de fietsverhuur per maand in 2011 als grafiek…" value={prompt} onChange={e => setPrompt(e.target.value)} maxLength={2000} disabled={busy} />
          <div><span>Modeltekst en UI worden afzonderlijk verwerkt.</span>{busy ? <Button type="button" onClick={() => void stop()}><Square size={13} /> Stop chat</Button> : <Button type="submit" disabled={!prompt.trim() || !catalog?.provider.available}><ArrowUp size={15} /> Verstuur chat</Button>}</div></form>
        {!!log.length && <details className="chat-lab-inspection"><summary>Live events ({log.length})</summary><ol>{log.map((event, i) => <li key={i}><code>{event.at_ms ?? '—'} ms · {event.type} {event.name || ''}</code></li>)}</ol></details>}
        {!!recent.length && <details className="chat-lab-inspection"><summary>Opgeslagen beurten</summary>{recent.map(turn => <button key={turn.id} disabled={busy} onClick={async () => {try {setTurns([await jsonRequest(`turns/${turn.id}`)]); localStorage.setItem('acre-chatlab-turn', turn.id);} catch (e) {setError(e.message);}}}>{turn.prompt} · {turn.status}</button>)}</details>}
      </TabsContent>
      <TabsContent value="replay"><Card className="chat-lab-replay"><CardHeader><CardTitle>Dezelfde gebeurtenissen, vijf hookmomenten.</CardTitle><p>Vergelijk gecontroleerde voorbeelden of een opgeslagen live beurt. Er wordt geen nieuw chatantwoord gegenereerd.</p></CardHeader><CardContent>
        <div className="chat-lab-controls"><label>Voorbeeld<select aria-label="Replayvoorbeeld" value={caseId} onChange={e => setCaseId(e.target.value)} disabled={busy}>{catalog?.examples.map(example => <option key={example.id} value={example.id}>{example.title}</option>)}</select></label><label>Selectie tijdens replay<select aria-label="Replay interactieroute" value={replayRouting} onChange={e => setReplayRouting(e.target.value as Routing)} disabled={busy}><option value="rules">Bronregels · snelle baseline</option><option value="gemma">Gedeelde Gemma-embeddings</option></select></label></div>
        <Button onClick={() => void compare()} disabled={busy}><Play size={14} />{busy ? 'Vergelijken…' : 'Vergelijk vijf hooks'}</Button>
        {replay && <div className="chat-lab-comparison" role="region" aria-label="Replayresultaten"><p>{replay.source === 'curated_fixture' ? 'Gecontroleerd voorbeeld · illustratieve eventklok' : 'Opgenomen live modelstream · oorspronkelijke eventklok'}{replay.expected && ` · annotatie: ${replay.expected}`}</p><Table><TableHeader><TableRow><TableHead>Hook</TableHead><TableHead>Uitkomst</TableHead><TableHead>Eerste UI</TableHead><TableHead>Match</TableHead></TableRow></TableHeader><TableBody>{replay.results.map(row => <TableRow key={row.hook}><TableCell>{HOOKS[row.hook]}</TableCell><TableCell>{row.ui_mode}</TableCell><TableCell>{row.first_ui_at_ms === null ? '—' : `${Math.round(row.first_ui_at_ms)} ms`}</TableCell><TableCell>{row.matches_annotation === null ? 'Geen label' : row.matches_annotation ? 'Ja' : 'Nee'}</TableCell></TableRow>)}</TableBody></Table><p className="chat-lab-note">{replay.note}</p><details className="chat-lab-inspection"><summary>Alle replaymetingen</summary><pre>{JSON.stringify(replay, null, 2)}</pre></details></div>}
      </CardContent></Card></TabsContent>
      <TabsContent value="experiments"><PresentationExperiments lastTurnId={turns[turns.length - 1]?.id} /></TabsContent>
      <TabsContent value="live-trial"><LiveTrials /></TabsContent>
    </Tabs>
    {error && <Alert variant="destructive" role="alert"><AlertDescription>{error}</AlertDescription></Alert>}
    <p className="chat-lab-note">In de ACRE-route bestuurt de native runtime de bronstappen; GenUI verzorgt de presentatie. Gemma-rankings zijn geen gekalibreerde kansen. Een getrainde interactieclassifier en toegang tot interne LLM-lagen zijn vervolgstappen.</p>
  </div>;
}
