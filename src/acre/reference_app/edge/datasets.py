"""Typed, deterministic data execution. Models select plans, never numeric answers."""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
from statistics import mean

from .contracts import Block, DataBinding, DataPlan


class PlanningError(ValueError):
    """An unsupported or ambiguous plan should ask for clarification."""


FIELDS = {
    "dteday": {"type": "date", "label": "Datum", "aliases": ["datum", "date", "maand", "month", "jaar", "year"]},
    "cnt": {"type": "measure", "label": "Verhuur", "unit": "verhuurbewegingen", "aliases": ["verhuur", "rentals", "ritten", "totaal", "total"]},
    "casual": {"type": "measure", "label": "Incidentele gebruikers", "unit": "verhuurbewegingen", "aliases": ["incidenteel", "incidentele", "casual", "losse"]},
    "registered": {"type": "measure", "label": "Geregistreerde gebruikers", "unit": "verhuurbewegingen", "aliases": ["geregistreerd", "geregistreerde", "registered", "abonnees"]},
    "temp": {"type": "measure", "label": "Temperatuur (genormaliseerd)", "unit": "genormaliseerde temperatuur", "aliases": ["temperatuur", "temperature", "temp"]},
    "hum": {"type": "measure", "label": "Luchtvochtigheid (genormaliseerd)", "unit": "genormaliseerde luchtvochtigheid", "aliases": ["luchtvochtigheid", "humidity"]},
    "season": {"type": "category", "label": "Seizoen", "aliases": ["seizoen", "season"]},
    "workingday": {"type": "category", "label": "Werkdag", "aliases": ["werkdag", "workingday"]},
    "holiday": {"type": "category", "label": "Feestdag", "aliases": ["feestdag", "holiday"]},
    "weathersit": {"type": "category", "label": "Weersituatie", "aliases": ["weer", "weather"]},
}


@lru_cache(maxsize=1)
def dataset():
    path = Path(__file__).with_name("data") / "bike_sharing.json"
    if not path.is_file():
        raise PlanningError("De dataset ontbreekt. Voer scripts/prepare_genui_bike_data.py uit.")
    raw = path.read_bytes()
    value = json.loads(raw)
    if value.get("id") != "bike-sharing" or len(value.get("rows", [])) != 731:
        raise PlanningError("Ongeldige dataset-snapshot")
    value["version"] = hashlib.sha256(raw).hexdigest()
    return value


def list_datasets():
    item = dataset()
    return [{"id": item["id"], "title": item["title"], "version": item["version"], "rows": len(item["rows"]), "date_range": ["2011-01-01", "2012-12-31"], "license": item["license"], "attribution": item["attribution"], "fields": FIELDS}]


def validate_plan(plan: DataPlan):
    if plan.dataset_id != "bike-sharing":
        raise PlanningError("Onbekende dataset")
    if len({measure.column for measure in plan.measures}) != len(plan.measures):
        raise PlanningError("Dezelfde meetwaarde is meermaals opgegeven")
    for measure in plan.measures:
        field = FIELDS.get(measure.column)
        if not field or field["type"] != "measure":
            raise PlanningError(f"{measure.column} is geen ondersteunde numerieke meetwaarde")
    if plan.group_by:
        group = FIELDS.get(plan.group_by)
        if not group or group["type"] not in {"date", "category"}:
            raise PlanningError("Groepeer op een datum of categorie")
        if (group["type"] == "date") == (plan.time_grain == "category"):
            raise PlanningError("Tijdkorrel en groepeerkolom passen niet bij elkaar")
    units = {"dagen" if measure.aggregate == "count" else FIELDS[measure.column]["unit"] for measure in plan.measures}
    if len(units) > 1:
        raise PlanningError("Meetwaarden met verschillende eenheden vereisen aparte grafieken")
    for condition in plan.filters:
        field = FIELDS.get(condition.column)
        if field is None:
            raise PlanningError(f"Onbekende filterkolom: {condition.column}")
        if field["type"] == "date":
            try:
                date.fromisoformat(str(condition.value))
            except ValueError:
                raise PlanningError("Gebruik een geldige ISO-datum voor het datumfilter") from None
        elif isinstance(condition.value, bool) or not isinstance(condition.value, (float, int)) or not math.isfinite(condition.value):
            raise PlanningError("Dit filter verwacht een eindig getal")


def execute(plan: DataPlan):
    validate_plan(plan)
    item = dataset()
    rows = item["rows"]
    operations = {"eq": lambda a, b: a == b, "ne": lambda a, b: a != b, "gte": lambda a, b: a >= b, "lte": lambda a, b: a <= b}
    for condition in plan.filters:
        rows = [row for row in rows if operations[condition.operator](row[condition.column], condition.value)]
    groups = defaultdict(list)
    for row in rows:
        key = str(row[plan.group_by]) if plan.group_by else "Totaal"
        if plan.group_by == "dteday":
            key = key[:{"day": 10, "month": 7, "year": 4}[plan.time_grain]]
        groups[key].append(row)
    aggregates = {"sum": sum, "mean": mean, "count": len, "min": min, "max": max}
    result_rows = []
    for key, group in sorted(groups.items()):
        result_rows.append({"label": key, **{measure.column: float(aggregates[measure.aggregate]([row[measure.column] for row in group])) for measure in plan.measures}})
    # Never silently truncate a requested time series or a table.
    if len(result_rows) > plan.limit:
        raise PlanningError(f"Dit plan levert {len(result_rows)} groepen op. Kies een grotere tijdkorrel of een kleiner datumbereik.")
    result = {"rows": result_rows, "rows_matched": len(rows), "empty": not rows}
    result_hash = hashlib.sha256(json.dumps({"plan": plan.model_dump(), "version": item["version"], "result": result}, sort_keys=True).encode()).hexdigest()
    binding = DataBinding(plan=plan, dataset_version=item["version"], result_hash=result_hash, rows_matched=len(rows), unit="dagen" if plan.measures[0].aggregate == "count" else FIELDS[plan.measures[0].column]["unit"], attribution=item["attribution"])
    return result, binding


def materialize(block: Block, plan: DataPlan):
    if block.content.component == "Metrics" and plan.group_by is not None:
        raise PlanningError("Kerncijfers vereisen een totaalberekening zonder groepering")
    result, binding = execute(plan)
    rows = result["rows"]
    if not rows:
        raise PlanningError("Geen gegevens voor dit filter. Kies een periode binnen 2011–2012.")
    cid = block.content.component
    if cid == "BarChart":
        if len(plan.measures) != 1:
            raise PlanningError("Gebruik voor deze vergelijking een grafiek per meetwaarde of een tabel")
        column = plan.measures[0].column
        content = {"component": cid, "items": [{"label": row["label"], "value": row[column]} for row in rows]}
    elif cid == "DataTable":
        content = {"component": cid, "columns": ["Periode" if plan.group_by == "dteday" else "Groep", *[FIELDS[m.column]["label"] for m in plan.measures]], "rows": [[row["label"], *[format(row[m.column], ".15g") for m in plan.measures]] for row in rows]}
    elif cid == "Metrics":
        content = {"component": cid, "items": [{"label": FIELDS[m.column]["label"], "value": format(rows[0][m.column], ".15g"), "detail": f"{m.aggregate} · {binding.rows_matched} dagen · {binding.unit}"} for m in plan.measures]}
    else:
        raise PlanningError("Dit component ondersteunt geen databinding")
    return Block(id=block.id, title=block.title, source="dataset", content=content, binding=binding)
