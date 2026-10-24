"""Vendor an attributed, checksum-verified snapshot of UCI's real daily rentals."""
import csv
import hashlib
import io
import json
from pathlib import Path
from urllib.request import urlopen
import zipfile

URL = "https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip"
SHA256 = "b70182d0d0508e9abbb79306ce5c0cec34869000f8220175ac83d11dbe845401"


if __name__ == "__main__":
    with urlopen(URL, timeout=30) as response:
        body = response.read(1_000_001)
    if hashlib.sha256(body).hexdigest() != SHA256:
        raise ValueError("UCI archive changed; inspect the new source before updating the snapshot")
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        source = list(csv.DictReader(io.StringIO(archive.read("day.csv").decode("utf-8-sig"))))
    rows = [{key: value if key == "dteday" else float(value) if key in {"temp", "atemp", "hum", "windspeed"} else int(value) for key, value in row.items()} for row in source]
    assert len(rows) == 731 and all(row["cnt"] == row["casual"] + row["registered"] for row in rows)
    payload = {"id": "bike-sharing", "title": "Fietsverhuur · UCI · 2011–2012", "source_url": URL, "archive_sha256": SHA256, "license": "CC BY 4.0", "attribution": "Fanaee-T, H. (2013). Bike Sharing. UCI Machine Learning Repository. https://doi.org/10.24432/C5W894", "rows": rows}
    path = Path(__file__).resolve().parents[1] / "src/acre/reference_app/edge/data/bike_sharing.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Stored {len(rows)} verified daily observations at {path}")
