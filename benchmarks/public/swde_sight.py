"""Haillo Sight (visual schema extractor) on SWDE.

SWDE (Hao et al., SIGIR 2011) has 124k product/entity pages from 80 real websites in
8 verticals. Every site has its own layout, so a zero-shot extractor that never saw a
site is tested on exactly what Sight claims: finding fields on layouts it has not seen.

Pipeline: raw SWDE HTML -> rendered offline in Chromium (Playwright, network blocked)
-> every element with its own visible text becomes a VisualElement with a bounding box
-> VisualSchemaExtractor.extract() with a per-vertical schema, zero-shot.

Systems:
  sight             full adapter (EmbeddingGemma 2 + spatial geometry + spectral diffusion)
  sight_text_only   same adapter with use_spatial=False (ablation: what geometry adds)
  llm_page_text     reference: a local LLM reads the page's visible text and returns JSON
                    (needs --endpoint with a running llama-server)

Metric: per field, a prediction is correct when, after normalisation, it equals a gold
value or contains it with little extra text (SWDE gold values are text nodes and often
include a label such as "Height:"). Reported per vertical and field, plus abstentions.
"""
from __future__ import annotations

import argparse
import ast
import html
import json
import random
import re
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Dict, List

from common import CACHE, Timer, hf_file, wilson, write_result

SWDE_REPO = "abdo-Mansour/SWDE"
RENDER_DIR = CACHE / "swde_rendered"

EXTRACT_JS = r"""
() => {
  const out = [];
  const walker = document.createTreeWalker(document.body || document.documentElement, NodeFilter.SHOW_ELEMENT);
  let idx = 0;
  const depthOf = (el) => { let d = 0; while (el.parentElement) { d++; el = el.parentElement; } return d; };
  for (let el = walker.currentNode; el; el = walker.nextNode()) {
    const tag = el.tagName.toLowerCase();
    if (["script", "style", "noscript", "head", "title", "meta", "link"].includes(tag)) continue;
    let own = "";
    for (const n of el.childNodes) if (n.nodeType === 3) own += n.textContent;
    own = own.replace(/\s+/g, " ").trim();
    if (!own) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === "hidden" || cs.display === "none") continue;
    out.push({id: "e" + (idx++), tag, text: own.slice(0, 300), bbox: {x: r.x + scrollX, y: r.y + scrollY, width: r.width, height: r.height}, depth: depthOf(el)});
  }
  return out;
}
"""


def schemas():
    from src.acre.adapters.visual.contracts import TargetFieldContract as F
    from src.acre.adapters.visual.contracts import UniversalPrimitiveType as T

    return {
        "nbaplayer": [
            F("name", T.FREE_TEXT, "Find the full name of the basketball player this page is about", ["name", "player"]),
            F("team", T.FREE_TEXT, "Find the name of the player's current basketball team", ["team"]),
            F("height", T.FREE_TEXT, "Find the player's height in feet and inches", ["height", "ht"]),
            F("weight", T.FREE_TEXT, "Find the player's weight in pounds", ["weight", "wt", "lbs"]),
        ],
        "camera": [
            F("manufacturer", T.FREE_TEXT, "Find the brand or manufacturer of the camera", ["brand", "manufacturer", "by"]),
            F("product_title", T.FREE_TEXT, "Find the full product title of the camera including the model", ["product", "title", "model"]),
            F("price", T.CURRENCY, "Find the current selling price of the camera", ["price", "our price", "sale price", "your price"]),
        ],
    }


def norm(s: str) -> str:
    s = html.unescape(html.unescape(s or "")).replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip().lower()


def is_match(pred: str, golds: List[str]) -> bool:
    p = norm(pred)
    if not p:
        return False
    for g in golds:
        g = norm(g)
        if not g:
            continue
        if p == g or (g in p and len(p) <= 2 * len(g) + 12) or (p in g and len(p) >= 0.6 * len(g)):
            return True
    return False


def sample_pages(verticals, pages_per_site: int, seed: int) -> List[dict]:
    import pandas as pd

    rng = random.Random(seed)
    out = []
    for v in verticals:
        df = pd.read_parquet(hf_file(SWDE_REPO, f"data/{v}-00000-of-00001.parquet"))
        by_site = defaultdict(list)
        for row in df.itertuples():
            by_site[row.website_name].append(row)
        root = CACHE / "swde" / v
        site_dirs = {p.name.split("-", 1)[1].split("(")[0]: p for p in root.iterdir()} if root.exists() else {}
        for site, rows in sorted(by_site.items()):
            if site not in site_dirs:
                continue
            for row in rng.sample(rows, min(pages_per_site, len(rows))):
                page_no = row.website_id.rsplit("_", 1)[1]
                path = site_dirs[site] / f"{page_no}.htm"
                if path.exists():
                    out.append({"vertical": v, "site": site, "page_id": row.website_id, "path": str(path), "gold": ast.literal_eval(row.gt)})
    return out


def render(pages: List[dict]) -> None:
    from playwright.sync_api import sync_playwright

    RENDER_DIR.mkdir(parents=True, exist_ok=True)
    todo = [p for p in pages if not (RENDER_DIR / f"{p['vertical']}__{p['page_id']}.json").exists()]
    if not todo:
        return
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1280, "height": 900}, java_script_enabled=False)
        ctx.route("**/*", lambda route: route.continue_() if route.request.url.startswith("file:") else route.abort())
        page = ctx.new_page()
        for n, p in enumerate(todo, 1):
            raw = Path(p["path"]).read_bytes().decode("utf-8", errors="replace")
            try:
                page.set_content(raw, wait_until="domcontentloaded", timeout=20000)
                elements = page.evaluate(EXTRACT_JS)
            except Exception as exc:
                elements = []
                print("render failed", p["page_id"], exc)
            (RENDER_DIR / f"{p['vertical']}__{p['page_id']}.json").write_text(json.dumps(elements), encoding="utf-8")
            if n % 50 == 0:
                print(f"rendered {n}/{len(todo)}", flush=True)
        browser.close()


def elements_for(p) -> List[dict]:
    return json.loads((RENDER_DIR / f"{p['vertical']}__{p['page_id']}.json").read_text(encoding="utf-8"))


def run_sight(pages, schema_map, use_spatial: bool, max_elements: int) -> List[Dict]:
    from src.acre.adapters.visual import VisualSchemaExtractor
    from src.acre.adapters.visual.contracts import VisualPolicyAction

    extractor = VisualSchemaExtractor(use_spatial=use_spatial)
    engine = extractor.embedding_engine
    original = engine.encode_passages
    cache: Dict[str, object] = {}

    def cached_encode(texts):
        # The text-only path encodes one element per call (extractor.py `_extract_field`);
        # batch the misses so the ablation finishes. Vectors are identical, only speed changes.
        import numpy as np

        missing = [t for t in dict.fromkeys(texts) if t not in cache]
        if missing:
            for t, v in zip(missing, original(missing)):
                cache[t] = v
        return np.stack([cache[t] for t in texts]) if texts else original(texts)

    engine.encode_passages = cached_encode
    out = []
    for n, p in enumerate(pages, 1):
        els = elements_for(p)[:max_elements]
        cache.clear()
        with Timer() as t:
            cached_encode([e["text"] for e in els])
            rep = extractor.extract(els, schema=schema_map[p["vertical"]]) if els else None
        fields = {}
        for f in schema_map[p["vertical"]]:
            d = rep.fields.get(f.field_name) if rep else None
            fields[f.field_name] = {"value": d.value if d else "", "action": d.policy_action.value if d else VisualPolicyAction.ESCALATE.value}
        out.append({"fields": fields, "ms": t.ms, "n_elements": len(els)})
        if n % 50 == 0:
            print(f"sight({'geo' if use_spatial else 'text'}) {n}/{len(pages)}", flush=True)
    return out


def run_llm(pages, schema_map, endpoint: str) -> List[Dict]:
    out = []
    for n, p in enumerate(pages, 1):
        text = "\n".join(e["text"] for e in elements_for(p))[:12000]
        names = [f.field_name for f in schema_map[p["vertical"]]]
        body = {
            "messages": [
                {"role": "system", "content": "Extract fields from a web page's visible text. Reply with only a JSON object with exactly these keys: " + ", ".join(names) + ". Copy values verbatim from the page. Use null when a value is not on the page."},
                {"role": "user", "content": text},
            ],
            "max_tokens": 200, "temperature": 0, "chat_template_kwargs": {"enable_thinking": False},
        }
        req = urllib.request.Request(endpoint + "/v1/chat/completions", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        with Timer() as t:
            try:
                with urllib.request.urlopen(req, timeout=300) as r:
                    content = json.loads(r.read())["choices"][0]["message"]["content"] or ""
            except Exception as exc:
                content = ""
                print("llm failed", p["page_id"], exc)
        m = re.search(r"\{.*\}", content, re.S)
        try:
            vals = json.loads(m.group(0)) if m else {}
        except Exception:
            vals = {}
        out.append({"fields": {k: {"value": str(vals.get(k) or ""), "action": "EXECUTE" if vals.get(k) else "ESCALATE"} for k in names}, "ms": t.ms})
        if n % 50 == 0:
            print(f"llm {n}/{len(pages)}", flush=True)
    return out


def score(pages, runs) -> Dict:
    per = defaultdict(lambda: {"n": 0, "correct": 0, "executed": 0, "correct_executed": 0})
    for p, r in zip(pages, runs):
        for fname, d in r["fields"].items():
            golds = [g for g in p["gold"].get(fname, []) if norm(g)]
            if not golds:
                continue
            key = f"{p['vertical']}.{fname}"
            ok = is_match(d["value"], golds)
            per[key]["n"] += 1
            per[key]["correct"] += ok
            if d["action"] == "EXECUTE":
                per[key]["executed"] += 1
                per[key]["correct_executed"] += ok
    table = {}
    tot = {"n": 0, "correct": 0, "executed": 0, "correct_executed": 0}
    for key, c in sorted(per.items()):
        for k in tot:
            tot[k] += c[k]
        table[key] = {"accuracy": round(c["correct"] / c["n"], 4), "n": c["n"], "executed_share": round(c["executed"] / c["n"], 4)}
    lo, hi = wilson(tot["correct"], tot["n"])
    import statistics

    return {
        "overall_field_accuracy": round(tot["correct"] / max(1, tot["n"]), 4),
        "ci95": [round(lo, 4), round(hi, 4)],
        "executed_share": round(tot["executed"] / max(1, tot["n"]), 4),
        "accuracy_when_executed": round(tot["correct_executed"] / max(1, tot["executed"]), 4),
        "median_ms_per_page": round(statistics.median(r["ms"] for r in runs), 1),
        "by_field": table,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verticals", default="nbaplayer,camera")
    ap.add_argument("--pages-per-site", type=int, default=20)
    ap.add_argument("--max-elements", type=int, default=600)
    ap.add_argument("--seed", type=int, default=13)
    ap.add_argument("--endpoint", default="", help="llama-server URL for the LLM reference; skipped when empty")
    ap.add_argument("--render-only", action="store_true")
    ap.add_argument("--llm-only", action="store_true", help="keep the Sight scores from the last run and add only the LLM reference")
    ap.add_argument("--model-label", default="")
    args = ap.parse_args()

    verticals = args.verticals.split(",")
    pages = sample_pages(verticals, args.pages_per_site, args.seed)
    print(f"{len(pages)} pages from {len({(p['vertical'], p['site']) for p in pages})} sites")
    render(pages)
    if args.render_only:
        return

    schema_map = schemas()
    systems = {}
    previous = CACHE.parent.parent / "results" / "public_benchmarks" / "swde_sight.json"
    if args.llm_only and previous.exists():
        systems = json.loads(previous.read_text(encoding="utf-8"))["systems"]
    else:
        systems["sight"] = score(pages, run_sight(pages, schema_map, True, args.max_elements))
        systems["sight_text_only"] = score(pages, run_sight(pages, schema_map, False, args.max_elements))
    if args.endpoint:
        systems["llm_page_text"] = score(pages, run_llm(pages, schema_map, args.endpoint))

    path = write_result("swde_sight", {
        "dataset": "SWDE raw HTML (mirror abdo-Mansour/SWDE), verticals: " + ", ".join(verticals),
        "protocol": f"{args.pages_per_site} random pages per site, all sites, zero-shot (no site-specific training), rendered offline 1280px, first {args.max_elements} text elements per page, seed {args.seed}",
        "n_pages": len(pages),
        "llm_reference_model": args.model_label or None,
        "systems": systems,
    })
    for k, v in systems.items():
        print(f"{k:16s} acc={v['overall_field_accuracy']:.3f} executed={v['executed_share']:.2f} acc_exec={v['accuracy_when_executed']:.3f} {v['median_ms_per_page']}ms")
    print("wrote", path)


if __name__ == "__main__":
    main()
