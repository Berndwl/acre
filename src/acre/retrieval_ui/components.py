"""UI Component and Pattern Catalog for Retrieval-First Generative UI in ACRE.

Defines 19 atomic UI cards inspired by ShapeShift, composite multi-card UI patterns,
and multi-prototype semantic representations in English and Dutch.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set


@dataclass(frozen=True)
class SlotDefinition:
    name: str
    slot_type: str  # "number", "string", "list", "datetime", "duration", "currency"
    required: bool = False
    description: str = ""


@dataclass(frozen=True)
class ComponentSpec:
    id: str
    title: str
    description: str
    prototypes: List[str]
    slots: List[SlotDefinition] = field(default_factory=list)
    negative_cues: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    category: str = "productivity"
    is_composite: bool = False
    sub_component_ids: List[str] = field(default_factory=list)


# 19 Atomic Components matching and extending ShapeShift
ATOMIC_COMPONENTS: List[ComponentSpec] = [
    ComponentSpec(
        id="split",
        title="Split Bill",
        description="Divide a bill, expense, or total monetary amount between a number of people.",
        prototypes=[
            "split 240 between 3 people",
            "divide €90 among six friends",
            "split the dinner bill four ways",
            "verdeel 120 euro over 4 personen",
            "wie betaalt wat van de rekening van 75 euro met 3 man",
            "split cost 50/50 with Sarah",
            "rekening splitsen voor 5 personen totaal 250 euro",
        ],
        slots=[
            SlotDefinition("amount", "number", required=True, description="Total amount to divide"),
            SlotDefinition("people", "number", required=True, description="Number of participants"),
            SlotDefinition("currency", "currency", required=False, description="Currency symbol or ISO code"),
        ],
        negative_cues=["spending without dividing", "just recording a single expense", "pure math without people"],
        tags=["finance", "math", "social"],
        category="finance",
    ),
    ComponentSpec(
        id="calc",
        title="Calculator",
        description="Mathematical calculation, arithmetic expression, percentage, or formula evaluation.",
        prototypes=[
            "18% of 3450",
            "42 * 7 + 19",
            "calculate 1500 / 12",
            "wat is 21% btw over 850 euro",
            "bereken 35 * 4.5",
            "square root of 144",
            "how much is 15 percent tip on 64",
        ],
        slots=[
            SlotDefinition("expression", "string", required=True, description="Mathematical expression"),
            SlotDefinition("result", "number", required=False, description="Evaluated numeric result"),
        ],
        negative_cues=["splitting between people", "currency conversion between countries", "unit conversion"],
        tags=["math", "utility"],
        category="utility",
    ),
    ComponentSpec(
        id="todo",
        title="Checklist / Todo",
        description="List of tasks, action items, checklist, or shopping items to buy or complete.",
        prototypes=[
            "buy milk, eggs, bread and coffee",
            "groceries: apples, bananas, chicken, pasta",
            "todo: review pull request, reply to email, update docs",
            "boodschappenlijstje: melk, brood, kaas en boter",
            "takenlijst voor morgen: bel tandarts, wassen draaien, stofzuigen",
            "items to pack for the trip: passport, charger, toothbrush",
            "tasks for sprint planning",
        ],
        slots=[
            SlotDefinition("items", "list", required=True, description="List of discrete items or tasks"),
            SlotDefinition("title", "string", required=False, description="List title or headline"),
        ],
        negative_cues=["single future reminder at a specific time", "scheduled calendar meeting"],
        tags=["productivity", "tasks"],
        category="productivity",
    ),
    ComponentSpec(
        id="timer",
        title="Timer / Focus",
        description="Countdown timer, focus session, pomodoro interval, break timer, or stopwatch duration.",
        prototypes=[
            "25 min focus",
            "timer for 10 minutes",
            "set a timer for 45 minutes of deep work",
            "zet een timer voor 15 minuten",
            "kookwekker 8 minuten eitje koken",
            "5 minute break timer",
            "countdown 30 seconds",
        ],
        slots=[
            SlotDefinition("duration_value", "number", required=True, description="Numeric duration value"),
            SlotDefinition("duration_unit", "string", required=True, description="Unit: min, sec, hours"),
            SlotDefinition("label", "string", required=False, description="Focus or activity name"),
        ],
        negative_cues=["days until a calendar date", "time zone lookup", "scheduled calendar meeting with date"],
        tags=["time", "productivity"],
        category="utility",
    ),
    ComponentSpec(
        id="event",
        title="Calendar Event",
        description="Scheduled appointment, meeting, conference call, gathering, or calendar event with a date and time.",
        prototypes=[
            "dinner with Priya Friday 8pm",
            "meet Alex tomorrow at 14:00 at Central Station",
            "Zoom call with engineering team Monday 10am",
            "tandarts afspraak volgende week dinsdag om 9 uur",
            "verjaardagsfeest zaterdag vanaf 20:00",
            "lunch meeting at Grand Cafe next Thursday",
            "sync with product manager 3pm",
        ],
        slots=[
            SlotDefinition("title", "string", required=True, description="Event name or description"),
            SlotDefinition("datetime", "datetime", required=True, description="Date and time of event"),
            SlotDefinition("location", "string", required=False, description="Physical location or link"),
            SlotDefinition("attendees", "list", required=False, description="People attending"),
        ],
        negative_cues=["countdown timer for minutes", "generic shopping list without time"],
        tags=["calendar", "time", "social"],
        category="calendar",
    ),
    ComponentSpec(
        id="reminder",
        title="Reminder",
        description="Reminder or alert for a single task to be performed at a later point in time.",
        prototypes=[
            "remind me to pay rent tomorrow",
            "don't forget to call mom tonight at 7",
            "remind me to take out the trash in 2 hours",
            "herinner mij eraan om de meterstanden door te geven",
            "vergeet niet de medicijnen in te nemen om 20:00",
            "remind me about the warranty deadline next month",
        ],
        slots=[
            SlotDefinition("task", "string", required=True, description="Task to be reminded of"),
            SlotDefinition("when", "string", required=False, description="When to trigger the reminder"),
        ],
        negative_cues=["multi-item grocery list", "full calendar event with attendees"],
        tags=["productivity", "alerts"],
        category="productivity",
    ),
    ComponentSpec(
        id="habit",
        title="Habit Routine",
        description="Recurring habit, daily routine, repetitive health or lifestyle practice.",
        prototypes=[
            "gym 3x a week",
            "drink 2 liters of water every morning",
            "meditate for 10 minutes daily",
            "dagelijks 10.000 stappen wandelen",
            "elke ochtend rekken en strekken",
            "read 20 pages every night before sleeping",
            "run 5k on Tuesday and Thursday",
        ],
        slots=[
            SlotDefinition("habit_name", "string", required=True, description="Routine activity description"),
            SlotDefinition("frequency", "string", required=False, description="Recurrence schedule"),
        ],
        negative_cues=["one-time timer", "one-time event"],
        tags=["lifestyle", "health"],
        category="lifestyle",
    ),
    ComponentSpec(
        id="color",
        title="Color Picker",
        description="Color representation, hexadecimal code, RGB, HSL values, or named color shade.",
        prototypes=[
            "#ff6b35",
            "rgb(34, 197, 94)",
            "tiffany blue color palette",
            "minecraft diamond aqua color hex",
            "kleurcode #3b82f6 helder blauw",
            "pastel mint green hex code",
            "deep navy background color",
        ],
        slots=[
            SlotDefinition("color_code", "string", required=True, description="Hex, RGB, or color name"),
            SlotDefinition("name", "string", required=False, description="Color name or mood label"),
        ],
        negative_cues=["note mentioning colored objects without color intent"],
        tags=["design", "utility"],
        category="design",
    ),
    ComponentSpec(
        id="expense",
        title="Expense Record",
        description="Record money spent, purchase, payment, receipt, or personal expense tracking.",
        prototypes=[
            "spent 450 on Uber",
            "paid €25 for lunch at cafe",
            "groceries expense $84.50 at Trader Joe's",
            "uitgave 65 euro voor benzine tanken",
            "betaald: 120 euro treinkaartje NS",
            "hotel booking expense 180 EUR",
            "bought new headphones for 99 dollars",
        ],
        slots=[
            SlotDefinition("amount", "number", required=True, description="Money spent"),
            SlotDefinition("category", "string", required=False, description="Expense category"),
            SlotDefinition("item", "string", required=False, description="Item or merchant description"),
            SlotDefinition("currency", "currency", required=False, description="Currency"),
        ],
        negative_cues=["splitting among friends", "currency exchange rate calculation"],
        tags=["finance", "tracking"],
        category="finance",
    ),
    ComponentSpec(
        id="convert",
        title="Unit Converter",
        description="Convert a measured physical quantity between units (length, weight, temperature, volume).",
        prototypes=[
            "5 miles in km",
            "72f to celsius",
            "convert 3 kg to pounds",
            "hoeveel kilometer is 10 mijl",
            "500 gram omrekenen naar ounces",
            "120 km/h in mph",
            "300 ml in fluid ounces",
        ],
        slots=[
            SlotDefinition("value", "number", required=True, description="Source quantity"),
            SlotDefinition("from_unit", "string", required=True, description="Source unit"),
            SlotDefinition("to_unit", "string", required=True, description="Target unit"),
            SlotDefinition("result", "number", required=False, description="Converted result"),
        ],
        negative_cues=["currency exchange rate", "timezone difference"],
        tags=["math", "utility"],
        category="utility",
    ),
    ComponentSpec(
        id="travel",
        title="Travel / Trip",
        description="Flight, train journey, hotel stay, vacation itinerary, or travel destination planning.",
        prototypes=[
            "flight to Goa next weekend",
            "train from Amsterdam to Paris on Friday",
            "hotel booking in London 3 nights",
            "weekendje weg naar Maastricht met de auto",
            "vlucht naar New York JFK vertrek 14 oktober",
            "road trip itinerary through Norway",
            "trip to Berlin for business",
        ],
        slots=[
            SlotDefinition("destination", "string", required=True, description="Destination city or place"),
            SlotDefinition("transport_mode", "string", required=False, description="Flight, train, car, bus"),
            SlotDefinition("departure_date", "string", required=False, description="Travel date"),
        ],
        negative_cues=["just a local taxi expense", "time zone calculation"],
        tags=["travel", "leisure"],
        category="travel",
    ),
    ComponentSpec(
        id="poll",
        title="Poll / Vote",
        description="Vote, multiple-choice dilemma, or comparison poll between alternative options.",
        prototypes=[
            "pizza or burgers for dinner?",
            "poll: coffee vs tea vs matcha",
            "should we launch on Tuesday or Thursday?",
            "stemmen: bowlen of karten met het team",
            "kiezen tussen iOS of Android",
            "which movie should we watch: Dune or Oppenheimer?",
        ],
        slots=[
            SlotDefinition("options", "list", required=True, description="Candidate choices"),
            SlotDefinition("question", "string", required=False, description="Poll question"),
        ],
        negative_cues=["single decision without alternatives", "random coin flip"],
        tags=["social", "decision"],
        category="social",
    ),
    ComponentSpec(
        id="contact",
        title="Contact Card",
        description="Person's contact information, telephone number, email address, and role.",
        prototypes=[
            "Rahul 98200 12345 rahul@example.com",
            "Dr. Jansen telefoon 0612345678 email jansen@ziekenhuis.nl",
            "Sarah Miller product manager sarah.m@company.org +3165551234",
            "contact opslaan: Bart van Dijk bart@test.nl 020-5551122",
            "save contact info for accountant Peter",
        ],
        slots=[
            SlotDefinition("name", "string", required=True, description="Person name"),
            SlotDefinition("phone", "string", required=False, description="Phone number"),
            SlotDefinition("email", "string", required=False, description="Email address"),
        ],
        negative_cues=["calendar meeting without contact save intent"],
        tags=["social", "people"],
        category="social",
    ),
    ComponentSpec(
        id="link",
        title="Bookmark / Link",
        description="Web URL, website bookmark, article link, or online reference with optional note.",
        prototypes=[
            "https://github.com/anishfn/shapeshift check later",
            "save this article link https://news.ycombinator.com/item?id=1234",
            "interessante website bewaren https://tweakers.net",
            "bookmark docs url https://docs.acre.dev/guide",
            "https://en.wikipedia.org/wiki/Solar_System read tonight",
        ],
        slots=[
            SlotDefinition("url", "string", required=True, description="Web URL"),
            SlotDefinition("note", "string", required=False, description="Annotation note"),
        ],
        negative_cues=["plain text without any web link"],
        tags=["web", "bookmarks"],
        category="utility",
    ),
    ComponentSpec(
        id="countdown",
        title="Countdown",
        description="Days or time remaining until a significant future calendar date, holiday, or milestone.",
        prototypes=[
            "days until Christmas",
            "countdown to my birthday in 18 days",
            "hoeveel dagen nog tot oud en nieuw",
            "countdown to vacation on July 15",
            "time left until project deadline November 1",
            "days remaining until marathon race",
        ],
        slots=[
            SlotDefinition("target_event", "string", required=True, description="Milestone name"),
            SlotDefinition("target_date", "string", required=False, description="Target calendar date"),
            SlotDefinition("days_left", "number", required=False, description="Computed days remaining"),
        ],
        negative_cues=["timer for minutes or seconds", "current time in another country"],
        tags=["time", "calendar"],
        category="time",
    ),
    ComponentSpec(
        id="timezone",
        title="Time Zone Converter",
        description="Translate clock time between international time zones, or check current time in a distant city.",
        prototypes=[
            "3pm PST in IST",
            "what time is it in Tokyo right now",
            "hoe laat is het in New York als het hier 16:00 is",
            "convert 10:00 CET to EST",
            "London time compared to Sydney Australia",
            "9am San Francisco time in Amsterdam",
        ],
        slots=[
            SlotDefinition("source_time", "string", required=False, description="Time of day"),
            SlotDefinition("from_zone", "string", required=False, description="Source time zone / city"),
            SlotDefinition("to_zone", "string", required=True, description="Target time zone / city"),
        ],
        negative_cues=["minutes focus timer", "countdown to future date"],
        tags=["time", "global"],
        category="time",
    ),
    ComponentSpec(
        id="random",
        title="Random Picker / Dice",
        description="Random choice generator, dice roller, coin flip, or random number generator.",
        prototypes=[
            "roll 2d6",
            "flip a coin heads or tails",
            "kop of munt gooien",
            "pick a random number between 1 and 100",
            "kies willekeurig een winnaar uit de lijst",
            "roll a 20-sided die d20",
            "random choice generator",
        ],
        slots=[
            SlotDefinition("action", "string", required=True, description="dice, coin, range, pick"),
            SlotDefinition("spec", "string", required=False, description="Dice notation or bounds"),
        ],
        negative_cues=["voting poll between choices where user decides"],
        tags=["math", "chance"],
        category="utility",
    ),
    ComponentSpec(
        id="goal",
        title="Goal Tracker",
        description="Measurable target tracking with current numerical progress and desired goal value.",
        prototypes=[
            "read 12 books this year, 4 done",
            "save 5000 euro for vacation, currently at 2100",
            "doel: 50 km hardlopen deze maand, nu 22 km gelopen",
            "lose 5 kg, 2 kg lost so far",
            "reach 10,000 youtube subscribers, currently at 6,400",
        ],
        slots=[
            SlotDefinition("title", "string", required=True, description="Goal name"),
            SlotDefinition("target", "number", required=True, description="Target value"),
            SlotDefinition("current", "number", required=False, description="Current progress value"),
            SlotDefinition("unit", "string", required=False, description="Unit of measurement"),
        ],
        negative_cues=["one-time expense record", "recurring daily habit with no numeric target"],
        tags=["productivity", "lifestyle"],
        category="productivity",
    ),
    ComponentSpec(
        id="note",
        title="Quick Note",
        description="Unstructured personal note, scratchpad, thought, quotation, or idea to be saved as text.",
        prototypes=[
            "idea for a sci-fi novel about Mars colony",
            "today felt productive after the morning walk",
            "the garden looks beautiful in the autumn sun",
            "notitie: controleer volgende week het cv-ketel rapport",
            "gedachte: eenvoudige architecturen schalen beter",
            "remember that quote by Donald Knuth on premature optimization",
        ],
        slots=[
            SlotDefinition("text", "string", required=True, description="Note body text"),
            SlotDefinition("title", "string", required=False, description="Optional note title"),
        ],
        negative_cues=["actionable shopping checklist with items", "structured arithmetic calculation"],
        tags=["notes", "text"],
        category="productivity",
    ),
]

# Composite UI Patterns (Co-retrieved compound UI workflows)
COMPOSITE_PATTERNS: List[ComponentSpec] = [
    ComponentSpec(
        id="pattern.travel_expense_splitter",
        title="Trip Expense & Splitter",
        description="Comprehensive travel card coupled with an expense tracker and bill splitter for group trips.",
        prototypes=[
            "flight to Barcelona next weekend, paid €320 for ticket and split hotel €600 between 3 of us",
            "weekend trip to Paris, spent 450 euro on hotel and dinner split between 4 friends",
            "groepsreis naar Berlijn: vlucht geboekt en kosten 800 euro verdelen over 4 personen",
            "trip to Rome with friends, total expenses 900 split equally",
        ],
        slots=[
            SlotDefinition("destination", "string", required=True, description="Trip destination"),
            SlotDefinition("total_expense", "number", required=True, description="Recorded expense"),
            SlotDefinition("people", "number", required=True, description="Number of participants"),
        ],
        tags=["travel", "finance", "composite"],
        category="composite",
        is_composite=True,
        sub_component_ids=["travel", "expense", "split"],
    ),
    ComponentSpec(
        id="pattern.meeting_prep_checklist",
        title="Meeting Prep & Contact Card",
        description="Calendar event paired with meeting attendee contact info and an action item checklist.",
        prototypes=[
            "meeting with Dr. Jansen tomorrow 10am jansen@ziekenhuis.nl, checklist: bring dossier, review scans",
            "sync with client Sarah Miller sarah@company.com Thursday 3pm, todo: send slides and prep contract",
            "afspraak met accountant Peter peter@bedrijf.nl vrijdag 14:00, takenlijst: jaarcijfers printen en btw-aangifte",
        ],
        slots=[
            SlotDefinition("event_title", "string", required=True, description="Meeting title"),
            SlotDefinition("contact_name", "string", required=True, description="Key attendee name"),
            SlotDefinition("checklist_items", "list", required=True, description="Preparation tasks"),
        ],
        tags=["calendar", "productivity", "composite"],
        category="composite",
        is_composite=True,
        sub_component_ids=["event", "contact", "todo"],
    ),
    ComponentSpec(
        id="pattern.daily_habit_timer",
        title="Daily Habit & Focus Timer",
        description="Recurring daily routine combined with an immediate focus countdown timer and reminder.",
        prototypes=[
            "daily meditation habit every morning, start 15 min focus timer now and remind me tomorrow at 7",
            "gym routine 3x a week, set 45 min workout timer",
            "dagelijkse studiegewoonte: 25 minuten focus sessie en herinnering voor vanavond",
        ],
        slots=[
            SlotDefinition("habit_name", "string", required=True, description="Habit activity"),
            SlotDefinition("timer_minutes", "number", required=True, description="Duration in minutes"),
        ],
        tags=["lifestyle", "time", "composite"],
        category="composite",
        is_composite=True,
        sub_component_ids=["habit", "timer", "reminder"],
    ),
    ComponentSpec(
        id="pattern.budget_currency_calculator",
        title="Budget & Currency Calculator",
        description="Financial calculation combining currency conversion, mathematical operations, and expense recording.",
        prototypes=[
            "bought camera for $850 in US, convert to EUR and calculate 21% vat",
            "uitgave 1200 dollar omrekenen naar euro en 15% korting berekenen",
            "calculate total budget 4500 USD converted to EUR minus 20% expenses",
        ],
        slots=[
            SlotDefinition("amount", "number", required=True, description="Base currency amount"),
            SlotDefinition("calculation", "string", required=True, description="Arithmetic formula"),
        ],
        tags=["finance", "math", "composite"],
        category="composite",
        is_composite=True,
        sub_component_ids=["expense", "convert", "calc"],
    ),
]

ALL_COMPONENTS: List[ComponentSpec] = ATOMIC_COMPONENTS + COMPOSITE_PATTERNS
COMPONENT_REGISTRY: Dict[str, ComponentSpec] = {item.id: item for item in ALL_COMPONENTS}
ATOMIC_IDS: Set[str] = {item.id for item in ATOMIC_COMPONENTS}
PATTERN_IDS: Set[str] = {item.id for item in COMPOSITE_PATTERNS}
