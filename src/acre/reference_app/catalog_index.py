"""Shared catalog documents and validation for the precomputed retrieval index."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Mapping

import numpy as np

INDEX_PATH = Path(__file__).with_name("catalog_embeddings.npz")
DIMENSIONS = 256
FORMAT_VERSION = 1
REBUILD_COMMAND = ".venv/Scripts/python.exe scripts/precompute_catalog_embeddings.py"


def catalog_documents() -> dict[str, str]:
    """Use the same registry plus domain extensions as the runtime grounder."""
    from acre.final_validation.unseen_components_phase7 import PHASE7_UNSEEN_SCHEMAS
    from acre.reference_app.component_registry import UNIVERSAL_COMPONENT_REGISTRY

    schemas = [*UNIVERSAL_COMPONENT_REGISTRY.list_all(), *PHASE7_UNSEEN_SCHEMAS.values()]
    docs = {}
    for schema in schemas:
        if schema.id in docs:
            raise ValueError(f"Duplicate retrieval component ID: {schema.id}")
        props = " ".join(
            f"{key} ({getattr(prop, 'expected_type', 'any')}): {getattr(prop, 'description', '')}"
            for key, prop in schema.props.items()
        )
        docs[schema.id] = (
            f"{schema.title}. Category: {schema.category}. Purpose: {schema.semantic_description}. "
            f"Supported Concepts: {' '.join(schema.supported_intents)}. "
            f"Examples: {' '.join(getattr(schema, 'example_queries', []))}. Properties: {props}."
        )
    return docs


def index_manifest(documents: Mapping[str, str], model: str) -> dict[str, Any]:
    return {
        "format_version": FORMAT_VERSION,
        "model": model,
        "dimensions": DIMENSIONS,
        "document_hashes": {
            cid: hashlib.sha256(text.encode("utf-8")).hexdigest()
            for cid, text in documents.items()
        },
    }


def embedding_model() -> str:
    return os.getenv("ACRE_EMBEDDINGS_MODEL") or "google/embeddinggemma-2"


def validate_index(
    vectors: np.ndarray, component_ids: list[str], manifest: dict[str, Any],
    documents: Mapping[str, str], model: str,
) -> None:
    """Reject stale or corrupt artifacts before they can silently miss components."""
    problems = []
    indexed, expected = set(component_ids), set(documents)
    if len(indexed) != len(component_ids):
        problems.append("duplicate component IDs")
    if missing := sorted(expected - indexed):
        problems.append("missing component IDs: " + ", ".join(missing))
    if extra := sorted(indexed - expected):
        problems.append("unknown component IDs: " + ", ".join(extra))
    if manifest != index_manifest(documents, model):
        problems.append("catalog document hashes, model or index format changed")
    if vectors.shape != (len(component_ids), DIMENSIONS):
        problems.append(f"invalid vector shape {vectors.shape}")
    elif not np.isfinite(vectors).all() or not np.allclose(np.linalg.norm(vectors, axis=1), 1.0, atol=1e-4):
        problems.append("vectors must be finite and L2-normalized")
    if problems:
        raise ValueError("Invalid GenUI catalog index: " + "; ".join(problems) + f". Rebuild: {REBUILD_COMMAND}")


def load_index(path: str | Path = INDEX_PATH) -> tuple[np.ndarray, list[str]]:
    with np.load(path, allow_pickle=False) as data:
        vectors = data["embeddings"].copy()
        ids = [str(cid) for cid in data["component_ids"]]
        manifest = json.loads(str(data["manifest"].item())) if "manifest" in data else {}
    validate_index(vectors, ids, manifest, catalog_documents(), embedding_model())
    return vectors, ids
