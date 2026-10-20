// Data plumbing and explicit application adaptations live here. MCP snapshots
// remain unchanged. Failing replacements stop upstream drift silently
// turning a source integration into an approximation.
export const sourceBlocks = ['checklist', 'faq-accordion', 'fold-dropdown', 'label-input', 'tab-bar', 'tree-view', 'collapsing-sidebar', 'world-clock', 'segment-timer', 'range', 'tag-input', 'liq-arrange', 'billing-card', 'stacked-bars', 'resizable-panels', 'toast-stack'];

export function integrate(code, id) {
  if (!sourceBlocks.includes(id)) return code;
  const replace = (from, to) => {
    if (!code.includes(from)) throw new Error(`Bencho ${id}: integration anchor missing: ${from.slice(0, 65)}`);
    code = code.replace(from, to);
  };
  const inject = s => {
    const fn = /export function \w+\([\s\S]*?\) \{/;
    const match = code.match(fn);
    if (!match) throw new Error(`Bencho ${id}: exported component missing`);
    replace(match[0], match[0] + '\n  const { p: acre, patch: acrePatch, node: acreNode } = useBlock();\n' + s + '\n');
  };
  code = 'import { useBlock, useField, numeric, hash } from "../../bridge";\n' + code;
  if (id === 'checklist') {
    inject('const MAX = Math.max(100, (acre.items || []).length + 1);');
    replace('const [items, setItems] = useState(() =>\n    TASKS.map((text) => ({ text, done: false })));', `const [items, setItems] = useField('items', (v = []) => v.map((t, i) => ({ ...t, id: t.id ?? String(i), text: t.title ?? t.text ?? '', done: !!t.completed })), v => v.map((t, i) => ({ ...t, id: t.id ?? ('item_' + Date.now() + '_' + i), title: t.text, completed: t.done })));`);
    replace('if (!fell) return;', 'return; // ACRE tasks persist; the showcase reset must never erase user data.');
    replace('drift={DRIFT[i]}', 'drift={DRIFT[i % DRIFT.length]}');
    replace('const id = window.setTimeout(', 'const id = window.setTimeout('); // anchor for upstream reset documentation
  }
  if (id === 'faq-accordion') {
    code = code.replace('type CSSProperties, useState', 'type CSSProperties, useId, useState');
    inject(`const ITEMS = (acre.items || []).map(t => ({q: t.title || t.question || '', a: String(t.content || t.answer || '')}));
  single = !acre.allow_multiple;
  const answerId = useId().replace(/:/g, '');`);
    replace('const [open, setOpen] = useState<number[]>([0]);', `const [open, setOpen] = useField<number[]>(single ? 'active_index' : 'active_indices', v => Array.isArray(v) ? v : v >= 0 ? [v] : [] , v => single ? (v[0] ?? -1) : v);`);
    code = code.replaceAll('fqa-a-${i}', 'fqa-a-${answerId}-${i}');
  }
  if (id === 'fold-dropdown') {
    inject(`const OPTIONS = (acre.options || []).map((o, i) => ({label: typeof o === 'string' ? o : o.label, Icon: [ArrowUp, ChartNoAxesColumnIncreasing, Bookmark, ArrowDown][i % 4]}));
  const W = 320, BOX_W = 292;
  const N = OPTIONS.length;
  const H = 2 * ((Math.max(0, N - 1)) * ROW + ROW / 2 + PAD) + 24;
  const ANCHOR_TOP = H / 2 - ROW / 2;`);
    replace('const [sel, setSel] = useState(0);', `const [sel, setSel] = useField('selected_value', v => Math.max(0, (acre.options || []).findIndex(o => (typeof o === 'string' ? o : o.value) === v)), i => {const o = acre.options[i]; return typeof o === 'string' ? o : o.value;});`);
    code = code.replaceAll('fdd-${hot}', 'fdd-${acreNode.id}-${hot}').replaceAll('fdd-${sel}', 'fdd-${acreNode.id}-${sel}');
    replace('id={`fdd-${i}`}', 'id={`fdd-${useBlock().node.id}-${i}`}');
    replace('aria-label="Sort by"', 'aria-label={acre.label || "Select an option"}');
    replace('<span>{label}</span>', '<span className="fdd-label" title={label}>{label}</span>');
  }
  if (id === 'label-input') {
    inject('');
    replace('const label = secret ? "Password" : "Email";', 'const label = acre.label || (secret ? "Password" : "Email");');
    replace('const [value, setValue] = useState("");', 'const [value, setValue] = useField("value", v => String(v ?? ""));');
    replace('type={secret && !show ? "password" : secret ? "text" : "email"}', 'type={secret && !show ? "password" : (acre.type || "text")}');
  }
  if (id === 'tab-bar') {
    inject(`const source = acre.tabs || acre.options || [];
  const TABS = source.map((t, i) => ({label: typeof t === 'string' ? t : t.label, Icon: [House, Search, Inbox, Bookmark][i % 4]}));`);
    replace('const [on, setOn] = useState(0);', `const [on, setOn] = useField(acre.tabs ? 'active_tab_id' : 'selected_id', v => Math.max(0, source.findIndex(t => (t.id ?? t) === v)), i => source[i]?.id ?? source[i]);`);
  }
  if (id === 'tree-view') {
    inject(`const convert = n => ({ name: n.name, ...(n.children ? { kids: n.children.map(convert) } : {}) });
  const TREE = {name: acre.root_name || 'Files', kids: (acre.nodes || []).map(convert)};
  const H = count(TREE) * ROW + PAD * 2;`);
    replace('new Set(["Project", "Project/Components"])', `new Set([TREE.name, ...(acre.nodes || []).filter(n => n.is_expanded).map(n => TREE.name + '/' + n.name)])`);
    replace('const [picked, setPicked] = useState("Project/Components/Button.tsx");', 'const [picked, setPicked] = useField("selected_path", v => v || "");');
  }
  if (id === 'collapsing-sidebar') {
    replace('<GradientAvatar seed={WORKSPACE} size={34} radius={0} colors={family(ORB_HUE)} />', '<span style={{display:"block",width:34,height:34,background:"var(--brand)"}} />');
    inject(`const NAV = (acre.items || []).map((n, i) => ({ label: n.label, Icon: [House, Folder, Inbox, Calendar, Settings][i % 5], count: n.badge }));
  const WORKSPACE = acre.brand_name || 'ACRE';`);
    replace('const [open, setOpen] = useState(true);', 'const [open, setOpen] = useField("collapsed", v => !v, v => !v);');
    replace('const [active, setActive] = useState(0);', `const [active, setActive] = useField('active_id', v => Math.max(0, (acre.items || []).findIndex(n => v ? n.id === v : n.active)), i => acre.items[i]?.id);`);
  }
  if (id === 'world-clock') {
    inject('');
    replace('const me = localCity();\n    return [me, ...OTHERS.filter((c) => c.tz !== me.tz)].slice(0, 4);', `return (acre.clocks || []).map(c => ({name: c.city, tz: c.timezone}));`);
  }
  if (id === 'segment-timer') {
    inject('start = acre.duration_minutes ?? acre.work_minutes ?? ((acre.total_seconds || 1500) / 60);');
    replace('const [left, setLeft] = useState(start * 60000);', 'const [left, setLeft] = useState((acre.remaining_seconds ?? start * 60) * 1000);');
    replace('const [running, setRunning] = useState(false);', 'const [running, setRunning] = useState(!!acre.is_running);');
    replace('setRunning(false);\n    setMins(start);\n    setLeft(start * 60000);', 'setMins(start);\n    setLeft((acre.remaining_seconds ?? start * 60) * 1000);');
    replace('window.setTimeout(() => refill.current(), 1400);', 'acrePatch({is_running: false, remaining_seconds: 0});');
    replace('setRunning(false);\n    sweepTo(mins);', 'setRunning(false);\n    sweepTo(mins);\n    acrePatch({is_running:false, remaining_seconds:mins * 60});');
    // Persist only semantic state transitions, never a network request per animation frame.
    replace('const run = left / 60000;', `const didMount = useRef(false);
  useEffect(() => {
    if (!didMount.current) { didMount.current = true; return; }
    acrePatch({ is_running: running, remaining_seconds: Math.ceil(left / 1000), total_seconds: mins * 60, duration_minutes: mins });
  }, [running, mins]);
  useEffect(() => { setRunning(!!acre.is_running); }, [acre.is_running]);
  const run = left / 60000;`);
  }
  if (id === 'range') {
    inject(`const MIN = acre.min_val ?? 0, MAX = acre.max_val ?? 300;
  const GAP = Math.min(acre.step || 1, MAX - MIN);
  const clamp = v => Math.min(MAX, Math.max(MIN, v));
  const toP = v => (v - MIN) / Math.max(1, MAX - MIN);
  const money = v => (acre.unit || '') + Number(v.toFixed(2));`);
    replace('const step = [1, 5, 10].includes(stepIn) ? stepIn : 10;', 'const step = Math.max(0.001, acre.step || stepIn);');
    replace('const [lo, setLo] = useState(60);', 'const [lo, setLo] = useField("current_min", v => v ?? MIN);');
    replace('const [hi, setHi] = useState(200);', 'const [hi, setHi] = useField("current_max", v => v ?? MAX);');
  }
  if (id === 'tag-input') {
    inject('max = acre.max_tags || 8;');
    replace('const [tags, setTags] = useState<Tag[]>(() => START.map(make));', 'const [tags, setTags] = useField("tags", (v = []) => v.map(text => ({text, id: hash(text)})), v => v.map(t => t.text));');
  }
  if (id === 'liq-arrange') {
    code = code.replace('animate, motion,', 'animate, motion, motionValue,');
    inject(`const seed = useRef(acre.items || []);
  const PEOPLE = seed.current.map((t, i) => ({ id: t.id || String(i), name: (acre.items || []).find(n => n.id === t.id)?.text || t.text || t.title || '', here: false, tint: 'var(--surface-3)' }));`);
    replace('useState<number[]>([0, 1, 2, 3])', 'useState<number[]>(() => PEOPLE.map((_, i) => i))');
    replace('const ys = useMemo(() => [y0, y1, y2, y3], [y0, y1, y2, y3]);', 'const ys = useMemo(() => PEOPLE.map((_, i) => motionValue(i * step)), [PEOPLE.length]);');
    replace('setHeld(null);\n    vel.set(0);', `setHeld(null);
    acrePatch({items: order.map(i => (acre.items || []).find(t => t.id === seed.current[i].id) || seed.current[i])});
    vel.set(0);`);
    replace('"--step": `${step}px`,', 'height: PEOPLE.length * step, "--step": `${step}px`,');
    replace('className="arr-row"', `className="arr-row"
              tabIndex={0}
              role="button"
              aria-label={p.name + ', position ' + (order.indexOf(i) + 1) + '. Use arrow keys to reorder.'}
              onKeyDown={e => {
                if (e.key !== 'ArrowUp' && e.key !== 'ArrowDown') return;
                e.preventDefault();
                const at = order.indexOf(i), to = Math.max(0, Math.min(order.length - 1, at + (e.key === 'ArrowDown' ? 1 : -1)));
                const next = order.filter(n => n !== i); next.splice(to, 0, i); setOrder(next);
                acrePatch({items:next.map(n => (acre.items || []).find(t => t.id === seed.current[n].id) || seed.current[n])});
              }}`);
  }
  if (id === 'billing-card') {
    code = 'import { chartColor } from "../../palette";\n' + code;
    inject(`spent = acre.spent ?? numeric(acre.total_expense);
  const LIMIT = Math.max(acre.allocated || spent || 1, 1);
  const cats = acre.categories || [{name: 'Spent', amount: spent, percentage: 100}];
  const sumCats = cats.reduce((sum, c) => sum + numeric(c.amount), 0);
  const W = 340, H = Math.max(306, 186 + cats.length * 34);
  const LINES = cats.map((c, i) => ({ label: c.name, share: sumCats ? numeric(c.amount) / sumCats : 0, color: chartColor(i) }));
  const money = v => new Intl.NumberFormat('en', {style:'currency', currency: acre.currency || 'EUR', maximumFractionDigits:2}).format(v);`);
    replace('3 days left in cycle', '{acre.budget_name || acre.title || "Expenses"}');
    replace('const used = Math.max(0, Math.min(LIMIT, spent));', 'const used = Math.max(0, spent);');
    replace('<i>of {money(LIMIT)}</i>', '<i>{acre.allocated != null ? "of " + money(LIMIT) : cats.length + " categories"}</i>');
    replace('{Math.round((used / LIMIT) * 100)}%', '{acre.allocated != null ? Math.round((used / LIMIT) * 100) + "%" : "Total"}');
    replace('(amts[i] / LIMIT) * 100', '(amts[i] / Math.max(LIMIT, used, 1)) * 100');
  }
  if (id === 'stacked-bars') {
    inject(`bars = Math.max(1, (acre.values || acre.categories || []).length);
  const CATS = [acre.series_name || 'Value'];`);
    replace('const n = Math.max(2, Math.round(bars));', 'const n = Math.max(1, Math.round(bars));');
    replace('const data = useMemo(() => makeBars(mode, n), [mode, n]);', `const data = (acre.values || []).map((v, i) => ({vals: [numeric(v)], esc: 0, label: String(acre.categories?.[i] ?? i + 1), short: String(acre.categories?.[i] ?? i + 1)}));`);
    replace('const maxT = Math.max(...totals);', 'const maxT = Math.max(1, ...totals);');
    replace('const maxE = Math.max(...data.map((b) => b.esc));', 'const maxE = Math.max(1, ...data.map((b) => b.esc));');
    replace('esc: Math.max(3, (b.esc / maxE) * (BH - LIFT - 2))', 'esc: b.esc > 0 ? Math.max(3, (b.esc / maxE) * (BH - LIFT - 2)) : 0');
    replace('<div className="stb-title">Traffic</div>', '<div className="stb-title">{acre.title || "Overview"}</div>');
    replace('<div className="stb-sub">Last {n} {mode === "Day" ? "days" : "weeks"}</div>', '<div className="stb-sub">{n} categories</div>');
    replace('<div className="stb-seg-ctl" data-mode={mode} role="tablist">', '<div className="stb-seg-ctl" data-mode={mode} role="tablist" hidden>');
    replace('<span className="stb-unit">visits</span>', '<span className="stb-unit">{acre.unit || "total"}</span>');
  }
  if (id === 'resizable-panels') {
    inject('const SOLO = Math.max(MIN, Math.min(W - MIN, (acre.split_ratio ?? .5) * (W - LINE)));');
    replace('const settle = (s: Side, to: number) => {', 'const settle = (s: Side, to: number) => {\n    if (s === "start") acrePatch({split_ratio: to / (W - LINE)});');
    // Pane is a child with the same bridge. Keep geometric keys for its skeleton.
    code = code.replace('function Pane({ name, width }: { name: string; width: MotionValue<number> }) {', `function Pane({ name, width }: { name: string; width: MotionValue<number> }) {
  const {p: acre} = useBlock();
  const title = name === 'Sidebar' ? acre.left_title : name === 'Content' ? acre.right_title : name;`);
    replace('<b className="rzp-title">{name}</b>', '<b className="rzp-title" title={title || name}>{title || name}</b>');
  }
  if (id === 'toast-stack') {
    inject('const SHOWN = Math.max(1, (acre.notifications || []).length);');
    const start = code.indexOf('  const [stack, setStack]');
    const end = code.indexOf('  const [leaving', start);
    code = code.slice(0, start) + `  const [stack, setStack] = useField('notifications', (v = []) => v.map(t => ({...t, kind: t.kind || 'info', body: t.time || t.message || ''})), v => v);\n` + code.slice(end);
    const ds = code.indexOf('  const dismiss =');
    const de = code.indexOf('  const retry =', ds);
    if(ds < 0 || de < 0) throw new Error('toast dismiss anchor missing');
    code = code.slice(0, ds) + `  const dismiss = (id) => { setStack(s => s.filter(t => t.id !== id)); };\n` + code.slice(de);
  }
  return code;
}
