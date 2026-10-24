"""Vendor the official MIT-licensed shadcn/ui New York components used by Edge."""
import concurrent.futures
import json
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parents[1] / "src/acre/reference_app/web/frontend/edge/ui"
COMPONENTS = ["button", "card", "badge", "input", "label", "textarea", "checkbox", "switch", "separator", "table", "tabs", "alert", "progress", "radio-group", "sheet", "resizable"]


def fetch(name):
    with urllib.request.urlopen(f"https://ui.shadcn.com/r/styles/new-york-v4/{name}.json", timeout=30) as response:
        data = json.load(response)
    for file in data["files"]:
        if file["type"] == "registry:ui":
            content = file["content"].replace('from "cn"', 'from "../utils"').replace("@/lib/utils", "../utils").replace("@/components/ui/", "./")
            (ROOT / Path(file["path"]).name).write_text(content, encoding="utf-8")
    return name


if __name__ == "__main__":
    ROOT.mkdir(parents=True, exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        print(list(pool.map(fetch, COMPONENTS)))
    with urllib.request.urlopen("https://raw.githubusercontent.com/shadcn-ui/ui/main/LICENSE.md", timeout=30) as response:
        (ROOT / "LICENSE").write_bytes(response.read())
