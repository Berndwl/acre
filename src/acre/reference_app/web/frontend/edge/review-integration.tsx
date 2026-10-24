import React, { useEffect, useRef, useState } from 'react';
import { GitBranch, Search, ExternalLink, Network, Cpu } from 'lucide-react';
import { Button } from './ui/button';
import { Badge } from './ui/badge';
import { Input } from './ui/input';
import { Label } from './ui/label';
import { Alert, AlertDescription } from './ui/alert';
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from './ui/sheet';
import { Tabs, TabsContent, TabsList, TabsTrigger } from './ui/tabs';
import { Checkbox } from './ui/checkbox';
import type { Evidence, ReviewAction, ReviewDocument } from './review-types';

type Props = { doc: ReviewDocument; busy: boolean; act: (action: ReviewAction) => void; locate: (evidence: Evidence) => void; resume: (id: string) => void };
type SearchResults = { searched_nodes: number; results: { node_id: string; review_id: string; text: string; label: string; kind: string; score: number }[] };
const show = (value: unknown) => typeof value === 'string' ? value : JSON.stringify(value);

export function ReviewIntegration(props: Props) {
  if (!props.doc.graph || !props.doc.acre) return <Alert className="review-legacy"><AlertDescription><span>Deze oudere controle gebruikt de losse flow. Koppelen bewaart je bron, voorstellen en correcties.</span><Button variant="outline" size="sm" disabled={props.busy} onClick={() => props.act({ type: 'integrate' })}>Koppel aan Gemma, graph en ACRE</Button></AlertDescription></Alert>;
  return <ConnectedReview {...props} />;
}

function ConnectedReview({ doc, busy, locate, resume }: Props) {
  const graph = doc.graph!;
  const [open, setOpen] = useState(false);
  const [tab, setTab] = useState('graph');
  const [selected, setSelected] = useState('task');
  const [query, setQuery] = useState('');
  const [across, setAcross] = useState(false);
  const [searching, setSearching] = useState(false);
  const [results, setResults] = useState<SearchResults | null>(null);
  const [error, setError] = useState('');
  const abort = useRef<AbortController | null>(null);
  useEffect(() => { setResults(null); setSelected('task'); setQuery(''); setError(''); return () => abort.current?.abort(); }, [doc.id]);
  const node = graph.nodes.find(item => item.id === selected) || graph.nodes[0];
  const edges = graph.edges.filter(edge => edge.source === node?.id || edge.target === node?.id);
  const neighbors = new Set(edges.flatMap(edge => [edge.source, edge.target]));
  const neighborhood = graph.nodes.filter(item => neighbors.has(item.id) || item.id === node?.id);
  function jump(id: string) {
    const target = graph.nodes.find(item => item.id === id);
    if (target?.attributes.kind === 'source_fragment') {
      locate({ start: target.span[0], end: target.span[1], quote: String(target.value) }); setOpen(false);
    } else setSelected(id);
  }
  async function search() {
    abort.current?.abort(); const controller = new AbortController(); abort.current = controller;
    setSearching(true); setError('');
    try {
      const response = await fetch(`/api/genui/v2/review/sessions/${doc.id}/search?q=${encodeURIComponent(query)}&across=${across}`, { signal: controller.signal });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || data.error?.message || 'Zoeken mislukt');
      setResults(data);
    } catch (e) { if (e.name !== 'AbortError') setError(e.message); }
    finally { if (abort.current === controller) setSearching(false); }
  }
  return <section className="review-integration" aria-label="Gekoppelde pipeline">
    <div className="review-integration-stage"><Cpu size={17} /><div><small>1 · TAAK & SCHEMA</small><strong>{doc.routing?.method === 'gemma' ? 'EmbeddingGemma 2' : 'Bronregels · baseline'}</strong><span>{doc.schema?.label} · {doc.routing?.selection_origin === 'human' ? 'expliciet gekozen' : doc.routing?.method === 'gemma' ? 'modelvoorstel' : 'vaste keuze'}</span></div></div>
    <div className="review-integration-stage"><Network size={17} /><div><small>2 · SEMANTISCHE GRAPH</small><strong>{graph.nodes.length} nodes · {graph.edges.length} relaties</strong><span>{graph.metadata.embedded_nodes} nodes met embeddings</span></div></div>
    <div className="review-integration-stage"><GitBranch size={17} /><div><small>3 · ACRE → GENUI</small><strong>{doc.acre?.status === 'CANCELLED' ? 'Geannuleerd' : doc.acre_decision?.mode === 'ASK_USER' ? 'Menselijke controle nodig' : doc.acre?.status === 'VERIFIED_SUCCESS' ? 'Review afgerond' : 'Gereed om af te ronden'}</strong><span>{doc.patterns.map(pattern => pattern.component).join(' + ')}</span></div></div>
    <Sheet open={open} onOpenChange={setOpen}><SheetTrigger asChild><Button size="sm" variant="outline">Bekijk graph & ACRE</Button></SheetTrigger><SheetContent className="review-sheet review-graph-sheet"><SheetHeader><SheetTitle>Gemma → graph → ACRE → GenUI</SheetTitle><SheetDescription>Bronrelaties zijn gecontroleerde tekstverbindingen. Semantische nabijheid bewijst geen gelijkheid of waarheid.</SheetDescription></SheetHeader><div className="review-sheet-body"><Tabs value={tab} onValueChange={setTab}><TabsList><TabsTrigger value="graph">Graph</TabsTrigger><TabsTrigger value="search">Semantisch zoeken</TabsTrigger><TabsTrigger value="runtime">ACRE-run</TabsTrigger><TabsTrigger value="routing">Selectie</TabsTrigger></TabsList>
      <TabsContent value="graph"><Label htmlFor="review-graph-node">Inspecteer een node</Label><select id="review-graph-node" className="review-node-select" value={node?.id} onChange={e => setSelected(e.target.value)}>{graph.nodes.map(item => <option key={item.id} value={item.id}>{item.attributes.kind} · {show(item.value)?.slice(0, 85)}</option>)}</select><div className="review-graph-focus"><Badge variant="outline">{node?.node_type}</Badge><strong>{show(node?.value)}</strong><small>{node?.id}</small></div><div className="review-graph-neighbors">{neighborhood.slice(0, 16).map(item => <button key={item.id} aria-pressed={item.id === selected} onClick={() => jump(item.id)}><small>{item.attributes.kind}</small><span>{show(item.value)?.slice(0, 160)}</span>{item.attributes.kind === 'source_fragment' && <em>Bekijk in bron ↗</em>}</button>)}</div><h3>Relaties van deze node</h3>{edges.slice(0, 30).map((edge, index) => <div className="review-graph-edge" key={index}><button onClick={() => jump(edge.source)}>{edge.source}</button><Badge variant="secondary">{edge.relation}</Badge><button onClick={() => jump(edge.target)}>{edge.target}</button>{edge.relation === 'SEMANTICALLY_SIMILAR' && <small>Cosine {edge.attributes.cosine_similarity} · geen bewijs</small>}</div>)}<p className="review-panel-hint">Dit is de opgeslagen graph voor revisie {doc.revision}; de inspectie toont de gekozen node en maximaal zestien buren.</p></TabsContent>
      <TabsContent value="search"><form className="review-graph-search" onSubmit={e => { e.preventDefault(); void search(); }}><Label htmlFor="review-graph-query">Zoek in de embeddinggraph</Label><div><Input id="review-graph-query" value={query} maxLength={500} placeholder="Bijvoorbeeld: stukprijs of contactpersoon" onChange={e => setQuery(e.target.value)} /><Button type="submit" disabled={busy || searching || !query.trim() || doc.routing?.method !== 'gemma'}><Search size={14} /> Zoek</Button></div><div><Checkbox id="review-search-history" checked={across} onCheckedChange={value => setAcross(value === true)} /><Label htmlFor="review-search-history">Zoek ook in eerdere controles</Label></div></form>{doc.routing?.method !== 'gemma' && <p>Deze expliciete baseline heeft geen embeddingindex.</p>}{error && <Alert variant="destructive"><AlertDescription>{error}</AlertDescription></Alert>}{results && <><p className="review-panel-hint">{results.searched_nodes} nodes doorzocht. Scores zijn cosine similarity, geen kans op juistheid.</p>{results.results.map(result => <button className="review-search-result" key={`${result.review_id}-${result.node_id}`} onClick={() => { if (result.review_id === doc.id) { setSelected(result.node_id); setTab('graph'); } else { setOpen(false); resume(result.review_id); } }}><div><strong>{result.label}</strong><Badge variant="outline">{result.score.toFixed(3)}</Badge></div><p>{result.text}</p><small>{result.kind === 'human_value' ? 'Handmatige waarde' : 'Extractievoorstel'} · {result.review_id === doc.id ? 'deze controle' : 'eerdere controle openen'}</small></button>)}</>}</TabsContent>
      <TabsContent value="runtime"><div className="review-run-heading"><Badge variant="outline">{doc.acre?.status}</Badge><a href={doc.acre?.links.self} target="_blank" rel="noreferrer">Open native ACRE-run <ExternalLink size={12} /></a></div><code>{doc.acre?.run_id}</code><p className="review-panel-hint">De run wacht tot jij de review afrondt. Succes betekent een afgeronde review; bronwaarheid is daarmee niet onafhankelijk bewezen.</p><h3>Besluit van de centrale ACRE-engine</h3><p>{doc.acre_decision?.mode} · {doc.acre_decision?.selected}</p><p className="review-panel-hint">{doc.acre_decision?.reason}</p>{doc.acre?.trace_events.map(event => <div className="review-event" key={event.sequence}><strong>{event.sequence}. {event.type}</strong><small>{event.data.step || event.data.action?.type || (event.data.revision !== undefined ? `Revisie ${event.data.revision}` : '')}{event.data.elapsed_ms !== undefined ? ` · ${event.data.elapsed_ms} ms` : ''}</small></div>)}</TabsContent>
      <TabsContent value="routing"><h3>Taak- en schemaselectie</h3><p className="review-panel-hint">{doc.instruction}</p><p className="review-panel-hint">{doc.routing?.model || 'Geen embeddingmodel'} · {doc.routing?.dimensions || 0} dimensies · {doc.routing?.query_cache_hit ? 'Querycache-hit' : 'Nieuwe query'}</p>{[['Taken', doc.routing?.task_candidates], ['Schema’s', doc.routing?.schema_candidates], ['UI-patronen (retrieval)', doc.routing?.pattern_candidates]].map(([title, values]) => <section key={String(title)} className="review-ranking"><h3>{String(title)}</h3>{(values as { id: string; score: number }[] | undefined)?.map(item => <div key={item.id}><span>{item.id}</span><code>{item.score.toFixed(3)}</code></div>)}</section>)}<p className="review-panel-hint">Scores zijn niet gekalibreerd. ACRE kiest alleen uit interacties die op basis van de graph toegestaan zijn; noodzakelijke controlevelden blijven zichtbaar.</p></TabsContent>
    </Tabs></div></SheetContent></Sheet>
  </section>;
}
