"""Precomputes Gemma-2 embeddings for all 65 UI component schemas.

Produces src/acre/reference_app/catalog_embeddings.npz for instantaneous,
language-agnostic semantic component retrieval without keyword dictionaries.
"""

from __future__ import annotations

import numpy as np

from acre.developer_platform.embeddings import EmbeddingGemma2Embeddings
from acre.final_validation.unseen_components_phase7 import PHASE7_UNSEEN_SCHEMAS
from acre.reference_app.component_registry import UNIVERSAL_COMPONENT_REGISTRY


def precompute():
    embedder = EmbeddingGemma2Embeddings(local_files_only=True, device="cuda")
    all_schemas = list(UNIVERSAL_COMPONENT_REGISTRY.list_all()) + list(PHASE7_UNSEEN_SCHEMAS.values())
    component_ids = [s.id for s in all_schemas]

    docs = []
    for s in all_schemas:
        props_parts = []
        for k, v in s.props.items():
            exp_t = getattr(v, "expected_type", "any")
            desc = getattr(v, "description", "")
            props_parts.append(f"{k} ({exp_t}): {desc}")
        props_str = " ".join(props_parts)
        intents_str = " ".join(s.supported_intents)
        examples_str = " ".join(getattr(s, "example_queries", []))
        doc = (
            f"{s.title}. Category: {s.category}. Purpose: {s.semantic_description}. "
            f"Supported Concepts: {intents_str}. Examples: {examples_str}. Properties: {props_str}."
        )
        docs.append(doc)

    print(f"Embedding {len(docs)} component contracts with Google Gemma Embedding 2 (256d)...")
    vecs = np.array(embedder.embed(docs, role="DOCUMENT"), dtype=np.float32)

    # L2 normalize
    norms = np.linalg.norm(vecs, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    vecs = vecs / norms

    out_path = "src/acre/reference_app/catalog_embeddings.npz"
    np.savez_compressed(out_path, embeddings=vecs, component_ids=np.array(component_ids))
    print(f"Successfully saved catalog embeddings to {out_path}! Matrix: {vecs.shape}")


if __name__ == "__main__":
    precompute()
