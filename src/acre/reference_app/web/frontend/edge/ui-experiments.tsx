import React, { useEffect, useRef, useState } from 'react';
import { Button } from './ui/button';
import { Badge } from './ui/badge';
import { Card, CardContent, CardHeader, CardTitle } from './ui/card';
import { Label } from './ui/label';
import { Textarea } from './ui/textarea';
import { Alert, AlertDescription } from './ui/alert';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from './ui/table';
import { UIRenderer } from './renderer';
import type { Spec } from './types';

type Variant = 'explicit' | 'rules' | 'gemma' | 'llm';
type Catalog = {variants: {id: Variant; title: string; description: string}[]; cases: {id: string; title: string; prompt: string; accepted: string[]}[]};
type Result = {variant: Variant; status: string; ui_mode?: string; predicted_mode?: string; wall_ms?: number; model_calls: number; matches_annotation?: boolean | null; error?: string; reason?: string; details: Record<string, any>; ui?: {kind: string; spec?: Spec; question?: string}; validation?: Record<string, any>};
type Experiment = {id: string; revision: number; prompt: string; accepted_modes: string[] | null; preparation_ms: number; source: string; neutral_source: {source_id: string; available: boolean; rows: unknown[]}; selector_input: unknown; results: Result[]; annotations: {variant: Variant; rating: string; note: string}[]; note: string};
const ROOT = '/api/genui/v2/chat/experiments';

async function requestJSON(path: string, body?: unknown, signal?: AbortSignal) {
  const response = await fetch(ROOT + path, {signal, ...body === undefined ? {} : {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)}});
  const value = await response.json();
  if (!response.ok) throw new Error(value.error?.message || (typeof value.detail === 'string' ? value.detail : 'Proef mislukt.'));
  return value;
}

export function PresentationExperiments({lastTurnId}: {lastTurnId?: string}) {
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [caseId, setCaseId] = useState('trend');
  const [turnId, setTurnId] = useState<string | null>(null);
  const [prompt, setPrompt] = useState('');
  const [fixedView, setFixedView] = useState('table');
  const [includeLLM, setIncludeLLM] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [experiment, setExperiment] = useState<Experiment | null>(null);
  const [recent, setRecent] = useState<{id: string; prompt: string}[]>([]);
  const [note, setNote] = useState('');
  const [testRating, setTestRating] = useState(false);
  const controller = useRef<AbortController | null>(null);
  const pendingRating = useRef<{key: string; body: unknown} | null>(null);
  const serial = useRef(0);
  useEffect(() => {
    const abort = new AbortController();
    Promise.all([requestJSON('/catalog', undefined, abort.signal), requestJSON('/runs', undefined, abort.signal)]).then(([info, history]) => {
      setCatalog(info); setRecent(history); setPrompt(info.cases[0].prompt);
      const id = localStorage.getItem('acre-ui-experiment');
      if (id) requestJSON(`/runs/${id}`, undefined, abort.signal).then(setExperiment).catch(() => {});
    }).catch(e => {if (e.name !== 'AbortError') setError(e.message);});
    return () => {abort.abort(); controller.current?.abort();};
  }, []);

  function choose(id: string) {setTurnId(null); setCaseId(id); setPrompt(catalog?.cases.find(c => c.id === id)?.prompt || '');}

  async function compare() {
    if (busy || !catalog) return;
    setBusy(true); setError('');
    const abort = new AbortController(); controller.current = abort;
    const original = catalog.cases.find(c => c.id === caseId)?.prompt;
    const body = {...turnId ? {turn_id: turnId} : {case_id: caseId}, ...prompt.trim() && (turnId || prompt !== original) ? {prompt: prompt.trim()} : {}, explicit_view: fixedView, include_llm: includeLLM, seed: serial.current++};
    try {
      const result = await requestJSON('/compare', body, abort.signal);
      setExperiment(result); pendingRating.current = null;
      localStorage.setItem('acre-ui-experiment', result.id);
      setRecent(await requestJSON('/runs', undefined, abort.signal));
    } catch (e) {if (e.name !== 'AbortError') setError(e.message);}
    finally {controller.current = null; setBusy(false);}
  }

  async function rate(variant: Variant, rating: string) {
    if (!experiment || busy) return;
    setBusy(true); setError('');
    const key = `${experiment.id}:${variant}:${rating}:${note}:${testRating}`;
    if (pendingRating.current?.key !== key) pendingRating.current = {key, body: {action_id: crypto.randomUUID(), expected_revision: experiment.revision, variant, rating, note, reviewer_kind: testRating ? 'agent_test' : 'human'}};
    try {setExperiment(await requestJSON(`/runs/${experiment.id}/ratings`, pendingRating.current.body)); pendingRating.current = null;}
    catch (e) {setError(e.message);} finally {setBusy(false);}
  }

  return <section className="presentation-experiments" aria-label="Vergelijk vier UI-routes">
    <h2>Welke selector voegt iets toe?</h2><p className="chat-lab-note">Vier presentaties van dezelfde bron. Deze proef begint nadat brondata beschikbaar zijn. De vaste tool-UI hergebruikt zijn eerdere keuze; alleen variant D doet een nieuwe LLM-aanvraag.</p>
    <div className="chat-lab-controls"><label>Scenario<select aria-label="UI-experiment scenario" value={caseId} disabled={busy} onChange={e => choose(e.target.value)}>{catalog?.cases.map(c => <option key={c.id} value={c.id}>{c.title}</option>)}</select></label><label>Vaste toolweergave bij scenario’s<select aria-label="Vaste toolweergave" value={fixedView} disabled={busy || !!turnId} onChange={e => setFixedView(e.target.value)}><option value="table">Tabel</option><option value="chart">Grafiek</option></select></label></div>
    <div className="experiment-source-controls">{lastTurnId && <Button variant="outline" size="sm" disabled={busy} onClick={() => {setTurnId(lastTurnId); setPrompt('');}}>Gebruik laatste chatbeurt als bron</Button>}{turnId && <span>Opgenomen bron: {turnId.slice(0, 8)} · lege opdracht behoudt de oorspronkelijke vraag</span>}<label><input type="checkbox" checked={includeLLM} disabled={busy} onChange={e => setIncludeLLM(e.target.checked)} /> Lokale LLM-variant uitvoeren</label></div>
    <Label htmlFor="experiment-prompt">Opdracht bij deze bron · wijzig de vraag om aanpassing te testen</Label><Textarea id="experiment-prompt" value={prompt} disabled={busy} onChange={e => setPrompt(e.target.value)} maxLength={2000} placeholder="Laat leeg om de vraag uit de chatbeurt te behouden." />
    <div className="experiment-actions"><Button onClick={() => void compare()} disabled={busy || !catalog || (!turnId && !prompt.trim())}>{busy ? 'Varianten uitvoeren…' : 'Vergelijk vier UI-routes'}</Button>{busy && <Button variant="outline" onClick={() => controller.current?.abort()}>Stop vergelijking</Button>}</div>
    {error && <Alert variant="destructive" role="alert"><AlertDescription>{error}</AlertDescription></Alert>}
    {experiment && <div className="experiment-results" role="region" aria-label="Resultaten vier UI-routes"><div className="experiment-result-heading"><h3>{experiment.prompt}</h3><a href={`${ROOT}/runs/${experiment.id}/export`}>Download proef + beoordelingen</a></div>
      <p className="chat-lab-note">Bron {experiment.neutral_source.source_id.slice(0, 12)} · {experiment.neutral_source.rows.length} rijen · bronvoorbereiding {experiment.preparation_ms} ms{experiment.accepted_modes ? ` · ontwikkelannotatie: ${experiment.accepted_modes.join(' / ')}` : ' · geen geschiktheidslabel'}</p>
      <Table><TableHeader><TableRow><TableHead>Variant</TableHead><TableHead>Keuze</TableHead><TableHead>Selectie + validatie</TableHead><TableHead>Nieuwe LLM-calls</TableHead><TableHead>Match</TableHead></TableRow></TableHeader><TableBody>{experiment.results.map(row => <TableRow key={row.variant}><TableCell>{catalog?.variants.find(v => v.id === row.variant)?.title || row.variant}</TableCell><TableCell>{row.status === 'ok' ? row.ui_mode : row.status}</TableCell><TableCell>{row.wall_ms === undefined ? '—' : `${row.wall_ms} ms`}</TableCell><TableCell>{row.model_calls}</TableCell><TableCell>{row.matches_annotation == null ? '—' : row.matches_annotation ? 'Ja' : 'Nee'}</TableCell></TableRow>)}</TableBody></Table>
      <p className="chat-lab-note">{experiment.note}</p>
      <details className="chat-lab-inspection"><summary>Controleer de neutrale selectorinput</summary><p>Deze input bevat geen bestaande componentkeuze of ontwikkellabel. C en D ontvangen dezelfde context.</p><pre>{JSON.stringify(experiment.selector_input, null, 2)}</pre></details>
      <Label htmlFor="experiment-review-note">Notitie bij je beoordeling</Label><Textarea id="experiment-review-note" value={note} onChange={e => setNote(e.target.value)} maxLength={1000} placeholder="Bijvoorbeeld: ik kan het exacte getal sneller terugvinden in de tabel." />
      <label className="experiment-test-rating"><input type="checkbox" checked={testRating} disabled={busy} onChange={e => setTestRating(e.target.checked)} /> Markeer als testbeoordeling · geen menselijk trainingslabel</label>
      <div className="experiment-variant-grid">{experiment.results.map(row => {const info = catalog?.variants.find(v => v.id === row.variant); const annotation = [...experiment.annotations].reverse().find(a => a.variant === row.variant); return <Card key={row.variant} data-variant={row.variant}><CardHeader><CardTitle>{info?.title}</CardTitle><p className="chat-lab-note">{info?.description}</p><Badge variant="outline">{row.ui_mode || row.status}</Badge></CardHeader><CardContent>
        {row.error && <p role="status" className="experiment-error">{row.error}</p>}{row.reason && <p>{row.reason}</p>}
        {row.status === 'ok' && <details className="experiment-preview"><summary>Bekijk gekozen interface</summary>{row.ui?.kind === 'data' && row.ui.spec ? <UIRenderer spec={row.ui.spec} wireframe={false} onChange={() => {}} /> : row.ui?.kind === 'clarify' ? <div className="experiment-question"><strong>{row.ui.question}</strong><p>Voorstel voor een vervolgvraag. Deze presentatieproef voert geen vervolgstap uit.</p></div> : <p>Tekst zonder aanvullende interface.</p>}</details>}
        {row.details.token_usage_available && <p className="chat-lab-note">Modeltokens: {row.details.token_usage?.prompt_tokens} in / {row.details.token_usage?.completion_tokens} uit.</p>}
        {row.details.embedding_contexts && <p className="chat-lab-note">Embeddingcache: {row.details.embedding_cache_hits}/{row.details.embedding_contexts} contexten. Ongetraind, ongekalibreerd.</p>}
        {row.status === 'ok' && <div className="experiment-rating" aria-label={`Beoordeel ${row.variant}`}>{[['helpful', 'Nuttig'], ['unnecessary', 'Overbodig'], ['wrong', 'Verkeerd']].map(([value, label]) => <Button key={value} variant={annotation?.rating === value ? 'secondary' : 'outline'} size="sm" aria-pressed={annotation?.rating === value} disabled={busy} onClick={() => void rate(row.variant, value)}>{label}</Button>)}</div>}
        {annotation && <p className="chat-lab-note">Beoordeling opgeslagen: {annotation.rating}</p>}
        <details className="chat-lab-inspection"><summary>Voorstel, Gemma-rankings & ACRE</summary><pre>{JSON.stringify({proposal: row.predicted_mode, details: row.details, validation: row.validation}, null, 2)}</pre></details>
      </CardContent></Card>;})}</div>
    </div>}
    {!!recent.length && <details className="chat-lab-inspection"><summary>Opgeslagen presentatieproeven</summary>{recent.map(run => <button key={run.id} disabled={busy} onClick={async () => {try {setExperiment(await requestJSON(`/runs/${run.id}`)); localStorage.setItem('acre-ui-experiment', run.id); pendingRating.current = null;} catch (e) {setError(e.message);}}}>{run.prompt} · {run.id.slice(0, 8)}</button>)}</details>}
  </section>;
}
