"""Bounded, data-only UI protocol. No generated code, HTML or arbitrary props."""
from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class MetricProps(Contract):
    label: str = Field(max_length=120)
    value: str = Field(max_length=120)
    detail: str = Field(default="", max_length=200)


class Metrics(Contract):
    component: Literal["Metrics"] = "Metrics"
    items: list[MetricProps] = Field(min_length=1, max_length=8)


class DataTable(Contract):
    component: Literal["DataTable"] = "DataTable"
    columns: list[str] = Field(min_length=1, max_length=12)
    rows: list[list[str]] = Field(max_length=100)

    @model_validator(mode="after")
    def rectangular(self):
        if any(len(row) != len(self.columns) for row in self.rows):
            raise ValueError("Each table row must match the columns")
        return self


class Datum(Contract):
    label: str = Field(max_length=120)
    value: float = Field(ge=0, le=1e12, allow_inf_nan=False)


class Measure(Contract):
    column: str = Field(pattern=r"^[a-zA-Z_][a-zA-Z0-9_]{0,63}$")
    aggregate: Literal["sum", "mean", "count", "min", "max"] = "sum"


class DataFilter(Contract):
    column: str = Field(pattern=r"^[a-zA-Z_][a-zA-Z0-9_]{0,63}$")
    operator: Literal["eq", "ne", "gte", "lte"] = "eq"
    value: str | int | float


class DataPlan(Contract):
    dataset_id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,79}$")
    measures: list[Measure] = Field(min_length=1, max_length=4)
    group_by: str | None = Field(default=None, pattern=r"^[a-zA-Z_][a-zA-Z0-9_]{0,63}$")
    time_grain: Literal["day", "month", "year", "category"] = "month"
    filters: list[DataFilter] = Field(default_factory=list, max_length=12)
    limit: int = Field(default=24, ge=1, le=100)


class DataBinding(Contract):
    plan: DataPlan
    dataset_version: str = Field(pattern=r"^[a-f0-9]{64}$")
    result_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    rows_matched: int = Field(ge=0)
    unit: str = Field(max_length=80)
    attribution: str = Field(max_length=500)


class Region(Contract):
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")
    layout: Literal["stack", "grid"] = "stack"
    children: list[str] = Field(default_factory=list, max_length=32)
    block_ids: list[str] = Field(default_factory=list, max_length=32)


class Relation(Contract):
    source: str
    target: str
    kind: Literal["compares", "shares_dataset"]


class BarChart(Contract):
    component: Literal["BarChart"] = "BarChart"
    items: list[Datum] = Field(min_length=1, max_length=24)


class Task(Contract):
    label: str = Field(max_length=200)
    done: bool = False


class Tasks(Contract):
    component: Literal["Tasks"] = "Tasks"
    items: list[Task] = Field(min_length=1, max_length=30)


class FormField(Contract):
    name: str = Field(pattern=r"^[a-z][a-z0-9_]{0,39}$")
    label: str = Field(max_length=120)
    kind: Literal["text", "email", "number", "date", "textarea"] = "text"
    required: bool = False


class Form(Contract):
    component: Literal["Form"] = "Form"
    fields: list[FormField] = Field(min_length=1, max_length=12)
    submit: str = Field(default="Opslaan", max_length=80)

    @model_validator(mode="after")
    def unique_names(self):
        if len({field.name for field in self.fields}) != len(self.fields):
            raise ValueError("Form field names must be unique")
        return self


class Setting(Contract):
    label: str = Field(max_length=120)
    description: str = Field(default="", max_length=250)
    enabled: bool = False


class Settings(Contract):
    component: Literal["Settings"] = "Settings"
    items: list[Setting] = Field(min_length=1, max_length=20)


class Plan(Contract):
    name: str = Field(max_length=80)
    price: str = Field(max_length=80)
    features: list[str] = Field(min_length=1, max_length=12)


class Pricing(Contract):
    component: Literal["Pricing"] = "Pricing"
    plans: list[Plan] = Field(min_length=1, max_length=4)


class Summary(Contract):
    component: Literal["Summary"] = "Summary"
    text: str = Field(max_length=4000)


class LineSeries(Contract):
    label: str = Field(min_length=1, max_length=120)
    items: list[Datum] = Field(min_length=1, max_length=100)


class LineChart(Contract):
    component: Literal['LineChart'] = 'LineChart'
    series: list[LineSeries] = Field(min_length=1, max_length=4)
    unit: str = Field(default='', max_length=80)

    @model_validator(mode='after')
    def aligned(self):
        labels = [p.label for p in self.series[0].items]
        if len(labels) != len(set(labels)) or any([p.label for p in s.items] != labels for s in self.series):
            raise ValueError('Line series require identical, unique ordered labels')
        if len({s.label for s in self.series}) != len(self.series):
            raise ValueError('Line series names must be unique')
        return self


Content = Annotated[Union[Metrics, DataTable, BarChart, LineChart, Tasks, Form, Settings, Pricing, Summary], Field(discriminator="component")]


class Block(Contract):
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")
    title: str = Field(max_length=160)
    source: Literal["demo", "provided", "input", "dataset"] = "demo"
    content: Content
    binding: DataBinding | None = None


class UISpec(Contract):
    version: Literal["acre.ui/1", "acre.ui/2"] = "acre.ui/2"
    layout: Literal["stack", "grid"] = "stack"
    blocks: list[Block] = Field(default_factory=list, max_length=32)
    regions: list[Region] = Field(default_factory=list, max_length=17)
    relations: list[Relation] = Field(default_factory=list, max_length=64)

    @model_validator(mode="after")
    def unique_ids(self):
        if len({block.id for block in self.blocks}) != len(self.blocks):
            raise ValueError("Block IDs must be unique")
        block_ids = {block.id for block in self.blocks}
        for block in self.blocks:
            if (block.source == "dataset") != (block.binding is not None):
                raise ValueError("Dataset blocks require a binding and other blocks cannot claim one")
        for relation in self.relations:
            if relation.source not in block_ids or relation.target not in block_ids or relation.source == relation.target:
                raise ValueError("Relations must reference two existing distinct blocks")
        if self.regions:
            regions = {region.id: region for region in self.regions}
            if len(regions) != len(self.regions) or "root" not in regions:
                raise ValueError("Regions require unique IDs and a root")
            seen, attached = set(), []
            def visit(rid, depth=0):
                if rid in seen or rid not in regions or depth > 8:
                    raise ValueError("Layout must be an acyclic tree with bounded depth")
                seen.add(rid)
                attached.extend(regions[rid].block_ids)
                for child in regions[rid].children:
                    visit(child, depth + 1)
            visit("root")
            if seen != set(regions) or len(attached) != len(set(attached)) or set(attached) != block_ids:
                raise ValueError("Every region and block must be reachable exactly once")
        return self


class GenerateRequest(Contract):
    prompt: str = Field(min_length=1, max_length=8000)
    previous: UISpec | None = None
    data: dict[str, Content] = Field(default_factory=dict, max_length=8)
    retrieval: Literal["hybrid", "lexical"] = "hybrid"
    dataset_id: str | None = Field(default=None, pattern=r"^[a-z][a-z0-9_-]{0,79}$")
    inference: Literal["retrieval", "gemma_choice", "mediapipe", "gliner", "gliner_decide"] = "retrieval"


    @model_validator(mode="after")
    def valid_input(self):
        if not self.prompt.strip():
            raise ValueError("Prompt cannot be blank")
        if any(key != value.component for key, value in self.data.items()):
            raise ValueError("Data keys must match their component")
        return self


class RebindRequest(Contract):
    spec: UISpec
    block_id: str
    filters: list[DataFilter] = Field(max_length=12)
