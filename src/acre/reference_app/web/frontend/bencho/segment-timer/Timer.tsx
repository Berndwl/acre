import { type CSSProperties, useEffect, useRef, useState } from "react";
import { RotateCcw } from "lucide-react";

/* ── AND IT ANSWERS THE HAND ─────────────────────────────
   Dragging swells the ticks round your finger in a wave that
   settles back with a little give when you let go; the time
   lifts while you hold it and each new minute pops in. The
   button gives under a press and bounces as it changes shape.
   Reset, +5 and the end of a run do not jump the dial: the ring
   sweeps to its new length, a notch per minute it passes. Bounce
   sets how much give there is in all of it. */

/* ══ Segment timer ════════════════════════════════════════
   A focus timer you set by hand. Sixty ticks round a dial, one a
   minute; drag round it and the lit run follows your finger, the
   time in the middle counting with it. Press play and the run
   drains back toward the top, the tick it is on fading as its
   minute goes.

   ── THE DIAL IS THE TIME ────────────────────────────────
   No second hand and no progress ring laid over the ticks: the
   lit ticks ARE what is left. The one at the leading end carries
   the part of its minute still to go as its strength, so the ring
   moves every second without anything moving round it.

   ── DRAGGING CANNOT WRAP ────────────────────────────────
   The minute is read off the angle, and an angle has a seam at
   the top: past it, 60 becomes 1. A move that jumps more than
   half the dial in one step is a crossing of that seam, not a
   real move, so it holds at whichever end it came from.

   ── THE BUTTON IS DRAWN, NOT SWAPPED ────────────────────
   Pause is two bars; play is the same two shapes with their inner
   edges pulled together into a triangle split down its axis. One
   number moves eight points between them. */

const W = 260;
const H = 316;
const D = 220; // the dial
const C = D / 2;
const R = 96; // the ticks' outer edge
const TICKS = 60;

/* the two marks, four points per half, wound the same way so
   nothing turns inside out on the way between them */
const PAUSE = [
  [6.5, 5, 10, 5, 10, 19, 6.5, 19],
  [14, 5, 17.5, 5, 17.5, 19, 14, 19],
];
const PLAY = [
  [7.5, 5, 13, 8.4, 13, 15.6, 7.5, 19],
  [13, 8.4, 19, 12, 19, 12, 13, 15.6],
];
const QUART = (t: number) => 1 - (1 - t) ** 4;

function mark(k: number) {
  /* k 0 = play, 1 = pause */
  return PLAY.map((q, h) => {
    const p = q.map((v, i) => v + (PAUSE[h][i] - v) * k);
    return `M${p[0]} ${p[1]}L${p[2]} ${p[3]}L${p[4]} ${p[5]}L${p[6]} ${p[7]}Z`;
  }).join("");
}

const clock = (ms: number) => {
  const s = Math.ceil(ms / 1000);
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
};

/* how far a tick is from the run's leading edge, as a swell: a
   short wave either side of it */
const swell = (i: number, lead: number) => Math.exp(-((i - lead) ** 2) / 8);

export function Timer({ start = 25, corner = 20, bounce = 50 }: { start?: number; corner?: number; bounce?: number }) {
  const [dragging, setDragging] = useState(false);
  /* nothing pops on first paint, only once the time has been set */
  const touched = useRef(false);
  const [sweeping, setSweeping] = useState(false);
  const sweep = useRef(0);
  const [mins, setMins] = useState(start); // what it is set to
  const [left, setLeft] = useState(start * 60000); // what is left
  const [running, setRunning] = useState(false);
  const [k, setK] = useState(0); // the button's shape, 0 play → 1 pause
  /* the ring refills by sweeping, once a run has ended */
  const refill = useRef<() => void>(() => {});
  const dial = useRef<SVGSVGElement | null>(null);
  const endAt = useRef(0);
  const lastMin = useRef(start);

  /* the Start knob is a new setting, not a nudge to a running timer */
  useEffect(() => {
    setRunning(false);
    setMins(start);
    setLeft(start * 60000);
  }, [start]);

  /* the clock: only while it runs, so a wall of these is still */
  useEffect(() => {
    if (!running) return;
    endAt.current = performance.now() + left;
    let raf = 0;
    const tick = () => {
      const rest = Math.max(0, endAt.current - performance.now());
      const m = Math.ceil(rest / 60000);
      lastMin.current = m;
      setLeft(rest);
      if (rest <= 0) {
        setRunning(false);
        /* a beat on the empty ring, then it is set again */
        window.setTimeout(() => refill.current(), 1400);
        return;
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [running]);

  /* the button's morph, eased from wherever it is */
  useEffect(() => {
    const from = k, to = running ? 1 : 0;
    if (from === to) return;
    const t0 = performance.now();
    let raf = 0;
    const step = (now: number) => {
      const t = Math.min(1, (now - t0) / 260);
      setK(from + (to - from) * QUART(t));
      if (t < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [running]);

  /* ── setting it by hand ───────────────────────────────── */
  const minuteAt = (e: PointerEvent | React.PointerEvent, prev: number) => {
    const b = dial.current!.getBoundingClientRect();
    const x = e.clientX - (b.left + b.width / 2);
    const y = e.clientY - (b.top + b.height / 2);
    const a = (Math.atan2(x, -y) * 180) / Math.PI; // 0 at the top, clockwise
    let m = Math.round(((a + 360) % 360) / 6);
    if (m === 0) m = prev > 30 ? 60 : 1;
    /* a jump of half the dial is the seam being crossed */
    if (Math.abs(m - prev) > 30) m = prev > 30 ? 60 : 1;
    return Math.max(1, Math.min(60, m));
  };
  const set = (m: number) => {
    touched.current = true;
    lastMin.current = m;
    setMins(m);
    setLeft(m * 60000);
  };
  /* the ring travels to a new length rather than jumping to it */
  const sweepTo = (m: number) => {
    touched.current = true;
    cancelAnimationFrame(sweep.current);
    const from = left, to = m * 60000;
    const t0 = performance.now();
    let last = Math.ceil(from / 60000);
    setMins(m);
    setSweeping(true);
    const step = (now: number) => {
      const t = Math.min(1, (now - t0) / 520);
      const v = from + (to - from) * QUART(t);
      const cur = Math.ceil(v / 60000);
      if (cur !== last) { last = cur; }
      setLeft(v);
      if (t < 1) sweep.current = requestAnimationFrame(step);
      else { setLeft(to); lastMin.current = m; setSweeping(false); }
    };
    sweep.current = requestAnimationFrame(step);
  };
  useEffect(() => () => cancelAnimationFrame(sweep.current), []);

  const down = (e: React.PointerEvent) => {
    if (e.button !== 0) return;
    e.preventDefault();
    cancelAnimationFrame(sweep.current);
    setSweeping(false);
    setRunning(false);
    setDragging(true);
    const id = e.pointerId;
    let prev = mins;
    set((prev = minuteAt(e, prev)));
    const move = (ev: PointerEvent) => {
      if (ev.pointerId !== id) return;
      set((prev = minuteAt(ev, prev)));
    };
    const up = (ev: PointerEvent) => {
      if (ev.pointerId !== id) return;
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      window.removeEventListener("pointercancel", up);
      setDragging(false);
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
    window.addEventListener("pointercancel", up);
  };
  const key = (e: React.KeyboardEvent) => {
    const d = e.key === "ArrowUp" || e.key === "ArrowRight" ? 1 : e.key === "ArrowDown" || e.key === "ArrowLeft" ? -1 : 0;
    if (!d) return;
    e.preventDefault();
    setRunning(false);
    set(Math.max(1, Math.min(60, mins + d)));
  };

  const toggle = () => {
    if (!running && left <= 0) setLeft(mins * 60000);
    lastMin.current = Math.ceil(left / 60000);
    setRunning((r) => !r);
  };
  const reset = () => {
    setRunning(false);
    sweepTo(mins);
  };
  /* five more minutes, running or not; the dial tops out at sixty */
  const more = () => {
    const next = Math.min(60, Math.ceil(left / 60000) + 5);
    if (running) {
      endAt.current += next * 60000 - left;
      setMins((m) => Math.min(60, Math.max(m, next)));
      return;
    }
    sweepTo(next);
  };

  refill.current = () => sweepTo(mins);

  /* how far round the lit run reaches, and how strong its end is */
  const run = left / 60000;
  const full = Math.floor(run);
  const part = run - full;
  const changed = left !== mins * 60000;

  return (
    <div
      className="tmr"
      data-running={running || undefined}
      data-drag={dragging || undefined}
      style={{
        width: W, height: H, ["--tmr-r" as string]: `${corner}px`,
        /* Bounce is how far past its mark everything springs */
        ["--tmr-pop" as string]: `cubic-bezier(0.24, ${(1 + (Math.max(0, Math.min(100, bounce)) / 100) * 0.9).toFixed(2)}, 0.38, 1)`,
      } as CSSProperties}
    >
      <svg
        ref={dial}
        className="tmr-dial"
        width={D}
        height={D}
        viewBox={`0 0 ${D} ${D}`}
        onPointerDown={down}
        onKeyDown={key}
        tabIndex={0}
        role="slider"
        aria-label="Timer length"
        aria-valuemin={1}
        aria-valuemax={60}
        aria-valuenow={mins}
        aria-valuetext={`${mins} minutes`}
      >
        {Array.from({ length: TICKS }, (_, i) => {
          const a = ((i + 0.5) / TICKS) * Math.PI * 2;
          const long = i % 5 === 4;
          const len = long ? 14 : 10;
          const sx = C + Math.sin(a) * R, sy = C - Math.cos(a) * R;
          const ex = C + Math.sin(a) * (R - len), ey = C - Math.cos(a) * (R - len);
          const lit = i < full ? 1 : i === full ? part : 0;
          /* the swell: a wave round the leading tick while you drag,
             and just the leading tick, faintly, while it runs */
          const s = dragging ? swell(i, full) * 0.6 : running && i === full ? 0.25 : 0;
          return (
            <g key={i} className="tmr-arm" style={{ transformOrigin: `${sx}px ${sy}px`, scale: `${1 + s}` } as CSSProperties}>
              <line className="tmr-tick" x1={sx} y1={sy} x2={ex} y2={ey} />
              <line className="tmr-tick" data-on x1={sx} y1={sy} x2={ex} y2={ey} style={{ opacity: lit }} />
            </g>
          );
        })}
      </svg>
      <div className="tmr-read" aria-live="off">
        <span className="tmr-time">
          {/* Price flow's pop: while you set it, a character that CHANGES
              is a new element and rises in out of a slight blur, left to
              right; the ones that stay put do not move. While it runs the
              characters keep their elements, so the seconds just tick */}
          {clock(sweeping ? Math.ceil(left / 60000) * 60000 : left).split("").map((ch, i) => (
            <span
              key={`${i}-${ch}`}
              className="tmr-ch"
              data-pop={(!running && touched.current) || undefined}
              style={{ ["--i" as string]: i } as CSSProperties}
            >
              {ch}
            </span>
          ))}
        </span>
      </div>
      <div className="tmr-ops">
        <button
          type="button"
          className="tmr-go"
          aria-label={running ? "Pause" : "Start"}
          onClick={toggle}
        >
          <svg key={running ? "on" : "off"} className="tmr-mark" width="24" height="24" viewBox="0 0 24 24" aria-hidden="true">
            <path d={mark(k)} />
          </svg>
        </button>
        <button type="button" className="tmr-more" aria-label="Five more minutes" onClick={more} disabled={Math.ceil(left / 60000) >= 60}>
          +5
        </button>
        <button
          type="button"
          className="tmr-reset"
          aria-label="Reset"
          data-on={changed || undefined}
          disabled={!changed}
          onClick={reset}
        >
          <RotateCcw size={16} strokeWidth={2} />
        </button>
      </div>
    </div>
  );
}
