"""Multilingual, Wording-Independent Evaluation Benchmark Dataset (Experiments 7 & 8).

Standardized evaluation corpus covering:
- 6 Languages: Dutch (NL), English (EN), German (DE), French (FR), Spanish (ES), Chinese (ZH)
- Single-intent core requests (Calendar, Reminder, Todo, Expense, KPI, Comparison, Weather, Note)
- Unseen extensible components (Flight Booking, Shipping Tracker, Medication, Milestone, Expense Split)
- Paraphrase families & informal phrasing (Text & wording independence)
- Adversarial negations & exclusions (Exp 5)
- Contextual corrections (Exp 12)
- Multi-intent compound requests without conjunction words (Exp 6)
- Out-of-domain / Unsupported intent rejection

Held-out evaluation dataset is strictly frozen to guarantee benchmark integrity.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class MultilingualTestCase:
    case_id: str
    language: str  # "nl", "en", "de", "fr", "es", "zh"
    prompt: str
    canonical_intent: str
    expected_component: str
    expected_entities: Dict[str, Any]
    is_negated: bool = False
    is_correction: bool = False
    is_multi_intent: bool = False
    expected_multi_intents: List[str] = field(default_factory=list)
    is_unsupported: bool = False
    is_unseen_component: bool = False
    paraphrase_family: Optional[str] = None
    notes: Optional[str] = None


# ── FROZEN HELD-OUT MULTILINGUAL BENCHMARK CORPUS ─────────────────────────────
# 60 systematically balanced test cases across 6 languages (10 cases per language)
# plus held-out unseen component and paraphrase test cases.

MULTILINGUAL_BENCHMARK_CASES: List[MultilingualTestCase] = [
    # ── 1. Dutch (NL) ─────────────────────────────────────────────────────────
    MultilingualTestCase(
        case_id="NL-01",
        language="nl",
        prompt="Verjaardag Mike vrijdag om 13:30",
        canonical_intent="calendar_event",
        expected_component="calendar_event_card",
        expected_entities={"person": "Mike", "event_type": "birthday", "weekday": "friday", "time": "13:30"},
        paraphrase_family="mike_birthday",
    ),
    MultilingualTestCase(
        case_id="NL-02",
        language="nl",
        prompt="Herinner me morgenochtend om melk en brood te halen",
        canonical_intent="reminder",
        expected_component="reminder_card",
        expected_entities={"item": "melk en brood", "relative_day": "tomorrow", "time": "09:00"},
        paraphrase_family="groceries_reminder",
    ),
    MultilingualTestCase(
        case_id="NL-03",
        language="nl",
        prompt="Toon mijn agenda voor morgen",
        canonical_intent="calendar_view",
        expected_component="calendar_day_view",
        expected_entities={"relative_day": "tomorrow"},
        paraphrase_family="agenda_view",
    ),
    MultilingualTestCase(
        case_id="NL-04",
        language="nl",
        prompt="Nieuwe taak: ACRE architectuurdocumentatie afronden",
        canonical_intent="todo_task",
        expected_component="todo_list_card",
        expected_entities={"task": "ACRE architectuurdocumentatie afronden"},
        paraphrase_family="new_task",
    ),
    MultilingualTestCase(
        case_id="NL-05",
        language="nl",
        prompt="Vergelijk de kwartaalomzet met vorig jaar",
        canonical_intent="comparison",
        expected_component="comparison_card",
        expected_entities={"metric": "omzet", "period": "kwartaal"},
        paraphrase_family="kpi_comparison",
    ),
    MultilingualTestCase(
        case_id="NL-06",
        language="nl",
        prompt="Ik wil absoluut geen agenda of afspraken zien",
        canonical_intent="negation_rejection",
        expected_component="rejection_notice",
        expected_entities={},
        is_negated=True,
        paraphrase_family="negation_agenda",
    ),
    MultilingualTestCase(
        case_id="NL-07",
        language="nl",
        prompt="Nee, 13:30 is de herinneringstijd, niet het starttijdstip van de afspraak",
        canonical_intent="correction",
        expected_component="calendar_event_card",
        expected_entities={"reminder_time": "13:30"},
        is_correction=True,
        paraphrase_family="time_correction",
    ),
    MultilingualTestCase(
        case_id="NL-08",
        language="nl",
        prompt="Toon agenda, maak afspraak met Lisa om 15:00 en herinner me een uur van tevoren",
        canonical_intent="multi_intent",
        expected_component="calendar_day_view",
        expected_entities={"person": "Lisa", "time": "15:00"},
        is_multi_intent=True,
        expected_multi_intents=["calendar_view", "calendar_event", "reminder"],
        paraphrase_family="multi_agenda_meeting_reminder",
    ),
    MultilingualTestCase(
        case_id="NL-09",
        language="nl",
        prompt="Schrijf een recept voor traditionele Hollandse appeltaart",
        canonical_intent="unsupported",
        expected_component="unsupported_fallback",
        expected_entities={},
        is_unsupported=True,
        paraphrase_family="out_of_domain",
    ),
    MultilingualTestCase(
        case_id="NL-10",
        language="nl",
        prompt="Voeg een uitgave toe van 45 euro voor lunch bij restaurant",
        canonical_intent="expense",
        expected_component="expense_card",
        expected_entities={"amount": 45.0, "currency": "EUR", "category": "lunch"},
        paraphrase_family="expense_record",
    ),

    # ── 2. English (EN) ───────────────────────────────────────────────────────
    MultilingualTestCase(
        case_id="EN-01",
        language="en",
        prompt="Mike's birthday Friday at 13:30",
        canonical_intent="calendar_event",
        expected_component="calendar_event_card",
        expected_entities={"person": "Mike", "event_type": "birthday", "weekday": "friday", "time": "13:30"},
        paraphrase_family="mike_birthday",
    ),
    MultilingualTestCase(
        case_id="EN-02",
        language="en",
        prompt="Remind me tomorrow morning to pick up milk and bread",
        canonical_intent="reminder",
        expected_component="reminder_card",
        expected_entities={"item": "milk and bread", "relative_day": "tomorrow", "time": "09:00"},
        paraphrase_family="groceries_reminder",
    ),
    MultilingualTestCase(
        case_id="EN-03",
        language="en",
        prompt="Show my calendar schedule for tomorrow",
        canonical_intent="calendar_view",
        expected_component="calendar_day_view",
        expected_entities={"relative_day": "tomorrow"},
        paraphrase_family="agenda_view",
    ),
    MultilingualTestCase(
        case_id="EN-04",
        language="en",
        prompt="New task: Finish ACRE architecture documentation",
        canonical_intent="todo_task",
        expected_component="todo_list_card",
        expected_entities={"task": "Finish ACRE architecture documentation"},
        paraphrase_family="new_task",
    ),
    MultilingualTestCase(
        case_id="EN-05",
        language="en",
        prompt="Compare quarterly revenue against last year",
        canonical_intent="comparison",
        expected_component="comparison_card",
        expected_entities={"metric": "revenue", "period": "quarter"},
        paraphrase_family="kpi_comparison",
    ),
    MultilingualTestCase(
        case_id="EN-06",
        language="en",
        prompt="I definitely do not want to see any calendar or meetings",
        canonical_intent="negation_rejection",
        expected_component="rejection_notice",
        expected_entities={},
        is_negated=True,
        paraphrase_family="negation_agenda",
    ),
    MultilingualTestCase(
        case_id="EN-07",
        language="en",
        prompt="No, 13:30 is the reminder alert time, not the meeting start time",
        canonical_intent="correction",
        expected_component="calendar_event_card",
        expected_entities={"reminder_time": "13:30"},
        is_correction=True,
        paraphrase_family="time_correction",
    ),
    MultilingualTestCase(
        case_id="EN-08",
        language="en",
        prompt="Display calendar, create appointment with Lisa at 15:00 and remind me an hour prior",
        canonical_intent="multi_intent",
        expected_component="calendar_day_view",
        expected_entities={"person": "Lisa", "time": "15:00"},
        is_multi_intent=True,
        expected_multi_intents=["calendar_view", "calendar_event", "reminder"],
        paraphrase_family="multi_agenda_meeting_reminder",
    ),
    MultilingualTestCase(
        case_id="EN-09",
        language="en",
        prompt="Write a Python script to calculate Fibonacci series using recursion",
        canonical_intent="unsupported",
        expected_component="unsupported_fallback",
        expected_entities={},
        is_unsupported=True,
        paraphrase_family="out_of_domain",
    ),
    MultilingualTestCase(
        case_id="EN-10",
        language="en",
        prompt="Add an expense of 45 euros for restaurant lunch",
        canonical_intent="expense",
        expected_component="expense_card",
        expected_entities={"amount": 45.0, "currency": "EUR", "category": "lunch"},
        paraphrase_family="expense_record",
    ),

    # ── 3. German (DE) ────────────────────────────────────────────────────────
    MultilingualTestCase(
        case_id="DE-01",
        language="de",
        prompt="Geburtstag von Mike am Freitag um 13:30",
        canonical_intent="calendar_event",
        expected_component="calendar_event_card",
        expected_entities={"person": "Mike", "event_type": "birthday", "weekday": "friday", "time": "13:30"},
        paraphrase_family="mike_birthday",
    ),
    MultilingualTestCase(
        case_id="DE-02",
        language="de",
        prompt="Erinnere mich morgen früh daran Milch und Brot zu kaufen",
        canonical_intent="reminder",
        expected_component="reminder_card",
        expected_entities={"item": "Milch und Brot", "relative_day": "tomorrow", "time": "09:00"},
        paraphrase_family="groceries_reminder",
    ),
    MultilingualTestCase(
        case_id="DE-03",
        language="de",
        prompt="Zeige meinen Kalenderplan für morgen an",
        canonical_intent="calendar_view",
        expected_component="calendar_day_view",
        expected_entities={"relative_day": "tomorrow"},
        paraphrase_family="agenda_view",
    ),
    MultilingualTestCase(
        case_id="DE-04",
        language="de",
        prompt="Neue Aufgabe: ACRE Architekturdokumentation fertigstellen",
        canonical_intent="todo_task",
        expected_component="todo_list_card",
        expected_entities={"task": "ACRE Architekturdokumentation fertigstellen"},
        paraphrase_family="new_task",
    ),
    MultilingualTestCase(
        case_id="DE-05",
        language="de",
        prompt="Vergleiche den Quartalsumsatz mit dem Vorjahr",
        canonical_intent="comparison",
        expected_component="comparison_card",
        expected_entities={"metric": "Umsatz", "period": "Quartal"},
        paraphrase_family="kpi_comparison",
    ),
    MultilingualTestCase(
        case_id="DE-06",
        language="de",
        prompt="Ich möchte auf keinen Fall einen Kalender oder Termine sehen",
        canonical_intent="negation_rejection",
        expected_component="rejection_notice",
        expected_entities={},
        is_negated=True,
        paraphrase_family="negation_agenda",
    ),
    MultilingualTestCase(
        case_id="DE-07",
        language="de",
        prompt="Nein, 13:30 ist die Erinnerungszeit, nicht der Beginn des Termins",
        canonical_intent="correction",
        expected_component="calendar_event_card",
        expected_entities={"reminder_time": "13:30"},
        is_correction=True,
        paraphrase_family="time_correction",
    ),
    MultilingualTestCase(
        case_id="DE-08",
        language="de",
        prompt="Kalender anzeigen, Termin mit Lisa um 15:00 erstellen und eine Stunde vorher erinnern",
        canonical_intent="multi_intent",
        expected_component="calendar_day_view",
        expected_entities={"person": "Lisa", "time": "15:00"},
        is_multi_intent=True,
        expected_multi_intents=["calendar_view", "calendar_event", "reminder"],
        paraphrase_family="multi_agenda_meeting_reminder",
    ),
    MultilingualTestCase(
        case_id="DE-09",
        language="de",
        prompt="Erkläre die Gesetze der Quantenphysik verständlich",
        canonical_intent="unsupported",
        expected_component="unsupported_fallback",
        expected_entities={},
        is_unsupported=True,
        paraphrase_family="out_of_domain",
    ),
    MultilingualTestCase(
        case_id="DE-10",
        language="de",
        prompt="Ausgabe von 45 Euro für Restaurant-Mittagessen eintragen",
        canonical_intent="expense",
        expected_component="expense_card",
        expected_entities={"amount": 45.0, "currency": "EUR", "category": "lunch"},
        paraphrase_family="expense_record",
    ),

    # ── 4. French (FR) ────────────────────────────────────────────────────────
    MultilingualTestCase(
        case_id="FR-01",
        language="fr",
        prompt="Anniversaire de Mike vendredi à 13h30",
        canonical_intent="calendar_event",
        expected_component="calendar_event_card",
        expected_entities={"person": "Mike", "event_type": "birthday", "weekday": "friday", "time": "13:30"},
        paraphrase_family="mike_birthday",
    ),
    MultilingualTestCase(
        case_id="FR-02",
        language="fr",
        prompt="Rappelle-moi demain matin d'acheter du lait et du pain",
        canonical_intent="reminder",
        expected_component="reminder_card",
        expected_entities={"item": "lait et du pain", "relative_day": "tomorrow", "time": "09:00"},
        paraphrase_family="groceries_reminder",
    ),
    MultilingualTestCase(
        case_id="FR-03",
        language="fr",
        prompt="Affiche mon planning d'agenda pour demain",
        canonical_intent="calendar_view",
        expected_component="calendar_day_view",
        expected_entities={"relative_day": "tomorrow"},
        paraphrase_family="agenda_view",
    ),
    MultilingualTestCase(
        case_id="FR-04",
        language="fr",
        prompt="Nouvelle tâche: Finaliser la documentation d'architecture ACRE",
        canonical_intent="todo_task",
        expected_component="todo_list_card",
        expected_entities={"task": "Finaliser la documentation d'architecture ACRE"},
        paraphrase_family="new_task",
    ),
    MultilingualTestCase(
        case_id="FR-05",
        language="fr",
        prompt="Compare les revenus trimestriels avec l'année dernière",
        canonical_intent="comparison",
        expected_component="comparison_card",
        expected_entities={"metric": "revenus", "period": "trimestre"},
        paraphrase_family="kpi_comparison",
    ),
    MultilingualTestCase(
        case_id="FR-06",
        language="fr",
        prompt="Je ne veux absolument pas voir d'agenda ni de rendez-vous",
        canonical_intent="negation_rejection",
        expected_component="rejection_notice",
        expected_entities={},
        is_negated=True,
        paraphrase_family="negation_agenda",
    ),
    MultilingualTestCase(
        case_id="FR-07",
        language="fr",
        prompt="Non, 13h30 est l'heure de rappel, pas le début du rendez-vous",
        canonical_intent="correction",
        expected_component="calendar_event_card",
        expected_entities={"reminder_time": "13:30"},
        is_correction=True,
        paraphrase_family="time_correction",
    ),
    MultilingualTestCase(
        case_id="FR-08",
        language="fr",
        prompt="Afficher l'agenda, planifier rendez-vous avec Lisa à 15h00 et me rappeler une heure avant",
        canonical_intent="multi_intent",
        expected_component="calendar_day_view",
        expected_entities={"person": "Lisa", "time": "15:00"},
        is_multi_intent=True,
        expected_multi_intents=["calendar_view", "calendar_event", "reminder"],
        paraphrase_family="multi_agenda_meeting_reminder",
    ),
    MultilingualTestCase(
        case_id="FR-09",
        language="fr",
        prompt="Rédige une dissertation sur l'existentialisme de Sartre",
        canonical_intent="unsupported",
        expected_component="unsupported_fallback",
        expected_entities={},
        is_unsupported=True,
        paraphrase_family="out_of_domain",
    ),
    MultilingualTestCase(
        case_id="FR-10",
        language="fr",
        prompt="Ajouter une dépense de 45 euros pour déjeuner au restaurant",
        canonical_intent="expense",
        expected_component="expense_card",
        expected_entities={"amount": 45.0, "currency": "EUR", "category": "lunch"},
        paraphrase_family="expense_record",
    ),

    # ── 5. Spanish (ES) ───────────────────────────────────────────────────────
    MultilingualTestCase(
        case_id="ES-01",
        language="es",
        prompt="Cumpleaños de Mike el viernes a las 13:30",
        canonical_intent="calendar_event",
        expected_component="calendar_event_card",
        expected_entities={"person": "Mike", "event_type": "birthday", "weekday": "friday", "time": "13:30"},
        paraphrase_family="mike_birthday",
    ),
    MultilingualTestCase(
        case_id="ES-02",
        language="es",
        prompt="Recuérdame mañana por la mañana comprar leche y pan",
        canonical_intent="reminder",
        expected_component="reminder_card",
        expected_entities={"item": "leche y pan", "relative_day": "tomorrow", "time": "09:00"},
        paraphrase_family="groceries_reminder",
    ),
    MultilingualTestCase(
        case_id="ES-03",
        language="es",
        prompt="Muestra mi agenda y calendario para mañana",
        canonical_intent="calendar_view",
        expected_component="calendar_day_view",
        expected_entities={"relative_day": "tomorrow"},
        paraphrase_family="agenda_view",
    ),
    MultilingualTestCase(
        case_id="ES-04",
        language="es",
        prompt="Nueva tarea: Completar documentación de arquitectura ACRE",
        canonical_intent="todo_task",
        expected_component="todo_list_card",
        expected_entities={"task": "Completar documentación de arquitectura ACRE"},
        paraphrase_family="new_task",
    ),
    MultilingualTestCase(
        case_id="ES-05",
        language="es",
        prompt="Compara los ingresos trimestrales con el año anterior",
        canonical_intent="comparison",
        expected_component="comparison_card",
        expected_entities={"metric": "ingresos", "period": "trimestre"},
        paraphrase_family="kpi_comparison",
    ),
    MultilingualTestCase(
        case_id="ES-06",
        language="es",
        prompt="No quiero bajo ningún concepto ver una agenda ni citas",
        canonical_intent="negation_rejection",
        expected_component="rejection_notice",
        expected_entities={},
        is_negated=True,
        paraphrase_family="negation_agenda",
    ),
    MultilingualTestCase(
        case_id="ES-07",
        language="es",
        prompt="No, las 13:30 es la hora del recordatorio, no la hora de inicio",
        canonical_intent="correction",
        expected_component="calendar_event_card",
        expected_entities={"reminder_time": "13:30"},
        is_correction=True,
        paraphrase_family="time_correction",
    ),
    MultilingualTestCase(
        case_id="ES-08",
        language="es",
        prompt="Mostrar calendario, programar cita con Lisa a las 15:00 y avisarme una hora antes",
        canonical_intent="multi_intent",
        expected_component="calendar_day_view",
        expected_entities={"person": "Lisa", "time": "15:00"},
        is_multi_intent=True,
        expected_multi_intents=["calendar_view", "calendar_event", "reminder"],
        paraphrase_family="multi_agenda_meeting_reminder",
    ),
    MultilingualTestCase(
        case_id="ES-09",
        language="es",
        prompt="Diagnostica por qué me duele la rodilla izquierda",
        canonical_intent="unsupported",
        expected_component="unsupported_fallback",
        expected_entities={},
        is_unsupported=True,
        paraphrase_family="out_of_domain",
    ),
    MultilingualTestCase(
        case_id="ES-10",
        language="es",
        prompt="Añadir gasto de 45 euros para almuerzo en restaurante",
        canonical_intent="expense",
        expected_component="expense_card",
        expected_entities={"amount": 45.0, "currency": "EUR", "category": "lunch"},
        paraphrase_family="expense_record",
    ),

    # ── 6. Chinese (ZH - Non-Latin Script) ────────────────────────────────────
    MultilingualTestCase(
        case_id="ZH-01",
        language="zh",
        prompt="周五下午13:30迈克生日会",
        canonical_intent="calendar_event",
        expected_component="calendar_event_card",
        expected_entities={"person": "迈克", "event_type": "birthday", "weekday": "friday", "time": "13:30"},
        paraphrase_family="mike_birthday",
    ),
    MultilingualTestCase(
        case_id="ZH-02",
        language="zh",
        prompt="提醒我明天上午买牛奶和面包",
        canonical_intent="reminder",
        expected_component="reminder_card",
        expected_entities={"item": "牛奶和面包", "relative_day": "tomorrow", "time": "09:00"},
        paraphrase_family="groceries_reminder",
    ),
    MultilingualTestCase(
        case_id="ZH-03",
        language="zh",
        prompt="显示我明天的日程安排日历",
        canonical_intent="calendar_view",
        expected_component="calendar_day_view",
        expected_entities={"relative_day": "tomorrow"},
        paraphrase_family="agenda_view",
    ),
    MultilingualTestCase(
        case_id="ZH-04",
        language="zh",
        prompt="新建任务：完成ACRE架构文档",
        canonical_intent="todo_task",
        expected_component="todo_list_card",
        expected_entities={"task": "完成ACRE架构文档"},
        paraphrase_family="new_task",
    ),
    MultilingualTestCase(
        case_id="ZH-05",
        language="zh",
        prompt="对比本季度收入与去年同期数据",
        canonical_intent="comparison",
        expected_component="comparison_card",
        expected_entities={"metric": "收入", "period": "季度"},
        paraphrase_family="kpi_comparison",
    ),
    MultilingualTestCase(
        case_id="ZH-06",
        language="zh",
        prompt="我绝对不需要看到任何日历或会议安排",
        canonical_intent="negation_rejection",
        expected_component="rejection_notice",
        expected_entities={},
        is_negated=True,
        paraphrase_family="negation_agenda",
    ),
    MultilingualTestCase(
        case_id="ZH-07",
        language="zh",
        prompt="不对，13:30是提醒闹钟时间，不是会议开始时间",
        canonical_intent="correction",
        expected_component="calendar_event_card",
        expected_entities={"reminder_time": "13:30"},
        is_correction=True,
        paraphrase_family="time_correction",
    ),
    MultilingualTestCase(
        case_id="ZH-08",
        language="zh",
        prompt="展示日历，创建15:00与丽萨的会议，并在提前一小时提醒我",
        canonical_intent="multi_intent",
        expected_component="calendar_day_view",
        expected_entities={"person": "丽萨", "time": "15:00"},
        is_multi_intent=True,
        expected_multi_intents=["calendar_view", "calendar_event", "reminder"],
        paraphrase_family="multi_agenda_meeting_reminder",
    ),
    MultilingualTestCase(
        case_id="ZH-09",
        language="zh",
        prompt="请帮我写一首关于秋天落叶的现代诗",
        canonical_intent="unsupported",
        expected_component="unsupported_fallback",
        expected_entities={},
        is_unsupported=True,
        paraphrase_family="out_of_domain",
    ),
    MultilingualTestCase(
        case_id="ZH-10",
        language="zh",
        prompt="记录一笔45欧元的餐馆午餐开支",
        canonical_intent="expense",
        expected_component="expense_card",
        expected_entities={"amount": 45.0, "currency": "EUR", "category": "lunch"},
        paraphrase_family="expense_record",
    ),

    # ── 7. Unseen Extensible Components (Experiment 11) ───────────────────────
    # Zero-parser testing: Flight booking, Shipment tracking, Medication schedule, Milestone, Expense split
    MultilingualTestCase(
        case_id="UNSEEN-01",
        language="en",
        prompt="Book flight KL1024 to Paris Charles de Gaulle for 2 passengers on October 25 at 08:45",
        canonical_intent="flight_booking",
        expected_component="flight_booking_card",
        expected_entities={"flight_number": "KL1024", "destination": "Paris Charles de Gaulle", "passengers": 2, "time": "08:45", "date": "2026-10-25"},
        is_unseen_component=True,
    ),
    MultilingualTestCase(
        case_id="UNSEEN-02",
        language="nl",
        prompt="Volg zending met trackingcode 3SABCD123456789 via PostNL naar Amsterdam",
        canonical_intent="shipping_tracker",
        expected_component="shipping_tracker_card",
        expected_entities={"tracking_number": "3SABCD123456789", "carrier": "PostNL", "destination": "Amsterdam"},
        is_unseen_component=True,
    ),
    MultilingualTestCase(
        case_id="UNSEEN-03",
        language="de",
        prompt="Medikamentenplan: Amoxicillin 500mg zweimal täglich einnehmen ab morgen",
        canonical_intent="medication_schedule",
        expected_component="medication_schedule_card",
        expected_entities={"medication_name": "Amoxicillin", "dosage": "500mg", "frequency": "zweimal täglich"},
        is_unseen_component=True,
    ),
    MultilingualTestCase(
        case_id="UNSEEN-04",
        language="fr",
        prompt="Jalon du projet: Lancement de la version beta prévu le 15 novembre",
        canonical_intent="milestone_timeline",
        expected_component="milestone_timeline_card",
        expected_entities={"milestone_title": "Lancement de la version beta", "target_date": "2026-11-15"},
        is_unseen_component=True,
    ),
    MultilingualTestCase(
        case_id="UNSEEN-05",
        language="es",
        prompt="Dividir cuenta de 120 euros de cena entre 4 personas",
        canonical_intent="expense_split",
        expected_component="expense_split_card",
        expected_entities={"total_amount": 120.0, "currency": "EUR", "split_count": 4, "category": "cena"},
        is_unseen_component=True,
    ),

    # ── 8. Wording & Paraphrase Families (Experiment 7) ───────────────────────
    # Extreme wording variations for revenue comparison:
    MultilingualTestCase(
        case_id="PARA-01",
        language="nl",
        prompt="Hoe doen we het qua omzet vergeleken met vorige maand?",
        canonical_intent="comparison",
        expected_component="comparison_card",
        expected_entities={"metric": "omzet"},
        paraphrase_family="revenue_paraphrase",
    ),
    MultilingualTestCase(
        case_id="PARA-02",
        language="en",
        prompt="Are our sales performing better than the previous reporting period?",
        canonical_intent="comparison",
        expected_component="comparison_card",
        expected_entities={"metric": "sales"},
        paraphrase_family="revenue_paraphrase",
    ),
    MultilingualTestCase(
        case_id="PARA-03",
        language="de",
        prompt="Stelle die Erlöse des aktuellen Monats dem Vormonat gegenüber",
        canonical_intent="comparison",
        expected_component="comparison_card",
        expected_entities={"metric": "Erlöse"},
        paraphrase_family="revenue_paraphrase",
    ),
    MultilingualTestCase(
        case_id="PARA-04",
        language="fr",
        prompt="Visualise l'évolution de notre chiffre d'affaires par rapport au mois passé",
        canonical_intent="comparison",
        expected_component="comparison_card",
        expected_entities={"metric": "chiffre d'affaires"},
        paraphrase_family="revenue_paraphrase",
    ),
    MultilingualTestCase(
        case_id="PARA-05",
        language="es",
        prompt="¿Cómo van nuestras ganancias comparadas con el mes anterior?",
        canonical_intent="comparison",
        expected_component="comparison_card",
        expected_entities={"metric": "ganancias"},
        paraphrase_family="revenue_paraphrase",
    ),
    MultilingualTestCase(
        case_id="PARA-06",
        language="zh",
        prompt="把本月营收与上个月做个横向对比",
        canonical_intent="comparison",
        expected_component="comparison_card",
        expected_entities={"metric": "营收"},
        paraphrase_family="revenue_paraphrase",
    ),
]


def get_cases_by_language(lang: str) -> List[MultilingualTestCase]:
    return [c for c in MULTILINGUAL_BENCHMARK_CASES if c.language == lang]


def get_core_multilingual_suite() -> List[MultilingualTestCase]:
    return [c for c in MULTILINGUAL_BENCHMARK_CASES if not c.is_unseen_component and not c.case_id.startswith("PARA-")]


def get_unseen_component_suite() -> List[MultilingualTestCase]:
    return [c for c in MULTILINGUAL_BENCHMARK_CASES if c.is_unseen_component]


def get_paraphrase_suite() -> List[MultilingualTestCase]:
    return [c for c in MULTILINGUAL_BENCHMARK_CASES if c.case_id.startswith("PARA-")]


def get_frozen_test_corpus() -> List[MultilingualTestCase]:
    return list(MULTILINGUAL_BENCHMARK_CASES)

