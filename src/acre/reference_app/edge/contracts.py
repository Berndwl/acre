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


Content = Annotated[Union[Metrics, DataTable, BarChart, Tasks, Form, Settings, Pricing, Summary], Field(discriminator="component")]


class Block(Contract):
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")
    title: str = Field(max_length=160)
    source: Literal["demo", "provided", "input"] = "demo"
    content: Content


class UISpec(Contract):
    version: Literal["acre.ui/1"] = "acre.ui/1"
    layout: Literal["stack", "grid"] = "stack"
    blocks: list[Block] = Field(default_factory=list, max_length=12)

    @model_validator(mode="after")
    def unique_ids(self):
        if len({block.id for block in self.blocks}) != len(self.blocks):
            raise ValueError("Block IDs must be unique")
        return self


class GenerateRequest(Contract):
    prompt: str = Field(min_length=1, max_length=4000)
    previous: UISpec | None = None
    data: dict[str, Content] = Field(default_factory=dict, max_length=8)
    retrieval: Literal["hybrid", "lexical"] = "hybrid"

    @model_validator(mode="after")
    def valid_input(self):
        if not self.prompt.strip():
            raise ValueError("Prompt cannot be blank")
        if any(key != value.component for key, value in self.data.items()):
            raise ValueError("Data keys must match their component")
        return self
