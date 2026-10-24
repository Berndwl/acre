"""Grounded registry extractor for ACRE platform capabilities and UI templates."""
from __future__ import annotations

from typing import Dict, List
from .contracts import CapabilityCandidate, SlotDefinition


def load_grounded_candidates() -> Dict[str, CapabilityCandidate]:
    """Extract demonstrable candidates from ACRE codebase."""
    candidates: Dict[str, CapabilityCandidate] = {}

    try:
        from src.acre.developer_platform.registry import CAPABILITIES
        for item in CAPABILITIES.list():
            cap_id = item["id"]
            domain = item.get("domain", "general")
            desc = item.get("description", "")
            risk = item.get("risk", "LOW")
            op_class = item.get("operation_class", "EXECUTE")

            arg_schema = item.get("argument_schema", {})
            props = arg_schema.get("properties", {})
            required_names = set(arg_schema.get("required", []))

            slots = []
            for prop_name, prop_def in props.items():
                p_type = prop_def.get("type", "string")
                slots.append(SlotDefinition(
                    name=prop_name,
                    type=p_type,
                    required=(prop_name in required_names),
                    description=prop_def.get("description", ""),
                ))

            candidates[cap_id] = CapabilityCandidate(
                id=cap_id,
                name=item.get("name") or cap_id,
                domain=domain,
                description=desc,
                operation_class=op_class,
                slots=tuple(slots),
                risk_level=risk,
            )
    except Exception as exc:
        pass

    # UI Templates from Catalog
    try:
        from src.acre.reference_app.edge.catalog import CATALOG
        for cat in CATALOG:
            comp_id = f"ui.{cat['id']}"
            slots = []
            if cat["id"] in {"BarChart", "LineChart"}:
                slots.append(SlotDefinition(name="measure", type="string", required=True, description="Meetwaarde zoals verhuur of omzet"))
                slots.append(SlotDefinition(name="grain", type="string", required=False, description="Tijdsresolutie: month, year, day"))
            elif cat["id"] == "DataTable":
                slots.append(SlotDefinition(name="dataset", type="string", required=True, description="Naam van gegevensset"))
            elif cat["id"] == "Metrics":
                slots.append(SlotDefinition(name="metric_key", type="string", required=True, description="KPI veldnaam"))
            elif cat["id"] == "Tasks":
                slots.append(SlotDefinition(name="project_name", type="string", required=False, description="Projectlabel"))

            candidates[comp_id] = CapabilityCandidate(
                id=comp_id,
                name=cat["title"],
                domain="ui_components",
                description=cat["description"],
                operation_class="RENDER",
                slots=tuple(slots),
                risk_level="LOW",
            )
    except Exception as exc:
        pass

    return candidates
