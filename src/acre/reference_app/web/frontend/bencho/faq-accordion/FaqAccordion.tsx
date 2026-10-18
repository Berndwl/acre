import { type CSSProperties, useState } from "react";
import { ChevronDown, Plus } from "lucide-react";

/* ══ FAQ accordion ════════════════════════════════════════
   Four questions, hairlines between them, straight on the ground
   with no box round them. Press a
   question and its answer opens under it; press again, or another
   question, and it closes.

   ── THE ROW GROWS, THE WORDS WAIT ───────────────────────
   The answer sits in a grid row that eases from 0fr to 1fr, so the
   card grows by exactly the answer's own height with nothing
   measured. The words fade in only once the room is there, and
   leave at once on the way back, so text never shows squeezed
   between two rows.

   ── THE ANSWER EASES IN WORD BY WORD ───────────────────
   Each word rises a few pixels out of a soft blur, a beat after the
   one before it, so the answer reads as arriving rather than being
   switched on. Closing is one quick fade, all at once: nobody waits
   for words to leave.

   ── ONE MARK, TWO STATES ────────────────────────────────
   The plus turns a quarter and a half into a cross, or the chevron
   flips: the same glyph moving, not one swapped for another.

   ── THE FRAME IS THE OPEN LIST ──────────────────────────
   The block is sized for the list with its longest answer open, so
   the wall measures one box whatever is open. */

const W = 300;
const H = 300;

const ITEMS = [
  { q: "Can I use it in client work?", a: "Yes. Anything you build, personal or commercial, with no credit needed." },
  { q: "Does it work with Tailwind?", a: "Every block ships as plain CSS, so it sits beside Tailwind or any setup you have." },
  { q: "Is there a dark mode?", a: "Each block reads two colour tokens, so it turns with your theme." },
  { q: "How often are blocks added?", a: "New ones land every week, and anything you copied stays yours." },
];

export function FaqAccordion({
  icon = "Plus",
  single = true,
}: {
  icon?: "Plus" | "Chevron";
  /* one answer open at a time, or each on its own */
  single?: boolean;
}) {
  const [open, setOpen] = useState<number[]>([0]);

  const toggle = (i: number) => {
    const was = open.includes(i);
    setOpen((o) => (was ? o.filter((x) => x !== i) : single ? [i] : [...o, i]));
  };

  const Mark = icon === "Chevron" ? ChevronDown : Plus;

  return (
    <div className="fqa" style={{ width: W, height: H } as CSSProperties}>
      <div className="fqa-list" data-icon={icon}>
        {ITEMS.map((it, i) => {
          const on = open.includes(i);
          return (
            <div key={it.q} className="fqa-item" data-open={on || undefined}>
              <button
                type="button"
                className="fqa-q"
                aria-expanded={on}
                aria-controls={`fqa-a-${i}`}
                onClick={() => toggle(i)}
              >
                <span>{it.q}</span>
                <Mark className="fqa-mark" size={16} strokeWidth={2} aria-hidden="true" />
              </button>
              <div className="fqa-a" id={`fqa-a-${i}`} role="region">
                <div>
                  <p aria-label={it.a}>
                    {it.a.split(" ").map((w, k) => (
                      <span key={k} aria-hidden="true" style={{ "--k": k } as CSSProperties}>{w}</span>
                    ))}
                  </p>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
