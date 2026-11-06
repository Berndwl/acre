"""Affordance model, phase 0: exploration + schema induction on synthetic apps with a known schema.

For every app: serve it locally, explore it in a real browser (Playwright Chromium) with a
resettable sandbox, induce PlatformCapability records, score them against the generator's
ground truth, then replay every induced write with fresh arguments and check whether its own
verification agrees with the sandbox's hidden state.

Perception is a DOM oracle in phase 0 (see src/acre/affordance/explorer.py), so these numbers
are an upper bound for perception and a measurement of exploration, induction and verification.

  python benchmarks/affordance/run_phase0.py                  # 50 held-out test apps
  python benchmarks/affordance/run_phase0.py --split dev --n 20
  python benchmarks/affordance/run_phase0.py --vision         # also screen identity from EmbeddingGemma 2 images
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
import tempfile
import time
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "benchmarks" / "public"))

from common import wilson  # noqa: E402
from src.acre.affordance.evaluate import replay, score  # noqa: E402
from src.acre.affordance.explorer import Explorer  # noqa: E402
from src.acre.affordance.induction import induce  # noqa: E402
from src.acre.affordance.synthetic_apps import AppServer, generate_app, ground_truth  # noqa: E402

RESULTS = ROOT / "results" / "affordance_phase0"
SPLITS = {"dev": 0, "test": 10_000}  # seed offsets; test apps are never looked at while building heuristics


def _post(url):
    from urllib.request import Request, urlopen
    urlopen(Request(url, data=b"", method="POST")).read()


def run_app(browser, seed: int, shots: Path, pixel=None):
    """``pixel`` is None for the DOM oracle, or (RoleModel, WindowsOcr) for pixel perception."""
    spec = generate_app(seed)
    truth = ground_truth(spec)
    with AppServer(spec) as server:
        reset = lambda: _post(server.base_url + "/__reset")
        started = time.perf_counter()
        if pixel is None:
            ctx = None
            page = browser.new_page()
            explorer = Explorer(page, server.base_url, reset=reset, screenshot_dir=shots)
        else:
            from src.acre.affordance.pixel_explorer import PixelExplorer
            ctx = browser.new_context(device_scale_factor=2, viewport={"width": 1100, "height": 1500})
            page = ctx.new_page()
            explorer = PixelExplorer(page, server.base_url, reset=reset, model=pixel[0], ocr=pixel[1],
                                     screenshot_dir=shots)
        trace = explorer.run()
        explore_s = time.perf_counter() - started
        induced = induce(trace)
        scored = score(spec, induced, truth)
        replays = replay(page, server.base_url, induced, truth, explorer=explorer if pixel else None, spec=spec)
        page.close()
        if ctx is not None:
            ctx.close()
    return {
        "app": spec.app_id, "seed": seed, "lang": spec.lang, "theme": spec.theme,
        "opaque_urls": any(e.slug != e.key + "s" for e in spec.entities),
        "entities": [e.key for e in spec.entities], "explore_seconds": round(explore_s, 2),
        "page_loads": trace.page_loads, "approvals_requested": trace.approvals_requested,
        "score": scored, "replay": replays,
        "screens": [{"template": p.template, "screenshot": p.screenshot} for p in trace.pages],
        "induced": induced,
    }


def vision_identity(apps):
    """Leave-one-out 1-NN over screenshot embeddings within each app: is the nearest screen of the same type?"""
    import numpy as np
    from src.acre.developer_platform.embeddings import EmbeddingGemma2Embeddings
    model = EmbeddingGemma2Embeddings(dimensions=256, local_files_only=True)
    hits = total = 0
    chance = 0.0  # expected hit rate when the neighbour is a random other screen of the same app
    for app in apps:
        screens = [s for s in app["screens"] if s["screenshot"]]
        if len(screens) < 3:
            continue
        vecs = np.array(model.embed_images([s["screenshot"] for s in screens]))
        sims = vecs @ vecs.T
        np.fill_diagonal(sims, -1)
        for i, s in enumerate(screens):
            others = [j for j in range(len(screens)) if screens[j]["template"] == s["template"] and j != i]
            if not others:
                continue  # a screen type seen once has no correct neighbour
            total += 1
            chance += len(others) / (len(screens) - 1)
            hits += screens[int(sims[i].argmax())]["template"] == s["template"]
    return {"screens_scored": total, "nn_same_type": hits, "accuracy": round(hits / total, 4) if total else None,
            "ci95": [round(x, 4) for x in wilson(hits, total)],
            "random_neighbour_baseline": round(chance / total, 4) if total else None}


def aggregate(apps):
    rows = [r for a in apps for r in a["score"]["rows"]]
    writes = [r for r in rows if r["write"]]
    truth = sum(a["score"]["truth"] for a in apps)
    induced = sum(a["score"]["induced"] for a in apps)
    matched = sum(a["score"]["matched"] for a in apps)
    reps = [r for a in apps for r in a["replay"] if r.get("truth")]
    attempted = [r for r in reps if r.get("attempted")]
    ok = sum(r["reported"] and r["actual"] for r in attempted)
    false_success = sum(r["reported"] and not r["actual"] for r in attempted)
    # every ground-truth write counts, matched or not
    gt_writes = len(writes) + sum(1 for a in apps for u in a["score"]["unmatched_truth"]
                                  if not u.endswith((".list", ".get")))

    def rate(key, subset):
        vals = [r[key] for r in subset if r[key] is not None]
        k = sum(bool(v) for v in vals)
        return {"rate": round(k / len(vals), 4) if vals else None, "n": len(vals),
                "ci95": [round(x, 4) for x in wilson(k, len(vals))]}

    return {
        "apps": len(apps),
        "capability_recall": {"rate": round(matched / truth, 4), "n": truth, "ci95": [round(x, 4) for x in wilson(matched, truth)]},
        "capability_precision": {"rate": round(matched / induced, 4) if induced else None, "n": induced,
                                 "ci95": [round(x, 4) for x in wilson(matched, induced)]},
        "argument_schema_f1": round(mean(r["args_f1"] for r in rows), 4) if rows else None,
        "side_effect_accuracy": rate("side_effect_ok", rows),
        "effect_correctness": rate("effects_ok", writes),
        "verification_pairing": rate("verification_ok", writes),
        "preconditions": rate("preconditions_ok", writes),
        "reversibility": rate("reversibility_ok", writes),
        "risk_exact": rate("risk_ok", rows),
        "risk_underestimated": sum(r["risk_under"] for r in rows),
        "verified_executable_rate": {"rate": round(ok / gt_writes, 4) if gt_writes else None, "n": gt_writes,
                                     "ci95": [round(x, 4) for x in wilson(ok, gt_writes)],
                                     "note": "verified successes over all ground-truth writes, so missed writes count as failures"},
        "replay_attempted": len(attempted), "replay_not_attempted": len(reps) - len(attempted),
        "false_successes": false_success,
        "approvals_requested": sum(a["approvals_requested"] for a in apps),
        "median_page_loads": sorted(a["page_loads"] for a in apps)[len(apps) // 2],
        "median_explore_seconds": sorted(a["explore_seconds"] for a in apps)[len(apps) // 2],
        "unmatched_truth_examples": sorted({u.split(".", 1)[1] for a in apps for u in a["score"]["unmatched_truth"]}),
        "spurious_examples": sorted({s for a in apps for s in a["score"]["spurious"]})[:20],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=list(SPLITS), default="test")
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--vision", action="store_true")
    ap.add_argument("--perception", choices=["dom", "pixel"], default="dom")
    ap.add_argument("--only", type=int, nargs="*", help="positions within the split; writes a separate results file")
    args = ap.parse_args()
    from playwright.sync_api import sync_playwright
    RESULTS.mkdir(parents=True, exist_ok=True)
    shots_root = Path(tempfile.mkdtemp(prefix="affordance-shots-"))
    apps = []
    started = time.perf_counter()
    ocr = None
    pixel = None
    if args.perception == "pixel":
        from src.acre.affordance.ocr import WindowsOcr
        from src.acre.affordance.perception import RoleModel
        ocr = WindowsOcr("nl-NL")
        pixel = (RoleModel.load(ROOT / ".cache" / "affordance" / "role_model.joblib"), ocr)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for i in (args.only if args.only else range(args.n)):
            seed = SPLITS[args.split] + i
            shots = shots_root / f"app-{seed}"
            shots.mkdir()
            try:
                apps.append(run_app(browser, seed, shots, pixel))
            except Exception as exc:  # a crash counts as an app with nothing found, never as a skip
                spec = generate_app(seed)
                truth = ground_truth(spec)
                print(f"synth-{seed:04d}: CRASH {type(exc).__name__}: {exc}", flush=True)
                apps.append({"app": spec.app_id, "seed": seed, "lang": spec.lang, "theme": spec.theme,
                             "opaque_urls": False, "entities": [e.key for e in spec.entities], "explore_seconds": 0,
                             "page_loads": 0, "approvals_requested": 0, "crashed": f"{type(exc).__name__}: {exc}",
                             "score": {"truth": len(truth), "induced": 0, "matched": 0, "rows": [],
                                       "unmatched_truth": [c["id"] for c in truth], "spurious": []},
                             "replay": [], "screens": [], "induced": []})
                continue
            s = apps[-1]["score"]
            print(f"{apps[-1]['app']}: matched {s['matched']}/{s['truth']}, induced {s['induced']}", flush=True)
        browser.close()
    if ocr is not None:
        ocr.close()
    summary = aggregate(apps)
    if args.vision:
        summary["vision_screen_identity"] = vision_identity(apps)
    suffix = ("" if args.perception == "dom" else f"_{args.perception}") + ("_subset" if args.only else "")
    summary["crashed_apps"] = sum(1 for a in apps if a.get("crashed"))
    out = {
        "benchmark": "affordance_phase0", "split": args.split, "perception": args.perception,
        "seeds": [a["seed"] for a in apps],
        "protocol": ("Synthetic multi-screen CRUD apps (2-4 entities, en/nl, 3 themes, half with opaque URL slugs). "
                     "Explorer: BFS crawl (max 4 instances per screen type) + 2 valid and 1 empty submission per POST "
                     "form, sandbox reset before each. Perception: " + ("DOM oracle" if args.perception == "dom" else "pixels only (Windows OCR + role classifier trained with the DOM as teacher)") + ". Scoring by route; replay with fresh "
                     "arguments, success judged by the capability's own verification, truth from hidden sandbox state."),
        "environment": {"python": platform.python_version(), "platform": platform.platform()},
        "wall_seconds": round(time.perf_counter() - started, 1),
        "summary": summary,
        "apps": [{k: v for k, v in a.items() if k not in ("screens", "induced")} for a in apps],
    }
    (RESULTS / f"phase0_{args.split}{suffix}.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    (RESULTS / f"phase0_{args.split}{suffix}_example_capabilities.json").write_text(
        json.dumps(apps[0]["induced"], indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
