import { type CSSProperties, useEffect, useMemo, useRef, useState } from "react";

/* ══ World clock ══════════════════════════════════════════
   Your time and three other cities, and a ruler along the foot
   that is the clock's hand. Drag the ruler and every city moves
   together, an hour per tick, so "what time is it there when it
   is four here" is a gesture rather than sums. Tap a city and it
   becomes the one the others are measured from.

   ── THE RULER IS AN OFFSET, NOT A TIME ──────────────────
   It holds one number, minutes away from now. The cities are
   read off `now + shift` in their own zones, so they can never
   disagree with each other, and "back to now" is that number
   going home to zero on a spring. While dragging it follows the
   finger exactly; let go and it is thrown — it coasts on the speed
   the hand gave it and lands, loosely, on a quarter.

   ── ZONES ARE ASKED, NEVER WRITTEN DOWN ─────────────────
   Offsets come from Intl for the moment being shown, so a city
   crossing into summer time while you scrub shifts its own
   offset by the hour it really does. Nothing here knows that New
   York is five hours behind London; it asks.

   ── HOME CHANGES IN PLACE ───────────────────────────────
   Tapping a row makes it home where it stands: the grey wash
   moves to it and every offset is measured from it again, but no
   city changes its seat. A list that reorders under your finger
   is a list you have to read again. */

const PX_PER_HOUR = 30; // the ruler's scale, measured along the ring
/* the ring's radius, and how much of it shows either side of the
   hand: a wide ring, so only its gentle front arc is on the card */
const ORBIT = 260;
const HALF = 150;
const RANGE = 12 * 60; // how far the ruler reaches either way, in minutes
const W = 300;

type City = { tz: string; name: string };

const OTHERS: City[] = [
  { tz: "America/Los_Angeles", name: "San Francisco" },
  { tz: "America/New_York", name: "New York" },
  { tz: "Europe/London", name: "London" },
  { tz: "Asia/Tokyo", name: "Tokyo" },
];

function localCity(): City {
  const tz = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  const name = (tz.split("/").pop() || tz).replace(/_/g, " ");
  return { tz, name };
}

/* minutes a zone is ahead of UTC at a given moment */
function offsetOf(tz: string, at: Date) {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: tz, hourCycle: "h23",
    year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric",
  }).formatToParts(at);
  const n = (t: string) => Number(parts.find((p) => p.type === t)?.value);
  const asUtc = Date.UTC(n("year"), n("month") - 1, n("day"), n("hour") % 24, n("minute"));
  return Math.round((asUtc - Math.floor(at.getTime() / 60000) * 60000) / 60000);
}

function hourIn(tz: string, at: Date) {
  return Number(new Intl.DateTimeFormat("en-US", { timeZone: tz, hour: "numeric", hourCycle: "h23" }).format(at)) % 24;
}

/* what the hour means there */
/* what the hour means there — not drawn, only said to a screen
   reader in the row's label */
function status(h: number): "morning" | "work" | "evening" | "night" {
  if (h >= 9 && h < 18) return "work";
  if (h >= 6 && h < 9) return "morning";
  if (h >= 18 && h < 22) return "evening";
  return "night";
}
const WORDS = { morning: "Morning", work: "Working day", evening: "Evening", night: "Night" } as const;

function signed(min: number) {
  if (min === 0) return "Same time";
  const m = Math.abs(min), h = Math.floor(m / 60), r = m % 60;
  const txt = r ? (h ? `${h}h ${r}m` : `${r}m`) : `${h}h`;
  return `${min > 0 ? "+" : "−"}${txt}`;
}

export function WorldClock({ clock = "24h", corner = 20 }: { clock?: string; corner?: number }) {
  const h12 = clock === "12h";
  const [now, setNow] = useState(() => Date.now());
  const [shift, setShift] = useState(0); // minutes, live while dragging
  const [cities] = useState<City[]>(() => {
    const me = localCity();
    return [me, ...OTHERS.filter((c) => c.tz !== me.tz)].slice(0, 4);
  });
  const [homeTz, setHomeTz] = useState(() => cities[0].tz);

  /* the real time moves on, once a minute */
  useEffect(() => {
    const t = window.setInterval(() => setNow(Date.now()), 15000);
    return () => window.clearInterval(t);
  }, []);

  const at = useMemo(() => new Date(now + shift * 60000), [now, shift]);
  const home = cities.find((c) => c.tz === homeTz) ?? cities[0];
  const homeOff = offsetOf(home.tz, at);

  /* ── the ruler ── */
  const ruler = useRef<HTMLDivElement | null>(null);
  const live = useRef(shift);
  live.current = shift;
  const anim = useRef(0);

  /* ── the landing is loose, and it carries the throw ──
     The spring starts at the speed the hand let go with, so a flick
     keeps travelling, and it is under-damped (0.62) so the hand runs
     a touch past its quarter and settles back. It clicks every hour
     it crosses on the way, the same as a drag does */
  const springTo = (to: number, v0 = 0) => {
    cancelAnimationFrame(anim.current);
    let x = live.current, v = v0, last = performance.now();
    let hour = Math.round(x / 60);
    const k = 120, c = 2 * Math.sqrt(k) * 0.62;
    const step = (t: number) => {
      const dt = Math.min(0.05, (t - last) / 1000);
      last = t;
      v += (k * (to - x) - c * v) * dt;
      x += v * dt;
      const h = Math.round(x / 60);
      if (h !== hour) { hour = h; }
      if (Math.abs(to - x) < 0.5 && Math.abs(v) < 1) { setShift(to); return; }
      setShift(x);
      anim.current = requestAnimationFrame(step);
    };
    anim.current = requestAnimationFrame(step);
  };

  useEffect(() => {
    const el = ruler.current;
    if (!el) return;
    let held = false, x0 = 0, s0 = 0, lastHour = 0;
    /* how fast the ruler is going, in minutes a second, smoothed */
    let vel = 0, lastS = 0, lastT = 0;
    const scale = () => el.getBoundingClientRect().width / el.offsetWidth || 1;
    const down = (e: PointerEvent) => {
      if (e.button !== 0) return;
      cancelAnimationFrame(anim.current);
      held = true;
      x0 = e.clientX;
      s0 = live.current;
      lastHour = Math.round(s0 / 60);
      vel = 0; lastS = s0; lastT = performance.now();
      el.dataset.held = "true";
      try { el.setPointerCapture(e.pointerId); } catch { /* scripted pointers */ }
    };
    const move = (e: PointerEvent) => {
      if (!held) return;
      /* dragging left moves time forward, the way a tape runs */
      let s = s0 - ((e.clientX - x0) / scale() / PX_PER_HOUR) * 60;
      /* rubber past twelve hours either way */
      if (s > RANGE) s = RANGE + (s - RANGE) * 0.25;
      if (s < -RANGE) s = -RANGE + (s + RANGE) * 0.25;
      const hr = Math.round(s / 60);
      if (hr !== lastHour) { lastHour = hr; }
      const now = performance.now();
      const dt = (now - lastT) / 1000;
      if (dt > 0.001) {
        vel = vel * 0.4 + ((s - lastS) / dt) * 0.6;
        lastS = s; lastT = now;
      }
      setShift(s);
    };
    const up = (e: PointerEvent) => {
      if (!held) return;
      held = false;
      el.dataset.held = "";
      try { el.releasePointerCapture(e.pointerId); } catch { /* never captured */ }
      /* a hand that stopped before letting go has thrown nothing */
      const v = performance.now() - lastT > 90 ? 0 : Math.max(-2400, Math.min(2400, vel));
      /* where the throw would coast to, landed on a quarter */
      const glide = live.current + v * 0.8;
      const to = Math.max(-RANGE, Math.min(RANGE, Math.round(glide / 15) * 15));
      springTo(to, v);
    };
    const wheel = (e: WheelEvent) => {
      const d = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY;
      if (!d) return;
      e.preventDefault();
      cancelAnimationFrame(anim.current);
      const to = Math.max(-RANGE, Math.min(RANGE, Math.round((live.current + Math.sign(d) * 15) / 15) * 15));
      springTo(to);
    };
    el.addEventListener("pointerdown", down);
    el.addEventListener("pointermove", move);
    el.addEventListener("pointerup", up);
    el.addEventListener("pointercancel", up);
    el.addEventListener("wheel", wheel, { passive: false });
    return () => {
      cancelAnimationFrame(anim.current);
      el.removeEventListener("pointerdown", down);
      el.removeEventListener("pointermove", move);
      el.removeEventListener("pointerup", up);
      el.removeEventListener("pointercancel", up);
      el.removeEventListener("wheel", wheel);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  /* ── the ruler is a ring, seen edge on ─────────────────────
     The ticks are a quarter-hour apart along a circle of radius
     ORBIT, and what is drawn is the front of that circle turned to
     face you: a tick at arc distance x sits at ORBIT·sin(x/ORBIT)
     from the hand, narrows a little by the cosine and rises a
     little toward the ends. The ring is wide, so only a gentle arc
     of it is on the card — depth, not a bowl. The ends fade out.

     At rest the ring is set on the nearest quarter, so the hand
     always stands ON a tick with the ruler symmetrical either side
     of it; the times in the rows stay exact to the minute. Ticks
     are keyed by their quarter, so one keeps its element as it
     travels. Hours are marked against the HOME clock. */
  const minuteNow = Number(new Intl.DateTimeFormat("en-US", { timeZone: home.tz, minute: "numeric" }).format(new Date(now)));
  const hourNow = hourIn(home.tz, new Date(now));
  const Q = PX_PER_HOUR / 4;
  const quarter = Math.round(minuteNow / 15) * 15;
  const centre = ((quarter + shift) / 60) * PX_PER_HOUR;
  const reach = ORBIT * Math.asin(Math.min(1, (HALF + 6) / ORBIT));
  const ticks: { k: number; X: number; c: number; fade: number; hour: boolean; label?: number }[] = [];
  for (let k = Math.ceil((centre - reach) / Q); k <= Math.floor((centre + reach) / Q); k++) {
    const a = (k * Q - centre) / ORBIT;
    const X = ORBIT * Math.sin(a);
    const hour = k % 4 === 0;
    const h = ((((hourNow + k / 4) % 24) + 24) % 24);
    /* gone by the card's edge, on a curve that keeps the middle solid */
    const fade = Math.max(0, 1 - (Math.abs(X) / HALF) ** 3);
    ticks.push({ k, X, c: Math.cos(a), fade, hour, label: hour ? (h12 ? (h % 12 || 12) : h) : undefined });
  }

  const makeHome = (tz: string) => {
    if (tz === home.tz) return;
    setHomeTz(tz);
  };

  const fmt = (tz: string) => new Intl.DateTimeFormat("en-US", {
    timeZone: tz, hour: h12 ? "numeric" : "2-digit", minute: "2-digit", hourCycle: h12 ? "h12" : "h23",
  }).format(at);

  const shifted = Math.round(shift / 15) * 15 !== 0;

  return (
    <div
      className="wck"
      style={{ ["--wck-r" as string]: `${corner}px`, ["--wck-in" as string]: `${Math.max(0, corner - 8)}px`, width: W } as CSSProperties}
    >
      <div className="wck-list">
        {cities.map((c) => {
          const isHome = c.tz === home.tz;
          const off = offsetOf(c.tz, at) - homeOff;
          const st = status(hourIn(c.tz, at));
          return (
            <div
              key={c.tz}
              className="wck-row"
              data-home={isHome || undefined}
              role="button"
              tabIndex={0}
              aria-label={`${c.name}, ${fmt(c.tz)}, ${WORDS[st]}${isHome ? ", home" : ". Make this home"}`}
              onClick={() => makeHome(c.tz)}
              onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); makeHome(c.tz); } }}
            >
              <div className="wck-main">
                <span className="wck-city">
                  {c.name}
                  {isHome && shifted ? (
                    /* turned off now: the home row offers the way back;
                       how far it has turned is on the dial already */
                    <button
                      type="button"
                      className="wck-now"
                      aria-label={`${signed(Math.round(shift / 15) * 15)}. Back to now`}
                      onClick={(e) => { e.stopPropagation(); springTo(0); }}
                    >
                      Now
                    </button>
                  ) : (
                    /* home needs no word: the grey row says it */
                    isHome ? null : <span className="wck-off">{signed(off)}</span>
                  )}
                </span>
                <span className="wck-time">{fmt(c.tz)}</span>
              </div>
            </div>
          );
        })}
      </div>
      <div className="wck-dial">
        <div
          ref={ruler}
          className="wck-ruler"
          role="slider"
          tabIndex={0}
          aria-label="Shift time"
          aria-valuemin={-RANGE}
          aria-valuemax={RANGE}
          aria-valuenow={Math.round(shift)}
          aria-valuetext={signed(Math.round(shift / 15) * 15)}
          onKeyDown={(e) => {
            const by = e.key === "ArrowRight" ? 60 : e.key === "ArrowLeft" ? -60 : 0;
            if (!by) return;
            e.preventDefault();
            springTo(Math.max(-RANGE, Math.min(RANGE, Math.round((live.current + by) / 15) * 15)));
          }}
        >
          <div className="wck-tape">
            {ticks.map((t) => {
              const lift = (1 - t.c) * 30;
              return (
                <span
                  key={t.k}
                  className="wck-tick"
                  data-hour={t.hour || undefined}
                  style={{
                    transform: `translate(${t.X}px, ${-lift}px) scale(${t.c}, ${0.6 + 0.4 * t.c})`,
                    opacity: t.fade,
                  }}
                />
              );
            })}
            {/* every hour carries its number, in the home zone, so the
                ring says where it has been turned to once it stops */}
            {ticks.filter((t) => t.hour && t.fade > 0.2).map((t) => (
              <span
                key={`h${t.k}`}
                className="wck-hr"
                style={{
                  transform: `translate(${t.X}px, ${-(1 - t.c) * 30}px) scale(${0.8 + 0.2 * t.c})`,
                  opacity: t.fade ** 1.5,
                }}
              >
                {t.label}
              </span>
            ))}
          </div>
          <span className="wck-hand" aria-hidden="true" />
        </div>
      </div>
    </div>
  );
}
