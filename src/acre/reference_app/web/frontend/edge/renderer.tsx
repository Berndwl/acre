import React, { useId, useState } from 'react';
import { Check, Search, CheckCheck, ArrowUpRight } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from './ui/card';
import { Badge } from './ui/badge';
import { Button } from './ui/button';
import { Input } from './ui/input';
import { Textarea } from './ui/textarea';
import { Label } from './ui/label';
import { Checkbox } from './ui/checkbox';
import { Switch } from './ui/switch';
import { Separator } from './ui/separator';
import { Progress } from './ui/progress';
import { Alert, AlertDescription } from './ui/alert';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from './ui/table';
import type { Block, Content, Spec } from './types';

class BlockBoundary extends React.Component<React.PropsWithChildren, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() { return this.state.failed ? <Alert><AlertDescription>Dit onderdeel kon niet worden weergegeven.</AlertDescription></Alert> : this.props.children; }
}

function TableView({ data }: { data: Extract<Content, { component: 'DataTable' }> }) {
  const [query, setQuery] = useState('');
  const [sort, setSort] = useState<{ column: number; direction: number } | null>(null);
  const rows = data.rows.filter(row => row.some(cell => cell.toLocaleLowerCase().includes(query.toLocaleLowerCase())));
  if (sort) rows.sort((a, b) => a[sort.column].localeCompare(b[sort.column], 'nl', { numeric: true }) * sort.direction);
  return <div className="table-view"><div className="table-search"><Search size={15} /><Input aria-label="Zoek in tabel" placeholder="Zoeken in gegevens…" value={query} onChange={e => setQuery(e.target.value)} /></div>
    <Table><TableHeader><TableRow>{data.columns.map((column, index) => <TableHead key={index} aria-sort={sort?.column === index ? sort.direction === 1 ? 'ascending' : 'descending' : 'none'}><button onClick={() => setSort({ column: index, direction: sort?.column === index ? -sort.direction : 1 })}>{column} ↕</button></TableHead>)}</TableRow></TableHeader>
      <TableBody>{rows.map((row, i) => <TableRow key={i}>{row.map((cell, j) => <TableCell key={j}>{cell}</TableCell>)}</TableRow>)}</TableBody></Table>
    <p className="table-count">{rows.length} van {data.rows.length} resultaten</p></div>;
}

function LocalForm({ data }: { data: Extract<Content, { component: 'Form' }> }) {
  const id = useId();
  const [saved, setSaved] = useState<Record<string, string> | null>(null);
  return <form className="generated-form" onSubmit={e => { e.preventDefault(); setSaved(Object.fromEntries([...new FormData(e.currentTarget)].map(([key, value]) => [key, String(value)]))); }}>
    {data.fields.map(field => <div className="form-field" key={field.name}><Label htmlFor={`${id}-${field.name}`}>{field.label}{field.required && ' *'}</Label>
      {field.kind === 'textarea' ? <Textarea id={`${id}-${field.name}`} name={field.name} required={field.required} placeholder={field.label} /> : <Input id={`${id}-${field.name}`} name={field.name} type={field.kind} required={field.required} placeholder={field.label} />}</div>)}
    <div className="form-actions"><Button type="submit">{data.submit}<ArrowUpRight size={14} /></Button><span>Alleen in deze browsersessie</span></div>
    {saved && <Alert role="status"><CheckCheck /><AlertDescription><strong>In deze sessie bewaard</strong><dl>{Object.entries(saved).map(([key, value]) => <div key={key}><dt>{data.fields.find(f => f.name === key)?.label}</dt><dd>{value || '—'}</dd></div>)}</dl></AlertDescription></Alert>}
  </form>;
}

function PricingView({ data }: { data: Extract<Content, { component: 'Pricing' }> }) {
  const [selected, setSelected] = useState<string | null>(null);
  return <div><div className="pricing-grid">{data.plans.map((plan, i) => <Card key={i} className={selected === plan.name ? 'chosen-plan' : ''}><CardHeader><CardTitle>{plan.name}</CardTitle><p className="plan-price">{plan.price}</p></CardHeader><CardContent><ul>{plan.features.map((feature, j) => <li key={j}><Check size={14} />{feature}</li>)}</ul><Button variant={selected === plan.name ? 'default' : 'outline'} onClick={() => setSelected(plan.name)}>{selected === plan.name ? 'Geselecteerd' : `Kies ${plan.name}`}</Button></CardContent></Card>)}</div>{selected && <p className="local-notice" role="status">{selected} geselecteerd als voorbeeld. Er is geen abonnement afgesloten.</p>}</div>;
}

function ContentView({ content, onChange }: { content: Content; onChange: (content: Content) => void }) {
  const id = useId();
  switch (content.component) {
    case 'Metrics': return <div className="metrics-grid">{content.items.map((item, i) => <div className="metric" key={i}><span>{item.label}</span><strong>{item.value}</strong><small>{item.detail}</small></div>)}</div>;
    case 'DataTable': return <TableView data={content} />;
    case 'BarChart': {
      const max = Math.max(...content.items.map(item => item.value), 1);
      return <div className="bar-chart" role="img" aria-label={content.items.map(item => `${item.label}: ${item.value}`).join(', ')}>{content.items.map((item, i) => <div className="chart-row" key={i}><span>{item.label}</span><Progress aria-label={item.label} value={item.value / max * 100} /><strong>{new Intl.NumberFormat('nl-NL').format(item.value)}</strong></div>)}</div>;
    }
    case 'Tasks': {
      const done = content.items.filter(item => item.done).length;
      return <div className="task-list"><div className="task-progress"><span>{done} van {content.items.length} afgerond</span><Progress aria-label="Voortgang taken" value={done / content.items.length * 100} /></div>{content.items.map((item, i) => <div className="task-row" key={i}><Checkbox id={`${id}-${i}`} checked={item.done} onCheckedChange={checked => onChange({ ...content, items: content.items.map((task, index) => index === i ? { ...task, done: checked === true } : task) })} /><Label htmlFor={`${id}-${i}`} className={item.done ? 'task-done' : ''}>{item.label}</Label></div>)}</div>;
    }
    case 'Settings': return <div className="settings-list">{content.items.map((item, i) => <React.Fragment key={i}>{i > 0 && <Separator />}<div className="setting-row"><div><Label htmlFor={`${id}-${i}`}>{item.label}</Label><p>{item.description}</p></div><Switch id={`${id}-${i}`} checked={item.enabled} onCheckedChange={enabled => onChange({ ...content, items: content.items.map((setting, index) => index === i ? { ...setting, enabled } : setting) })} /></div></React.Fragment>)}</div>;
    case 'Form': return <LocalForm data={content} />;
    case 'Pricing': return <PricingView data={content} />;
    case 'Summary': return <p className="summary-text">{content.text}</p>;
    default: return <Alert><AlertDescription>Onbekend componenttype</AlertDescription></Alert>;
  }
}

export function UIRenderer({ spec, wireframe, onChange }: { spec: Spec; wireframe: boolean; onChange: (spec: Spec) => void }) {
  return <div className={`ui-spec ${spec.layout === 'grid' ? 'ui-grid' : ''}`} data-testid="ui-spec">
    {spec.blocks.map(block => <BlockBoundary key={block.id}><Card className={`ui-block ${wireframe ? 'wireframe-block' : ''}`} data-component={block.content.component}>
      <CardHeader><div className="block-heading"><CardTitle>{block.title}</CardTitle><Badge variant="outline">{block.source === 'demo' ? 'Voorbeelddata' : block.source === 'provided' ? 'Aangeleverde data' : 'Uit je vraag'}</Badge></div></CardHeader>
      <CardContent>{wireframe ? <div className="wireframe" aria-label={`Wireframe ${block.content.component}`}><span>{block.content.component}</span><div className={`wireframe-shapes shape-${block.content.component}`}><i /><i /><i /></div></div> : <ContentView content={block.content} onChange={content => onChange({ ...spec, blocks: spec.blocks.map(item => item.id === block.id ? { ...item, content } : item) })} />}</CardContent>
    </Card></BlockBoundary>)}
  </div>;
}
