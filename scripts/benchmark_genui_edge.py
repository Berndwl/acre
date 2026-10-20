"""Small reproducible retrieval audit; does not claim general benchmark quality."""
import argparse
import json
from pathlib import Path
import platform
import statistics
import sys
import time

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parents[1])]
from acre.reference_app.edge.contracts import GenerateRequest
from acre.reference_app.edge.engine import EdgeEngine

CASES = [
    ("Laat mijn belangrijkste KPI zien", ["Metrics"]),
    ("Toon gebruikers en conversie", ["Metrics"]),
    ("Show total revenue", ["Metrics"]),
    ("Toon een doorzoekbare klanten tabel", ["DataTable"]),
    ("Show orders in a table", ["DataTable"]),
    ("Zet de facturen in kolommen", ["DataTable"]),
    ("Toon een staafdiagram van verkopen", ["BarChart"]),
    ("Visualise the monthly trend", ["BarChart"]),
    ("Toon grafiek: Jan=12, Feb=18, Mar=24", ["BarChart"]),
    ("Ik wil een checklist voor werkzaamheden", ["Tasks"]),
    ("Show my todo tasks", ["Tasks"]),
    ("Maak takenlijst: Onderzoek, Ontwerp, Test", ["Tasks"]),
    ("Maak een registratie formulier", ["Form"]),
    ("Create a signup form", ["Form"]),
    ("Maak contactformulier met email", ["Form"]),
    ("Ik wil mijn notificaties aanpassen", ["Settings"]),
    ("Show privacy preferences", ["Settings"]),
    ("Geef instellingen voor meldingen", ["Settings"]),
    ("Vergelijk prijsplannen", ["Pricing"]),
    ("Compare subscriptions and plans", ["Pricing"]),
    ("Toon pakketten met tarieven", ["Pricing"]),
    ("Toon een notitie", ["Summary"]),
    ("Show information text", ["Summary"]),
    ("Geef een tekst met toelichting", ["Summary"]),
    ("Toon kerncijfers en een tabel met klanten", ["Metrics", "DataTable"]),
    ("Maak een formulier en instellingen voor privacy", ["Form", "Settings"]),
    ("Wat is de hoofdstad van Japan?", []),
    ("Hello how are you?", []),
]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--retrieval", choices=["hybrid", "lexical"], default="hybrid")
    parser.add_argument("--output", default="results/genui_edge/audit.json")
    args = parser.parse_args()
    engine = EdgeEngine()
    cold = time.perf_counter()
    engine.generate(GenerateRequest(prompt="Toon dashboard", retrieval=args.retrieval))
    cold_ms = (time.perf_counter() - cold) * 1000
    rows = []
    for prompt, expected in CASES:
        result = engine.generate(GenerateRequest(prompt=prompt, retrieval=args.retrieval))
        d = result["diagnostics"]
        rows.append({"prompt": prompt, "expected": expected, "actual": d["selected"], "correct": set(d["selected"]) == set(expected), "diagnostics": d})
    cached = [engine.generate(GenerateRequest(prompt=CASES[0][0], retrieval=args.retrieval))["diagnostics"]["total_ms"] for _ in range(10)]
    times = sorted(row["diagnostics"]["total_ms"] for row in rows)
    report = {"note": "Small hand-authored smoke audit; not a representative quality or hardware benchmark", "platform": platform.platform(), "retrieval": args.retrieval, "cold_ms": round(cold_ms, 2), "cases": len(rows), "exact_matches": sum(row["correct"] for row in rows), "warm_median_ms": statistics.median(times), "warm_p95_ms": times[int((len(times) - 1) * .95)], "cached_median_ms": statistics.median(cached), "rows": rows}
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "rows"}, indent=2))
    for row in rows:
        if not row["correct"]:
            print(f"MISS {row['prompt']!r}: {row['actual']} != {row['expected']}")
