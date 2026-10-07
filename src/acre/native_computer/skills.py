"""Semantic native skills with explicit applicability and stale-skill checks."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, List


@dataclass(frozen=True)
class NativeSkill:
    id: str
    application: str
    version: str
    steps: List[Dict[str, Any]]
    required_elements: List[str]
    postconditions: Dict[str, Any]

    def to_dict(self):
        return asdict(self)


FORM_SAVE = NativeSkill(
    id="native.form.save", application="fixture_primary", version="1.0",
    steps=[
        {"kind": "SET_TEXT", "target": "street_input"},
        {"kind": "SET_TEXT", "target": "city_input"},
        {"kind": "SET_TEXT", "target": "postcode_input"},
        {"kind": "CLICK", "target": "save_button"},
    ],
    required_elements=["street_input", "city_input", "postcode_input", "save_button", "status_text"],
    postconditions={"status_text": "saved"},
)


def assess_applicability(skill: NativeSkill, element_ids: List[str]) -> Dict[str, Any]:
    missing = sorted(set(skill.required_elements) - set(element_ids))
    return {
        "skill": skill.id,
        "applicable": not missing,
        "status": "APPLICABLE" if not missing else "STALE_SKILL",
        "missing_elements": missing,
        "may_execute": not missing,
    }
