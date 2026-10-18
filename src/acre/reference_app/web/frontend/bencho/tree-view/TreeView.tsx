import { type CSSProperties, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { ChevronRight, File, Folder, FolderOpen } from "lucide-react";

/* ══ Tree view ════════════════════════════════════════════
   A project's files as a tree. Press a folder and its contents
   slide open under it; press it again and they fold away. Press a
   file and it is the one selected.

   ── ONE ROW, ONE MEASURE ────────────────────────────────
   Every row is the same height and every level steps in by one
   indent, so the tree reads as a grid rather than a list of
   different things. A folder and a file differ only in their mark
   and in the chevron the folder carries; the chevron's slot is
   kept empty on a file, so the names of a level all start at the
   same x whatever they are.

   ── THE GUIDE IS THE PARENT'S ───────────────────────────
   A hairline runs down from each open folder through its
   children, at the x of the folder's own chevron, so you can
   follow which level a row belongs to. It is drawn by the group
   of children, not by each row, so it is one line and it grows
   with the group as it opens.

   ── OPENING IS HEIGHT, THEN ROWS ────────────────────────
   The group's height springs from nothing to its content with no
   overshoot — a list that bounces past its own length reads as
   loose — and the rows inside arrive a beat behind each other,
   a few pixels down and faded, so the opening has a direction.

   The frame is the tree fully open, so the wall fits the block
   once; the card inside grows and shrinks from its top. */

type Node = { name: string; kids?: Node[] };

const TREE: Node = {
  name: "Project",
  kids: [
    { name: "Brand", kids: [{ name: "Logo.svg" }, { name: "Colors.json" }] },
    {
      name: "Components",
      kids: [{ name: "Button.tsx" }, { name: "Dropdown.tsx" }, { name: "Tooltip.tsx" }],
    },
    { name: "README.md" },
  ],
};

const W = 264;
const ROW = 32;
const PAD = 8;
/* every row the tree can show at once, so the frame never resizes */
const count = (n: Node): number => 1 + (n.kids ?? []).reduce((s, k) => s + count(k), 0);
const H = count(TREE) * ROW + PAD * 2;

export function TreeView({
  indent = 22,
  guides = true,
  corner = 20,
}: {
  indent?: number;
  guides?: boolean;
  corner?: number;
}) {
  const [open, setOpen] = useState<Set<string>>(() => new Set(["Project", "Project/Components"]));
  const [picked, setPicked] = useState("Project/Components/Button.tsx");

  const toggle = (path: string) => {
    setOpen((s) => {
      const next = new Set(s);
      if (next.has(path)) { next.delete(path); } else { next.add(path); }
      return next;
    });
  };

  const row = (n: Node, path: string, depth: number, i: number) => {
    const folder = !!n.kids;
    const isOpen = folder && open.has(path);
    const on = !folder && picked === path;
    return (
      <motion.li
        key={path}
        className="tre-item"
        initial={depth === 0 ? false : { opacity: 0, y: -4 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0, transition: { duration: 0.16 } }}
        transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1], delay: 0.03 + i * 0.03 }}
      >
        <button
          type="button"
          className="tre-row"
          data-on={on || undefined}
          aria-expanded={folder ? isOpen : undefined}
          aria-current={on || undefined}
          /* the row STARTS at its level rather than padding in to it,
             so its hover and its selection begin right of the guide
             line it hangs from instead of running over it */
          style={{ marginLeft: depth * indent, width: `calc(100% - ${depth * indent}px)` }}
          onClick={() => {
            if (folder) toggle(path);
            else { setPicked(path); }
          }}
        >
          <span className="tre-chev" data-open={isOpen || undefined} aria-hidden="true">
            {folder && <ChevronRight size={14} strokeWidth={2} />}
          </span>
          <span className="tre-mark" aria-hidden="true">
            {folder ? (isOpen ? <FolderOpen size={16} strokeWidth={2} /> : <Folder size={16} strokeWidth={2} />) : <File size={16} strokeWidth={2} />}
          </span>
          <span className="tre-name">{n.name}</span>
        </button>
        <AnimatePresence initial={false}>
          {isOpen && (
            <motion.ul
              key="kids"
              className="tre-kids"
              data-guides={guides || undefined}
              /* under the folder's chevron: its row's 6px pad plus half the 14px mark */
              style={{ ["--tre-x" as string]: `${depth * indent + 13}px` } as CSSProperties}
              initial={{ height: 0 }}
              animate={{ height: "auto" }}
              exit={{ height: 0 }}
              transition={{ type: "spring", duration: 0.42, bounce: 0 }}
            >
              {n.kids!.map((k, j) => row(k, `${path}/${k.name}`, depth + 1, j))}
            </motion.ul>
          )}
        </AnimatePresence>
      </motion.li>
    );
  };

  return (
    <div className="tre" style={{ width: W, height: H, ["--tre-r" as string]: `${corner}px` } as CSSProperties}>
      {/* the card is only as tall as what is open; it grows because
          its groups do, so it needs no animation of its own */}
      <ul className="tre-card" aria-label="Project files">
        {row(TREE, TREE.name, 0, 0)}
      </ul>
    </div>
  );
}
