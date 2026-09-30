"""
Zero-Oracle Semantic Data Interface & Leakage Defense Contract.

Strictly enforces that at inference time, the model receives ONLY:
- raw_text: natural language passage
- candidate_texts: natural language candidate hypotheses

All gold symbolic metadata:
- gold entity IDs / spans
- gold relation endpoints / types
- gold initial evidence
- gold candidate entity mappings
- gold depth / template_id / domain_id
are strictly quarantined and forbidden at inference time.
"""

from __future__ import annotations
import json
import dataclasses
from dataclasses import dataclass
from typing import List, Dict, Any, Optional


@dataclass(frozen=True)
class ZeroOracleSemanticInput:
    """
    Sanitized input object for zero-oracle inference.
    Contains strictly natural language strings.
    """
    problem_id: str
    raw_text: str
    candidate_texts: List[str]

    def __post_init__(self):
        # Assert no symbolic metadata is attached
        d = self.__dict__
        forbidden = [
            "edges", "edge_index", "edge_type", "evidence", "initial_evidence",
            "query_candidates", "target_viable", "depth", "trajectory_beliefs",
            "entity_names", "symbolic_graph", "oracle_beliefs", "template_id"
        ]
        for f in forbidden:
            assert f not in d, f"Leakage detected: forbidden field '{f}' present in ZeroOracleSemanticInput!"


def create_sanitized_input(
    problem_id: str,
    raw_text: str,
    candidate_texts: List[str],
) -> ZeroOracleSemanticInput:
    """Creates a strictly sanitized zero-oracle input instance."""
    return ZeroOracleSemanticInput(
        problem_id=str(problem_id),
        raw_text=str(raw_text),
        candidate_texts=[str(c) for c in candidate_texts],
    )


def export_zero_oracle_jsonl(inputs: List[ZeroOracleSemanticInput], file_path: str):
    """
    Exports inputs to minimal JSONL containing strictly text and candidates.
    Ensures zero possibility of in-memory object reuse or metadata leakage.
    """
    with open(file_path, "w", encoding="utf-8") as f:
        for item in inputs:
            record = {
                "problem_id": item.problem_id,
                "text": item.raw_text,
                "candidates": item.candidate_texts,
            }
            f.write(json.dumps(record) + "\n")


def load_zero_oracle_jsonl(file_path: str) -> List[ZeroOracleSemanticInput]:
    """Loads strictly sanitized zero-oracle inputs from disk."""
    items = []
    with open(file_path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            data = json.loads(line)
            items.append(create_sanitized_input(
                problem_id=data["problem_id"],
                raw_text=data["text"],
                candidate_texts=data["candidates"],
            ))
    return items
