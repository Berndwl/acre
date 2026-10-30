"""Haillo Route (zero-decode adapter) on BFCL v3 function selection.

Scope: this measures WHICH function gets picked, not the arguments, so it is a
function-selection score on BFCL data, not an official BFCL leaderboard score.

Categories:
  multiple       200 items, 2-4 candidate functions, exactly one is right
  live_multiple  user-contributed real APIs (sampled, at most 26 candidates)
  irrelevance    none of the given functions fits; the right move is to not call anything

Systems (same local model via llama-server):
  route            one prefill; the next-token distribution over candidate letters goes through
                   ZeroDecodeASTEvaluator (conformal set, EXECUTE / CLARIFY / ESCALATE) with default
                   settings. Not executing counts as abstaining.
  route_mass       same call; declines when the model's total probability on the tool letters is
                   below min_candidate_mass, tuned on a disjoint calibration slice.
  route_none       the menu gets one extra option "none of these tools fits" (abstain_candidate_id);
                   declines when that option wins. One call, like route.
  route_none_mass  route_none plus the mass threshold, tuned the same way.
  generate         the usual approach: the model writes the call as JSON (or "none"); we parse the name.

Test items are the first --limit per category after a seeded shuffle; the next --limit are the
calibration slice for the thresholds.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import string
import urllib.request
from typing import Dict, List

import numpy as np

from common import Timer, hf_file, wilson, write_result

BFCL = "gorilla-llm/Berkeley-Function-Calling-Leaderboard"
LETTERS = string.ascii_uppercase
NONE_ID = "__none__"
SYSTEM = "You route a user request to exactly one tool. Reply with the single letter of the best tool."


def post(endpoint: str, body: dict) -> dict:
    req = urllib.request.Request(endpoint + "/v1/chat/completions", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())


def load_category(cat: str, limit: int, seed: int) -> List[dict]:
    items = [json.loads(l) for l in hf_file(BFCL, f"BFCL_v3_{cat}.json").open(encoding="utf-8")]
    answers = {}
    if cat != "irrelevance":
        for l in hf_file(BFCL, f"possible_answer/BFCL_v3_{cat}.json").open(encoding="utf-8"):
            a = json.loads(l)
            answers[a["id"]] = [next(iter(g)) for g in a["ground_truth"]]
    out = []
    for it in items:
        fns = it["function"]
        # one letter stays free for the "none of these" option
        if len(fns) > len(LETTERS) - 1 or len(fns) < 1:
            continue
        gold = answers.get(it["id"], [None])[0]
        if cat != "irrelevance" and gold not in [f["name"] for f in fns]:
            continue
        question = " ".join(m["content"] for turn in it["question"] for m in turn if m["role"] == "user")
        out.append({"id": it["id"], "category": cat, "question": question, "functions": fns, "gold": gold})
    random.Random(seed).shuffle(out)
    return out[:limit] if limit else out


def letter_logprobs(endpoint: str, fns, question: str, with_none: bool) -> tuple[np.ndarray, float, float]:
    """Log-probs of the option letters for the next token, plus the leftover mass on any other token."""
    names = [(f["name"], f.get("description", "")) for f in fns]
    if with_none:
        names.append(("none_of_these", "None of the tools above fits this request."))
    k = len(names)
    tools = "\n".join(f"{LETTERS[i]}: {n} - {d[:300]}" for i, (n, d) in enumerate(names))
    body = {
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": f"Tools:\n{tools}\n\nRequest: {question}\nLetter:"}],
        "max_tokens": 1, "temperature": 0, "logprobs": True, "top_logprobs": 20, "chat_template_kwargs": {"enable_thinking": False},
    }
    with Timer() as t:
        res = post(endpoint, body)
    lp = np.full(k, -30.0)
    for tok in res["choices"][0]["logprobs"]["content"][0]["top_logprobs"]:
        c = tok["token"].strip()
        if len(c) == 1 and c in LETTERS[:k]:
            i = LETTERS.index(c)
            lp[i] = np.logaddexp(lp[i], tok["logprob"]) if lp[i] > -30.0 else tok["logprob"]
    other = float(np.log(max(1e-12, 1.0 - float(np.exp(lp).sum()))))
    return lp, other, t.ms


def route_eval(evaluator, fns, lp: np.ndarray, other: float, with_none: bool, min_mass=None):
    """Runs the letter distribution through the adapter; the vocabulary is the letters, a terminal and 'other'."""
    from src.acre.adapters.zerodecode import ZeroDecodeCandidate

    k = len(lp)
    terminal = k
    ids = [f["name"] for f in fns] + ([NONE_ID] if with_none else [])
    cands = [ZeroDecodeCandidate(candidate_id=ids[i], payload={"name": ids[i]}, tokens=[i]) for i in range(k)]
    leaf = np.full(k + 2, -30.0)
    leaf[terminal] = 0.0
    if k == 1:
        # token healing moves a lone candidate's letter into the prompt: the root is then the
        # position after the letter, and the letter's own probability goes in as the shared prefix
        root, prefix_lp = leaf, float(lp[0])
    else:
        root, prefix_lp = np.concatenate([lp, [-30.0, other]]), 0.0
    evaluator.terminal_token_id = terminal
    evaluator.abstain_candidate_id = NONE_ID if with_none else None
    evaluator.min_candidate_mass = min_mass
    trie, _, _ = evaluator.prepare_trie("route", cands)
    return evaluator.evaluate_logits("route", cands, root, [leaf] * trie.active_batch_size_m, shared_prefix_logprob=prefix_lp)


def route_one(endpoint: str, item: dict) -> Dict:
    fns = item["functions"]
    lp, other, ms = letter_logprobs(endpoint, fns, item["question"], with_none=False)
    lp_n, other_n, ms_n = letter_logprobs(endpoint, fns, item["question"], with_none=True)
    return {"lp": lp, "other": other, "ms": ms, "lp_none": lp_n, "other_none": other_n, "ms_none": ms_n}


def decide(evaluator, item, raw, with_none: bool, min_mass=None) -> Dict:
    lp, other, ms = (raw["lp_none"], raw["other_none"], raw["ms_none"]) if with_none else (raw["lp"], raw["other"], raw["ms"])
    res = route_eval(evaluator, item["functions"], lp, other, with_none, min_mass)
    pick = None if res.declined else res.selected_candidate_id
    return {"pick": pick, "action": res.policy_action.value, "declined": res.declined, "mass": res.candidate_mass, "ms": ms}


def tune_mass(evaluator, items, raws, with_none: bool) -> float:
    """Picks the mass threshold that maximises correct outcomes on the calibration slice
    (relevant: right tool and not declined; irrelevant: declined)."""
    best, best_ok = 0.0, -1
    for thr in [0.0] + [round(float(x), 3) for x in np.linspace(0.05, 0.99, 95)]:
        ok = 0
        for it, raw in zip(items, raws):
            d = decide(evaluator, it, raw, with_none, thr)
            ok += d["declined"] if it["category"] == "irrelevance" else (not d["declined"] and d["pick"] == it["gold"])
        if ok > best_ok:
            best, best_ok = thr, ok
    return best


def generate_one(endpoint: str, item: dict) -> Dict:
    tools = json.dumps([{"name": f["name"], "description": f.get("description", ""), "parameters": f.get("parameters", {})} for f in item["functions"]])[:12000]
    body = {
        "messages": [
            {"role": "system", "content": "You can call one of the tools below. Respond with only a JSON object {\"name\": <tool name>, \"arguments\": {...}}. If no tool fits the request, respond with {\"name\": \"none\"}.\nTools: " + tools},
            {"role": "user", "content": item["question"]},
        ],
        "max_tokens": 256, "temperature": 0, "chat_template_kwargs": {"enable_thinking": False},
    }
    with Timer() as t:
        res = post(endpoint, body)
    text = res["choices"][0]["message"]["content"] or ""
    # Gemma 4 often answers in its native tool syntax: <|tool_call>call:NAME{...}<tool_call|>
    m = re.search(r'"name"\s*:\s*"([^"]+)"', text) or re.search(r"call:([A-Za-z0-9_.\-]+)\s*\{", text)
    name = m.group(1) if m else "none"
    return {"pick": None if name.lower() == "none" else name, "ms": t.ms, "completion_tokens": res.get("usage", {}).get("completion_tokens")}


def score(items, runs, abstain_key=None) -> Dict:
    out = {}
    for cat in sorted({i["category"] for i in items}):
        rows = [(i, r) for i, r in zip(items, runs) if i["category"] == cat]
        n = len(rows)
        if cat == "irrelevance":
            ok = sum(1 for i, r in rows if (r.get(abstain_key) != "EXECUTE" if abstain_key else r["pick"] is None))
            lo, hi = wilson(ok, n)
            out[cat] = {"n": n, "correctly_declined": round(ok / n, 4), "ci95": [round(lo, 4), round(hi, 4)]}
            if abstain_key:
                out[cat]["declined_as_no_fit"] = round(sum(1 for _, r in rows if r.get("declined")) / n, 4)
        else:
            ok = sum(1 for i, r in rows if r["pick"] == i["gold"])
            lo, hi = wilson(ok, n)
            entry = {"n": n, "selection_accuracy": round(ok / n, 4), "ci95": [round(lo, 4), round(hi, 4)]}
            if abstain_key:
                acted = [(i, r) for i, r in rows if r[abstain_key] == "EXECUTE"]
                entry["executed_share"] = round(len(acted) / n, 4)
                entry["accuracy_when_executed"] = round(sum(r["pick"] == i["gold"] for i, r in acted) / max(1, len(acted)), 4)
                entry["wrongly_declined"] = round(sum(1 for _, r in rows if r.get("declined")) / n, 4)
            out[cat] = entry
        out[cat]["median_ms"] = round(float(np.median([r["ms"] for _, r in rows])), 1)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--endpoint", default="http://127.0.0.1:1237")
    ap.add_argument("--limit", type=int, default=100, help="test items per category (the same number again is the calibration slice)")
    ap.add_argument("--seed", type=int, default=13)
    ap.add_argument("--model-label", default="Qwen3-8B UD-Q4_K_XL (llama.cpp), thinking off")
    ap.add_argument("--skip-generate", action="store_true")
    args = ap.parse_args()

    from src.acre.adapters.zerodecode import ZeroDecodeASTEvaluator

    test, cal = [], []
    for cat in ("multiple", "live_multiple", "irrelevance"):
        rows = load_category(cat, 2 * args.limit, args.seed)
        test += rows[: args.limit]
        cal += rows[args.limit :]
    evaluator = ZeroDecodeASTEvaluator()

    cal_raw = []
    for n, it in enumerate(cal, 1):
        cal_raw.append(route_one(args.endpoint, it))
        if n % 50 == 0:
            print(f"cal {n}/{len(cal)}", flush=True)
    thr_mass = tune_mass(evaluator, cal, cal_raw, with_none=False)
    thr_none_mass = tune_mass(evaluator, cal, cal_raw, with_none=True)
    print("thresholds", thr_mass, thr_none_mass, flush=True)

    raws, gen_runs = [], []
    for n, it in enumerate(test, 1):
        raws.append(route_one(args.endpoint, it))
        if not args.skip_generate:
            gen_runs.append(generate_one(args.endpoint, it))
        if n % 50 == 0:
            print(f"test {n}/{len(test)}", flush=True)

    def runs(with_none, thr=None):
        return [decide(evaluator, it, r, with_none, thr) for it, r in zip(test, raws)]

    systems = {
        "route": {"by_category": score(test, runs(False), abstain_key="action"), "note": "Adapter defaults (execute >= 0.70, conformal alpha 0.10), no decline path."},
        "route_mass": {"by_category": score(test, runs(False, thr_mass), abstain_key="action"), "min_candidate_mass": thr_mass,
                       "note": "Declines when total next-token probability on the tool letters is below min_candidate_mass (tuned on the calibration slice)."},
        "route_none": {"by_category": score(test, runs(True), abstain_key="action"),
                       "note": "Extra menu option 'none of these tools fits' as abstain_candidate_id; declines when it wins."},
        "route_none_mass": {"by_category": score(test, runs(True, thr_none_mass), abstain_key="action"), "min_candidate_mass": thr_none_mass,
                            "note": "route_none plus the mass threshold, tuned on the calibration slice."},
        "route_raw_argmax": {"by_category": score(test, [{"pick": it["functions"][int(r["lp"].argmax())]["name"], "ms": r["ms"]} for it, r in zip(test, raws)]),
                             "note": "Same single call, plain argmax letter, no calibration or abstention."},
    }
    if gen_runs:
        systems["generate"] = {"by_category": score(test, gen_runs), "note": "Model writes the full JSON call (up to 256 tokens); tool name parsed from it."}
    path = write_result("bfcl_route", {
        "dataset": "BFCL v3 (gorilla-llm/Berkeley-Function-Calling-Leaderboard): multiple, live_multiple, irrelevance",
        "scope": "function-name selection and declining irrelevant requests; arguments are not scored",
        "model": args.model_label,
        "protocol": f"{args.limit} test items per category, the next {args.limit} per category as calibration slice, seed {args.seed}, temperature 0",
        "systems": systems,
    })
    print(json.dumps(systems, indent=1))
    print("wrote", path)


if __name__ == "__main__":
    main()
