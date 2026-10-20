"""Build/check the complete GenUI index using a locally cached embedding model."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "src"))

import numpy as np

from acre.reference_app.catalog_index import (
    DIMENSIONS, INDEX_PATH, catalog_documents, embedding_model,
    index_manifest, load_index, validate_index,
)


def precompute(output: Path = INDEX_PATH, *, device: str = "auto", batch_size: int = 8) -> None:
    from acre.developer_platform.embeddings import EmbeddingGemma2Embeddings

    documents = catalog_documents()
    ids = list(documents)
    model = embedding_model()
    embedder = EmbeddingGemma2Embeddings(
        model=model, dimensions=DIMENSIONS, local_files_only=True,
        device=device, batch_size=batch_size,
    )
    print(f"Embedding {len(ids)} component contracts with {model} ({DIMENSIONS}d)...", flush=True)
    vectors = np.asarray(embedder.embed(list(documents.values()), role="DOCUMENT"), dtype=np.float32)
    manifest = index_manifest(documents, model)
    validate_index(vectors, ids, manifest, documents, model)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=output.parent, suffix=".npz", delete=False) as tmp:
            temp_path = Path(tmp.name)
            np.savez_compressed(tmp, embeddings=vectors, component_ids=np.asarray(ids),
                                manifest=np.asarray(json.dumps(manifest, sort_keys=True)))
            tmp.flush()
            os.fsync(tmp.fileno())
        load_index(temp_path)
        os.replace(temp_path, output)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()
    print(f"Saved {len(ids)} components to {output}; coverage, normalized vectors and manifest verified.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check coverage/manifest without loading a model")
    parser.add_argument("--output", type=Path, default=INDEX_PATH)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--batch-size", type=int, default=8)
    args = parser.parse_args()
    if args.check:
        vectors, ids = load_index(args.output)
        print(f"Catalog index OK: {len(ids)} components, {vectors.shape[1]} dimensions.")
    else:
        precompute(args.output, device=args.device, batch_size=args.batch_size)
