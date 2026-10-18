import { type CSSProperties, type KeyboardEvent, useEffect, useLayoutEffect, useRef, useState } from "react";
import { Bookmark, House, Inbox, Search, type LucideIcon } from "lucide-react";

/* ══ Tab bar ══════════════════════════════════════════════
   Icons until chosen: the tab you pick opens to show its name, and a
   light tile slides over to sit under it.

   ── ONE TILE, ON A SPRING ───────────────────────────────
   The tile is a single element that travels, not a background each
   tab fades in and out — a fade is two events, a slide is one. It
   chases the chosen tab's live box every frame on a spring, so as the
   tab widens to make room for its name the tile widens with it,
   overshoots a touch and settles. Bounce sets how much.

   ── THE NAME OPENS TO ITS WORD ──────────────────────────
   The name sits in a grid column that eases from 0fr to 1fr, so the
   tab widens to exactly what its word needs with nothing measured, and
   the word slides out from behind the icon as the room opens. The tab
   that closes does the same thing backwards at the same moment.

   ── SQUARE, SOFTENED ────────────────────────────────────
   The bar and the tile are rounded rectangles, not pills; the tile's
   corner is the bar's less its padding, so the two stay concentric.

   ── SOLID COLOURS ───────────────────────────────────────
   Unchosen icons are a real grey mixed from the ink and its ground,
   not the ink at low opacity, so they read the same on any surface.

   ── A REAL TAB LIST ─────────────────────────────────────
   role="tablist", arrow keys move between tabs, and only the chosen
   one is in the tab order. */

const TABS: { label: string; Icon: LucideIcon }[] = [
  { label: "Home", Icon: House },
  { label: "Search", Icon: Search },
  { label: "Inbox", Icon: Inbox },
  { label: "Saved", Icon: Bookmark },
];
const PAD = 5;

export function TabBar({ corner = 20, bounce = 50 }: { corner?: number; bounce?: number }) {
  const [on, setOn] = useState(0);
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);
  const tile = useRef<HTMLSpanElement | null>(null);
  const pos = useRef({ x: 0, w: 0, vx: 0, vw: 0 });
  const zeta = 1 - Math.max(0, Math.min(100, bounce)) * 0.0055; // 1 → no overshoot, 0.45 → lively

  /* first paint: the tile is simply where the chosen tab is */
  useLayoutEffect(() => {
    const t = tabs.current[on];
    if (!t || !tile.current) return;
    pos.current = { x: t.offsetLeft, w: t.offsetWidth, vx: 0, vw: 0 };
    tile.current.style.transform = `translateX(${t.offsetLeft}px)`;
    tile.current.style.width = `${t.offsetWidth}px`;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  /* after a change: chase the chosen tab's live box on a spring until
     both have settled */
  useEffect(() => {
    const el = tile.current;
    if (!el) return;
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
      const t = tabs.current[on];
      if (t) { el.style.transform = `translateX(${t.offsetLeft}px)`; el.style.width = `${t.offsetWidth}px`; }
      return;
    }
    const k = 260;
    const c = 2 * Math.sqrt(k) * zeta;
    let raf = 0;
    let last = 0;
    let quiet = 0;
    const step = (now: number) => {
      const t = tabs.current[on];
      if (!t) return;
      const dt = last ? Math.min(0.032, (now - last) / 1000) : 1 / 60;
      last = now;
      const p = pos.current;
      const tx = t.offsetLeft, tw = t.offsetWidth;
      p.vx += (k * (tx - p.x) - c * p.vx) * dt;
      p.vw += (k * (tw - p.w) - c * p.vw) * dt;
      p.x += p.vx * dt;
      p.w += p.vw * dt;
      el.style.transform = `translateX(${p.x.toFixed(2)}px)`;
      el.style.width = `${p.w.toFixed(2)}px`;
      const still = Math.abs(tx - p.x) < 0.2 && Math.abs(tw - p.w) < 0.2 && Math.abs(p.vx) < 2 && Math.abs(p.vw) < 2;
      quiet = still ? quiet + 1 : 0;
      if (quiet < 6) raf = requestAnimationFrame(step);
      else { el.style.transform = `translateX(${tx}px)`; el.style.width = `${tw}px`; p.x = tx; p.w = tw; p.vx = p.vw = 0; }
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [on, zeta]);

  const pick = (i: number) => {
    if (i === on) return;
    setOn(i);
  };

  const key = (e: KeyboardEvent) => {
    const by = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!by) return;
    e.preventDefault();
    const next = (on + by + TABS.length) % TABS.length;
    pick(next);
    tabs.current[next]?.focus();
  };

  return (
    <div
      className="tbb"
      role="tablist"
      aria-label="Sections"
      style={{ ["--tbb-r" as string]: `${corner}px`, ["--tbb-pad" as string]: `${PAD}px` } as CSSProperties}
    >
      <span ref={tile} className="tbb-tile" aria-hidden="true" />
      {TABS.map(({ label, Icon }, i) => (
        <button
          key={label}
          ref={(el) => { tabs.current[i] = el; }}
          type="button"
          role="tab"
          className="tbb-tab"
          aria-selected={i === on}
          aria-label={label}
          tabIndex={i === on ? 0 : -1}
          data-on={i === on || undefined}
          onClick={() => pick(i)}
          onKeyDown={key}
        >
          <Icon className="tbb-icon" size={16} strokeWidth={2} aria-hidden="true" />
          <span className="tbb-name">
            <span>{label}</span>
          </span>
        </button>
      ))}
    </div>
  );
}
