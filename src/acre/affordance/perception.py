"""Pixel perception: a screenshot becomes titles, links, buttons, fields, label/value pairs and table rows.

Candidates come from pixels only: OCR text segments (Windows.Media.Ocr) and rectangles found
with OpenCV. A gradient-boosting classifier assigns each candidate a role. It is trained with the
DOM as teacher: on training screens the DOM says which role each candidate really has; at run
time the DOM is never read. Structure (which label belongs to which field, which cells form a row)
is assembled from geometry.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np

from .ocr import Word

SEGMENT_ROLES = ("title", "nav_link", "link", "cell_link", "button", "label", "value", "header", "cell",
                 "alert", "text", "input_value")
BOX_ROLES = ("none", "input", "select", "button")

# DOM teacher: roles of text-bearing elements and of control boxes, in CSS pixels
TEACHER_JS = r"""
() => {
  const out = [];
  const add = (el, role) => { const r = el.getBoundingClientRect(); if (r.width > 0 && r.height > 0)
    out.push({role, x: r.x, y: r.y, w: r.width, h: r.height}); };
  const main = document.querySelector('main') || document.body;
  document.querySelectorAll('nav a').forEach(a => add(a, 'nav_link'));
  main.querySelectorAll('h1').forEach(e => add(e, 'title'));
  main.querySelectorAll('td a').forEach(e => add(e, 'cell_link'));
  main.querySelectorAll('a').forEach(e => { if (!e.closest('td')) add(e, 'link'); });
  main.querySelectorAll('button').forEach(e => add(e, 'button'));
  main.querySelectorAll('label, dt').forEach(e => add(e, 'label'));
  main.querySelectorAll('dd').forEach(e => add(e, 'value'));
  main.querySelectorAll('th').forEach(e => add(e, 'header'));
  main.querySelectorAll('td').forEach(e => { if (!e.querySelector('a')) add(e, 'cell'); });
  main.querySelectorAll('[role=alert]').forEach(e => add(e, 'alert'));
  main.querySelectorAll('p, li').forEach(e => { if (!e.querySelector('a,button,input,select,label')) add(e, 'text'); });
  const boxes = [];
  main.querySelectorAll('input, select, button').forEach(e => { const r = e.getBoundingClientRect();
    if (r.width > 0) boxes.push({role: e.tagName === 'SELECT' ? 'select' : e.tagName === 'BUTTON' ? 'button' : 'input',
                                 x: r.x, y: r.y, w: r.width, h: r.height}); });
  return {elements: out, boxes};
}
"""


@dataclass
class Segment:
    text: str
    x: int
    y: int
    w: int
    h: int
    role: str = "text"

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2


@dataclass
class Box:
    x: int
    y: int
    w: int
    h: int
    role: str = "none"
    text: str = ""

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2

    def contains(self, px: float, py: float, pad: int = 0) -> bool:
        return self.x - pad <= px <= self.x + self.w + pad and self.y - pad <= py <= self.y + self.h + pad


WORD_GAP = 0.7  # x text height. Measured on DOM-labelled screens: 0.9 merged adjacent links in small
# fonts (legacy 7.2% of segments spanned two elements, 1.4% at 0.7); 0.5 split hundreds of phrases.


def segments_from_words(words: Sequence[Word]) -> List[Segment]:
    """Group OCR words into segments: same OCR line and a horizontal gap below WORD_GAP x height."""
    segs: List[Segment] = []
    for line in sorted({w.line for w in words}):
        row = sorted((w for w in words if w.line == line), key=lambda w: w.x)
        cur: List[Word] = []
        for w in row:
            if cur and w.x - cur[-1].x2 > WORD_GAP * max(cur[-1].h, w.h):
                segs.append(_merge(cur))
                cur = []
            cur.append(w)
        if cur:
            segs.append(_merge(cur))
    return segs


def _merge(words: List[Word]) -> Segment:
    x, y = min(w.x for w in words), min(w.y for w in words)
    return Segment(" ".join(w.text for w in words), x, y, max(w.x2 for w in words) - x, max(w.y2 for w in words) - y)


def detect_boxes(img: np.ndarray) -> List[Box]:
    """Rectangles that look like controls: closed contours, roughly rectangular, control-sized."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 30, 90)
    edges = cv2.dilate(edges, np.ones((2, 2), np.uint8))
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    boxes: List[Box] = []
    for c in contours:
        x, y, w, h = cv2.boundingRect(c)
        if not (40 <= w <= 0.95 * img.shape[1] and 24 <= h <= 110 and w / h >= 1.3):
            continue
        if cv2.contourArea(c) < 0.6 * w * h:  # outline must enclose most of its bounding rectangle
            continue
        if not _straight_sides(edges, x, y, w, h):  # bold letters can enclose a rectangle too
            continue
        boxes.append(Box(x, y, w, h))
    # drop near-duplicates (inner and outer edge of one border)
    boxes.sort(key=lambda b: b.w * b.h, reverse=True)
    kept: List[Box] = []
    for b in boxes:
        if not any(_iou(b, k) > 0.6 for k in kept):
            kept.append(b)
    return kept


def _straight_sides(edges: np.ndarray, x: int, y: int, w: int, h: int, band: int = 4, cover: float = 0.85) -> bool:
    """All four sides of a control are continuous lines: most positions along each side have an edge pixel."""
    top = edges[y:y + band, x + band:x + w - band].any(axis=0)
    bottom = edges[y + h - band:y + h, x + band:x + w - band].any(axis=0)
    left = edges[y + band:y + h - band, x:x + band].any(axis=1)
    right = edges[y + band:y + h - band, x + w - band:x + w].any(axis=1)
    return all(side.size and side.mean() >= cover for side in (top, bottom, left, right))


def drop_boxes_cutting_words(boxes: List[Box], words: Sequence[Word]) -> List[Box]:
    """A control holds whole words. A rectangle that a word runs across (bold letters can close
    one) is not a control."""
    def cuts(b: Box, w: Word) -> bool:
        vertical = min(b.y + b.h, w.y2) - max(b.y, w.y) > 0.5 * w.h
        crosses = (w.x < b.x < w.x2 - 0.15 * w.w) or (w.x + 0.15 * w.w < b.x + b.w < w.x2)
        return vertical and crosses
    return [b for b in boxes if not any(cuts(b, w) for w in words)]


def _iou(a, b) -> float:
    x1, y1 = max(a.x, b.x), max(a.y, b.y)
    x2, y2 = min(a.x + a.w, b.x + b.w), min(a.y + a.h, b.y + b.h)
    inter = max(0, x2 - x1) * max(0, y2 - y1)
    union = a.w * a.h + b.w * b.h - inter
    return inter / union if union else 0.0


# --- features -----------------------------------------------------------------------------------

def _colors(img: np.ndarray, x: int, y: int, w: int, h: int) -> Tuple[np.ndarray, np.ndarray]:
    H, W = img.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    patch = img[y0:y1, x0:x1].reshape(-1, 3).astype(np.float32)
    if len(patch) == 0:
        return np.zeros(3), np.zeros(3)
    ring = np.concatenate([img[max(0, y0 - 3):y0, x0:x1].reshape(-1, 3), img[y1:min(H, y1 + 3), x0:x1].reshape(-1, 3)])
    bg = np.median(ring if len(ring) else patch, axis=0).astype(np.float32)
    dist = np.linalg.norm(patch - bg, axis=1)
    fg = patch[dist >= np.quantile(dist, 0.85)].mean(axis=0)
    return fg, bg


def _hsv(bgr: np.ndarray) -> np.ndarray:
    px = np.uint8([[np.clip(bgr, 0, 255)]])
    return cv2.cvtColor(px, cv2.COLOR_BGR2HSV)[0, 0].astype(np.float32)


# Features describe an element relative to its own page and neighbours, not in absolute colours or
# sizes: a classifier trained on a handful of themes otherwise learns those themes, not the roles.

def _chroma(bgr: np.ndarray) -> float:
    """How coloured a colour is (max - min channel). HSV saturation is unusable for dark colours: near
    black text gets the maximum saturation from a one-unit channel difference."""
    return float(np.max(bgr) - np.min(bgr))


def _lum(bgr: np.ndarray) -> float:
    return float(0.114 * bgr[0] + 0.587 * bgr[1] + 0.299 * bgr[2])


def page_context(img: np.ndarray, segs: List[Segment]) -> Dict[str, Any]:
    """The page's own background, ordinary text colour and text height, plus each segment's colours."""
    small = (img[::8, ::8] // 16).reshape(-1, 3)
    values, counts = np.unique(small, axis=0, return_counts=True)
    page_bg = values[counts.argmax()].astype(np.float32) * 16 + 8
    colours = [_colors(img, s.x, s.y, s.w, s.h) for s in segs]
    body = np.median(np.array([fg for fg, _ in colours]), axis=0) if segs else np.zeros(3, np.float32)
    med_h = float(np.median([s.h for s in segs])) if segs else 20.0
    return {"page_bg": page_bg, "body_fg": body, "med_h": med_h, "colours": colours,
            "local_bg": [_local_bg(img, s.x, s.y, s.w, s.h, med_h) for s in segs]}


def _local_bg(img: np.ndarray, x: int, y: int, w: int, h: int, med_h: float) -> np.ndarray:
    """The background of the area around an element: a header row or a nav bar differs from it, text on
    a panel does not, whatever colour the panel has."""
    H, W = img.shape[:2]
    r = int(4 * med_h)
    window = img[max(0, y - r):min(H, y + h + r):2, max(0, x - 2 * r):min(W, x + w + 2 * r):2].reshape(-1, 3)
    return np.median(window, axis=0).astype(np.float32) if len(window) else np.zeros(3, np.float32)


def _underlined(img: np.ndarray, s: Segment, fg: np.ndarray) -> float:
    """How much of the segment's width one row in its text colour covers, in the lower half of the text
    and just below it. An underline covers nearly all of it; no row through letters does (descenders
    such as the g in "Back" push the OCR box past the underline, so the box edge is not enough)."""
    H, W = img.shape[:2]
    band = img[max(0, s.y + s.h // 2):min(H, s.y + s.h + 6), max(0, s.x):min(W, s.x + s.w)].astype(np.float32)
    if band.size == 0:
        return 0.0
    close = np.linalg.norm(band - fg, axis=2) < 60
    return float(close.mean(axis=1).max())


def _box_neighbours(b: Box, boxes: List[Box]) -> Tuple[int, int]:
    """(boxes touching it side by side in a row, boxes stacked on it with the same left edge and width)."""
    touching = sum(1 for o in boxes if o is not b and abs(o.cy - b.cy) < 0.3 * b.h and
                   (abs(o.x - (b.x + b.w)) < 8 or abs(b.x - (o.x + o.w)) < 8))
    stacked = sum(1 for o in boxes if o is not b and abs(o.x - b.x) < 6 and abs(o.w - b.w) < 6 and o.y != b.y)
    return touching, stacked


def signature(segs: List[Segment]) -> List[Tuple[str, int, int]]:
    """What a screen is remembered by for persistence: its texts and where they stood."""
    return [(s.text, s.x, s.y) for s in segs]


def persistence(segs: List[Segment], memory: Sequence[List[Tuple[str, int, int]]], tol: int = 12) -> List[float]:
    """Per segment: the share of other screens of the same app with the same text in the same place.
    Navigation and other chrome persist on every screen; titles, labels and values do not."""
    if not memory:
        return [0.0] * len(segs)
    out = []
    for s in segs:
        hits = sum(1 for screen in memory
                   if any(t == s.text and abs(x - s.x) <= tol and abs(y - s.y) <= tol for t, x, y in screen))
        out.append(hits / len(memory))
    return out


def segment_features(img: np.ndarray, segs: List[Segment], boxes: List[Box], ctx: Optional[Dict[str, Any]] = None,
                     memory: Optional[Sequence[List[Tuple[str, int, int]]]] = None) -> np.ndarray:
    H, W = img.shape[:2]
    ctx = ctx or page_context(img, segs)
    persist = persistence(segs, memory or [])
    med_h, page_bg, body = ctx["med_h"], ctx["page_bg"], ctx["body_fg"]
    neighbours = {id(b): _box_neighbours(b, boxes) for b in boxes}
    fg_of = {id(s): c[0] for s, c in zip(segs, ctx["colours"])}
    rows = []
    for s, (fg, bg), around, kept in zip(segs, ctx["colours"], ctx["local_bg"], persist):
        inside = [b for b in boxes if b.contains(s.cx, s.cy, pad=2)]
        box = min(inside, key=lambda b: b.w * b.h) if inside else None
        touch, stack = neighbours[id(box)] if box else (0, 0)
        same_row = [o for o in segs if o is not s and abs(o.cy - s.cy) < 0.6 * max(o.h, s.h)]
        left = [o for o in same_row if o.cx < s.cx]
        right = [o for o in same_row if o.cx > s.cx]
        same_col = sum(1 for o in segs if o is not s and abs(o.x - s.x) < 0.4 * med_h)
        box_right = [b for b in boxes if b is not box and abs(b.cy - s.cy) < 0.6 * b.h and b.x >= s.x + s.w - 4]
        box_below = [b for b in boxes if b is not box and 0 <= b.y - (s.y + s.h) < 2.5 * med_h and abs(b.x - s.x) < 2 * med_h]
        similar_row = sum(1 for o in same_row if np.linalg.norm(fg_of[id(o)] - fg) < 40)
        t = s.text
        rows.append([
            s.x / W, s.y / H, s.w / W, s.h / med_h, len(t),
            sum(c.isdigit() for c in t) / max(1, len(t)), sum(c.isupper() for c in t) / max(1, len(t)),
            float("@" in t), float(bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", t))), float(bool(re.fullmatch(r"-?\d+", t))),
            float(t.endswith(":")), float(len(t.split())), float(t[:1].isupper()),
            # colour, relative to this page
            float(np.linalg.norm(fg - body)), float(np.linalg.norm(bg - around)), float(np.linalg.norm(fg - bg)),
            _chroma(fg), _chroma(bg) - _chroma(around), (_lum(bg) - _lum(around)) / 255, (_lum(fg) - _lum(body)) / 255, _underlined(img, s, fg),
            # the box the text sits in
            float(box is not None), (box.w / W) if box else 0.0, (box.h / med_h) if box else 0.0,
            (abs(s.cx - box.cx) / box.w) if box else 0.0, (abs(s.x - box.x) / max(1, box.w)) if box else 0.0,
            float(touch), float(stack),
            (float(np.linalg.norm(_colors(img, box.x, box.y, box.w, box.h)[1] - around)) if box else 0.0),
            # neighbours
            len(same_row), len(left), len(right), similar_row, same_col,
            ((s.x - max(o.x + o.w for o in left)) / med_h) if left else -1.0,
            ((min(b.x for b in box_right) - (s.x + s.w)) / med_h) if box_right else -1.0,
            float(bool(box_below)),
            float(s.x < 0.2 * W), float(s.y < 0.08 * H),
            kept, float(len(memory or [])),
        ])
    return np.array(rows, dtype=np.float32).reshape(len(segs), -1)


def box_features(img: np.ndarray, boxes: List[Box], segs: List[Segment], ctx: Optional[Dict[str, Any]] = None) -> np.ndarray:
    H, W = img.shape[:2]
    ctx = ctx or page_context(img, segs)
    med_h, page_bg = ctx["med_h"], ctx["page_bg"]
    rows = []
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    for b in boxes:
        inner = img[b.y + 3:b.y + b.h - 3, b.x + 3:b.x + b.w - 3].reshape(-1, 3).astype(np.float32)
        fill = np.median(inner, axis=0) if len(inner) else np.zeros(3)
        std = float(inner.std()) if len(inner) else 0.0
        right = gray[b.y + 3:b.y + b.h - 3, b.x + int(0.8 * b.w):b.x + b.w - 3]
        left = gray[b.y + 3:b.y + b.h - 3, b.x + 3:b.x + int(0.2 * b.w)]
        texts = [s for s in segs if b.contains(s.cx, s.cy, pad=2)]
        centred = min((abs(s.cx - b.cx) / b.w for s in texts), default=1.0)
        lefty = min((abs(s.x - b.x) / b.w for s in texts), default=1.0)
        touch, stack = _box_neighbours(b, boxes)
        label_left = [s for s in segs if s not in texts and abs(s.cy - b.cy) < 0.6 * b.h and s.x + s.w <= b.x + 4]
        text_fg = _colors(img, texts[0].x, texts[0].y, texts[0].w, texts[0].h)[0] if texts else fill
        around = _local_bg(img, b.x, b.y, b.w, b.h, med_h)
        rows.append([b.x / W, b.y / H, b.w / W, b.h / med_h, b.w / b.h,
                     float(np.linalg.norm(fill - around)), (_lum(fill) - _lum(around)) / 255, _chroma(fill), std,
                     float(right.std()) if right.size else 0.0, float(left.std()) if left.size else 0.0,
                     len(texts), centred, lefty, sum(len(s.text) for s in texts),
                     float(np.linalg.norm(text_fg - fill)), float(touch), float(stack),
                     float(bool(label_left)), ((b.x - max(s.x + s.w for s in label_left)) / med_h) if label_left else -1.0])
    return np.array(rows, dtype=np.float32).reshape(len(boxes), -1)


# --- DOM teacher --------------------------------------------------------------------------------

def teacher_labels(teacher: Dict[str, Any], segs: List[Segment], boxes: List[Box], scale: float):
    """Label pixel candidates with the role of the DOM element under them (training only)."""
    els = [Box(int(e["x"] * scale), int(e["y"] * scale), int(e["w"] * scale), int(e["h"] * scale), e["role"])
           for e in teacher["elements"]]
    ctl = [Box(int(e["x"] * scale), int(e["y"] * scale), int(e["w"] * scale), int(e["h"] * scale), e["role"])
           for e in teacher["boxes"]]
    seg_labels = []
    for s in segs:
        if any(c.role in ("input", "select") and c.contains(s.cx, s.cy) for c in ctl):
            seg_labels.append("input_value")
            continue
        hits = [e for e in els if e.contains(s.cx, s.cy, pad=2)]
        seg_labels.append(min(hits, key=lambda e: e.w * e.h).role if hits else "text")
    box_labels = []
    for b in boxes:
        best = max(ctl, key=lambda c: _iou(b, c), default=None)
        box_labels.append(best.role if best is not None and _iou(b, best) > 0.5 else "none")
    return seg_labels, box_labels


# --- classifier ---------------------------------------------------------------------------------

class RoleModel:
    def __init__(self, seg_model=None, box_model=None):
        self.seg_model = seg_model
        self.box_model = box_model

    @classmethod
    def train(cls, seg_X, seg_y, box_X, box_y, seed: int = 0) -> "RoleModel":
        from sklearn.ensemble import HistGradientBoostingClassifier
        seg = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.08, random_state=seed).fit(seg_X, seg_y)
        box = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.08, random_state=seed).fit(box_X, box_y)
        return cls(seg, box)

    def save(self, path: Path) -> None:
        import joblib
        joblib.dump({"seg": self.seg_model, "box": self.box_model}, path)

    @classmethod
    def load(cls, path: Path) -> "RoleModel":
        import joblib
        data = joblib.load(path)
        return cls(data["seg"], data["box"])

    # navigation is whatever stays put across screens; with enough screens seen, a segment that does not
    # persist is never navigation, whatever it looks like
    MIN_MEMORY, MIN_PERSISTENCE, NAV_PERSISTENCE = 3, 0.4, 0.8

    def predict_segments(self, X: np.ndarray, exclude_value: bool = False) -> np.ndarray:
        """Segment roles; the last two feature columns are persistence and the number of screens remembered.
        ``exclude_value``: field values are assigned by their box (see classify), never predicted."""
        proba = self.seg_model.predict_proba(X)
        classes = list(self.seg_model.classes_)
        if "nav_link" in classes:
            nav = classes.index("nav_link")
            enough = X[:, -1] >= self.MIN_MEMORY
            proba[enough & (X[:, -2] < self.MIN_PERSISTENCE), nav] = -1.0
            # and what stays put on most screens is navigation (or other chrome, which is harmless to click)
            proba[enough & (X[:, -2] >= self.NAV_PERSISTENCE), nav] = 2.0
        if exclude_value and "input_value" in classes:
            proba[:, classes.index("input_value")] = -1.0
        return np.array(classes, dtype=object)[proba.argmax(axis=1)]

    def classify(self, img: np.ndarray, segs: List[Segment], boxes: List[Box], memory=None) -> None:
        """Boxes first; then text, where the box a text sits in decides: the text in a field is its
        value, the text in a button is the button, and text outside a field is never a field value."""
        ctx = page_context(img, segs)
        if boxes:
            for b, role in zip(boxes, self.box_model.predict(box_features(img, boxes, segs, ctx))):
                b.role = str(role)
                # boxes that touch side by side form a table row (shaded column headers), not buttons
                if b.role == "button" and _box_neighbours(b, boxes)[0] > 0:
                    b.role = "none"
        if not segs:
            return
        roles = self.predict_segments(segment_features(img, segs, boxes, ctx, memory), exclude_value=True)
        for s, role in zip(segs, roles):
            inside = [b for b in boxes if b.role != "none" and b.contains(s.cx, s.cy, pad=2)]
            box = min(inside, key=lambda b: b.w * b.h) if inside else None
            if box is not None and box.role in ("input", "select"):
                s.role = "input_value"
            elif box is not None and box.role == "button":
                s.role = "button"
            else:
                s.role = str(role)


# --- structure ----------------------------------------------------------------------------------

DATE_HINT = re.compile(r"^(dd|mm|jjjj|yyyy|tt)[-/.](dd|mm|jjjj|yyyy|tt)[-/.](dd|mm|jjjj|yyyy|tt)$", re.I)


@dataclass
class Control:
    kind: str  # input | select | date
    label: str
    value: str
    box: Box
    label_x: int = 0
    label_y: int = 0


@dataclass
class Screen:
    title: str
    links: List[Dict[str, Any]] = field(default_factory=list)   # text, x, y, in_nav, in_table
    buttons: List[Dict[str, Any]] = field(default_factory=list)  # text, x, y, context
    controls: List[Control] = field(default_factory=list)
    kv: Dict[str, str] = field(default_factory=dict)
    rows: List[Dict[str, Any]] = field(default_factory=list)     # key, x, y, values
    alerts: List[str] = field(default_factory=list)
    text: str = ""
    date_order: Optional[str] = None


def _same_row(a, b) -> bool:
    return abs(a.cy - b.cy) < 0.6 * max(a.h, b.h)


def clean_label(text: str) -> str:
    """The same field is "Status *" on a form and "Status:" on a detail screen."""
    return text.strip().rstrip(":*").strip()


LABEL_LIKE = ("label", "button", "text", "cell", "value", "header")


def assemble(segs: List[Segment], boxes: List[Box]) -> Screen:
    titles = sorted((s for s in segs if s.role == "title"), key=lambda s: -s.h)
    screen = Screen(title=titles[0].text if titles else "")
    screen.text = " ".join(s.text for s in sorted(segs, key=lambda s: (s.y, s.x)) if s.role in ("text", "title", "alert"))
    screen.alerts = [s.text for s in segs if s.role == "alert"]

    ctl_boxes = [b for b in boxes if b.role in ("input", "select")]
    btn_boxes = [b for b in boxes if b.role == "button"]
    used = set()
    # "Name" stands in the same place on many screens of an app and so looks like navigation; right
    # beside a field, or right above and aligned with it, it is that field's label
    for s in segs:
        if s.role == "nav_link" and any(
                (abs(s.cy - b.cy) < 0.6 * b.h and 0 <= b.x - (s.x + s.w) < 3 * b.h)
                or (abs(s.x - b.x) <= 12 and 0 <= b.y - (s.y + s.h) < 0.8 * b.h) for b in ctl_boxes):
            s.role = "label"
    for s in segs:
        if s.role in ("nav_link", "link", "cell_link"):
            screen.links.append({"text": s.text, "x": s.cx, "y": s.cy, "in_nav": s.role == "nav_link",
                                 "in_table": s.role == "cell_link"})
    labels = [s for s in segs if s.role == "label"]
    # what stands next to a field names it, whatever its role was read as, unless it sits in a box itself
    boxed = lambda s: any(b.role != "none" and b.contains(s.cx, s.cy, 2) for b in boxes)
    namers = [s for s in segs if s.role in LABEL_LIKE and not boxed(s)]
    for b in sorted(ctl_boxes, key=lambda b: b.y):
        inside = [s for s in segs if b.contains(s.cx, s.cy, 2) and s.role in ("input_value", "value", "cell", "text")]
        value = " ".join(s.text for s in sorted(inside, key=lambda s: s.x))
        # label: nearest label segment on the same row to the left, else directly above
        row = [l for l in namers if abs(l.cy - b.cy) < 0.6 * b.h and l.cx < b.x]
        above = [l for l in namers if l.y + l.h <= b.y + 2 and b.y - (l.y + l.h) < 2 * b.h and abs(l.x - b.x) < b.w]
        lab = max(row, key=lambda l: l.x) if row else (max(above, key=lambda l: l.y) if above else None)
        if lab is None:
            continue
        kind = b.role
        if DATE_HINT.match(value.replace(" ", "")):
            screen.date_order = value.replace(" ", "")
            kind, value = "date", ""
        elif re.fullmatch(r"\d{2}[-/.]\d{2}[-/.]\d{4}", value.replace(" ", "")):
            kind = "date"
        screen.controls.append(Control(kind, clean_label(lab.text), value, b, lab.x, lab.y))
        used.add(id(lab))

    # buttons: a button-role segment, or the text inside a box classified as button
    btn_segs = [s for s in segs if s.role == "button" or any(b.contains(s.cx, s.cy, 2) for b in btn_boxes)]
    for s in btn_segs:
        if s.role in ("nav_link", "link", "cell_link", "input_value") or id(s) in used:
            continue
        above = [o for o in segs if o.role == "text" and o.y + o.h <= s.y and s.y - (o.y + o.h) < 4 * s.h
                 and o.x < s.x + s.w]
        context = max(above, key=lambda o: o.y).text if above else ""
        screen.buttons.append({"text": s.text, "x": s.cx, "y": s.cy, "context": context, "boxed": boxed(s)})
        used.add(id(s))

    # "Status:  New" is a pair whatever roles the two texts were read as
    for s in segs:
        if not s.text.rstrip().endswith(":") or id(s) in used or boxed(s) or clean_label(s.text) in screen.kv:
            continue
        right = [o for o in segs if o is not s and _same_row(s, o) and o.x > s.x and not boxed(o)
                 and o.role not in ("nav_link", "button") and not o.text.rstrip().endswith(":")]
        if right:
            screen.kv[clean_label(s.text)] = min(right, key=lambda o: o.x).text

    # label/value pairs: a label with a value on its row to the right (detail screens)
    values = [s for s in segs if s.role == "value" and not s.text.rstrip().endswith(":")]
    for lab in labels:
        if id(lab) in used or clean_label(lab.text) in screen.kv:
            continue
        right = [v for v in values if _same_row(lab, v) and v.x > lab.x]
        if right:
            screen.kv[clean_label(lab.text)] = min(right, key=lambda v: v.x).text
            continue
        # stacked layout: the value directly under its label
        below = [v for v in values if v.y >= lab.y + lab.h - 2 and v.y - (lab.y + lab.h) < 2 * lab.h
                 and abs(v.x - lab.x) < 2 * lab.h]
        if below:
            screen.kv[clean_label(lab.text)] = min(below, key=lambda v: v.y).text

    # table rows: cells grouped by row; a row is known by its link. Column names come from header
    # segments when there are any, so one missed header does not hide the whole table.
    headers = sorted((s for s in segs if s.role == "header"), key=lambda s: s.x)
    cells = [s for s in segs if s.role in ("cell", "cell_link")]
    for s in sorted(cells, key=lambda s: s.cy):
        row = next((r for r in screen.rows if abs(r["y"] - s.cy) < 0.6 * s.h), None)
        if row is None:
            row = {"key": None, "x": None, "y": s.cy, "cells": []}
            screen.rows.append(row)
        row["cells"].append(s)
        # a row can hold several links (record, project, person); the leftmost is the record's own
        if s.role == "cell_link" and (row["key"] is None or s.cx < row["x"]):
            row["key"], row["x"] = s.text, s.cx
    for row in screen.rows:
        cells_in_row = sorted(row.pop("cells"), key=lambda s: s.x)
        if headers:
            row["values"] = {min(headers, key=lambda h: abs(h.x - c.x)).text: c.text for c in cells_in_row}
        else:
            row["values"] = {f"column {i + 1}": c.text for i, c in enumerate(cells_in_row)}
    screen.rows = [r for r in screen.rows if r["key"] is not None]
    return screen


def read_words(img_path: str, ocr, boxes: Optional[List[Box]] = None) -> List[Word]:
    """Two OCR passes. OCR drops or shifts text that shares a line with a coloured control, so
    the second pass reads the screen with every control box painted over in its surrounding
    colour: text outside boxes comes from that pass, text inside boxes from the first."""
    img = cv2.imread(img_path)
    first = ocr.read(img_path)
    boxes = drop_boxes_cutting_words(detect_boxes(img) if boxes is None else boxes, first)
    if not boxes:
        return first
    masked = img.copy()
    for b in boxes:
        ring = np.concatenate([img[max(0, b.y - 4):b.y, b.x:b.x + b.w].reshape(-1, 3),
                               img[b.y + b.h:b.y + b.h + 4, b.x:b.x + b.w].reshape(-1, 3)])
        colour = np.median(ring, axis=0) if len(ring) else np.array([255, 255, 255])
        cv2.rectangle(masked, (b.x - 2, b.y - 2), (b.x + b.w + 2, b.y + b.h + 2), colour.tolist(), -1)
    masked_path = str(Path(img_path).with_suffix(".masked.png"))
    cv2.imwrite(masked_path, masked)
    second = ocr.read(masked_path)
    inside = lambda w: any(b.contains(w.x + w.w / 2, w.y + w.h / 2) for b in boxes)
    offset = max((w.line for w in second), default=-1) + 1
    return [w for w in second if not inside(w)] + [Word(w.text, w.x, w.y, w.w, w.h, w.line + offset)
                                                     for w in first if inside(w)]


def screen_candidates(img: np.ndarray, words: Sequence[Word]) -> Tuple[List[Segment], List[Box]]:
    """The same candidates at training and at run time: segments, and boxes no word runs across."""
    return segments_from_words(words), drop_boxes_cutting_words(detect_boxes(img), words)


def perceive(img_path: str, ocr, model: RoleModel, memory: Optional[list] = None) -> Screen:
    """``memory``: signatures of other screens of the same app (one per screen, not this one).
    The returned screen carries its own ``signature`` for the caller to remember."""
    img = cv2.imread(img_path)
    segs, boxes = screen_candidates(img, read_words(img_path, ocr))
    model.classify(img, segs, boxes, memory)
    screen = assemble(segs, boxes)
    screen.signature = signature(segs)
    screen.segments, screen.boxes = segs, boxes  # what was seen, for inspection and later correction
    return screen


def reassemble(screen: Screen) -> Screen:
    """Rebuild a screen after trying things out corrected some of its roles."""
    fresh = assemble(screen.segments, screen.boxes)
    fresh.signature, fresh.segments, fresh.boxes = screen.signature, screen.segments, screen.boxes
    if hasattr(screen, "path"):
        fresh.path = screen.path
    return fresh
