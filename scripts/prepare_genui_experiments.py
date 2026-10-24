"""Install optional experiment packages locally and fetch pinned model assets.

Requires the existing requirements-embeddinggemma2.txt environment first. Package
targets reuse its torch/transformers stack, without upgrading the application's venv.
No package installation or network downloads occur inside GenUI request handlers.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    config = json.loads((ROOT / "configs/genui_edge_experiments.json").read_text())
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", choices=list(config["models"]), required=True)
    parser.add_argument("--install-deps", action="store_true", help="Install isolated optional packages; assumes the Gemma environment is already present")
    args = parser.parse_args()
    item = config["models"][args.backend]
    if args.install_deps:
        target = ROOT / f".cache/genui-{item['dependencies']}-deps"
        subprocess.run([sys.executable,"-m","pip","install","--target",str(target),"--no-deps","--upgrade",*config["packages"][item["dependencies"]]], check=True)
    from huggingface_hub import snapshot_download
    target = ROOT / item["directory"]
    snapshot_download(item["repo"], revision=item["revision"], local_dir=target, allow_patterns=[item["weight_file"]] if args.backend == "mediapipe" else ["*.json","*.safetensors","*.model","*.txt"])
    digest = hashlib.sha256()
    with (target/item["weight_file"]).open("rb") as weight:
        for chunk in iter(lambda: weight.read(1024*1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != item["sha256"]:
        raise RuntimeError("Weight checksum mismatch; do not use this asset")
    print(json.dumps({"backend":args.backend,"revision":item["revision"],"weight_sha256":digest.hexdigest(),"path":str(target)},indent=2))


if __name__ == "__main__":
    main()
