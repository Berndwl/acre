"""Characterize the frozen v2 pipeline on external briefs, not an SDK benchmark score."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
from acre.reference_app.edge.contracts import GenerateRequest
from acre.reference_app.edge.engine import EdgeEngine


def main():
    briefs = json.loads((ROOT / ".cache/genui_research_2026_10_20/public_briefs.json").read_text(encoding="utf-8"))
    engine = EdgeEngine()
    engine.warmup()
    records = []
    for brief in briefs:
        result = engine.generate(GenerateRequest(prompt=brief["prompt"]))
        diagnostics = result["diagnostics"]
        seen = {int(match.group(1)) for candidate in diagnostics["candidates"] if (match := re.match(r"^(\d+)\.", candidate["clause"]))}
        records.append({"id": brief["name"], "band": brief["band"], "requirements": brief["requirements"], "numbered_requirements_reached_retrieval": len(seen), "clauses_retrieved": len(diagnostics["candidates"]), "patterns": diagnostics["selected"], "blocks": len(result["spec"]["blocks"]), "sources": dict(Counter(block["source"] for block in result["spec"]["blocks"])), "status": diagnostics["status"], "retrieval_mode": diagnostics["mode"], "total_ms": diagnostics["total_ms"]})
    groups = defaultdict(list)
    for row in records:
        groups[row["band"]].append(row)
    report = {"note": "External prompt diagnostic only. No official SDK scorer run; no requirement correctness, interaction success, visual score or SOTA comparison is claimed. Prompts contain requested content but no real tool data. Missing requirement numbers mean those numbered clauses were never individually passed to the retriever.", "brief_count": len(records), "all_hybrid": all(row["retrieval_mode"] == "hybrid" for row in records), "briefs_with_requirement_lines_dropped": sum(row["numbered_requirements_reached_retrieval"] < row["requirements"] for row in records), "all_blocks_demo_count": sum(bool(row["sources"]) and set(row["sources"]) == {"demo"} for row in records), "needs_clarification_count": sum(row["status"] == "needs_clarification" for row in records), "warm_median_ms": statistics.median(row["total_ms"] for row in records), "by_band": {band: {"count": len(rows), "requirements_total": sum(row["requirements"] for row in rows), "requirements_reached_retrieval": sum(row["numbered_requirements_reached_retrieval"] for row in rows), "mean_blocks": statistics.mean(row["blocks"] for row in rows)} for band, rows in sorted(groups.items())}, "records": records}
    output = ROOT / "results/genui_research_2026_10_20/public_probe.json"
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "records"}, indent=2))


if __name__ == "__main__":
    main()
