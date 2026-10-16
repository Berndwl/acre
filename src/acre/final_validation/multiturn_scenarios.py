"""Workstream C: Conversational Continuity & Multi-Turn State Validation (Phase 7).

Defines 20 realistic multi-turn conversational scenarios (3 to 5 turns each) testing:
- Slot reassignment (time, date, attendees, amounts, locations, thresholds)
- Relation detachment and replacement
- Context preservation (unaffected slots retain their values)
- Cross-lingual turn switching (NL -> EN -> DE -> FR -> ES -> ZH)
- Cumulative state correctness across conversational turns
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ConversationalTurn:
    """Represents a single conversational turn in a multi-turn dialogue."""
    turn_index: int
    query: str
    language: str
    expected_type: str  # "initial", "correction", "addition", "cancellation"
    expected_slots: Dict[str, Any]
    retained_slots: List[str]
    overwritten_slots: Dict[str, Any] = field(default_factory=dict)


@dataclass
class MultiTurnScenario:
    """A multi-turn dialogue benchmark scenario."""
    id: str
    title: str
    domain: str
    turns: List[ConversationalTurn]


PHASE7_MULTITURN_SCENARIOS: List[MultiTurnScenario] = [
    # Scenario 1: Meeting time reschedule (NL)
    MultiTurnScenario(
        id="scen_01_meeting_time",
        title="Calendar Meeting Time Reschedule",
        domain="calendar",
        turns=[
            ConversationalTurn(
                turn_index=1,
                query="Plan morgen om 14:00 een overleg met Bob",
                language="nl",
                expected_type="initial",
                expected_slots={"time": "14:00", "person": "Bob"},
                retained_slots=[],
            ),
            ConversationalTurn(
                turn_index=2,
                query="Maak er 15:30 van",
                language="nl",
                expected_type="correction",
                expected_slots={"time": "15:30", "person": "Bob"},
                retained_slots=["person"],
                overwritten_slots={"time": "15:30"},
            ),
            ConversationalTurn(
                turn_index=3,
                query="Verplaats het toch naar 16:00",
                language="nl",
                expected_type="correction",
                expected_slots={"time": "16:00", "person": "Bob"},
                retained_slots=["person"],
                overwritten_slots={"time": "16:00"},
            ),
        ],
    ),

    # Scenario 2: Attendee swap (EN)
    MultiTurnScenario(
        id="scen_02_attendee_swap",
        title="Calendar Attendee Swap",
        domain="calendar",
        turns=[
            ConversationalTurn(
                turn_index=1,
                query="Schedule a meeting with Bob at 10:00 on Friday",
                language="en",
                expected_type="initial",
                expected_slots={"time": "10:00", "person": "Bob"},
                retained_slots=[],
            ),
            ConversationalTurn(
                turn_index=2,
                query="Actually change attendee from Bob to Alice",
                language="en",
                expected_type="correction",
                expected_slots={"time": "10:00", "person": "Alice"},
                retained_slots=["time"],
                overwritten_slots={"person": "Alice"},
            ),
            ConversationalTurn(
                turn_index=3,
                query="Add Charlie to the meeting as well",
                language="en",
                expected_type="addition",
                expected_slots={"time": "10:00"},
                retained_slots=["time"],
            ),
        ],
    ),

    # Scenario 3: Date shift with unaffected time (DE)
    MultiTurnScenario(
        id="scen_03_date_shift",
        title="Calendar Date Shift",
        domain="calendar",
        turns=[
            ConversationalTurn(
                turn_index=1,
                query="Termin mit Markus um 11:00 am Montag",
                language="de",
                expected_type="initial",
                expected_slots={"time": "11:00", "person": "Markus"},
                retained_slots=[],
            ),
            ConversationalTurn(
                turn_index=2,
                query="Verschiebe den Termin auf Dienstag",
                language="de",
                expected_type="correction",
                expected_slots={"time": "11:00", "person": "Markus"},
                retained_slots=["time", "person"],
            ),
            ConversationalTurn(
                turn_index=3,
                query="Ändere die Uhrzeit auf 14:00",
                language="de",
                expected_type="correction",
                expected_slots={"time": "14:00", "person": "Markus"},
                retained_slots=["person"],
                overwritten_slots={"time": "14:00"},
            ),
        ],
    ),

    # Scenario 4: Meeting + Reminder offset adjustment (FR)
    MultiTurnScenario(
        id="scen_04_reminder_offset",
        title="Meeting with Reminder Offset Modification",
        domain="calendar_reminder",
        turns=[
            ConversationalTurn(
                turn_index=1,
                query="Réunion avec Jean à 14:00 et rappelle-moi 15 minutes avant",
                language="fr",
                expected_type="initial",
                expected_slots={"time": "14:00", "person": "Jean", "offset": "15M"},
                retained_slots=[],
            ),
            ConversationalTurn(
                turn_index=2,
                query="Change le rappel à 30 minutes avant",
                language="fr",
                expected_type="correction",
                expected_slots={"time": "14:00", "person": "Jean", "offset": "30M"},
                retained_slots=["time", "person"],
                overwritten_slots={"offset": "30M"},
            ),
            ConversationalTurn(
                turn_index=3,
                query="En fait décale la réunion à 15:00",
                language="fr",
                expected_type="correction",
                expected_slots={"time": "15:00", "person": "Jean"},
                retained_slots=["person"],
                overwritten_slots={"time": "15:00"},
            ),
        ],
    ),

    # Scenario 5: Expense split party size change (ES)
    MultiTurnScenario(
        id="scen_05_expense_split_people",
        title="Expense Split Participant Modification",
        domain="finance",
        turns=[
            ConversationalTurn(
                turn_index=1,
                query="Carlos pagó 120 euros para 4 personas",
                language="es",
                expected_type="initial",
                expected_slots={"total_amount": 120.0, "paid_by": "Carlos", "num_people": 4, "amount_per_person": 30.0},
                retained_slots=[],
            ),
            ConversationalTurn(
                turn_index=2,
                query="Corrige a 5 personas en lugar de 4",
                language="es",
                expected_type="correction",
                expected_slots={"total_amount": 120.0, "paid_by": "Carlos", "num_people": 5, "amount_per_person": 24.0},
                retained_slots=["total_amount", "paid_by"],
                overwritten_slots={"num_people": 5, "amount_per_person": 24.0},
            ),
            ConversationalTurn(
                turn_index=3,
                query="Elena pagó la cuenta en lugar de Carlos",
                language="es",
                expected_type="correction",
                expected_slots={"total_amount": 120.0, "paid_by": "Elena", "num_people": 5},
                retained_slots=["total_amount", "num_people"],
                overwritten_slots={"paid_by": "Elena"},
            ),
        ],
    ),

    # Scenario 6: Expense split amount adjustment (ZH)
    MultiTurnScenario(
        id="scen_06_expense_amount",
        title="Expense Split Total Amount Adjustment",
        domain="finance",
        turns=[
            ConversationalTurn(
                turn_index=1,
                query="张伟垫付了200元，4个人分摊",
                language="zh",
                expected_type="initial",
                expected_slots={"total_amount": 200.0, "paid_by": "张伟", "num_people": 4, "amount_per_person": 50.0},
                retained_slots=[],
            ),
            ConversationalTurn(
                turn_index=2,
                query="金额改成300元",
                language="zh",
                expected_type="correction",
                expected_slots={"total_amount": 300.0, "paid_by": "张伟", "num_people": 4, "amount_per_person": 75.0},
                retained_slots=["paid_by", "num_people"],
                overwritten_slots={"total_amount": 300.0, "amount_per_person": 75.0},
            ),
            ConversationalTurn(
                turn_index=3,
                query="改为5个人分摊",
                language="zh",
                expected_type="correction",
                expected_slots={"total_amount": 300.0, "paid_by": "张伟", "num_people": 5, "amount_per_person": 60.0},
                retained_slots=["total_amount", "paid_by"],
                overwritten_slots={"num_people": 5, "amount_per_person": 60.0},
            ),
        ],
    ),

    # Scenario 7: Flight booking time and code adjustment (EN)
    MultiTurnScenario(
        id="scen_07_flight_reschedule",
        title="Flight Booking Reschedule",
        domain="travel",
        turns=[
            ConversationalTurn(
                turn_index=1,
                query="Book flight KL1021 from AMS to LHR at 09:15",
                language="en",
                expected_type="initial",
                expected_slots={"flight_number": "KL1021", "origin": "AMS", "destination": "LHR", "departure_time": "09:15"},
                retained_slots=[],
            ),
            ConversationalTurn(
                turn_index=2,
                query="Change departure time to 11:45",
                language="en",
                expected_type="correction",
                expected_slots={"flight_number": "KL1021", "origin": "AMS", "destination": "LHR", "departure_time": "11:45"},
                retained_slots=["flight_number", "origin", "destination"],
                overwritten_slots={"departure_time": "11:45"},
            ),
            ConversationalTurn(
                turn_index=3,
                query="Change destination to CDG instead of LHR",
                language="en",
                expected_type="correction",
                expected_slots={"flight_number": "KL1021", "origin": "AMS", "destination": "CDG", "departure_time": "11:45"},
                retained_slots=["flight_number", "origin", "departure_time"],
                overwritten_slots={"destination": "CDG"},
            ),
        ],
    ),

    # Scenario 8: Shipping tracker carrier update (NL)
    MultiTurnScenario(
        id="scen_08_shipping_carrier",
        title="Shipping Tracker Carrier Update",
        domain="logistics",
        turns=[
            ConversationalTurn(
                turn_index=1,
                query="Volg pakket 3S12345678 van PostNL naar Amsterdam",
                language="nl",
                expected_type="initial",
                expected_slots={"tracking_number": "3S12345678", "carrier": "PostNL", "destination": "Amsterdam"},
                retained_slots=[],
            ),
            ConversationalTurn(
                turn_index=2,
                query="Het is verzonden met DHL in plaats van PostNL",
                language="nl",
                expected_type="correction",
                expected_slots={"tracking_number": "3S12345678", "carrier": "DHL", "destination": "Amsterdam"},
                retained_slots=["tracking_number", "destination"],
                overwritten_slots={"carrier": "DHL"},
            ),
            ConversationalTurn(
                turn_index=3,
                query="Bestemming gewijzigd naar Rotterdam",
                language="nl",
                expected_type="correction",
                expected_slots={"tracking_number": "3S12345678", "carrier": "DHL", "destination": "Rotterdam"},
                retained_slots=["tracking_number", "carrier"],
                overwritten_slots={"destination": "Rotterdam"},
            ),
        ],
    ),

    # Scenario 9: Medication schedule dosage adjustment (DE)
    MultiTurnScenario(
        id="scen_09_medication_dosage",
        title="Medication Schedule Adjustment",
        domain="health",
        turns=[
            ConversationalTurn(
                turn_index=1,
                query="Erinnerung Aspirin 500mg um 08:00 einnehmen",
                language="de",
                expected_type="initial",
                expected_slots={"medication": "Aspirin", "dosage": "500mg", "time": "08:00"},
                retained_slots=[],
            ),
            ConversationalTurn(
                turn_index=2,
                query="Ändere die Dosis auf 100mg",
                language="de",
                expected_type="correction",
                expected_slots={"medication": "Aspirin", "dosage": "100mg", "time": "08:00"},
                retained_slots=["medication", "time"],
                overwritten_slots={"dosage": "100mg"},
            ),
            ConversationalTurn(
                turn_index=3,
                query="Uhrzeit auf 09:30 verschieben",
                language="de",
                expected_type="correction",
                expected_slots={"medication": "Aspirin", "dosage": "100mg", "time": "09:30"},
                retained_slots=["medication", "dosage"],
                overwritten_slots={"time": "09:30"},
            ),
        ],
    ),

    # Scenario 10: KPI metric view period change (FR)
    MultiTurnScenario(
        id="scen_10_kpi_period",
        title="KPI Metric View Period Change",
        domain="business",
        turns=[
            ConversationalTurn(
                turn_index=1,
                query="Affiche le chiffre d'affaires pour Q3",
                language="fr",
                expected_type="initial",
                expected_slots={"metric": "chiffre d'affaires", "period": "Q3"},
                retained_slots=[],
            ),
            ConversationalTurn(
                turn_index=2,
                query="Passe à Q4 s'il te plaît",
                language="fr",
                expected_type="correction",
                expected_slots={"metric": "chiffre d'affaires", "period": "Q4"},
                retained_slots=["metric"],
                overwritten_slots={"period": "Q4"},
            ),
            ConversationalTurn(
                turn_index=3,
                query="Compare avec l'année précédente",
                language="fr",
                expected_type="addition",
                expected_slots={"metric": "chiffre d'affaires", "period": "Q4"},
                retained_slots=["metric", "period"],
            ),
        ],
    ),

    # Scenario 11: Cross-lingual NL -> EN -> DE meeting adjustment
    MultiTurnScenario(
        id="scen_11_crosslingual_meeting",
        title="Cross-Lingual NL -> EN -> DE Meeting Reschedule",
        domain="calendar",
        turns=[
            ConversationalTurn(
                turn_index=1,
                query="Plan morgen om 14:00 een overleg met Lisa",
                language="nl",
                expected_type="initial",
                expected_slots={"time": "14:00", "person": "Lisa"},
                retained_slots=[],
            ),
            ConversationalTurn(
                turn_index=2,
                query="Move it to 16:30 instead",
                language="en",
                expected_type="correction",
                expected_slots={"time": "16:30", "person": "Lisa"},
                retained_slots=["person"],
                overwritten_slots={"time": "16:30"},
            ),
            ConversationalTurn(
                turn_index=3,
                query="Füge Markus zu diesem Treffen hinzu",
                language="de",
                expected_type="addition",
                expected_slots={"time": "16:30"},
                retained_slots=["time"],
            ),
        ],
    ),

    # Scenario 12: Cross-lingual FR -> ES -> EN table booking
    MultiTurnScenario(
        id="scen_12_crosslingual_restaurant",
        title="Cross-Lingual FR -> ES -> EN Table Booking",
        domain="hospitality",
        turns=[
            ConversationalTurn(
                turn_index=1,
                query="Réserve une table pour 2 personnes au Bistro Parisien à 19:30",
                language="fr",
                expected_type="initial",
                expected_slots={"party_size": 2, "time": "19:30"},
                retained_slots=[],
            ),
            ConversationalTurn(
                turn_index=2,
                query="Cambia la reserva para 4 personas en la terraza",
                language="es",
                expected_type="correction",
                expected_slots={"party_size": 4, "time": "19:30"},
                retained_slots=["time"],
                overwritten_slots={"party_size": 4},
            ),
            ConversationalTurn(
                turn_index=3,
                query="Postpone reservation time to 20:30",
                language="en",
                expected_type="correction",
                expected_slots={"party_size": 4, "time": "20:30"},
                retained_slots=["party_size"],
                overwritten_slots={"time": "20:30"},
            ),
        ],
    ),

    # Scenario 13: Cross-lingual ZH -> EN -> NL flight reschedule
    MultiTurnScenario(
        id="scen_13_crosslingual_flight",
        title="Cross-Lingual ZH -> EN -> NL Flight Adjustment",
        domain="travel",
        turns=[
            ConversationalTurn(
                turn_index=1,
                query="预订CA981航班从PEK到JFK，时间是13:00",
                language="zh",
                expected_type="initial",
                expected_slots={"flight_number": "CA981", "origin": "PEK", "destination": "JFK", "departure_time": "13:00"},
                retained_slots=[],
            ),
            ConversationalTurn(
                turn_index=2,
                query="Delay flight departure to 15:00",
                language="en",
                expected_type="correction",
                expected_slots={"flight_number": "CA981", "origin": "PEK", "destination": "JFK", "departure_time": "15:00"},
                retained_slots=["flight_number", "origin", "destination"],
                overwritten_slots={"departure_time": "15:00"},
            ),
            ConversationalTurn(
                turn_index=3,
                query="Verander vluchtnummer naar CA983",
                language="nl",
                expected_type="correction",
                expected_slots={"flight_number": "CA983", "origin": "PEK", "destination": "JFK", "departure_time": "15:00"},
                retained_slots=["origin", "destination", "departure_time"],
                overwritten_slots={"flight_number": "CA983"},
            ),
        ],
    ),

    # Scenario 14: Partial cancellation in multi-turn (Meeting + Reminder)
    MultiTurnScenario(
        id="scen_14_partial_cancellation",
        title="Selective Component Cancellation in Multi-Turn",
        domain="calendar_reminder",
        turns=[
            ConversationalTurn(
                turn_index=1,
                query="Afspraak met Carlos om 10:00 en herinner me 15 minuten van tevoren",
                language="nl",
                expected_type="initial",
                expected_slots={"time": "10:00", "person": "Carlos", "offset": "15M"},
                retained_slots=[],
            ),
            ConversationalTurn(
                turn_index=2,
                query="Verwijder de herinnering, maar behoud de afspraak",
                language="nl",
                expected_type="cancellation",
                expected_slots={"time": "10:00", "person": "Carlos"},
                retained_slots=["time", "person"],
            ),
            ConversationalTurn(
                turn_index=3,
                query="Verschuif het overleg naar 11:00",
                language="nl",
                expected_type="correction",
                expected_slots={"time": "11:00", "person": "Carlos"},
                retained_slots=["person"],
                overwritten_slots={"time": "11:00"},
            ),
        ],
    ),

    # Scenario 15: Milestone due date extension
    MultiTurnScenario(
        id="scen_15_milestone_extension",
        title="Project Milestone Date Extension",
        domain="task_milestone",
        turns=[
            ConversationalTurn(
                turn_index=1,
                query="Finish architecture freeze by Friday with Alice",
                language="en",
                expected_type="initial",
                expected_slots={"task": "architecture freeze", "assignee": "Alice"},
                retained_slots=[],
            ),
            ConversationalTurn(
                turn_index=2,
                query="Reassign task from Alice to Bob",
                language="en",
                expected_type="correction",
                expected_slots={"task": "architecture freeze", "assignee": "Bob"},
                retained_slots=["task"],
                overwritten_slots={"assignee": "Bob"},
            ),
            ConversationalTurn(
                turn_index=3,
                query="Postpone deadline by one week",
                language="en",
                expected_type="correction",
                expected_slots={"task": "architecture freeze", "assignee": "Bob"},
                retained_slots=["task", "assignee"],
            ),
        ],
    ),

    # Scenario 16: Smart Thermostat multi-turn adjustment
    MultiTurnScenario(
        id="scen_16_thermostat_control",
        title="Smart Thermostat Multi-Turn Adjustment",
        domain="smart_home",
        turns=[
            ConversationalTurn(
                turn_index=1,
                query="Set thermostat to 20 degrees in living room",
                language="en",
                expected_type="initial",
                expected_slots={"target_temperature": 20.0, "room": "living room"},
                retained_slots=[],
            ),
            ConversationalTurn(
                turn_index=2,
                query="Make it 21.5 degrees instead",
                language="en",
                expected_type="correction",
                expected_slots={"target_temperature": 21.5, "room": "living room"},
                retained_slots=["room"],
                overwritten_slots={"target_temperature": 21.5},
            ),
            ConversationalTurn(
                turn_index=3,
                query="Switch mode to eco",
                language="en",
                expected_type="correction",
                expected_slots={"target_temperature": 21.5, "room": "living room", "mode": "eco"},
                retained_slots=["target_temperature", "room"],
                overwritten_slots={"mode": "eco"},
            ),
        ],
    ),

    # Scenario 17: Restaurant reservation party & time change
    MultiTurnScenario(
        id="scen_17_restaurant_table",
        title="Restaurant Reservation Party and Time Update",
        domain="hospitality",
        turns=[
            ConversationalTurn(
                turn_index=1,
                query="Reserve a table for 2 at Osteria at 19:00",
                language="en",
                expected_type="initial",
                expected_slots={"party_size": 2, "time": "19:00"},
                retained_slots=[],
            ),
            ConversationalTurn(
                turn_index=2,
                query="Increase party size to 6 people",
                language="en",
                expected_type="correction",
                expected_slots={"party_size": 6, "time": "19:00"},
                retained_slots=["time"],
                overwritten_slots={"party_size": 6},
            ),
            ConversationalTurn(
                turn_index=3,
                query="Change time to 20:30 on the terrace",
                language="en",
                expected_type="correction",
                expected_slots={"party_size": 6, "time": "20:30", "seating_area": "terrace"},
                retained_slots=["party_size"],
                overwritten_slots={"time": "20:30", "seating_area": "terrace"},
            ),
        ],
    ),

    # Scenario 18: Car rental return location update
    MultiTurnScenario(
        id="scen_18_car_rental",
        title="Car Rental Return Location Update",
        domain="mobility",
        turns=[
            ConversationalTurn(
                turn_index=1,
                query="Rent an SUV from Amsterdam to Amsterdam for 3 days",
                language="en",
                expected_type="initial",
                expected_slots={"vehicle_class": "suv", "pickup_location": "Amsterdam", "return_location": "Amsterdam", "rental_days": 3},
                retained_slots=[],
            ),
            ConversationalTurn(
                turn_index=2,
                query="Change return location to Rotterdam",
                language="en",
                expected_type="correction",
                expected_slots={"vehicle_class": "suv", "pickup_location": "Amsterdam", "return_location": "Rotterdam", "rental_days": 3},
                retained_slots=["vehicle_class", "pickup_location", "rental_days"],
                overwritten_slots={"return_location": "Rotterdam"},
            ),
            ConversationalTurn(
                turn_index=3,
                query="Extend rental to 5 days with insurance",
                language="en",
                expected_type="correction",
                expected_slots={"vehicle_class": "suv", "pickup_location": "Amsterdam", "return_location": "Rotterdam", "rental_days": 5, "insurance_included": True},
                retained_slots=["vehicle_class", "pickup_location", "return_location"],
                overwritten_slots={"rental_days": 5, "insurance_included": True},
            ),
        ],
    ),

    # Scenario 19: Job applicant interview adjustment
    MultiTurnScenario(
        id="scen_19_job_interview",
        title="Candidate Interview Scheduling & Rescheduling",
        domain="recruitment",
        turns=[
            ConversationalTurn(
                turn_index=1,
                query="Schedule technical interview for candidate Sarah at 10:00 with Markus",
                language="en",
                expected_type="initial",
                expected_slots={"candidate_name": "Sarah", "interview_round": "technical", "time": "10:00", "interviewer_name": "Markus"},
                retained_slots=[],
            ),
            ConversationalTurn(
                turn_index=2,
                query="Change interviewer from Markus to Elena",
                language="en",
                expected_type="correction",
                expected_slots={"candidate_name": "Sarah", "interview_round": "technical", "time": "10:00", "interviewer_name": "Elena"},
                retained_slots=["candidate_name", "interview_round", "time"],
                overwritten_slots={"interviewer_name": "Elena"},
            ),
            ConversationalTurn(
                turn_index=3,
                query="Reschedule time to 14:00",
                language="en",
                expected_type="correction",
                expected_slots={"candidate_name": "Sarah", "interview_round": "technical", "time": "14:00", "interviewer_name": "Elena"},
                retained_slots=["candidate_name", "interview_round", "interviewer_name"],
                overwritten_slots={"time": "14:00"},
            ),
        ],
    ),

    # Scenario 20: Inventory reorder threshold adjustment
    MultiTurnScenario(
        id="scen_20_inventory_reorder",
        title="Inventory Reorder Threshold Update",
        domain="inventory",
        turns=[
            ConversationalTurn(
                turn_index=1,
                query="Reorder product SKU-884 when stock reaches 50 units from supplier Bob",
                language="en",
                expected_type="initial",
                expected_slots={"product_sku": "SKU-884", "reorder_threshold": 50, "supplier": "Bob"},
                retained_slots=[],
            ),
            ConversationalTurn(
                turn_index=2,
                query="Update reorder threshold to 75 units",
                language="en",
                expected_type="correction",
                expected_slots={"product_sku": "SKU-884", "reorder_threshold": 75, "supplier": "Bob"},
                retained_slots=["product_sku", "supplier"],
                overwritten_slots={"reorder_threshold": 75},
            ),
            ConversationalTurn(
                turn_index=3,
                query="Switch supplier from Bob to Alice",
                language="en",
                expected_type="correction",
                expected_slots={"product_sku": "SKU-884", "reorder_threshold": 75, "supplier": "Alice"},
                retained_slots=["product_sku", "reorder_threshold"],
                overwritten_slots={"supplier": "Alice"},
            ),
        ],
    ),
]
