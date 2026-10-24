"""Commands for the evidence review runtime; independent of UI retrieval."""
from typing import Annotated, Literal, Union
from uuid import UUID

from pydantic import Field, field_validator

from .contracts import Contract

FieldId = Literal["product_name", "brand", "sku", "price", "availability", "person_name", "email", "phone", "company"]


class ReviewInput(Contract):
    kind: Literal["text", "html", "url"] = "text"
    content: str = Field(min_length=1, max_length=200_000)
    backend: Literal["rules", "gliner"] = "rules"
    instruction: str = Field(default="Haal de relevante gegevens uit de bron en laat mij ze controleren.", min_length=1, max_length=1000)
    routing: Literal["gemma", "rules"] = "gemma"
    schema_id: Literal["product", "contact"] | None = None

    @field_validator("content")
    @classmethod
    def nonempty(cls, value):
        if not value.strip():
            raise ValueError("Een bron mag niet leeg zijn")
        return value


class Accept(Contract):
    type: Literal["accept_candidate"]
    field_id: FieldId
    candidate_id: str = Field(max_length=80)


class Correct(Contract):
    type: Literal["correct_field"]
    field_id: FieldId
    value: str = Field(min_length=1, max_length=500)

    @field_validator("value")
    @classmethod
    def nonempty(cls, value):
        if not value.strip():
            raise ValueError("Gebruik overslaan voor een ontbrekende waarde")
        return value.strip()


class Skip(Contract):
    type: Literal["skip_field"]
    field_id: FieldId


class Lifecycle(Contract):
    type: Literal["confirm_singles", "finalize", "reopen", "integrate", "cancel"]


ReviewAction = Annotated[Union[Accept, Correct, Skip, Lifecycle], Field(discriminator="type")]


class Command(Contract):
    action_id: str
    expected_revision: int = Field(ge=0)
    action: ReviewAction

    @field_validator("action_id")
    @classmethod
    def uuid(cls, value):
        UUID(value)
        return value


FIELD_LABELS = {"product_name": "Productnaam", "brand": "Merk", "sku": "Artikelnummer", "price": "Prijs", "availability": "Beschikbaarheid"}
EXAMPLE = """Product: ACRE Field Recorder
Merk: Northwind Audio
Artikelnummer: NW-FR-240
Prijs per stuk: € 19,95
Prijs per doos (6 stuks): € 119,70
Beschikbaarheid: Op voorraad"""
