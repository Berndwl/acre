"""Affordance model on a real application: explore from pixels, induce, replay, and show what happened.

There is no generated ground truth here. What stays objective is the application's own database: a
reported success is checked against what was actually stored. Writes a results JSON and an inspection
page with every screen as the model saw it.

  python benchmarks/affordance/run_real_app.py --max-pages 40
  python -m http.server 8091 -d .cache/affordance/view      # or preview config "affordance-view"
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import cv2

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "benchmarks" / "affordance"))

from real_apps.redmine import Redmine, changed_tables  # noqa: E402
from real_apps.snipeit import SnipeIt  # noqa: E402
from view_page import write_view  # noqa: E402

from src.acre.affordance.evaluate import replay  # noqa: E402
from src.acre.affordance.induction import induce  # noqa: E402
from src.acre.affordance.ocr import WindowsOcr  # noqa: E402
from src.acre.affordance.perception import RoleModel  # noqa: E402
from src.acre.affordance.pixel_explorer import PixelExplorer  # noqa: E402

RESULTS = ROOT / "results" / "affordance_phase2"
VIEW = ROOT / ".cache" / "affordance" / "view"
AVOID = r"sign\s*out|log\s*out|administration|^help$"  # staying signed in, and in scope, is set-up, not a finding
# per app, fixed before it was first run; Snipe-IT's administration lives under "Settings" and "Admin"
APPS = {"redmine": (Redmine, AVOID, "Redmine 6.0"),
        "snipeit": (SnipeIt, AVOID + r"|^settings$|^admin$", "Snipe-IT")}


class RecordingExplorer(PixelExplorer):
    """Keeps what perception saw and what each action did, for the inspection page."""

    def __init__(self, *args, app: Any, shots: Path, **kwargs):
        super().__init__(*args, **kwargs)
        self.app = app
        self.shots = shots
        self.records: List[Dict[str, Any]] = []
        self.crawl_mutations: List[Dict[str, Any]] = []
        self.in_crawl = False
        self.stage = "crawl"

    def crawl(self) -> None:
        self.in_crawl = True
        super().crawl()
        self.in_crawl = False
        self.stage = "experiment"

    def _click(self, x: float, y: float, wait_ms: int = 1500) -> Optional[str]:
        if not self.in_crawl:
            return super()._click(x, y, wait_ms)
        # a crawl only reads; what a click changes anyway is a finding, and undone before the next one
        before, url = self.app.state(), self.page.url
        target = super()._click(x, y, wait_ms)
        changed = changed_tables(before, self.app.state())
        if changed:
            self.crawl_mutations.append({"page": urlparse(url).path, "x": x, "y": y, "changed": changed})
            self.reset()
        return target

    def _image(self, source: Optional[str] = None) -> str:
        name = f"{len(self.records):05d}.jpg"
        if source is None:
            source = str(self.work / "record.png")
            self.page.screenshot(path=source)
        img = cv2.imread(source)
        img = cv2.resize(img, (img.shape[1] // 2, img.shape[0] // 2), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(self.shots / name), img, [cv2.IMWRITE_JPEG_QUALITY, 80])
        return f"shots/{name}"

    def _record(self, kind: str, **extra) -> None:
        screen = self.screen
        self.records.append({
            "kind": kind, "stage": self.stage, "url": urlparse(self.page.url).path, "title": screen.title,
            "image": self._image(getattr(screen, "path", None)),
            "segments": [{"x": s.x // 2, "y": s.y // 2, "w": s.w // 2, "h": s.h // 2, "text": s.text, "role": s.role}
                         for s in screen.segments],
            "boxes": [{"x": b.x // 2, "y": b.y // 2, "w": b.w // 2, "h": b.h // 2, "role": b.role} for b in screen.boxes],
            "controls": [{"label": c.label, "kind": c.kind, "value": c.value} for c in screen.controls],
            "buttons": [b["text"] for b in screen.buttons],
            "alerts": screen.alerts,
            **extra})

    def _perceive(self, shot: bool):
        screen = super()._perceive(shot)
        if shot:
            self._record("screen")
        return screen

    def before_submit_click(self, button: Dict[str, Any]) -> None:
        self.records.append({"kind": "filled", "stage": self.stage, "url": urlparse(self.page.url).path,
                             "title": self.screen.title, "image": self._image(), "segments": [], "boxes": [],
                             "controls": [], "buttons": [], "alerts": [],
                             "click": {"x": button["x"] // 2, "y": button["y"] // 2, "text": button["text"]}})

    def _submit(self, page_path: str, form_action: str, values: Dict[str, str]):
        before = self.app.state()
        try:
            result = super()._submit(page_path, form_action, values)
        except Exception as exc:
            self._record("failed", action=form_action, values=dict(values), error=str(exc))
            raise
        self._record("result", action=form_action, values=dict(values),
                     changed=changed_tables(before, self.app.state()))
        return result


def make_judge(app: Any):
    def judge(cap: Dict[str, Any], args: Dict[str, str], target, before, after) -> bool:
        """True when the database changed and every typed value the action claims is really stored."""
        changed = changed_tables(before, after)
        if not changed:
            return False
        stored = json.dumps([app.rows(t) for t in changed], ensure_ascii=False)
        fields = {f["name"]: f for f in cap["metadata"]["affordance"]["replay"]["fields"]}
        for eff in cap.get("expected_effects", []):
            if "absent" in eff:
                if not any(delta < 0 for delta in changed.values()):
                    return False
                continue
            value = eff.get("equals", "")
            if not (isinstance(value, str) and value.startswith("$args.")):
                continue  # a constant effect shows a display text; the database holds its id
            name = value[6:]
            if fields.get(name, {}).get("type") != "select" and name in args and str(args[name]) not in stored:
                return False
        return True
    return judge


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--app", choices=sorted(APPS), default="redmine")
    ap.add_argument("--max-pages", type=int, default=40)
    ap.add_argument("--model", default=str(ROOT / ".cache" / "affordance" / "role_model.joblib"))
    ap.add_argument("--start", help="comma-separated start pages: a hint, reported as such; default is / only")
    ap.add_argument("--no-experiments", action="store_true", help="only crawl and show what was perceived")
    args = ap.parse_args()
    from playwright.sync_api import sync_playwright

    app_class, avoid, label = APPS[args.app]
    out_dir = VIEW / args.app
    shutil.rmtree(out_dir, ignore_errors=True)
    shots = out_dir / "shots"
    shots.mkdir(parents=True)
    RESULTS.mkdir(parents=True, exist_ok=True)

    app = app_class()
    app.up()
    base_url = app.base_url
    ocr = WindowsOcr("nl-NL")
    model = RoleModel.load(Path(args.model))
    started = time.perf_counter()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(device_scale_factor=2, viewport={"width": 1100, "height": 1500})
        # the sandbox never reaches anything but itself
        context.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base_url) else route.abort())
        cookies = app.sign_in(context)
        app.snapshot()  # after sign-in, because the session lives in the database

        def reset() -> None:
            app.reset()
            context.add_cookies(cookies)

        page = context.new_page()
        explorer = RecordingExplorer(page, base_url, reset=reset, model=model, ocr=ocr, app=app, shots=shots,
                                     avoid=avoid, max_pages=args.max_pages,
                                     start_paths=args.start.split(",") if args.start else None)
        induced: List[Dict[str, Any]] = []
        replays: List[Dict[str, Any]] = []
        error = None

        def save() -> None:
            trace = explorer.trace
            data = {
                "app": label, "start_paths": explorer.start_paths, "seconds": round(time.perf_counter() - started), "error": error,
                "pages": len(trace.pages), "page_loads": trace.page_loads, "experiments": len(trace.experiments),
                "approvals_requested": trace.approvals_requested, "crawl_mutations": explorer.crawl_mutations,
                "induced": induced, "replays": replays,
            }
            (RESULTS / f"{args.app}.json").write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
            write_view(out_dir / "index.html", data, explorer.records)

        try:
            reset()
            explorer.crawl()
            explorer.after_crawl()
            save()
            print(f"crawl: {len(explorer.trace.pages)} screens", flush=True)
            if not args.no_experiments:
                done = set()
                from src.acre.affordance.explorer import template
                for obs in list(explorer.trace.pages):
                    for form in obs.forms:
                        key = (form["method"], template(form["action"]))
                        if form["method"] == "POST" and key not in done:
                            done.add(key)
                            explorer.experiment(obs, form)
                            print(f"tried {form['action']} ({len(explorer.trace.experiments)} runs)", flush=True)
                            save()
                induced = induce(explorer.trace)
                print(f"induced {len(induced)}", flush=True)
                save()
                explorer.stage = "replay"
                replays = replay(page, base_url, induced, [], explorer=explorer, state=app.state, judge=make_judge(app))
        except Exception as exc:  # keep what was seen: the page is how a failure gets looked at
            error = f"{type(exc).__name__}: {exc}"
            print("ERROR", error, flush=True)
        save()
        browser.close()
    ocr.close()
    app.close()
    print(json.dumps({"pages": len(explorer.trace.pages), "experiments": len(explorer.trace.experiments),
                      "induced": len(induced), "writes_replayed": len(replays),
                      "false_successes": sum(1 for r in replays if r.get("reported") and not r.get("actual")),
                      "crawl_mutations": len(explorer.crawl_mutations), "error": error}, indent=2))


if __name__ == "__main__":
    main()
