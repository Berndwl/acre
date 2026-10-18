import { type CSSProperties, useEffect, useRef, useState } from "react";
import { animate, motion, type MotionValue, useMotionValue, useTransform } from "framer-motion";
import { ArrowDown, ArrowUp, Bookmark, ChartNoAxesColumnIncreasing, Check, ChevronDown, type LucideIcon } from "lucide-react";

/* ══ Dropdown ═════════════════════════════════════════════
   A select that opens OUT OF ITSELF. The chosen option stays in the
   button and the others spring out of it, always downward, with the
   surface growing round them. Pick one and it slides up into the
   button while the rest fold into it — it closes INTO the answer
   rather than vanishing.

   ── THE CHOICE IS ALWAYS ON TOP ─────────────────────────
   It used to keep the list's order and open round the choice, up or
   down depending on where it sat in the list — right for a native
   pop-up menu, and it read as a menu that could not decide which way
   to go. Now the choice is the first row and the others follow it
   in list order, so it opens the same way every time.

   ── ONE NUMBER IS THE OPENING ───────────────────────────
   `p` is how open it is, 0 to 1, on a spring that overshoots on the
   way out. Every row is drawn at its slot × ROW × p below the
   button: shut, all of them stack on the button and only the chosen
   one is inked; open, they stand in a column. The slots are fixed
   when it opens and kept while it shuts, so a picked row travels
   from its slot to the button as `p` falls — the slide home and the
   fold are one motion.

   ── THE SURFACE IS THE ROWS' OWN EXTENT ─────────────────
   Its height is the last row's place plus a margin, read off the
   same number, so it can never lag the rows inside it or clip one.
   It goes from the button's pill to a card's corner as it opens. */

const ROW = 40;
const PAD = 6;
const W = 240;
const BOX_W = 196;

/* plain marks, one stroke each. Newest and Oldest are one arrow
   pointing two ways — the two ends of the same list; the two in
   between say what they count, rising bars and a bookmark */
const OPTIONS: { label: string; Icon: LucideIcon }[] = [
  { label: "Newest", Icon: ArrowUp },
  { label: "Trending", Icon: ChartNoAxesColumnIncreasing },
  { label: "Most saved", Icon: Bookmark },
  { label: "Oldest", Icon: ArrowDown },
];
const N = OPTIONS.length;
/* the shut pill sits dead centre, so the block holds the open card's
   reach below the middle on both sides, and a margin */
const H = 2 * ((N - 1) * ROW + ROW / 2 + PAD) + 24;
const ANCHOR_TOP = H / 2 - ROW / 2;

/* the open spring: Bounce runs its damping from critical (44.7 at this
   stiffness: arrives with no overshoot) at 0 down to 18 at 100, the
   lively tune it used to ship at, which was too much at rest */
const openSpring = (bounce: number) => ({
  type: "spring" as const, stiffness: 500,
  damping: 44.7 - (44.7 - 18) * (Math.max(0, Math.min(100, bounce)) / 100),
});
const SHUT = { type: "spring", stiffness: 380, damping: 34 } as const;

export function FoldDropdown({ corner = 20, icons = true, bounce = 30 }: { corner?: number; icons?: boolean; bounce?: number }) {
  const [open, setOpen] = useState(false);
  const [sel, setSel] = useState(0);
  const [hot, setHot] = useState<number | null>(null);
  /* each option's slot below the button: the choice first, then the
     rest in list order. Set on opening, held through the close */
  const [slots, setSlots] = useState<number[]>(() => OPTIONS.map((_, i) => i));
  const p = useMotionValue(0);
  const root = useRef<HTMLDivElement>(null);

  const top = useTransform(p, (pv) => -PAD * Math.max(0, pv));
  const height = useTransform(p, (pv) => Math.max(ROW, (N - 1) * ROW * pv + ROW + PAD * 2 * Math.max(0, pv)));
  /* a pill shut, the card's corner open */
  const radius = useTransform(p, (pv) => ROW / 2 + (corner - ROW / 2) * Math.min(1, Math.max(0, pv)));
  const chevron = useTransform(p, (pv) => 1 - Math.min(1, Math.max(0, pv) * 2.5));

  const order = [sel, ...OPTIONS.map((_, i) => i).filter((i) => i !== sel)];
  const show = () => {
    if (open) return;
    const next: number[] = [];
    order.forEach((opt, slot) => { next[opt] = slot; });
    setSlots(next);
    setOpen(true);
    setHot(sel);
    animate(p, 1, openSpring(bounce));
  };
  const choose = (i: number) => {
    setOpen(false);
    setSel(i);
    setHot(null);
    animate(p, 0, SHUT);
  };
  const shut = () => choose(sel);

  /* a press anywhere else shuts it — a real one: the bench's scripted
     pointer rehearses on every card and must not close it */
  useEffect(() => {
    if (!open) return;
    const away = (e: PointerEvent) => {
      if (!e.isTrusted) return;
      if (!root.current?.contains(e.target as Node)) shut();
    };
    document.addEventListener("pointerdown", away);
    return () => document.removeEventListener("pointerdown", away);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, sel]);

  const key = (e: React.KeyboardEvent) => {
    if (!open) {
      if (e.key === "Enter" || e.key === " " || e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); show(); }
      return;
    }
    if (e.key === "Escape") { e.preventDefault(); shut(); }
    /* arrows walk the column as drawn, choice first */
    const seq = OPTIONS.map((_, i) => i).sort((a, b) => slots[a] - slots[b]);
    const at = seq.indexOf(hot ?? sel);
    if (e.key === "ArrowDown") { e.preventDefault(); setHot(seq[Math.min(N - 1, at + 1)]); }
    if (e.key === "ArrowUp") { e.preventDefault(); setHot(seq[Math.max(0, at - 1)]); }
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); choose(hot ?? sel); }
  };

  return (
    <div className="fdd" style={{ width: W, height: H, ["--fdd-r" as string]: `${corner}px` } as CSSProperties}>
      <div ref={root} className="fdd-anchor" style={{ width: BOX_W, height: ROW, top: ANCHOR_TOP }}>
        <motion.div
          className="fdd-box"
          data-open={open || undefined}
          style={{ y: top, height, borderRadius: radius }}
        />
        <div
          className="fdd-rows"
          role="listbox"
          tabIndex={0}
          aria-label="Sort by"
          aria-expanded={open}
          aria-activedescendant={open && hot !== null ? `fdd-${hot}` : `fdd-${sel}`}
          onKeyDown={key}
          onClick={() => { if (!open) show(); }}
        >
          {OPTIONS.map((o, i) => (
            <Row
              key={o.label}
              i={i}
              p={p}
              slot={slots[i]}
              label={o.label}
              Icon={icons ? o.Icon : null}
              chosen={i === sel}
              hot={open && hot === i}
              open={open}
              onPick={() => choose(i)}
              onHover={() => open && setHot(i)}
            />
          ))}
          <motion.span className="fdd-chev" style={{ opacity: chevron }} aria-hidden="true">
            <ChevronDown size={16} strokeWidth={2} />
          </motion.span>
        </div>
      </div>
    </div>
  );
}

function Row({ i, p, slot, label, Icon, chosen, hot, open, onPick, onHover }: {
  i: number; p: MotionValue<number>; slot: number; label: string; Icon: LucideIcon | null;
  chosen: boolean; hot: boolean; open: boolean; onPick: () => void; onHover: () => void;
}) {
  /* read through a ref: the slot changes on each opening, and the
     transform must use the current one, not the first it saw */
  const at = useRef(slot);
  at.current = slot;
  const y = useTransform(p, (pv) => at.current * ROW * pv);
  /* the chosen row is always inked; the others come in with the
     opening and are gone before it is shut */
  const opacity = useTransform(p, (pv) => (chosen ? 1 : Math.min(1, Math.max(0, pv * 1.6 - 0.25))));
  const scale = useTransform(p, (pv) => (chosen ? 1 : 0.92 + 0.08 * Math.min(1, Math.max(0, pv))));
  const tick = useTransform(p, (pv) => (chosen ? Math.min(1, Math.max(0, pv * 2 - 0.6)) : 0));
  return (
    <motion.div
      id={`fdd-${i}`}
      role="option"
      aria-selected={chosen}
      className="fdd-row"
      data-hot={hot || undefined}
      data-chosen={chosen || undefined}
      style={{ y, opacity, scale, height: ROW, pointerEvents: open || chosen ? "auto" : "none" }}
      onClick={(e) => { if (open) { e.stopPropagation(); onPick(); } }}
      onPointerEnter={onHover}
    >
      {Icon && <Icon size={16} strokeWidth={2} aria-hidden="true" />}
      <span>{label}</span>
      <motion.span className="fdd-tick" style={{ opacity: tick }} aria-hidden="true">
        <Check size={16} strokeWidth={2} />
      </motion.span>
    </motion.div>
  );
}
