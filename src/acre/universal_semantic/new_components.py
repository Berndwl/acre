"""Declarative Schema Registry for Unseen Components (Experiment 11).

Demonstrates zero-parser extensibility:
New components are introduced SOLELY through typed contracts and semantic definitions.
No new regexes, no language-specific word lists, no custom natural-language parser classes.
"""

from __future__ import annotations

from typing import Dict

from acre.intent_aware.catalog_contracts import (
    ActionMode,
    ComponentPropContract,
    ComponentSchema,
)

UNSEEN_COMPONENT_CATALOG: Dict[str, ComponentSchema] = {
    "flight_booking_card": ComponentSchema(
        id="flight_booking_card",
        title="Flight Booking Card",
        category="travel",
        semantic_description="Displays flight reservation details, flight number, origin, destination, passenger count, departure date and time.",
        supported_intents=["flight_booking", "airline_reservation", "flight_ticket", "book_flight"],
        supported_actions=[ActionMode.PREVIEW, ActionMode.DRAFT, ActionMode.VIEW],
        props={
            "flight_number": ComponentPropContract(name="flight_number", expected_type="str", required=False, description="Airline flight number or code"),
            "destination": ComponentPropContract(name="destination", expected_type="str", required=True, description="Destination airport or city"),
            "origin": ComponentPropContract(name="origin", expected_type="str", required=False, default=None, description="Departure airport or city"),
            "date": ComponentPropContract(name="date", expected_type="str", required=False, description="Departure date in ISO format YYYY-MM-DD"),
            "time": ComponentPropContract(name="time", expected_type="str", required=False, description="Departure time in HH:MM"),
            "passengers": ComponentPropContract(name="passengers", expected_type="int", required=False, default=1, description="Number of traveling passengers"),
        },
        supports_partial_data=True,
        validation_constraints=["has_destination"],
    ),

    "shipping_tracker_card": ComponentSchema(
        id="shipping_tracker_card",
        title="Shipping & Package Tracker",
        category="logistics",
        semantic_description="Tracks parcel shipment status, tracking code, carrier delivery company, and destination.",
        supported_intents=["shipping_tracker", "package_tracking", "parcel_status", "delivery_tracker"],
        supported_actions=[ActionMode.VIEW],
        props={
            "tracking_number": ComponentPropContract(name="tracking_number", expected_type="str", required=True, description="Postal parcel tracking barcode or identifier"),
            "carrier": ComponentPropContract(name="carrier", expected_type="str", required=False, description="Logistics carrier or courier company"),
            "destination": ComponentPropContract(name="destination", expected_type="str", required=False, description="Delivery destination city or address"),
            "status": ComponentPropContract(name="status", expected_type="str", required=False, default="IN_TRANSIT", description="Current shipping tracking status"),
        },
        supports_partial_data=True,
        validation_constraints=["has_tracking_number"],
    ),

    "medication_schedule_card": ComponentSchema(
        id="medication_schedule_card",
        title="Medication Schedule & Dosage Card",
        category="health",
        semantic_description="Schedules daily medical prescription intake, medication name, dosage strength, frequency, and administration time.",
        supported_intents=["medication_schedule", "prescription_intake", "pill_reminder", "medicine_dosage"],
        supported_actions=[ActionMode.PREVIEW, ActionMode.DRAFT],
        props={
            "medication_name": ComponentPropContract(name="medication_name", expected_type="str", required=True, description="Pharmaceutical medication brand or generic name"),
            "dosage": ComponentPropContract(name="dosage", expected_type="str", required=False, description="Prescribed dosage strength, e.g. 500mg"),
            "frequency": ComponentPropContract(name="frequency", expected_type="str", required=False, description="Frequency of intake per day or week"),
            "start_date": ComponentPropContract(name="start_date", expected_type="str", required=False, description="Schedule start date"),
            "time": ComponentPropContract(name="time", expected_type="str", required=False, description="Medication administration time"),
        },
        supports_partial_data=True,
        validation_constraints=["has_medication_name"],
    ),

    "milestone_timeline_card": ComponentSchema(
        id="milestone_timeline_card",
        title="Project Milestone Timeline Card",
        category="project_management",
        semantic_description="Presents project deliverables, milestone title, target deadline date, and delivery status.",
        supported_intents=["milestone_timeline", "project_deadline", "deliverable_target", "roadmap_milestone"],
        supported_actions=[ActionMode.VIEW, ActionMode.PREVIEW],
        props={
            "milestone_title": ComponentPropContract(name="milestone_title", expected_type="str", required=True, description="Name or summary of key project milestone"),
            "project_name": ComponentPropContract(name="project_name", expected_type="str", required=False, default=None, description="Parent project or initiative"),
            "target_date": ComponentPropContract(name="target_date", expected_type="str", required=False, description="Target completion deadline date"),
            "status": ComponentPropContract(name="status", expected_type="str", required=False, default="PLANNED", description="Milestone execution status"),
        },
        supports_partial_data=True,
        validation_constraints=["has_milestone_title"],
    ),

    "expense_split_card": ComponentSchema(
        id="expense_split_card",
        title="Expense Split & Bill Share Card",
        category="finance",
        semantic_description="Calculates bill splitting among multiple participants, total monetary amount, participant count, and spending category.",
        supported_intents=["expense_split", "bill_division", "split_cost", "group_expense"],
        supported_actions=[ActionMode.PREVIEW, ActionMode.COMMIT],
        props={
            "total_amount": ComponentPropContract(name="total_amount", expected_type="float", required=True, description="Total monetary amount to split"),
            "currency": ComponentPropContract(name="currency", expected_type="str", required=False, default="EUR", description="ISO currency code"),
            "split_count": ComponentPropContract(name="split_count", expected_type="int", required=True, description="Number of people dividing the bill"),
            "category": ComponentPropContract(name="category", expected_type="str", required=False, default="general", description="Expense category or activity"),
            "amount_per_person": ComponentPropContract(name="amount_per_person", expected_type="float", required=False, description="Calculated share per participant"),
        },
        supports_partial_data=True,
        validation_constraints=["has_total_amount_and_split_count"],
    ),
}

EXTENSIBLE_COMPONENT_SCHEMAS = UNSEEN_COMPONENT_CATALOG


def get_all_schemas() -> Dict[str, ComponentSchema]:
    from acre.intent_aware.catalog_contracts import INTENT_AWARE_COMPONENT_CATALOG
    merged = dict(INTENT_AWARE_COMPONENT_CATALOG)
    merged.update(UNSEEN_COMPONENT_CATALOG)
    return merged

