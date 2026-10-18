import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion, useAnimationControls } from "framer-motion";
import { X } from "lucide-react";

/* ══ Tag input ════════════════════════════════════════════
   A field of tags. Type and press Enter, Tab or a comma and the
   text springs out into a chip; Backspace on an empty field
   turns the last chip red, and a second Backspace takes it out.

   ── LAYOUT IS ANIMATED, NOT PLACED ──────────────────────
   Every chip is a framer layout element, and so is the field.
   A chip arriving pushes the text along; a chip leaving lets the
   rest close the gap; a row that fills wraps and the field grows
   to hold it — all of it measured by the browser and eased by
   the same spring, so nothing here knows where anything goes.

   ── A DUPLICATE IS ANSWERED, NOT ADDED ──────────────────
   Typing a tag that is already there shakes the one that is,
   rather than adding it twice or silently doing nothing. At
   the Max the whole field shakes and says so.

   ── ARMING BEFORE DELETING ──────────────────────────────
   One Backspace on an empty field only marks the last chip;
   the second takes it. Holding Backspace to clear a word should
   not carry on into the tags without anybody noticing. */

const START = ["Design", "Motion", "React"];
const KNOWN = [
  "Figma", "Framer", "Frontend", "Motion", "Mobile", "Research", "Prototyping",
  "Typography", "Tokens", "Accessibility", "Animation", "Branding", "Design", "React",
];

type Tag = { id: number; text: string };

let uid = 0;
const make = (text: string): Tag => ({ id: ++uid, text });

export function Tags({
  /* how springy a chip lands, 0..100 */
  bounce = 40,
  max = 6,
  suggest = "On",
  corner = 20,
}: {
  bounce?: number;
  max?: number;
  suggest?: string;
  corner?: number;
} = {}) {
  const [tags, setTags] = useState<Tag[]>(() => START.map(make));
  const [text, setText] = useState("");
  const [armed, setArmed] = useState(false);
  const [shook, setShook] = useState<{ id: number; n: number } | null>(null);
  const [pick, setPick] = useState(-1);
  const [focus, setFocus] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const field = useAnimationControls();

  const spring = { type: "spring" as const, bounce: (bounce / 100) * 0.55, duration: 0.42 };
  const full = tags.length >= max;

  const q = text.trim().toLowerCase();
  const options = suggest === "On" && q
    ? KNOWN.filter((k) => k.toLowerCase().includes(q) && !tags.some((t) => t.text.toLowerCase() === k.toLowerCase())).slice(0, 4)
    : [];
  useEffect(() => { setPick(-1); }, [q]);

  const refuse = () => {
    field.start({ x: [0, -6, 5, -3, 2, 0], transition: { duration: 0.42 } });
  };

  const add = (raw: string) => {
    const t = raw.trim().replace(/,+$/, "").trim();
    if (!t) return;
    const same = tags.find((x) => x.text.toLowerCase() === t.toLowerCase());
    if (same) {
      setShook((s) => ({ id: same.id, n: (s?.n ?? 0) + 1 }));
      setText("");
      return;
    }
    if (full) { refuse(); return; }
    setTags((l) => [...l, make(t)]);
    setText("");
    setArmed(false);
  };

  const remove = (id: number) => {
    setTags((l) => l.filter((t) => t.id !== id));
    setArmed(false);
    input.current?.focus({ preventScroll: true });
  };

  const onKey = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "ArrowDown" && options.length) {
      e.preventDefault();
      setPick((p) => (p + 1) % options.length);
      return;
    }
    if (e.key === "ArrowUp" && options.length) {
      e.preventDefault();
      setPick((p) => (p <= 0 ? options.length - 1 : p - 1));
      return;
    }
    if (e.key === "Enter" || (e.key === "Tab" && text.trim())) {
      e.preventDefault();
      add(pick >= 0 && options[pick] ? options[pick] : text);
      return;
    }
    if (e.key === "Escape") {
      setText("");
      return;
    }
    if (e.key === "Backspace" && !text && tags.length) {
      e.preventDefault();
      if (armed) remove(tags[tags.length - 1].id);
      else { setArmed(true); }
      return;
    }
    if (armed) setArmed(false);
  };

  const r = Math.max(0, corner);

  return (
    <div className="tgi" style={{ "--tgi-r": `${r}px`, "--tgi-in": `${Math.max(0, r - 6)}px` } as React.CSSProperties}>
      <motion.div
        layout
        transition={spring}
        animate={field}
        className="tgi-field"
        /* inline, so framer can keep the corner round while it
           animates the field's height with a scale */
        style={{ borderRadius: r }}
        data-focus={focus || undefined}
        onPointerDown={(e) => {
          if (e.target === e.currentTarget) {
            e.preventDefault();
            input.current?.focus({ preventScroll: true });
          }
        }}
      >
        <AnimatePresence initial={false} mode="popLayout">
          {tags.map((t, i) => (
            <motion.span
              key={t.id}
              layout
              className="tgi-chip"
              data-armed={(armed && i === tags.length - 1) || undefined}
              initial={{ opacity: 0, scale: 0.6, y: 4 }}
              animate={
                shook?.id === t.id
                  ? { opacity: 1, scale: 1, y: 0, x: [0, -4, 4, -3, 2, 0], transition: { x: { duration: 0.42 }, default: spring } }
                  : { opacity: 1, scale: 1, y: 0, x: 0, transition: spring }
              }
              exit={{ opacity: 0, scale: 0.6, transition: { duration: 0.16 } }}
              /* the shake is keyed so a second duplicate shakes again */
              data-shake={shook?.id === t.id ? shook.n : undefined}
            >
              {t.text}
              <button
                type="button"
                className="tgi-x"
                aria-label={`Remove ${t.text}`}
                tabIndex={-1}
                onPointerDown={(e) => e.preventDefault()}
                onClick={() => remove(t.id)}
              >
                <X size={14} strokeWidth={2} />
              </button>
            </motion.span>
          ))}
          <motion.input
            key="input"
            layout
            transition={spring}
            ref={input}
            className="tgi-input"
            value={text}
            placeholder={full ? `Max ${max} tags` : tags.length ? "Add tag" : "Add a tag…"}
            aria-label="Add a tag"
            onChange={(e) => {
              const v = e.target.value;
              if (v.includes(",")) {
                add(v);
                return;
              }
              setText(v);
            }}
            onKeyDown={onKey}
            onFocus={() => setFocus(true)}
            onBlur={() => { setFocus(false); setArmed(false); }}
          />
        </AnimatePresence>

        <AnimatePresence>
          {focus && options.length > 0 && (
            <motion.ul
              className="tgi-menu"
              role="listbox"
              initial={{ opacity: 0, y: -4, scale: 0.98 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: -4, scale: 0.98, transition: { duration: 0.16 } }}
              transition={{ type: "spring", bounce: 0.25, duration: 0.22 }}
            >
              {options.map((o, i) => (
                <li
                  key={o}
                  role="option"
                  aria-selected={i === pick}
                  data-on={i === pick || undefined}
                  onPointerDown={(e) => { e.preventDefault(); add(o); }}
                  onPointerEnter={() => setPick(i)}
                >
                  {o}
                </li>
              ))}
            </motion.ul>
          )}
        </AnimatePresence>
      </motion.div>
    </div>
  );
}
