import { type CSSProperties, useState } from "react";

/* ══ Billing card ═════════════════════════════════════════
   What this cycle has cost so far against its limit, in one bar
   made of the four things it was spent on. Press the card and the
   key to the colours opens under it.

   ── THE BAR IS THE BREAKDOWN, SHUT OR OPEN ──────────────
   The bar is always the four parts, each its own colour, so the
   shut card already says where the money went. Opening adds the
   words: each line takes its dot from its segment, and pointing at
   a line lifts the segment it names while the others step back.

   ── THE WHOLE CARD IS THE CONTROL ───────────────────────
   No arrow on an edge: the card is one press target, and the
   expand mark in its corner says so — two square frame corners,
   which swap for two pointing in once it is open.

   ── THE HEIGHT IS THE GRID'S, NOT A NUMBER ──────────────
   The breakdown sits in a grid row that eases from 0fr to 1fr,
   so the card opens to exactly the height its lines need with
   nothing measured. The lines come in after the room for them,
   one after another, and leave before it closes.

   ── THE FRAME IS SIZED TO THE OPEN CARD ─────────────────
   The wall fits a block by its box, so a card that grew inside a
   box sized to its shut state would be rescaled mid-open. The
   frame holds the open card with only a little to spare, and the
   card sits in its middle, so shut it is centred and opening
   grows it evenly up and down. */

const W = 300;
const H = 306;
const LIMIT = 20;

/* the cycle so far, in the shares it is made of */
const LINES = [
  { label: "Requests", share: 0.466, color: "#5b6cf9" },
  { label: "Active CPU", share: 0.274, color: "#3fb0f2" },
  { label: "Events", share: 0.158, color: "#2fc59b" },
  { label: "Storage", share: 0.102, color: "#f5b642" },
];

const money = (v: number) => `$${v.toFixed(2)}`;

export function BillingCard({ spent = 18.08, corner = 20 }: { spent?: number; corner?: number }) {
  const [open, setOpen] = useState(false);
  const [hot, setHot] = useState<number | null>(null);
  const used = Math.max(0, Math.min(LIMIT, spent));
  /* each line rounded to the cent, and the last takes what is left,
     so the lines always add up to the total shown */
  const amts = LINES.map((l) => Math.round(used * l.share * 100) / 100);
  amts[amts.length - 1] = Math.round((used - amts.slice(0, -1).reduce((a, b) => a + b, 0)) * 100) / 100;

  const toggle = () => {
    setOpen((o) => !o);
    setHot(null);
  };

  return (
    <div
      className="bil-frame"
      style={{ width: W, height: H, ["--bil-r" as string]: `${corner}px` } as CSSProperties}
    >
      <div
        className="bil"
        role="button"
        tabIndex={0}
        aria-expanded={open}
        data-open={open || undefined}
        data-lit={hot !== null || undefined}
        onClick={toggle}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); }
        }}
      >
        <div className="bil-head">
          <span className="bil-title">3 days left in cycle</span>
          {/* two square corners out when shut, two in when open —
              mitred, not rounded, so the mark reads crisp at 16px */}
          <span className="bil-tag" aria-hidden="true">
            <svg className="bil-grow" width="16" height="16" viewBox="0 0 24 24" fill="none"
              stroke="currentColor" strokeWidth="2.2" strokeLinecap="square" strokeLinejoin="miter">
              <path d="M15 4h5v5" />
              <path d="M9 20H4v-5" />
            </svg>
            <svg className="bil-shrink" width="16" height="16" viewBox="0 0 24 24" fill="none"
              stroke="currentColor" strokeWidth="2.2" strokeLinecap="square" strokeLinejoin="miter">
              <path d="M4 14h6v6" />
              <path d="M20 10h-6V4" />
            </svg>
          </span>
        </div>

        <div className="bil-sum">
          <b>{money(used)}</b>
          <i>of {money(LIMIT)}</i>
          <span className="bil-pct">{Math.round((used / LIMIT) * 100)}%</span>
        </div>

        <div className="bil-bar" aria-hidden="true">
          {LINES.map((l, i) => (
            <span
              key={l.label}
              className="bil-seg"
              data-hot={hot === i || undefined}
              style={{ ["--w" as string]: `${(amts[i] / LIMIT) * 100}%`, background: l.color } as CSSProperties}
            />
          ))}
          {/* what is left of the limit: its own segment, not a track
              under the others, so the gaps between colours are card */}
          <span className="bil-rest" />
        </div>

        {/* the breakdown: a grid row easing from nothing to its own
            height, so there is no number to keep in step */}
        <div className="bil-more" aria-hidden={!open}>
          <div className="bil-more-in">
            <ul className="bil-lines">
              {LINES.map((l, i) => (
                <li
                  key={l.label}
                  style={{ ["--k" as string]: i } as CSSProperties}
                  onPointerEnter={() => open && setHot(i)}
                  onPointerLeave={() => setHot((h) => (h === i ? null : h))}
                >
                  <span className="bil-dot" style={{ background: l.color }} />
                  <span className="bil-label">{l.label}</span>
                  <span className="bil-amt">{money(amts[i])}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}
