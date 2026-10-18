import React, { useEffect, useId, useRef, useState } from 'react';
import { ArrowDown, ArrowUpRight, ArrowLeft, ArrowRight, Bell, Check, ChevronRight, Clock, File, GripVertical, Image, Layers, Mail, MoreHorizontal, Pause, Play, Plus, Search, ShieldCheck, Star, Trash2, Upload, User, X } from 'lucide-react';
import { motion, Reorder } from 'framer-motion';
import { useBlock, numeric, text, label, Props } from './bridge';
import { chartColor, chartLabelColor } from './palette';

export function Button({ children, onClick, primary = false, ...props }: any) {
  return <button type="button" className={primary ? 'primary' : ''} onClick={onClick} {...props}>{children}</button>;
}
export const Empty = ({ children = 'No items yet' }: any) => <div className="acre-empty">{children}</div>;
export const Pill = ({ children, status }: any) => <span className="acre-pill" data-status={status}>{children}</span>;
export const Avatar = ({ name = '' }: any) => <span className="acre-avatar">{String(name).split(' ').map(w => w[0]).slice(0, 2).join('')}</span>;
export const Progress = ({ value = 0 }: any) => <div className="acre-progress" role="progressbar" aria-valuenow={Math.round(value)} aria-valuemin={0} aria-valuemax={100}><i style={{ width: `${Math.min(100, Math.max(0, value))}%` }} /></div>;
export const Field = ({ title, children }: any) => <label className="field"><span>{title}</span>{children}</label>;

function Chart({ type, p }: { type: string; p: Props }) {
  const uid = useId().replace(/:/g, '');
  const [hot, setHot] = useState<number | null>(null);
  const [seriesIndex, setSeriesIndex] = useState(0);
  const series = p.series || [];
  const selected = series[seriesIndex] || {};
  const vals = (p.values || selected.data || selected.values || []).map(numeric);
  const labels = p.labels || p.categories || [];
  const title = p.title || 'Overview';
  const dataColour = chartColor;
  let plot: React.ReactNode;
  if (type === 'donut_chart') {
    const segs = p.segments || [];
    const total = segs.reduce((sum: number, s: Props) => sum + numeric(s.value), 0);
    let offset = 0;
    plot = <div className="acre-row acre-wrap"><svg viewBox="0 0 160 160" width="160" height="160" role="img" aria-label={title}>
      <circle cx="80" cy="80" r="57" fill="none" stroke="var(--surface-3)" strokeWidth="16" />
      {segs.map((s: Props, i: number) => { const size = total ? Math.max(0, numeric(s.value)) / total * 100 : 0; const before = offset; offset += size; return <circle key={i} cx="80" cy="80" r="57" fill="none" stroke={dataColour(i)} strokeWidth={hot === i ? 20 : 16} pathLength="100" strokeDasharray={`${Math.max(0, size - 1.5)} ${100 - Math.max(0, size - 1.5)}`} strokeDashoffset={-before} transform="rotate(-90 80 80)" onPointerEnter={() => setHot(i)} onPointerLeave={() => setHot(null)}><title>{s.label}: {s.value}</title></circle>; })}
      <text x="80" y="78" textAnchor="middle" fill="var(--ink)" fontSize="23" fontWeight="500">{text(hot === null ? total : segs[hot]?.value)}</text><text x="80" y="97" textAnchor="middle" fill="var(--ink-4)" fontSize="10">{hot === null ? 'Total' : segs[hot]?.label}</text>
    </svg><div className="acre-grow acre-stack">{segs.map((s: Props, i: number) => <div className="acre-row acre-between" key={i} onPointerEnter={() => setHot(i)} onPointerLeave={() => setHot(null)}><span className="acre-row"><i style={{ width: 7, height: 7, borderRadius: 2, background: dataColour(i) }} />{s.label}</span><small>{s.value}</small></div>)}</div></div>;
  } else if (type === 'heatmap_chart') {
    const matrix = p.matrix_data || p.data || [];
    const max = Math.max(1, ...matrix.flat().map(numeric));
    plot = <div className="acre-table-wrap"><table className="acre-table"><thead><tr><th />{(p.x_labels || []).map((x: string, i: number) => <th key={i}>{x}</th>)}</tr></thead><tbody>{matrix.map((r: any[], i: number) => <tr key={i}><th>{p.y_labels?.[i]}</th>{r.map((v, j) => <td key={j} title={`${p.y_labels?.[i]} ${p.x_labels?.[j]}: ${v}`} style={{ background: `color-mix(in srgb,var(--heat) calc(8% + ${Math.max(0, Math.min(1, numeric(v) / max))} * var(--heat-range)),var(--board))`, color: 'var(--ink)', textAlign: 'center', border: '3px solid var(--surface)', borderRadius: 7 }}>{v}</td>)}</tr>)}</tbody></table></div>;
  } else if (type === 'treemap_chart') {
    const cats = p.categories || [];
    const tiles: {c: Props; index: number; x: number; y: number; w: number; h: number}[] = [];
    // Partition along the longest edge; every tile retains its share of area.
    const partition = (items: {c: Props; index: number; value: number}[], x: number, y: number, w: number, h: number) => {
      if (!items.length) return;
      if (items.length === 1) { tiles.push({...items[0], x, y, w, h}); return; }
      const total = items.reduce((n, t) => n + t.value, 0);
      let cut = 1, sum = items[0].value;
      while (cut < items.length - 1 && Math.abs(sum + items[cut].value - total / 2) < Math.abs(sum - total / 2)) sum += items[cut++].value;
      const ratio = sum / total;
      if (w >= h) { partition(items.slice(0, cut), x, y, w * ratio, h); partition(items.slice(cut), x + w * ratio, y, w * (1 - ratio), h); }
      else { partition(items.slice(0, cut), x, y, w, h * ratio); partition(items.slice(cut), x, y + h * ratio, w, h * (1 - ratio)); }
    };
    partition(cats.map((c: Props, index: number) => ({c, index, value: Math.max(0, numeric(c.value))})).filter(t => t.value > 0), 0, 0, 360, 200);
    plot = tiles.length ? <div className="acre-treemap" role="img" aria-label={title}>{tiles.map(({c, index, x, y, w, h}) => <div key={index} data-small={h < 55} title={`${c.name}: ${c.value}`} style={{left:`${x / 360 * 100}%`,top:`${y / 2}%`,width:`${w / 360 * 100}%`,height:`${h / 2}%`,background:dataColour(index),color:chartLabelColor(index)}}><span>{c.name}</span><b>{c.value}</b></div>)}</div> : <Empty>No chart data</Empty>;
  } else if (type === 'funnel_chart') {
    const stages = p.stages || [];
    const max = Math.max(1, ...stages.map((s: Props) => numeric(s.count ?? s.value)));
    plot = <div className="acre-stack">{stages.map((s: Props, i: number) => <div key={i}><div className="acre-row acre-between"><small>{s.name || s.label}</small><span>{text(s.count ?? s.value)}</span></div><div style={{ height: 18, margin: '7px 0 0', width: `${Math.max(3, numeric(s.count ?? s.value) / max * 100)}%`, background: dataColour(i), borderRadius: 5 }} /><small>{s.conversion_pct || ''}</small></div>)}</div>;
  } else if (type === 'radar_chart') {
    const cats = p.categories || [];
    const max = Math.max(100, ...series.flatMap((s: Props) => s.values || []).map(numeric));
    const point = (i: number, v: number) => { const a = (i / cats.length * 2 * Math.PI) - Math.PI / 2; return `${180 + Math.cos(a) * v},${112 + Math.sin(a) * v}`; };
    plot = <svg viewBox="0 0 360 240" className="acre-chart" role="img" aria-label={title}>{[.25, .5, .75, 1].map(r => <polygon key={r} points={cats.map((_: any, i: number) => point(i, r * 78)).join(' ')} className="grid-line" fill="none" />)}{cats.map((s: string, i: number) => { const [x, y] = point(i, 100).split(','); return <text key={i} x={x} y={y} textAnchor="middle">{s}</text>; })}{series.map((s: Props, i: number) => <polygon key={i} points={(s.values || []).map((v: number, j: number) => point(j, v / max * 78)).join(' ')} stroke={dataColour(i)} fill={dataColour(i)} fillOpacity=".08" strokeWidth="1.5"><title>{s.name}</title></polygon>)}</svg>;
  } else if (type === 'scatter_plot') {
    const points = p.points || [];
    const xmin = Math.min(0, ...points.map((t: Props) => numeric(t.x))), xmax = Math.max(1, ...points.map((t: Props) => numeric(t.x)));
    const ymin = Math.min(...points.map((t: Props) => numeric(t.y))), ymax = Math.max(1, ...points.map((t: Props) => numeric(t.y)));
    plot = <svg viewBox="0 0 360 210" className="acre-chart" role="img" aria-label={title}>{[0, 1, 2, 3].map(i => <line key={i} x1="32" x2="340" y1={25 + i * 48} y2={25 + i * 48} className="grid-line" />)}{points.map((pt: Props, i: number) => <circle key={i} cx={32 + (numeric(pt.x) - xmin) / Math.max(1, xmax - xmin) * 305} cy={165 - (numeric(pt.y) - ymin) / Math.max(1, ymax - ymin) * 135} r="5" fill={dataColour(0)} className="data-point"><title>{pt.label}: {pt.x}, {pt.y}</title></circle>)}<text x="180" y="198" textAnchor="middle">{p.x_label}</text><text x="9" y="95" transform="rotate(-90 9 95)" textAnchor="middle">{p.y_label}</text></svg>;
  } else {
    const min = Math.min(0, ...vals), max = Math.max(1, ...vals);
    const xy = vals.map((v: number, i: number) => [20 + i * 320 / Math.max(1, vals.length - 1), 160 - (v - min) / Math.max(1, max - min) * 125]);
    const line = xy.map(([x, y]: number[], i: number) => `${i === 0 ? 'M' : 'L'}${x},${y}`).join(' ');
    plot = vals.length ? <div style={{ position: 'relative' }}><svg viewBox="0 0 360 205" className="acre-chart" role="img" aria-label={title}>
      <defs><linearGradient id={`area-${uid}`} x1="0" x2="0" y1="0" y2="1"><stop stopColor={dataColour(seriesIndex)} stopOpacity=".25" /><stop offset="1" stopColor={dataColour(seriesIndex)} stopOpacity="0" /></linearGradient></defs>
      {[0, 1, 2, 3].map(i => <line key={i} x1="20" x2="340" y1={35 + i * 42} y2={35 + i * 42} className="grid-line" />)}
      {type === 'area_chart' && <path d={`${line} L340,166 L20,166 Z`} fill={`url(#area-${uid})`} />}
      <path d={line} fill="none" stroke={dataColour(seriesIndex)} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      {xy.map(([x, y]: number[], i: number) => <g key={i} onPointerEnter={() => setHot(i)} onPointerLeave={() => setHot(null)}><rect x={x - 15} y="20" width="30" height="150" fill="transparent" /><circle cx={x} cy={y} r={hot === i ? 4 : 2.5} fill={dataColour(seriesIndex)} className="data-point"><title>{labels[i]}: {vals[i]}</title></circle></g>)}
      {labels.filter((_: any, i: number) => i === 0 || i === labels.length - 1 || i === Math.floor(labels.length / 2)).map((v: any, j: number) => <text key={j} x={[20, 180, 340][j]} y="192" textAnchor={j === 0 ? 'start' : 'end'}>{text(v)}</text>)}
    </svg>{hot !== null && <div className="acre-tooltip" style={{ left: `${Math.min(75, hot / Math.max(1, vals.length - 1) * 90)}%`, top: 0 }}>{labels[hot]} · {vals[hot]}</div>}</div> : <Empty>No chart data</Empty>;
  }
  return <div className="acre-stack"><div className="acre-row acre-between"><h4>{title}</h4>{series.length > 1 && type !== 'radar_chart' && <select aria-label="Data series" style={{ width: 'auto' }} value={seriesIndex} onChange={e => setSeriesIndex(Number(e.target.value))}>{series.map((s: Props, i: number) => <option key={i} value={i}>{s.name}</option>)}</select>}</div>{plot}</div>;
}

function Table({ kind }: { kind: string }) {
  const { p, patch, action } = useBlock();
  const [sort, setSort] = useState({ column: '', direction: 'asc' });
  const rows = p.rows || p.cohorts || p.resources || p.entries || p.logs || [];
  const cols = p.columns || (rows[0] ? Object.keys(rows[0]).filter(k => k !== 'id').map(k => ({ key: k, label: k.replaceAll('_', ' ') })) : []);
  const isPermission = kind === 'permissions_matrix';
  const field = isPermission ? 'resources' : 'rows';
  const update = (i: number, key: string, value: any) => patch({ [field]: rows.map((r: Props, j: number) => j === i ? { ...r, [key]: value } : r) });
  return <div className="acre-stack">{p.title && <h4>{p.title}</h4>}<div className="acre-table-wrap"><table className="acre-table"><thead><tr>{cols.map((c: Props, i: number) => <th key={i}><button onClick={() => { const direction = sort.column === c.key && sort.direction === 'asc' ? 'desc' : 'asc'; setSort({ column: c.key, direction }); if (kind === 'data_table') action('sort', { column: c.key, direction }); else { const copy = [...rows].sort((a, b) => String(a[c.key] ?? '').localeCompare(String(b[c.key] ?? ''), undefined, { numeric: true }) * (direction === 'asc' ? 1 : -1)); patch({ [kind === 'cohort_table' ? 'cohorts' : field]: copy }); } }}>{c.label || c.key}{sort.column === c.key && <ArrowDown size={11} style={{ transform: sort.direction === 'desc' ? 'rotate(180deg)' : '' }} />}</button></th>)}</tr></thead><tbody>{rows.map((r: Props, i: number) => <tr key={r.id || i}>{cols.map((c: Props, j: number) => <td key={j} style={kind === 'cohort_table' && /^m\d/.test(c.key) && r[c.key] != null ? { background: `color-mix(in srgb,var(--heat) calc(8% + ${Math.max(0, Math.min(1, numeric(r[c.key]) / 100))} * var(--heat-range)),var(--board))`, color: 'var(--ink)' } : undefined}>
    {isPermission && typeof r[c.key] === 'boolean' ? <input type="checkbox" aria-label={`${r.resource}: ${c.label}`} checked={r[c.key]} onChange={e => update(i, c.key, e.target.checked)} /> : kind === 'inline_editable_table' && c.editable ? <input aria-label={`${r.id}: ${c.label}`} defaultValue={text(r[c.key])} onBlur={e => update(i, c.key, typeof r[c.key] === 'number' ? Number(e.target.value) : e.target.value)} style={{ minWidth: 100 }} /> : text(r[c.key])}
  </td>)}</tr>)}</tbody></table>{!rows.length && <Empty />}</div>{p.total_hours != null && <small>{p.total_hours} hours recorded</small>}</div>;
}

function Calendar() {
  const { p, patch } = useBlock();
  const stamp = Date.parse(`1 ${p.month || ''}`);
  const date = Number.isNaN(stamp) ? new Date() : new Date(stamp);
  const count = new Date(date.getFullYear(), date.getMonth() + 1, 0).getDate();
  const offset = (new Date(date.getFullYear(), date.getMonth(), 1).getDay() + 6) % 7;
  return <div className="acre-stack"><div className="acre-row acre-between"><h4>{p.month}</h4><small>{p.events_count || 0} events</small></div><div className="acre-calendar">{['M', 'T', 'W', 'T', 'F', 'S', 'S'].map((d, i) => <small key={i}>{d}</small>)}{Array.from({ length: offset }, (_, i) => <span key={`blank-${i}`} />)}{Array.from({ length: count }, (_, i) => <button key={i} aria-pressed={p.active_day === i + 1} onClick={() => patch({ active_day: i + 1 })}>{i + 1}</button>)}</div></div>;
}

function Stopwatch() {
  const { p, patch } = useBlock();
  const [elapsed, setElapsed] = useState(p.elapsed_ms || 0);
  const current = useRef(elapsed); current.current = elapsed;
  useEffect(() => { setElapsed(p.elapsed_ms || 0); }, [p.elapsed_ms]);
  useEffect(() => { if (!p.is_running) return; const start = performance.now() - current.current; const id = setInterval(() => setElapsed(performance.now() - start), 80); return () => clearInterval(id); }, [p.is_running]);
  const time = (ms: number) => `${String(Math.floor(ms / 60000)).padStart(2, '0')}:${String(Math.floor(ms / 1000) % 60).padStart(2, '0')}.${String(Math.floor(ms / 10) % 100).padStart(2, '0')}`;
  return <div className="acre-stack"><small>{p.title}</small><div className="acre-value" style={{ textAlign: 'center', padding: '24px 0' }}>{time(elapsed)}</div><div className="acre-row" style={{ justifyContent: 'center' }}><Button primary onClick={() => patch({ is_running: !p.is_running, elapsed_ms: elapsed })}>{p.is_running ? <Pause size={14} /> : <Play size={14} />}{p.is_running ? 'Pause' : 'Start'}</Button><Button onClick={() => patch({ laps: [...(p.laps || []), elapsed] })} disabled={!elapsed}>Lap</Button><Button onClick={() => { setElapsed(0); patch({ elapsed_ms: 0, is_running: false, laps: [] }); }}>Reset</Button></div><ol className="acre-list">{(p.laps || []).map((v: number, i: number) => <li key={i} className="acre-row acre-between"><small>Lap {i + 1}</small>{time(v)}</li>)}</ol></div>;
}

function UploadField() {
  const { p, patch } = useBlock();
  const [over, setOver] = useState(false), [error, setError] = useState('');
  const attach = (files: FileList | File[] | null) => {
    const accepted: Props[] = []; const rejected: string[] = [];
    for (const f of Array.from(files || [])) {
      if (f.size > (p.max_size_mb || 50) * 1024 * 1024) { rejected.push(`${f.name} exceeds ${p.max_size_mb || 50} MB`); continue; }
      if (p.allowed_extensions?.length && !p.allowed_extensions.some((ext: string) => f.name.toLowerCase().endsWith(ext.toLowerCase()))) { rejected.push(`${f.name}: unsupported file type`); continue; }
      accepted.push({ name: f.name, size: f.size, type: f.type, status: 'attached' });
    }
    setError(rejected.join('. '));
    if (accepted.length) patch({ files: [...(p.files || []), ...accepted] });
  };
  return <div className="acre-stack"><div className="acre-upload" data-over={over} onDragOver={e => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={e => { e.preventDefault(); setOver(false); attach(e.dataTransfer.files); }}><Upload size={24} strokeWidth={1.5} /><h4>{p.label || 'Drop files here'}</h4><small>Choose files · up to {p.max_size_mb || 50} MB</small><input type="file" aria-label={p.label || 'Choose files'} multiple accept={p.allowed_extensions?.join(',')} onChange={e => attach(e.target.files)} /></div>{error && <span role="alert" className="acre-negative">{error}</span>}{(p.files || []).map((f: Props, i: number) => <div className="acre-row acre-between" key={i}><span className="acre-row"><File size={14} />{f.name}</span><small>Attached locally</small><Button aria-label={`Remove ${f.name}`} onClick={() => patch({ files: p.files.filter((_: any, j: number) => i !== j) })}><X size={12} /></Button></div>)}</div>;
}

function Choices({ kind }: { kind: string }) {
  const { p, patch } = useBlock();
  const opts = p.options || p.available_options || p.items || [];
  if (kind === 'combobox_autocomplete') return <SearchOptions />;
  return <div className="acre-stack"><small>{p.title || p.label}</small>{opts.map((o: any, i: number) => {
    const value = o.id ?? o.value ?? o;
    const checked = kind === 'multi_select' ? (p.selected_values || []).includes(value) : kind === 'checkbox_group' ? !!o.checked : p.selected_id === value;
    return <label className="acre-row acre-surface" key={i} style={{ cursor: 'pointer', padding: 12 }}><input type={kind === 'radio_group' ? 'radio' : 'checkbox'} name={`choice-${p.title || p.label}`} checked={checked} onChange={e => {
      if (kind === 'radio_group') patch({ selected_id: value });
      else if (kind === 'multi_select') patch({ selected_values: e.target.checked ? [...(p.selected_values || []), value] : (p.selected_values || []).filter((v: any) => v !== value) });
      else patch({ options: opts.map((v: any, j: number) => i === j ? { ...v, checked: e.target.checked } : v) });
    }} /><span className="acre-grow"><span>{label(o)}</span>{o.description && <small style={{ display: 'block' }}>{o.description}</small>}</span>{checked && <Check size={12} />}</label>;
  })}</div>;
}

function SearchOptions() {
  const { p, patch } = useBlock();
  const [q, setQ] = useState('');
  const items = (p.items || []).filter((o: Props) => `${o.label} ${o.subtext}`.toLowerCase().includes(q.toLowerCase()));
  return <div className="acre-stack"><Field title={p.label}><input placeholder={p.placeholder} value={q} onChange={e => setQ(e.target.value)} /></Field><div role="listbox" aria-label={p.label}>{items.map((o: Props, i: number) => <button key={i} role="option" aria-selected={p.selected_id === o.id} onClick={() => { patch({ selected_id: o.id }); setQ(o.label); }} className="acre-row acre-between" style={{ display: 'flex', width: '100%', borderRadius: 12, marginBottom: 4 }}><span style={{ textAlign: 'left' }}>{o.label}<small style={{ display: 'block' }}>{o.subtext}</small></span>{p.selected_id === o.id && <Check size={14} />}</button>)}</div></div>;
}

function RecordList({ kind }: { kind: string }) {
  const { p, patch, action } = useBlock();
  const fields: Record<string, string> = { timeline_card: 'events', calendar_day_view: 'slots', transaction_list: 'transactions', file_list: 'files', contact_list: 'contacts', activity_feed: 'activities', audit_log: 'logs', approval_queue: 'requests', comment_thread: 'comments', search_results: 'results', action_menu: 'actions', command_palette: 'recent_commands', user_account_menu: 'menu_items' };
  const field = fields[kind];
  const [q, setQ] = useState('');
  const [draft, setDraft] = useState('');
  const [selected, setSelected] = useState(-1);
  const items = (p[field] || []).filter((o: Props) => !q || JSON.stringify(o).toLowerCase().includes(q.toLowerCase()));
  const search = ['command_palette', 'search_results', 'contact_list'].includes(kind);
  return <div className="acre-stack">{(p.title || p.day_label || p.user_name) && <h4>{p.title || p.day_label || p.user_name}</h4>}{p.user_email && <small>{p.user_email}</small>}{search && <div className="acre-row"><Search size={16} /><input aria-label="Search" placeholder={p.placeholder || p.query || 'Search'} value={q} onChange={e => setQ(e.target.value)} /></div>}
    <ul className="acre-list">{items.map((o: Props, i: number) => <li key={o.id || i}><div className="acre-row">
      {kind === 'contact_list' || kind === 'comment_thread' ? <Avatar name={o.name || o.author} /> : kind === 'file_list' ? <File size={16} color="var(--ink-4)" /> : kind === 'calendar_day_view' ? <small style={{ minWidth: 35 }}>{o.time}</small> : <span style={{ width: 6, height: 6, borderRadius: '50%', background: selected === i ? 'var(--ok)' : 'var(--ink-5)', flexShrink: 0 }} />}
      <div className="acre-grow"><h4>{o.title || o.name || o.merchant || o.requester || o.author || o.label || [o.actor || o.user, o.action, o.target || o.resource].filter(Boolean).join(' ')}</h4><small>{o.description || o.snippet || o.message || o.body || o.role || o.type || o.timestamp || o.time || o.date || o.category || o.shortcut || o.size || ''}</small>{o.email && <small style={{ display: 'block' }}>{o.email}</small>}</div>
      {o.amount && <span style={{ fontSize: 12, whiteSpace: 'nowrap' }}>{o.amount}</span>}{o.duration && <Pill>{o.duration}</Pill>}
      {kind === 'approval_queue' && (o.status === 'pending' ? <div className="acre-row"><Button aria-label={`Approve ${o.requester}`} onClick={() => patch({ requests: p.requests.map((r: Props) => r.id === o.id ? { ...r, status: 'approved' } : r) })}><Check size={13} /></Button><Button aria-label={`Reject ${o.requester}`} onClick={() => patch({ requests: p.requests.map((r: Props) => r.id === o.id ? { ...r, status: 'rejected' } : r) })}><X size={13} /></Button></div> : <Pill status={o.status === 'approved' ? 'success' : 'danger'}>{o.status}</Pill>)}
      {kind === 'file_list' && <Button aria-label={`Remove ${o.name}`} onClick={() => patch({ files: p.files.filter((f: Props) => f.name !== o.name) })}><X size={12} /></Button>}
      {kind === 'comment_thread' && <Button aria-label={`Like comment by ${o.author}`} onClick={() => patch({ comments: p.comments.map((c: Props) => c.id === o.id ? { ...c, likes: (c.likes || 0) + 1 } : c) })}>♡ {o.likes}</Button>}
      {['action_menu', 'command_palette', 'user_account_menu'].includes(kind) && <Button aria-label={`Select ${o.label || o.title}`} onClick={() => { setSelected(i); patch({ selected_command: o.id || o.title || o.label }); }}>{selected === i ? <Check size={13} /> : <ChevronRight size={13} />}</Button>}
    </div></li>)}</ul>{!items.length && <Empty />}{kind === 'comment_thread' && <form className="acre-row" onSubmit={e => { e.preventDefault(); if (draft.trim()) { patch({ comments: [...(p.comments || []), { id: `comment_${Date.now()}`, author: 'You', message: draft.trim(), timestamp: 'Just now', likes: 0 }] }); setDraft(''); } }}><input aria-label="Write a comment" placeholder="Write a comment…" value={draft} onChange={e => setDraft(e.target.value)} /><button type="submit" aria-label="Post comment"><ArrowUpRight size={15} /></button></form>}</div>;
}

function Forms({ kind }: { kind: string }) {
  const { p, patch } = useBlock();
  const [done, setDone] = useState(false);
  const fields = p.fields || [];
  return <form className="acre-stack" onSubmit={e => { e.preventDefault(); setDone(true); patch({ submitted: true }); }}><h4>{p.title}</h4>{kind === 'wizard_form' && <><Progress value={(p.current_step || 1) / (p.total_steps || 3) * 100} /><small>{p.step_title || `Step ${p.current_step} of ${p.total_steps}`}</small></>}{fields.map((f: Props, i: number) => <Field title={f.label || f.name} key={i}>{f.type === 'textarea' ? <textarea value={f.value || ''} onChange={e => patch({ fields: fields.map((v: Props, j: number) => i === j ? { ...v, value: e.target.value } : v) })} /> : f.type === 'select' && f.options ? <select value={f.value || ''} onChange={e => patch({ fields: fields.map((v: Props, j: number) => i === j ? { ...v, value: e.target.value } : v) })}>{f.options.map((o: any, j: number) => <option key={j} value={o.value || o}>{label(o)}</option>)}</select> : <input type={['email', 'number', 'date', 'password'].includes(f.type) ? f.type : 'text'} required={f.required} value={f.value || ''} onChange={e => patch({ fields: fields.map((v: Props, j: number) => i === j ? { ...v, value: e.target.value } : v) })} />}</Field>)}{kind === 'wizard_form' ? <div className="acre-row acre-between"><Button disabled={(p.current_step || 1) <= 1} onClick={() => patch({ current_step: (p.current_step || 1) - 1 })}><ArrowLeft size={13} />Back</Button><Button primary onClick={() => { const step = p.current_step || 1; if (step < p.total_steps) patch({ current_step: step + 1 }); else { setDone(true); patch({ submitted: true }); } }}>{p.current_step >= p.total_steps ? 'Finish' : 'Continue'}<ArrowRight size={13} /></Button></div> : <button type="submit" className="primary">{p.submit_label || 'Submit'}</button>}{done && <small role="status" className="acre-positive">{p.success_message || 'Saved to this scene'}</small>}</form>;
}

function Kanban() {
  const { p, patch } = useBlock();
  const [drag, setDrag] = useState<{ column: string; card: string } | null>(null);
  const move = (from: string, card: string, to: string) => { if (from === to) return; const value = p.columns.find((c: Props) => c.id === from)?.cards.find((c: Props) => c.id === card); if (!value) return; patch({ columns: p.columns.map((c: Props) => ({ ...c, cards: c.id === from ? c.cards.filter((k: Props) => k.id !== card) : c.id === to ? [...c.cards, value] : c.cards })) }); };
  return <div className="acre-stack"><h4>{p.title}</h4><div className="acre-grid">{(p.columns || []).map((col: Props, i: number) => <div key={col.id} onDragOver={e => e.preventDefault()} onDrop={() => { if (drag) move(drag.column, drag.card, col.id); setDrag(null); }}><div className="acre-row acre-between" style={{ marginBottom: 12 }}><small>{col.title}</small><Pill>{col.cards.length}</Pill></div><div className="acre-stack">{col.cards.map((c: Props) => <div className="acre-surface acre-stack" key={c.id} draggable onDragStart={() => setDrag({ column: col.id, card: c.id })} onDragEnd={() => setDrag(null)}><h4>{c.title}</h4><div className="acre-row acre-between"><Pill>{c.tag}</Pill><Button aria-label={`Move ${c.title} to next column`} disabled={i === p.columns.length - 1} onClick={() => move(col.id, c.id, p.columns[i + 1].id)}><ArrowRight size={12} /></Button></div></div>)}</div></div>)}</div></div>;
}

// Every remaining registry ID has a deliberate layout. No JSON/debug card is used
// as a substitute for a component. Related controls share the same primitives.
export function DesignedComponent({ kind }: { kind: string }) {
  const { p, patch, action, node } = useBlock();
  const [local, setLocal] = useState('');
  const unique = useId();
  if (['line_chart', 'area_chart', 'donut_chart', 'scatter_plot', 'heatmap_chart', 'radar_chart', 'treemap_chart', 'funnel_chart'].includes(kind)) return <Chart type={kind} p={p} />;
  if (['data_table', 'cohort_table', 'pivot_table', 'inline_editable_table', 'permissions_matrix', 'time_tracking_sheet'].includes(kind)) return <Table kind={kind} />;
  if (['multi_select', 'checkbox_group', 'radio_group', 'combobox_autocomplete'].includes(kind)) return <Choices kind={kind} />;
  if (['timeline_card', 'calendar_day_view', 'transaction_list', 'file_list', 'contact_list', 'activity_feed', 'audit_log', 'approval_queue', 'comment_thread', 'search_results', 'action_menu', 'command_palette', 'user_account_menu'].includes(kind)) return <RecordList kind={kind} />;
  if (['form_container', 'wizard_form'].includes(kind)) return <Forms kind={kind} />;
  if (kind === 'calendar_month_view') return <Calendar />;
  if (kind === 'stopwatch') return <Stopwatch />;
  if (kind === 'file_upload') return <UploadField />;
  if (kind === 'kanban_board') return <Kanban />;
  if (['kpi_card', 'comparison_card'].includes(kind)) return <div className="acre-stack"><small>{p.metric || p.metric_name}</small><div className="acre-value">{text(p.value ?? p.current_value)}</div><div className="acre-row"><Pill status={(p.trend === 'down' || String(p.delta || p.delta_value).startsWith('-')) ? 'danger' : 'success'}><ArrowUpRight size={11} />{p.delta || p.delta_value}</Pill><small>{p.period || `${p.current_period || 'Current'} vs ${p.prior_period || 'previous'} · ${p.prior_value || ''}`}</small></div></div>;
  if (kind === 'metric_trend_grid') return <div className="acre-grid">{(p.metrics || []).map((m: Props, i: number) => <div className="acre-surface acre-stack" key={i}><small>{m.title}</small><div className="acre-value" style={{ fontSize: 26 }}>{m.value}</div><small className={m.is_positive ? 'acre-positive' : 'acre-negative'}>{m.change}</small><svg viewBox="0 0 160 35" aria-label={m.title} role="img"><polyline fill="none" stroke={chartColor(i)} strokeWidth="1.5" points={(m.points || []).map((v: number, j: number) => `${j * 160 / Math.max(1, m.points.length - 1)},${32 - v / Math.max(1, ...m.points) * 28}`).join(' ')} /></svg></div>)}</div>;
  if (kind === 'text_block') return <p style={{ textAlign: p.align || 'left', fontSize: { small: 12, base: 14, large: 18 }[p.size] || 14, lineHeight: 1.8, color: 'var(--ink-2)' }}>{p.content}</p>;
  if (kind === 'rich_text') return <Markdown source={p.markdown || ''} />;
  if (kind === 'heading_card') return <div className="acre-stack">{p.badge && <span><Pill>{p.badge}</Pill></span>}<h3 style={{ fontSize: 26, fontWeight: 500, letterSpacing: '-.045em' }}>{p.title}</h3><small>{p.subtitle}</small></div>;
  if (kind === 'info_card' || kind === 'callout_card') return <div className="acre-stack" role={kind === 'callout_card' ? 'status' : undefined}>{!p.dismissed && <><div className="acre-row acre-between"><span className="acre-row"><ShieldCheck size={17} /><h4>{p.title}</h4></span>{p.dismissible && <Button aria-label="Dismiss" onClick={() => patch({ dismissed: true })}><X size={13} /></Button>}</div><p style={{ color: 'var(--ink-3)' }}>{p.message || p.description}</p>{p.action_label && <Button onClick={() => patch({ expanded: !p.expanded })}>{p.action_label}<ArrowUpRight size={12} /></Button>}{p.expanded && <small>{p.detail || p.description}</small>}</>}</div>;
  if (kind === 'key_value_details') return <div className="acre-stack"><h4>{p.title}</h4><dl className="acre-list">{(p.entries || []).map((e: Props, i: number) => <div className="acre-row acre-between" style={{ padding: '10px 0', borderBottom: '1px solid var(--border)' }} key={i}><dt className="acre-muted">{e.label || e.key}</dt><dd style={{ margin: 0, textAlign: 'right' }}>{text(e.value)}</dd></div>)}</dl></div>;
  if (kind === 'progress_indicator' || kind === 'gauge_card') { const percent = kind === 'progress_indicator' ? numeric(p.percent) : (numeric(p.value) - numeric(p.min_val)) / Math.max(1, numeric(p.max_val) - numeric(p.min_val)) * 100; return <div className="acre-stack"><small>{p.label || p.title}</small><div className="acre-value">{kind === 'progress_indicator' ? `${p.percent}%` : p.value}<small> {p.unit}</small></div><Progress value={percent} /><small>{p.status_text || `${p.min_val} – ${p.max_val}`}</small>{kind === 'gauge_card' && <input type="range" aria-label={p.title} min={p.min_val} max={p.max_val} value={p.value} onChange={e => patch({ value: Number(e.target.value) })} />}</div>; }
  if (['multiline_input', 'notes_editor', 'markdown_editor', 'code_editor'].includes(kind)) { const field = kind === 'notes_editor' ? 'body' : kind === 'markdown_editor' ? 'content' : kind === 'code_editor' ? 'code' : 'value'; return <div className="acre-stack"><Field title={p.label || p.title}><textarea aria-label={p.label || p.title} className={kind === 'code_editor' ? 'acre-code' : ''} rows={p.rows || 6} placeholder={p.placeholder} readOnly={p.read_only} value={p[field] || ''} onChange={e => patch({ [field]: e.target.value })} /></Field>{kind === 'markdown_editor' && <Markdown source={p.content || ''} />}{kind === 'notes_editor' && <small>Changes saved to this scene</small>}</div>; }
  if (['number_input', 'date_picker', 'time_picker'].includes(kind)) return <Field title={p.label}><div className="acre-row"><input type={kind === 'number_input' ? 'number' : kind === 'date_picker' ? 'date' : 'time'} min={p.min ?? p.min_date} max={p.max ?? p.max_date} step={p.step} value={p.value ?? ''} onChange={e => patch({ value: kind === 'number_input' ? Number(e.target.value) : e.target.value })} />{p.unit && <small>{p.unit}</small>}</div></Field>;
  if (kind === 'date_range_picker') return <div className="acre-stack"><div className="acre-row"><Field title="From"><input type="date" value={p.start_date || ''} max={p.end_date || undefined} onChange={e => patch({ start_date: e.target.value, selected_preset: 'Custom' })} /></Field><Field title="To"><input type="date" value={p.end_date || ''} min={p.start_date || undefined} onChange={e => patch({ end_date: e.target.value, selected_preset: 'Custom' })} /></Field></div><div className="acre-row acre-wrap">{(p.presets || []).map((s: string) => <Button key={s} primary={p.selected_preset === s} onClick={() => { const end = new Date(), start = new Date(end); if (s.includes('7')) start.setDate(end.getDate() - 6); else if (s.includes('30')) start.setDate(end.getDate() - 29); else if (s.includes('Month')) start.setDate(1); else if (s.includes('Year')) { start.setMonth(0); start.setDate(1); } const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; patch({ selected_preset: s, start_date: iso(start), end_date: iso(end) }); }}>{s}</Button>)}</div></div>;
  if (kind === 'calendar_event_card' || kind === 'reminder_card') return <div className="acre-stack"><div className="acre-row"><Clock size={17} /><Pill>{p.date}</Pill></div><h3>{p.title}</h3><div className="acre-value" style={{ fontSize: 30 }}>{p.time}</div><small>{p.location || p.parent_event}</small>{p.attendees && <div className="acre-row">{p.attendees.map((name: string) => <Avatar key={name} name={name} />)}<small>{p.attendees.join(', ')}</small></div>}</div>;
  if (kind === 'schedule_agenda_overview') return <div className="acre-stack"><small>{p.date}</small><div className="acre-grid">{[['Meetings', p.meetings_count], ['Tasks', p.tasks_count], ['Focus hours', p.focus_hours]].map(([s, v]) => <div key={s} className="acre-stack"><div className="acre-value" style={{ fontSize: 30 }}>{v}</div><small>{s}</small></div>)}</div></div>;
  if (kind === 'stepper_card') return <div className="acre-stack">{(p.steps || []).map((s: any, i: number) => <div className="acre-step" key={i} data-current={i + 1 === p.current_step}><span>{i + 1 < p.current_step ? <Check size={12} /> : i + 1}</span><div><h4>{label(s)}</h4><small>{s.description}</small></div></div>)}<div className="acre-row acre-between"><Button disabled={p.current_step <= 1} onClick={() => patch({ current_step: p.current_step - 1 })}>Back</Button><Button primary disabled={p.current_step >= p.steps.length} onClick={() => patch({ current_step: p.current_step + 1 })}>Continue<ArrowRight size={12} /></Button></div></div>;
  if (kind === 'product_card') return <div className="acre-stack">{p.image_url ? <img src={p.image_url} alt={p.name} style={{ width: '100%', height: 150, objectFit: 'cover', borderRadius: 16 }} /> : <div className="acre-icon-slab"><Layers size={32} strokeWidth={1} /></div>}<h3>{p.name}</h3><div className="acre-row acre-between"><div className="acre-value" style={{ fontSize: 28 }}>{p.price}</div><small>★ {p.rating}</small></div><Button primary disabled={!p.in_stock} onClick={() => { action('add_to_cart'); setLocal('Added to cart'); }}>{local || (p.in_stock ? 'Add to cart' : 'Out of stock')}<Plus size={13} /></Button></div>;
  if (kind === 'shopping_cart') return <div className="acre-stack"><ul className="acre-list">{(p.items || []).map((item: Props, i: number) => <li className="acre-row acre-between" key={i}><div className="acre-grow"><h4>{item.name}</h4><small>{item.price}</small></div><Button aria-label={`Decrease ${item.name}`} onClick={() => action('edit_quantity', { itemId: item.id, delta: -1 })}>−</Button><span>{item.quantity}</span><Button aria-label={`Increase ${item.name}`} onClick={() => action('edit_quantity', { itemId: item.id, delta: 1 })}>+</Button></li>)}</ul><div className="acre-row acre-between"><small>Subtotal</small><span>{p.subtotal}</span></div><div className="acre-row acre-between"><small>Tax</small><span>{p.tax}</span></div><div className="acre-divider" /><div className="acre-row acre-between"><h4>Total</h4><h3>{p.total}</h3></div></div>;
  if (kind === 'pricing_comparison') return <div className="acre-grid">{(p.tiers || []).map((t: Props, i: number) => <div key={i} className="acre-surface acre-stack" style={{ border: t.is_featured ? '1px solid var(--brand)' : '1px solid transparent' }}><div className="acre-row acre-between"><h4>{t.name}</h4>{t.is_featured && <Pill>Popular</Pill>}</div><div className="acre-value" style={{ fontSize: 25 }}>{t.price}</div>{t.features.map((f: string) => <small key={f} className="acre-row"><Check size={12} />{f}</small>)}<Button primary={t.is_featured} onClick={() => patch({ selected_tier: t.name })}>{p.selected_tier === t.name ? 'Selected' : 'Choose plan'}</Button></div>)}</div>;
  if (kind === 'product_comparison') return <div className="acre-table-wrap"><table className="acre-table"><thead><tr><th>Feature</th>{(p.products || []).map((t: Props) => <th key={t.id}>{t.name}<br />{t.price}</th>)}</tr></thead><tbody>{(p.features || []).map((f: Props, i: number) => <tr key={i}><td>{f.name}</td>{p.products.map((prod: Props) => <td key={prod.id}>{text(f[prod.id])}</td>)}</tr>)}</tbody></table></div>;
  if (kind === 'invoice_preview') return <div className="acre-stack"><div className="acre-row acre-between"><h3>Invoice</h3><small>{p.invoice_number}</small></div><div><h4>{p.client_name}</h4><small>Due {p.due_date}</small></div><ul className="acre-list">{(p.items || []).map((i: Props, j: number) => <li className="acre-row acre-between" key={j}><span className="acre-grow">{i.description}<small style={{ display: 'block' }}>{i.hours} × {i.rate}</small></span><span>{i.amount}</span></li>)}</ul><div className="acre-row acre-between"><small>Total</small><h3>{p.total}</h3></div></div>;
  if (kind === 'confirmation_dialog') return <div className="acre-stack"><div className="acre-row"><Trash2 size={18} /><h3>{p.title}</h3></div><p style={{ color: 'var(--ink-3)' }}>{p.message}</p><div className="acre-row" style={{ justifyContent: 'end' }}><Button onClick={() => patch({ confirmed: false, dismissed: true })}>{p.cancel_label}</Button><Button className={p.is_danger && !p.confirmed ? "danger" : "primary"} onClick={() => patch({ confirmed: true })}>{p.confirmed ? <Check size={13} /> : null}{p.confirmed ? 'Confirmed' : p.confirm_label}</Button></div></div>;
  if (kind === 'profile_card') return <div className="acre-stack"><div className="acre-row"><Avatar name={p.name} /><div><h3>{p.name}</h3><small>{p.role}</small></div></div><div className="acre-divider" /><span className="acre-row"><Mail size={14} /><span style={{ color: 'var(--ink-3)' }}>{p.email}</span></span><span><Pill status="success"><span className="status-dot" />{p.status}</Pill></span></div>;
  if (kind === 'status_monitor') return <div className="acre-stack"><div className="acre-row acre-between"><Pill status={p.overall_status}><span className="status-dot" />{p.overall_status}</Pill><small>{p.uptime} uptime</small></div><ul className="acre-list">{(p.services || []).map((s: Props, i: number) => <li key={i} className="acre-row acre-between"><span>{s.name}</span><small className="acre-positive">{s.latency} · {s.status}</small></li>)}</ul></div>;
  if (kind === 'document_preview') return <div className="acre-stack"><div className="acre-icon-slab"><File size={32} strokeWidth={1} /></div><h3>{p.title}</h3><small>{p.author} · {p.pages} pages</small><p style={{ color: 'var(--ink-3)' }}>{p.snippet}</p></div>;
  if (kind === 'filter_bar') return <div className="acre-stack"><input aria-label="Filter search" placeholder="Search…" value={p.search_query || ''} onChange={e => patch({ search_query: e.target.value })} /><div className="acre-row acre-wrap">{(p.categories || []).map((c: string) => <Button key={c} primary={p.active_category === c} onClick={() => patch({ active_category: c })}>{c}</Button>)}</div></div>;
  if (kind === 'top_navigation') return <div className="acre-stack"><div className="acre-row acre-between"><div><small>{(p.breadcrumbs || []).map((b: Props) => b.label).join(' / ')}</small><h3>{p.page_title}</h3></div><Avatar name={p.user_name} /></div><div className="acre-row"><Search size={15} /><input aria-label="Navigation search" placeholder={p.search_placeholder} value={p.search_query || ''} onChange={e => patch({ search_query: e.target.value })} /><Button aria-label="Notifications" onClick={() => patch({ notifications_open: !p.notifications_open })}><Bell size={15} />{p.notifications_count}</Button></div>{p.notifications_open && <small>{p.notifications_count} notifications</small>}</div>;
  if (kind === 'resizable_grid') return <div className="acre-grid" style={{ gridTemplateColumns: `repeat(${Math.min(4, p.columns || 2)}, minmax(0,1fr))` }}>{(p.panels || []).map((panel: Props, i: number) => <div className="acre-surface acre-stack" key={i} style={{ gridColumn: `span ${Math.min(p.columns || 2, panel.col_span || 1)}`, resize: 'horizontal', overflow: 'auto', minWidth: 80 }}><div className="acre-row acre-between"><h4>{panel.title}</h4><GripVertical size={13} /></div><small>Drag the lower corner to resize</small><div className="acre-progress"><i style={{ width: `${35 + i * 18}%` }} /></div></div>)}</div>;
  if (kind === 'image_gallery') return <div className="acre-stack"><h4>{p.title}</h4><div className="acre-gallery">{(p.images || []).map((im: Props, i: number) => <figure key={i}><button aria-label={`Select ${im.caption}`} className="ghost" onClick={() => patch({ selected_index: i })} style={{ padding: 0, borderRadius: 16, outline: p.selected_index === i ? '2px solid var(--brand)' : undefined }}><img src={im.url} alt={im.caption || ''} loading="lazy" /></button><figcaption>{im.caption}</figcaption></figure>)}</div></div>;
  if (kind === 'audio_player' || kind === 'video_player') return <div className="acre-stack"><h4>{p.title}</h4><small>{p.artist || p.resolution}</small>{p.source_url || p.src ? (kind === 'audio_player' ? <audio controls src={p.source_url || p.src} onPlay={() => patch({ is_playing: true })} onPause={() => patch({ is_playing: false })} /> : <video controls src={p.source_url || p.src} onPlay={() => patch({ is_playing: true })} onPause={() => patch({ is_playing: false })} />) : <div className="acre-surface acre-stack"><div className="acre-row acre-between"><Play size={20} /><small>{p.duration || `${Math.floor((p.duration_seconds || 0) / 60)}:${String((p.duration_seconds || 0) % 60).padStart(2, '0')}`}</small></div><small>Add a source URL to play media</small><input type="url" aria-label="Media source URL" placeholder="https://…" onBlur={e => { if (e.target.value) patch({ source_url: e.target.value }); }} /></div>}</div>;
  if (kind === 'color_picker') return <div className="acre-stack"><small>{p.label}</small><div className="acre-row"><input type="color" aria-label={p.label} value={p.selected_color} onChange={e => patch({ selected_color: e.target.value })} style={{ width: 48, height: 48, border: 0, borderRadius: 14, background: 'transparent' }} /><span>{p.selected_color}</span></div><div className="acre-row acre-wrap">{(p.palette_presets || []).map((c: string) => <button key={c} aria-label={`Choose ${c}`} aria-pressed={p.selected_color === c} onClick={() => patch({ selected_color: c })} style={{ width: 30, height: 30, padding: 0, background: c, borderRadius: 10, outline: p.selected_color === c ? '2px solid var(--ink-4)' : undefined, outlineOffset: 3 }}>{p.selected_color === c && <Check size={13} color="white" />}</button>)}</div></div>;
  if (kind === 'rating_input') return <div className="acre-stack"><small>{p.label}</small><div className="acre-row">{Array.from({ length: p.max_stars || 5 }, (_, i) => <button key={i} className="ghost" aria-label={`Rate ${i + 1} stars`} onClick={e => { const box = e.currentTarget.getBoundingClientRect(); patch({ value: p.allow_half && e.clientX - box.left < box.width / 2 ? i + .5 : i + 1 }); }}><Star size={25} strokeWidth={1.25} fill={p.value >= i + 1 ? 'var(--warning)' : p.value > i ? 'color-mix(in srgb,var(--warning) 45%,transparent)' : 'transparent'} /></button>)}</div><small>{p.value} / {p.max_stars} · {p.review_count} reviews</small></div>;
  if (kind === 'bulk_action_toolbar') return p.is_visible === false ? <Empty>No selection</Empty> : <div className="acre-row acre-wrap acre-surface"><Pill>{p.selected_count} selected</Pill>{(p.actions || []).map((a: Props) => <Button key={a.id} onClick={() => patch({ last_action: a.id })}>{a.label}{p.last_action === a.id && <Check size={11} />}</Button>)}</div>;
  if (kind === 'api_key_manager') return <div className="acre-stack"><h4>{p.title}</h4><ul className="acre-list">{(p.keys || []).map((k: Props, i: number) => <li key={i} className="acre-stack"><div className="acre-row acre-between"><h4>{k.name}</h4><small>{k.scopes}</small></div><code className="acre-code">{k.prefix}</code><small>Created {k.created} · Last used {k.last_used}</small></li>)}</ul></div>;
  if (kind === 'feature_flag_manager') return <div className="acre-stack"><h4>{p.title}</h4><ul className="acre-list">{(p.flags || []).map((f: Props, i: number) => <li key={i}><label className="acre-row acre-between"><div className="acre-grow"><h4>{f.name}</h4><small>{f.description || f.environment}</small></div><input type="checkbox" role="switch" aria-label={f.name} checked={!!f.enabled} onChange={e => patch({ flags: p.flags.map((v: Props, j: number) => i === j ? { ...v, enabled: e.target.checked } : v) })} /></label></li>)}</ul></div>;
  return <Empty>Component unavailable: {node.component_id}</Empty>;
}

function Markdown({ source }: { source: string }) {
  const inline = (value: string) => value.split(/(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))/g).map((part, i) => {
    if (part.startsWith('**')) return <strong key={i} style={{fontWeight:550,color:'var(--ink)'}}>{part.slice(2,-2)}</strong>;
    if (part.startsWith('`')) return <code key={i}>{part.slice(1,-1)}</code>;
    const link = part.match(/^\[([^\]]+)\]\(([^)]+)\)$/);
    if (link) return /^(https?:\/\/|mailto:|#|\/)/i.test(link[2]) ? <a key={i} href={link[2]} style={{textDecoration:'underline',textUnderlineOffset:3}}>{link[1]}</a> : <span key={i}>{link[1]}</span>;
    return part;
  });
  return <div className="acre-stack">{String(source).split('\n').map((line, i) => line.startsWith('#') ? <h3 key={i}>{inline(line.replace(/^#+\s*/, ''))}</h3> : <p key={i} style={{ color: 'var(--ink-3)', lineHeight: 1.7 }}>{inline(line.replace(/^- /,'• '))}</p>)}</div>;
}
