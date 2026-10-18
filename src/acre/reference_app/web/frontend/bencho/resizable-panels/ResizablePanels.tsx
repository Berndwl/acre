import { type CSSProperties, type KeyboardEvent, type PointerEvent, useEffect, useRef, useState } from "react";
import { animate, motion, type MotionValue, useMotionValue, useMotionValueEvent, useTransform } from "framer-motion";

/* ══ Resizable panels ═════════════════════════════════════
   Two panes or three side by side — Sidebar, Content and, with
   three, Details — and a divider between each pair. Drag a divider and the two panes
   either side of it trade width; each pane reads out its own.

   ── TWO NUMBERS ARE THE LAYOUT ──────────────────────────
   The sidebar's width and the details' width. Content is what
   is left, so the three always add up to the frame and nothing
   can overflow it. Both are motion values: a drag writes them
   straight, a release or a key springs them, and the readouts
   are read off the same values, so the number never lags the
   edge it describes.

   ── THE EDGES RESIST, THEN GIVE ─────────────────────────
   No pane goes under MIN. Dragged past it, a side pane follows
   the finger at a third of the speed — it is being squeezed —
   and its words fade as it narrows. Let go there and it springs
   back to MIN; pull it past SHUT, or flick it shut, and it
   collapses to nothing. Its divider stays, so it can be dragged
   back out. Content never collapses: it is what the panes are
   for.

   ── A SEPARATOR, FOR THE KEYBOARD TOO ───────────────────
   Each divider is a focusable `role="separator"` with its values.
   Arrows move it 16px (64 with Shift), Home and End go to the
   limits, Enter folds the side pane away and back, and Escape in
   the middle of a drag puts it back where it was taken from.

   ── THE DRAG IS IN THE FRAME'S OWN PIXELS ───────────────
   The wall draws blocks scaled, so the pointer's travel is
   divided by the drawn scale before it moves anything — the
   divider stays under the finger at any size. */

const W = 300;
const H = 180;
const LINE = 1;
const MIN = 72;
const SHUT = 40;
const STEP = 16;
const BIG = 64;
const SIDE = 88;
/* with two panes the sidebar opens wider: there is no details pane
   to share the room with */
const SOLO = 128;
const SPRING = { type: "spring", stiffness: 380, damping: 34 } as const;

type Side = "start" | "end";

const LINES: Record<string, number[]> = {
  Sidebar: [72, 56, 64],
  Content: [92, 80, 86, 54],
  Details: [70, 88, 60],
};

function Pane({ name, width }: { name: string; width: MotionValue<number> }) {
  /* the readout is written straight to its node, not through state:
     the width can change while the parent is rendering (content is
     derived), and a setState then is a React warning, and a render
     per frame of a drag besides */
  const readout = useRef<HTMLSpanElement>(null);
  useMotionValueEvent(width, "change", (v) => {
    if (readout.current) readout.current.textContent = `${Math.round(v)} px`;
  });
  /* the words leave as the pane is squeezed under its minimum */
  const fade = useTransform(width, [SHUT, MIN], [0, 1]);
  return (
    <motion.div className="rzp-pane" style={{ width, flex: "none" }} data-name={name}>
      <motion.div className="rzp-in" style={{ opacity: fade }}>
        <b className="rzp-title">{name}</b>
        <span ref={readout} className="rzp-px">{Math.round(width.get())} px</span>
        <div className="rzp-lines" aria-hidden>
          {LINES[name].map((w, i) => <i key={i} style={{ width: `${w}%` }} />)}
        </div>
      </motion.div>
    </motion.div>
  );
}

export function ResizablePanels({ corner = 20, panels = 2 }: { corner?: number; panels?: 2 | 3 }) {
  const three = panels === 3;
  const start = useMotionValue(three ? SIDE : SOLO);
  /* two panes is three with the details folded to nothing and its
     divider gone, so the arithmetic is the same either way */
  const end = useMotionValue(three ? SIDE : 0);
  const room = useMotionValue(W - LINE * (panels - 1));
  const mid = useTransform(() => room.get() - start.get() - end.get());
  const frame = useRef<HTMLDivElement>(null);
  const drag = useRef<{ side: Side; x0: number; w0: number; scale: number; last: number; t: number; v: number } | null>(null);
  const kept = useRef<Record<Side, number>>({ start: three ? SIDE : SOLO, end: SIDE });
  /* the Panels knob starts the layout again from its own defaults */
  useEffect(() => {
    room.set(W - LINE * (panels - 1));
    start.set(three ? SIDE : SOLO);
    end.set(three ? SIDE : 0);
    kept.current = { start: three ? SIDE : SOLO, end: SIDE };
  }, [panels]); // eslint-disable-line react-hooks/exhaustive-deps
  const [live, setLive] = useState<Side | null>(null);
  const [, bump] = useState(0);

  const mv = (s: Side) => (s === "start" ? start : end);
  const other = (s: Side) => (s === "start" ? end : start);
  /* the most a side pane can take: what leaves content its minimum */
  const most = (s: Side) => room.get() - MIN - other(s).get();

  const settle = (s: Side, to: number) => {
    if (to >= MIN) kept.current[s] = to;
    animate(mv(s), to, SPRING);
    bump((n) => n + 1);
  };

  /* raw finger width → drawn width: free inside the limits, a third
     of the travel below MIN */
  const give = (s: Side, raw: number) => {
    const top = most(s);
    if (raw > top) return top;
    if (raw >= MIN) return raw;
    return Math.max(0, MIN - (MIN - raw) / 3);
  };

  const down = (s: Side) => (e: PointerEvent<HTMLDivElement>) => {
    if (e.button !== 0) return;
    const el = frame.current;
    const scale = el ? el.getBoundingClientRect().width / el.offsetWidth || 1 : 1;
    try { e.currentTarget.setPointerCapture(e.pointerId); } catch { /* scripted pointers */ }
    mv(s).stop();
    drag.current = { side: s, x0: e.clientX, w0: mv(s).get(), scale, last: mv(s).get(), t: performance.now(), v: 0 };
    setLive(s);
  };

  const move = (e: PointerEvent<HTMLDivElement>) => {
    const d = drag.current;
    if (!d) return;
    const dx = (e.clientX - d.x0) / d.scale;
    /* the sidebar grows to the right, the details to the left */
    const raw = d.w0 + (d.side === "start" ? dx : -dx);
    const w = give(d.side, raw);
    const now = performance.now();
    const dt = Math.max(1, now - d.t);
    d.v = d.v * 0.4 + ((raw - d.last) / dt) * 1000 * 0.6;
    d.last = raw;
    d.t = now;
    mv(d.side).set(w);
  };

  const up = (e: PointerEvent<HTMLDivElement>) => {
    const d = drag.current;
    if (!d) return;
    drag.current = null;
    setLive(null);
    try { e.currentTarget.releasePointerCapture(e.pointerId); } catch { /* never captured */ }
    const w = mv(d.side).get();
    /* a flick toward shut closes it from anywhere near the edge */
    const flick = d.v < -700 && w < MIN + 24;
    if (d.last < SHUT || flick) settle(d.side, 0);
    else if (w < MIN) settle(d.side, MIN);
    else settle(d.side, w);
  };

  /* Escape mid-drag: back to where it was taken from */
  useEffect(() => {
    if (!live) return;
    const esc = (e: globalThis.KeyboardEvent) => {
      const d = drag.current;
      if (e.key !== "Escape" || !d) return;
      /* this Escape cancels the drag; it must not also close
         whatever the block is open in */
      e.stopPropagation();
      drag.current = null;
      setLive(null);
      animate(mv(d.side), d.w0, SPRING);
    };
    window.addEventListener("keydown", esc, true);
    return () => window.removeEventListener("keydown", esc, true);
  });

  const key = (s: Side) => (e: KeyboardEvent<HTMLDivElement>) => {
    const w = mv(s).get();
    /* arrows move the DIVIDER, so left shrinks the sidebar and
       grows the details */
    const toward = s === "start" ? 1 : -1;
    const by = e.shiftKey ? BIG : STEP;
    let to: number | null = null;
    if (e.key === "ArrowRight") to = w + by * toward;
    else if (e.key === "ArrowLeft") to = w - by * toward;
    else if (e.key === "Home") to = s === "start" ? MIN : most(s);
    else if (e.key === "End") to = s === "start" ? most(s) : MIN;
    else if (e.key === "Enter") to = w > 0 ? 0 : Math.min(kept.current[s], most(s));
    if (to === null) return;
    e.preventDefault();
    if (e.key !== "Enter") to = w === 0 && to < w ? 0 : Math.min(most(s), Math.max(MIN, to));
    settle(s, to);
  };

  const divider = (s: Side, label: string) => {
    const w = Math.round(mv(s).get());
    return (
      <div
        className="rzp-div"
        role="separator"
        aria-orientation="vertical"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={Math.round(most(s))}
        aria-valuenow={w}
        tabIndex={0}
        data-live={live === s || undefined}
        onPointerDown={down(s)}
        onPointerMove={move}
        onPointerUp={up}
        onPointerCancel={up}
        onKeyDown={key(s)}
      >
        <span className="rzp-grip" />
      </div>
    );
  };

  return (
    <div
      ref={frame}
      className="rzp"
      data-drag={live ? "" : undefined}
      style={{ width: W, height: H, "--rzp-r": `${corner}px` } as CSSProperties}
    >
      <Pane name="Sidebar" width={start} />
      {divider("start", "Resize sidebar")}
      <Pane name="Content" width={mid} />
      {three && divider("end", "Resize details")}
      {three && <Pane name="Details" width={end} />}
    </div>
  );
}
