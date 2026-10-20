"""Coverage/drift gates that do not load an embedding model."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from acre.reference_app.catalog_index import (
    DIMENSIONS, catalog_documents, embedding_model, index_manifest, load_index, validate_index,
)


def test_checked_in_index_covers_current_registry_and_extensions():
    vectors, ids = load_index()
    assert set(ids) == set(catalog_documents())
    assert vectors.shape == (len(ids), DIMENSIONS)


@pytest.mark.parametrize("corruption", ["missing", "unknown", "duplicate", "changed_document", "wrong_model", "shape", "nan", "zero"])
def test_rejects_catalog_drift_and_invalid_vectors(corruption):
    documents = {"first": "First schema", "second": "Second schema"}
    ids = list(documents)
    vectors = np.eye(2, DIMENSIONS, dtype=np.float32)
    manifest = index_manifest(documents, "model")
    if corruption == "missing":
        ids, vectors = ids[:1], vectors[:1]
    elif corruption == "unknown":
        ids[0] = "removed_schema"
    elif corruption == "duplicate":
        ids[1] = ids[0]
    elif corruption == "changed_document":
        documents["second"] = "New description and examples"
    elif corruption == "wrong_model":
        manifest["model"] = "other-model"
    elif corruption == "shape":
        vectors = vectors[:, :128]
    elif corruption == "nan":
        vectors[0, 0] = np.nan
    elif corruption == "zero":
        vectors[0] = 0
    with pytest.raises(ValueError, match="Rebuild:"):
        validate_index(vectors, ids, manifest, documents, "model")


def test_retriever_refuses_incomplete_index_at_startup(tmp_path):
    from acre.structured_semantics.semantic_retriever import SemanticIntentRetriever

    documents = catalog_documents()
    missing_id = next(iter(documents))
    incomplete = {key: value for key, value in documents.items() if key != missing_id}
    path = tmp_path / "incomplete.npz"
    np.savez_compressed(path, embeddings=np.eye(len(incomplete), DIMENSIONS, dtype=np.float32),
        component_ids=np.asarray(list(incomplete)),
        manifest=np.asarray(json.dumps(index_manifest(incomplete, embedding_model()))))
    with pytest.raises(ValueError, match=f"missing component IDs: {missing_id}"):
        SemanticIntentRetriever(str(path))


def test_check_command_runs_outside_repo_without_embedding_model(tmp_path):
    repo = Path(__file__).resolve().parents[1]
    result = subprocess.run([sys.executable, str(repo / "scripts/precompute_catalog_embeddings.py"), "--check"],
                            cwd=tmp_path, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert f"Catalog index OK: {len(catalog_documents())} components" in result.stdout
