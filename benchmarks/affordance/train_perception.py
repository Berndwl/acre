"""Train and test the pixel role classifier with the DOM as teacher.

Training screens come from dev-split apps (seeds 0+); test screens from held-out test-split apps
(seeds 10000+). With --holdout-theme the classifier never sees that theme during training, which
measures generalisation to an unseen visual style. The DOM is only used to label candidates.

  python benchmarks/affordance/train_perception.py --train 40 --test 15
  python benchmarks/affordance/train_perception.py --train 40 --test 15 --holdout-theme legacy
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from src.acre.affordance.explorer import Explorer  # noqa: E402
from src.acre.affordance.ocr import WindowsOcr  # noqa: E402
from src.acre.affordance.perception import (TEACHER_JS, RoleModel, box_features, detect_boxes,  # noqa: E402
                                            page_context, read_words, screen_candidates, segment_features, signature,
                                            teacher_labels)
from src.acre.affordance.synthetic_apps import AppServer, generate_app  # noqa: E402

MODEL_DIR = ROOT / ".cache" / "affordance"
SCREEN_CACHE = MODEL_DIR / "screens"
RESULTS = ROOT / "results" / "affordance_phase1"
SCALE = 2
VIEWPORT = {"width": 1100, "height": 1500}


def screens_for_app(browser, seed: int, shots: Path, ocr: WindowsOcr, random_theme: bool = False):
    """Crawl one app (DOM explorer, training only), plus one validation-error screen per form."""
    spec = generate_app(seed, random_theme=random_theme)
    out = []
    with AppServer(spec) as server:
        reset = lambda: urlopen(Request(server.base_url + "/__reset", data=b"", method="POST")).read()
        dom_page = browser.new_page()
        explorer = Explorer(dom_page, server.base_url, reset=reset)
        explorer.crawl()
        dom_page.close()
        ctx = browser.new_context(device_scale_factor=SCALE, viewport=VIEWPORT)
        page = ctx.new_page()
        targets = [(p.url, None) for p in explorer.trace.pages]
        targets += [(p.url, f["action"]) for p in explorer.trace.pages for f in p.forms
                    if any(x["required"] for x in f["fields"])]
        for n, (url, empty_form) in enumerate(targets):
            page.goto(server.base_url + url)
            if empty_form:
                form = page.locator(f'form[action="{empty_form}"]').first
                for ctl in form.locator("input").all():
                    ctl.fill("")
                with page.expect_navigation():
                    form.locator("button").first.click()
            path = shots / f"{seed}-{n:03d}.png"
            page.screenshot(path=str(path))
            teacher = page.evaluate(TEACHER_JS)
            words = read_words(str(path), ocr)
            out.append({"seed": seed, "theme": spec.theme, "lang": spec.lang, "path": str(path),
                        "teacher": teacher, "words": [w.__dict__ for w in words]})
        ctx.close()
    return out


def detection_recall(screens):
    """Share of DOM elements that perception finds at all: a text segment over each text element,
    a detected box over each control. Misses here never reach the classifier."""
    from src.acre.affordance.ocr import Word
    from src.acre.affordance.perception import Box, _iou
    found, total = Counter(), Counter()
    for s in screens:
        img = cv2.imread(s["path"])
        segs, boxes = screen_candidates(img, [Word(**w) for w in s["words"]])
        for e in s["teacher"]["elements"]:
            el = Box(int(e["x"] * SCALE), int(e["y"] * SCALE), int(e["w"] * SCALE), int(e["h"] * SCALE))
            total[e["role"]] += 1
            found[e["role"]] += any(el.contains(g.cx, g.cy, 2) for g in segs)
        for c in s["teacher"]["boxes"]:
            cb = Box(int(c["x"] * SCALE), int(c["y"] * SCALE), int(c["w"] * SCALE), int(c["h"] * SCALE))
            total["box:" + c["role"]] += 1
            found["box:" + c["role"]] += any(_iou(cb, b) > 0.5 for b in boxes)
    return {k: {"found": found[k], "total": total[k], "recall": round(found[k] / total[k], 4)} for k in sorted(total)}


def cached_screens(name: str, seeds, random_theme: bool):
    """Render, OCR and label the screens once; later runs only re-featurize (perception code may change,
    the screenshots and the DOM teacher do not)."""
    from playwright.sync_api import sync_playwright
    folder = SCREEN_CACHE / name
    index = folder / "screens.json"
    if index.exists():
        return json.loads(index.read_text(encoding="utf-8"))
    folder.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p, WindowsOcr("nl-NL") as ocr:
        browser = p.chromium.launch()
        screens = [s for seed in seeds for s in screens_for_app(browser, seed, folder, ocr, random_theme=random_theme)]
        browser.close()
    index.write_text(json.dumps(screens), encoding="utf-8")
    return screens


def featurize(screens):
    from src.acre.affordance.ocr import Word
    seg_X, seg_y, box_X, box_y = [], [], [], []
    prepared = []
    for s in screens:
        img = cv2.imread(s["path"])
        segs, boxes = screen_candidates(img, [Word(**w) for w in s["words"]])
        prepared.append((s, img, segs, boxes))
    # persistence memory: every other screen of the same app, as the explorer remembers them
    by_app = {}
    for s, _, segs, _ in prepared:
        by_app.setdefault(s["seed"], []).append((s["path"], signature(segs)))
    for s, img, segs, boxes in prepared:
        memory = [sig for path, sig in by_app[s["seed"]] if path != s["path"]]
        sl, bl = teacher_labels(s["teacher"], segs, boxes, SCALE)
        ctx = page_context(img, segs)
        if segs:
            seg_X.append(segment_features(img, segs, boxes, ctx, memory))
            seg_y += sl
        if boxes:
            box_X.append(box_features(img, boxes, segs, ctx))
            box_y += bl
    return np.vstack(seg_X), np.array(seg_y), np.vstack(box_X), np.array(box_y)


def evaluate_screens(model, screens):
    """Classify each test screen exactly as the explorer does (RoleModel.classify, with the app's other
    screens as memory) and compare with the DOM teacher. Returns (theme, true, predicted) per segment and
    (true, predicted) per box."""
    from src.acre.affordance.ocr import Word
    prepared = []
    for s in screens:
        img = cv2.imread(s["path"])
        segs, boxes = screen_candidates(img, [Word(**w) for w in s["words"]])
        prepared.append((s, img, segs, boxes))
    by_app = {}
    for s, _, segs, _ in prepared:
        by_app.setdefault(s["seed"], []).append((s["path"], signature(segs)))
    seg_rows, box_rows = [], []
    for s, img, segs, boxes in prepared:
        sl, bl = teacher_labels(s["teacher"], segs, boxes, SCALE)
        model.classify(img, segs, boxes, [sig for path, sig in by_app[s["seed"]] if path != s["path"]])
        seg_rows += [(s["theme"], t, g.role) for t, g in zip(sl, segs)]
        box_rows += [(t, b.role) for t, b in zip(bl, boxes)]
    return seg_rows, box_rows


def report(y_true, y_pred):
    labels = sorted(set(y_true) | set(y_pred))
    per = {}
    for lab in labels:
        tp = int(np.sum((y_true == lab) & (y_pred == lab)))
        fp = int(np.sum((y_true != lab) & (y_pred == lab)))
        fn = int(np.sum((y_true == lab) & (y_pred != lab)))
        per[lab] = {"support": int(np.sum(y_true == lab)), "precision": round(tp / (tp + fp), 4) if tp + fp else None,
                    "recall": round(tp / (tp + fn), 4) if tp + fn else None}
    confusions = Counter((t, p) for t, p in zip(y_true.tolist(), y_pred.tolist()) if t != p)
    return {"accuracy": round(float(np.mean(y_true == y_pred)), 4), "n": int(len(y_true)), "per_role": per,
            "top_confusions": [{"true": t, "predicted": p, "count": n} for (t, p), n in confusions.most_common(12)]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", type=int, default=40)
    ap.add_argument("--test", type=int, default=15)
    ap.add_argument("--holdout-theme", default=None)
    ap.add_argument("--random-themes", action="store_true",
                    help="train only on generated themes; the hand-made test themes are then all unseen")
    args = ap.parse_args()
    train = cached_screens(f"train_{'random' if args.random_themes else 'hand'}_{args.train}", range(args.train),
                           args.random_themes)
    test = cached_screens(f"test_hand_{args.test}", range(10_000, 10_000 + args.test), False)
    if args.holdout_theme:
        train = [s for s in train if s["theme"] != args.holdout_theme]
        test = [s for s in test if s["theme"] == args.holdout_theme]
    sX, sy, bX, by = featurize(train)
    model = RoleModel.train(sX, sy, bX, by)
    seg_rows, box_rows = evaluate_screens(model, test)
    seg_true, seg_pred = np.array([r[1] for r in seg_rows]), np.array([r[2] for r in seg_rows])
    result = {
        "train_screens": len(train), "test_screens": len(test), "holdout_theme": args.holdout_theme,
        "train_themes": dict(Counter(s["theme"] for s in train)), "test_themes": dict(Counter(s["theme"] for s in test)),
        "segments": report(seg_true, seg_pred),
        "boxes": report(np.array([r[0] for r in box_rows]), np.array([r[1] for r in box_rows])),
        "detection_recall": detection_recall(test),
        "segments_by_test_theme": {t: report(np.array([r[1] for r in seg_rows if r[0] == t]),
                                             np.array([r[2] for r in seg_rows if r[0] == t]))
                                   for t in sorted({s["theme"] for s in test})},
        "segment_label_counts_train": dict(Counter(sy.tolist())),
    }
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS.mkdir(parents=True, exist_ok=True)
    suffix = f"_holdout_{args.holdout_theme}" if args.holdout_theme else ("_random_themes" if args.random_themes else "")
    if not args.holdout_theme:
        model.save(MODEL_DIR / "role_model.joblib")
    (RESULTS / f"perception{suffix}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "segment_label_counts_train"}, indent=1))


if __name__ == "__main__":
    main()
