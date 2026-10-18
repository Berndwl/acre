import { type CSSProperties, useId, useMemo, useRef, useState } from "react";

/* ══ Range ════════════════════════════════════════════════
   A price range picked over the prices themselves: a row of soft
   bars shows how the prices are spread, a thin line and two round
   grips sit under it, and the bars you have chosen stand up in ink
   while the rest sink back and fade. The selection is read off the
   shape of the data, not off a number.

   ── THREE WAYS TO DRAW THE SPREAD ───────────────────────
   Bars (the histogram), Dots (each column a stack of dots) or Lines
   (each column a hairline). The data and the behaviour are the same in
   all three; only the drawing changes.

   ── THE BARS ANSWER THE GRIPS ───────────────────────────
   A bar is in the range when its middle is. Coming in it rises to
   full height and darkens; going out it settles a little and fades,
   so dragging a grip sends a small wave along the edge of the range.

   ── THE PRICES ARE THE GRIPS ────────────────────────────
   Nothing on the line but the line: each end of the range is a price
   tag sitting on it, and you drag the tag. The line passes under the
   tags, so the chosen stretch runs from one price to the other.

   ── TWO TAGS THAT FLOW INTO ONE ─────────────────────────
   The tags are drawn twice: their shapes on a layer of their own,
   blurred together and cut back to a hard edge — a goo filter — so as
   two tags close in they reach for each other, neck, and fuse into one
   rounded tag holding both prices; their words on a sharp layer
   above, where no filter can smear them. The grips' closest gap is
   wide enough that the two prices themselves never collide.

   ── STEPS, FELT ─────────────────────────────────────────
   Prices move in steps (tens by default), a soft tick for each. The nearer grip answers
   a press anywhere on the slider; arrow keys move the focused grip by
   a step, Shift by five. */

const MIN = 0;
const MAX = 300;
const W = 300; // the slider's width
const R = 20; // about half a tag: the line runs from one tag's centre to the other's, and a tag at either end stays inside
/* a made-up spread of prices: most in the middle, a long tail upward.
   Sampled at whatever density is asked for, and the grain is read off
   the position rather than the index, so every density draws the same
   silhouette, finer or coarser */
const shapeOf = (n: number) =>
  Array.from({ length: n }, (_, i) => {
    const x = (i + 0.5) / n;
    const bell = Math.exp(-((x - 0.36) ** 2) / 0.05);
    const tail = 0.28 * Math.exp(-((x - 0.78) ** 2) / 0.02);
    const grain = 0.1 * Math.sin(x * 81) * Math.sin(x * 39);
    return Math.max(0.12, Math.min(1, bell + tail + grain));
  });
/* the closest the grips may come, in euros: enough that the two prices
   never collide, whatever the step */
const GAP = 40;

const clamp = (v: number) => Math.min(MAX, Math.max(MIN, v));
const toP = (v: number) => (v - MIN) / (MAX - MIN);
const money = (v: number) => `€${v}`;

type Which = "lo" | "hi";

/* density: how many bars slice the prices. step: what the prices snap
   to. bounce: how springy the bars are, rising into the range and
   settling out of it */
export function RangeSlider({ bars = true, density = 40, step: stepIn = 10, bounce = 50, look: lookIn = "Bars" }: {
  bars?: boolean; density?: number; step?: number; bounce?: number;
  /* how the spread is drawn: a histogram, stacks of dots, or hairlines */
  look?: string;
}) {
  const look = lookIn === "Dots" || lookIn === "Lines" ? lookIn : "Bars";
  const step = [1, 5, 10].includes(stepIn) ? stepIn : 10;
  const shape = useMemo(() => shapeOf(Math.round(Math.min(48, Math.max(16, density)))), [density]);
  const snap = (v: number) => clamp(Math.round(v / step) * step);
  /* dots sit on a square grid: one column per bar, the same pitch
     upward, and a dot a little smaller than its cell — so every dot is
     the same circle at any density */
  const pitch = (W - 2 * R) / shape.length;
  const dot = Math.max(2, pitch * 0.72);
  const rows = Math.max(3, Math.floor(64 / pitch));
  const [lo, setLo] = useState(60);
  const [hi, setHi] = useState(200);
  const [drag, setDrag] = useState<Which | null>(null);
  const goo = useId();
  const root = useRef<HTMLDivElement | null>(null);
  const vals = useRef({ lo: 60, hi: 200 });
  vals.current = { lo, hi };

  const fromX = (clientX: number) => {
    /* the block can be unmounted mid-drag (the page changed under the
       pointer): answer with where the grip already is */
    const el = root.current;
    if (!el) return vals.current.hi;
    const r = el.getBoundingClientRect();
    const s = r.width / el.offsetWidth;
    const p = (clientX - r.left - R * s) / (r.width - 2 * R * s);
    return MIN + Math.min(1, Math.max(0, p)) * (MAX - MIN);
  };

  const put = (which: Which, raw: number) => {
    const { lo: l, hi: h } = vals.current;
    const v = which === "lo" ? Math.min(snap(raw), h - GAP) : Math.max(snap(raw), l + GAP);
    if (v === (which === "lo" ? l : h)) return;
    if (which === "lo") setLo(v); else setHi(v);
    vals.current = which === "lo" ? { lo: v, hi: h } : { lo: l, hi: v };
  };

  const down = (e: React.PointerEvent) => {
    if (e.button !== 0) return;
    e.preventDefault();
    try { root.current?.setPointerCapture(e.pointerId); } catch { /* a scripted pointer */ }
    const at = fromX(e.clientX);
    const { lo: l, hi: h } = vals.current;
    /* the nearer grip; level with both, the drag's direction decides */
    let which: Which | null = Math.abs(Math.abs(at - l) - Math.abs(at - h)) < step / 2 ? null : Math.abs(at - l) < Math.abs(at - h) ? "lo" : "hi";
    if (which) { setDrag(which); put(which, at); }
    const move = (ev: PointerEvent) => {
      if (!root.current) { up(); return; }
      const now = fromX(ev.clientX);
      if (!which) {
        if (Math.abs(now - at) < step / 2) return;
        which = now < at ? "lo" : "hi";
        setDrag(which);
      }
      put(which, now);
    };
    const up = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      window.removeEventListener("pointercancel", up);
      try { root.current?.releasePointerCapture(e.pointerId); } catch { /* never captured */ }
      setDrag(null);
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
    window.addEventListener("pointercancel", up);
  };

  const key = (which: Which) => (e: React.KeyboardEvent) => {
    const by = Math.max(step, 10) * (e.shiftKey ? 5 : 1);
    const cur = which === "lo" ? lo : hi;
    if (e.key === "ArrowRight" || e.key === "ArrowUp") { e.preventDefault(); put(which, cur + by); }
    else if (e.key === "ArrowLeft" || e.key === "ArrowDown") { e.preventDefault(); put(which, cur - by); }
  };

  const a = toP(lo);
  const b = toP(hi);
  /* the goo filter is only on while the two tags are near enough to
     fuse; apart, they are plain shapes with nothing to compute */
  const near = (b - a) * (W - 2 * R) < 76;

  return (
    <div
      ref={root}
      className="rgn"
      data-drag={drag || undefined}
      data-near={near || undefined}
      style={{
        width: W,
        ["--rgn-a" as string]: a,
        ["--rgn-b" as string]: b,
        ["--rgn-r" as string]: `${R}px`,
        ["--rgn-ease" as string]: `cubic-bezier(0.34, ${(1 + Math.max(0, Math.min(100, bounce)) * 0.009).toFixed(3)}, 0.5, 1)`,
      } as CSSProperties}
      onPointerDown={down}
    >
      <div
        className="rgn-bars"
        data-look={look}
        data-on={bars || undefined}
        aria-hidden="true"
        style={{ ["--rgn-pitch" as string]: `${pitch}px`, ["--rgn-dot" as string]: `${dot}px` } as CSSProperties}
      >
        {shape.map((h, i) => {
          const mid = (i + 0.5) / shape.length;
          const inside = mid >= a && mid <= b;
          return (
            <i
              key={i}
              data-in={inside || undefined}
              /* dots: the column is a whole number of dots tall */
              style={(look === "Dots"
                ? { ["--rgn-dots" as string]: Math.max(1, Math.round(h * rows)) }
                : { ["--rgn-h" as string]: h }) as CSSProperties}
            />
          );
        })}
      </div>
      <div className="rgn-line">
        <span className="rgn-sel" />
        <span
          className="rgn-grip rgn-lo"
          role="slider"
          tabIndex={0}
          aria-label="Minimum price"
          aria-valuemin={MIN}
          aria-valuemax={hi - GAP}
          aria-valuenow={lo}
          aria-valuetext={money(lo)}
          onKeyDown={key("lo")}
        />
        <span
          className="rgn-grip rgn-hi"
          role="slider"
          tabIndex={0}
          aria-label="Maximum price"
          aria-valuemin={lo + GAP}
          aria-valuemax={MAX}
          aria-valuenow={hi}
          aria-valuetext={money(hi)}
          onKeyDown={key("hi")}
        />
        <div className="rgn-labels" aria-hidden="true">
          {/* the tags' shapes, fused by the filter; the words sit above */}
          <svg className="rgn-goo-defs" width="0" height="0">
            <filter id={goo} x="-30%" y="-150%" width="160%" height="400%">
              {/* blur, cut the alpha back to an edge, then paint the shape
                  in the tag's own colour — blurring the colour itself mixes
                  it with transparent black and leaves a grey halo */}
              <feGaussianBlur in="SourceAlpha" stdDeviation="4" result="soft" />
              <feColorMatrix in="soft" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 20 -8" result="edge" />
              <feFlood className="rgn-goo-fill" result="fill" />
              <feComposite in="fill" in2="edge" operator="in" />
            </filter>
          </svg>
          <div className="rgn-blobs" style={{ filter: near ? `url(#${goo})` : undefined }}>
            <span className="rgn-label rgn-blob rgn-label-lo">{money(lo)}</span>
            <span className="rgn-label rgn-blob rgn-label-hi">{money(hi)}</span>
          </div>
          <span className="rgn-label rgn-label-lo">{money(lo)}</span>
          <span className="rgn-label rgn-label-hi">{money(hi)}</span>
        </div>
      </div>
    </div>
  );
}
