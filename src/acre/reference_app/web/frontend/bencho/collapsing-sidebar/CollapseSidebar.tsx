import { type CSSProperties, useState } from "react";
import { Calendar, Folder, House, Inbox, PanelLeftClose, PanelLeftOpen, Settings, type LucideIcon } from "lucide-react";

import { GradientAvatar } from "@outpacelabs/avatars";

/* ══ Collapsing sidebar ═══════════════════════════════════
   A sidebar that folds down to its icons and back.

   ── THE ICONS NEVER MOVE ────────────────────────────────
   Every row keeps its icon in the same column, so collapsing is the
   panel closing from the right over a column that stays put; nothing
   your eye was on goes anywhere. The collapsed width is that column
   and its margin, exactly.

   ── THE WORDS LEAVE FIRST, AND COME BACK LAST ───────────
   Shutting, the labels fade before the panel narrows; opening, the
   panel widens and then they fade in. Text is never squeezed or cut
   mid-letter by an edge passing over it, which is what a sidebar
   whose width and words move together looks like. Coming in, each
   word slides out from behind its icon on an ease-out, a row after
   the one above it, so the column reads top to bottom; going, they
   ease back toward the icons together and are gone.

   ── THE HIGHLIGHT IS THE PANEL'S WIDTH ──────────────────
   The active row's ground is one element that slides between rows
   and is as wide as the panel's inside, so it runs the full row when
   open and lands as an exact square round the icon when shut — a
   row is as tall as the icon column is wide. The unread count does
   the same journey in its own way: a number at the row's end, a dot
   on the icon. */

/* ── inlined from site/orb ──────────────────────── */
/* ══ the orb ═══════════════════════════════════════════════
   A voice, drawn. Lifted out of Sounds.tsx when the overlay
   arrived and needed the same disc at three times the size —
   one file, because the alternative is two hue tables that
   agree until somebody retunes a note.

   Everything here is derived from VOICES. Nothing about a
   sound is written down twice. */

function family(hue: number): string[] {
  return [hsl(hue, 88, 64), hsl(hue + 34, 84, 58), hsl(hue - 20, 90, 68)];
}

/* hsl to hex, because the library takes hex and the palette
   above is reasoned about in degrees */
function hsl(h: number, s: number, l: number): string {
  const a = (s / 100) * Math.min(l / 100, 1 - l / 100);
  const f = (n: number) => {
    const k = (n + ((h % 360) + 360) / 30) % 12;
    const v = l / 100 - a * Math.max(-1, Math.min(k - 3, 9 - k, 1));
    return Math.round(255 * v)
      .toString(16)
      .padStart(2, "0");
  };
  return `#${f(0)}${f(8)}${f(4)}`;
}

const ROW = 36;
const GAP = 4;
const PAD = 10;
const OPEN_W = 220;
const SHUT_W = ROW + PAD * 2;

const NAV: { label: string; Icon: LucideIcon; count?: number }[] = [
  { label: "Home", Icon: House },
  { label: "Inbox", Icon: Inbox, count: 3 },
  { label: "Projects", Icon: Folder },
  { label: "Calendar", Icon: Calendar },
  { label: "Settings", Icon: Settings },
];

/* the workspace: a made-up studio, and its picture is one of the bench's
   gradient orbs — the same mesh the sounds and profiles wear */
const WORKSPACE = "Lumen Studio";
const ORB_HUE = 262;

const W = OPEN_W + 40;
const H = 360;

/* bounce 0..100 is how far the panel overshoots as it opens (0 settles
   straight in); speed scales every duration, words and panel alike.
   Shutting never bounces — a panel closing should land, not wobble. */
export function CollapseSidebar({ corner = 20, bounce = 70, speed = 1 }: { corner?: number; bounce?: number; speed?: number }) {
  const [open, setOpen] = useState(true);
  const [active, setActive] = useState(0);

  const toggle = () => { setOpen((o) => !o); };
  const pick = (i: number) => { if (i !== active) { setActive(i); } };

  return (
    <div className="csb-frame" style={{ width: W, height: H } as CSSProperties}>
      <nav
        className="csb"
        data-open={open || undefined}
        aria-label="Sidebar"
        style={{
          width: open ? OPEN_W : SHUT_W,
          ["--csb-r" as string]: `${corner}px`,
          ["--csb-row" as string]: `${ROW}px`,
          ["--csb-pad" as string]: `${PAD}px`,
          ["--csb-s" as string]: `${1 / Math.max(0.2, speed)}`,
          ["--csb-ease-open" as string]: `cubic-bezier(0.34, ${(1 + Math.max(0, Math.min(100, bounce)) * 0.008).toFixed(3)}, 0.5, 1)`,
        } as CSSProperties}
      >
        <div className="csb-head" style={{ ["--k" as string]: 0 } as CSSProperties}>
          <span className="csb-mark" aria-hidden="true">
            {/* drawn at 1.45× and cropped, as the orbs are: the middle of the
                mesh is where it blends, and at full frame a small square of
                it reads as one flat colour */}
            <span className="csb-orb">
              <GradientAvatar seed={WORKSPACE} size={34} radius={0} colors={family(ORB_HUE)} />
            </span>
          </span>
          <span className="csb-label csb-name">{WORKSPACE}</span>
        </div>

        <div className="csb-list">
          <span
            className="csb-hl"
            aria-hidden="true"
            style={{ translate: `0 ${active * (ROW + GAP)}px` }}
          />
          {NAV.map(({ label, Icon, count }, i) => (
            <button
              key={label}
              type="button"
              className="csb-item"
              style={{ ["--k" as string]: i + 1 } as CSSProperties}
              data-on={i === active || undefined}
              aria-current={i === active ? "page" : undefined}
              aria-label={open ? undefined : label}
              title={open ? undefined : label}
              onClick={() => pick(i)}
            >
              <span className="csb-ic">
                <Icon size={16} strokeWidth={2} aria-hidden="true" />
                {count ? <span className="csb-dot" aria-hidden="true" /> : null}
              </span>
              <span className="csb-label">{label}</span>
              {count ? <span className="csb-label csb-count">{count}</span> : null}
            </button>
          ))}
        </div>

        <div className="csb-foot">
          <button
            type="button"
            className="csb-item"
            style={{ ["--k" as string]: NAV.length + 1 } as CSSProperties}
            aria-expanded={open}
            aria-label={open ? "Collapse sidebar" : "Expand sidebar"}
            onClick={toggle}
          >
            <span className="csb-ic">
              {open
                ? <PanelLeftClose size={16} strokeWidth={2} aria-hidden="true" />
                : <PanelLeftOpen size={16} strokeWidth={2} aria-hidden="true" />}
            </span>
            <span className="csb-label">Collapse</span>
          </button>
        </div>
      </nav>
    </div>
  );
}
