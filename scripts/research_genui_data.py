"""Fetch a small real dataset and pin public benchmark briefs for GenUI research.

No downloaded code is executed. Raw benchmark text is kept as a source artifact,
not silently converted into training labels. UCI files are read inside the ZIP;
archive paths are never extracted to the filesystem.
"""
from collections import Counter, defaultdict
import ast
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/genui_research_2026_10_20"
CACHE = ROOT / ".cache/genui_research_2026_10_20"


def fetch(url, limit=8_000_000):
    with urlopen(Request(url, headers={"User-Agent": "ACRE-GenUI-research"}), timeout=45) as response:
        body = response.read(limit + 1)
    if len(body) > limit:
        raise ValueError("Research download exceeded the size bound")
    return body


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    manifest = {"retrieved_at": datetime.now(timezone.utc).isoformat(), "sources": []}
    bike_url = "https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip"
    body = fetch(bike_url)
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        rows = list(csv.DictReader(io.StringIO(archive.read("day.csv").decode("utf-8-sig"))))
    monthly = defaultdict(int)
    for row in rows:
        monthly[row["dteday"][:7]] += int(row["cnt"])
    profile = {
        "dataset": "UCI Bike Sharing", "source": "https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset",
        "license": "CC BY 4.0 (see UCI source page)", "citation": "Fanaee-T, H. (2013). Bike Sharing. UCI Machine Learning Repository. https://doi.org/10.24432/C5W894",
        "row_count": len(rows), "columns": list(rows[0]),
        "date_range": [min(row["dteday"] for row in rows), max(row["dteday"] for row in rows)],
        "total_rentals": sum(int(row["cnt"]) for row in rows),
        "integrity_checks": {"cnt_equals_casual_plus_registered": all(int(row["cnt"]) == int(row["casual"]) + int(row["registered"]) for row in rows)},
        "monthly_totals": [{"month": month, "rentals": count} for month, count in sorted(monthly.items())],
        "sample_rows": rows[:3],
        "research_point": "cnt is an observed count, not money; season/holiday/weathersit are coded categories, not continuous measures. casual and registered partition cnt and must not be summed again with cnt.",
        "example_data_contract": {"dataset_id": "uci-bike-sharing-day", "version_sha256": hashlib.sha256(body).hexdigest(), "measure": "cnt", "aggregation": "sum", "group_by": {"column": "dteday", "time_grain": "month"}, "unit": "rentals"},
    }
    (OUT / "bike_sharing_profile.json").write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest["sources"].append({"id": "uci-bike-sharing", "url": bike_url, "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body), "rows_profiled": len(rows)})
    commit = json.loads(fetch("https://api.github.com/repos/thesysdev/generative-ui-bench/commits/main"))["sha"]
    briefs_url = f"https://raw.githubusercontent.com/thesysdev/generative-ui-bench/{commit}/briefs/briefs.ts"
    briefs_body = fetch(briefs_url)
    text = briefs_body.decode("utf-8")
    # Decode only quoted string literals. Never execute TypeScript source.
    quoted = r'''(?:"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')'''
    pattern = rf'name:\s*({quoted}),\s*axis:\s*({quoted}),\s*band:\s*({quoted}),\s*reqs:\s*(\d+),\s*prompt:\s*({quoted})'
    briefs = [{"name": ast.literal_eval(name), "axis": ast.literal_eval(axis), "band": ast.literal_eval(band), "requirements": int(count), "prompt": ast.literal_eval(prompt)} for name, axis, band, count, prompt in re.findall(pattern, text)]
    if not briefs or len(briefs) != len(re.findall(r'\bname:\s*["\']', text)):
        raise ValueError("Upstream brief format changed; inspect source rather than guessing")
    (CACHE / "public_briefs.source.ts").write_bytes(briefs_body)
    (CACHE / "public_briefs.json").write_text(json.dumps(briefs, indent=2), encoding="utf-8")
    manifest["sources"].append({"id": "generative-ui-bench-briefs", "url": briefs_url, "commit": commit, "sha256": hashlib.sha256(briefs_body).hexdigest(), "bytes": len(briefs_body), "brief_count": len(briefs), "bands": dict(Counter(brief["band"] for brief in briefs)), "license_note": "Public benchmark source is an evaluation reference; availability alone is not a training/republication license. Check upstream rights before redistribution."})
    (OUT / "data_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({"bike_rows": len(rows), "rentals": profile["total_rentals"], "public_briefs": len(briefs), "output": str(OUT)}, indent=2))


if __name__ == "__main__":
    main()
