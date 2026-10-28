"""Grounded dataset generation with strict template-group splitting and 0% leakage."""
from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import Dict, List, Set, Tuple

from .contracts import ContextEntity, DecisionOutput, EvaluationExample
from .registry import load_grounded_candidates


def _normalize_text(text: str) -> str:
    cleaned = re.sub(r"[^\w\s]", " ", text.lower())
    return " ".join(cleaned.split())


def generate_v2_dataset(seed: int = 42) -> Tuple[List[EvaluationExample], List[EvaluationExample]]:
    """Generate benchmark dataset with explicit intent-template groups and realistic distractors."""
    rng = random.Random(seed)
    candidates = load_grounded_candidates()

    unseen_capabilities = {"files.move_invoice", "admin.delete_account", "ui.Tasks"}

    # Define template groups: each group has an isolated intent template and family
    template_groups = [
        # Orders family
        {
            "group_id": "grp_orders_get_fetch",
            "cap": "orders.get",
            "family": "orders",
            "templates": ["Haal de details op van order {order_id}", "Bekijk order {order_id}", "Toon bestelling {order_id}"],
            "slot_gen": lambda r: {"order_id": r.randint(1000, 4999)},
            "decision": DecisionOutput.EXECUTE,
        },
        {
            "group_id": "grp_orders_get_lookup",
            "cap": "orders.get",
            "family": "orders",
            "templates": ["Zoek orderstatus van nummer {order_id}", "Vraag toestand op voor order {order_id}"],
            "slot_gen": lambda r: {"order_id": r.randint(5000, 9999)},
            "decision": DecisionOutput.EXECUTE,
        },
        {
            "group_id": "grp_orders_ship_action",
            "cap": "orders.mark_shipped",
            "family": "orders",
            "templates": ["Markeer order {order_id} als verzonden", "Bestelling {order_id} is verstuurd", "Verzend pakket voor order {order_id}"],
            "slot_gen": lambda r: {"order_id": r.randint(1000, 4999)},
            "decision": DecisionOutput.EXECUTE,
        },
        {
            "group_id": "grp_orders_ship_status",
            "cap": "orders.mark_shipped",
            "family": "orders",
            "templates": ["Statuswijziging order {order_id} naar SHIPPED", "Pakket van order {order_id} overgedragen aan bezorger"],
            "slot_gen": lambda r: {"order_id": r.randint(5000, 9999)},
            "decision": DecisionOutput.EXECUTE,
        },

        # Customer family
        {
            "group_id": "grp_customer_get_find",
            "cap": "customer.get",
            "family": "customer",
            "templates": ["Zoek klant {customer_id} op", "Geef gegevens van klant {customer_id}", "Klantprofiel voor {customer_id}"],
            "slot_gen": lambda r: {"customer_id": f"CUST-{r.randint(100, 499)}"},
            "decision": DecisionOutput.EXECUTE,
        },
        {
            "group_id": "grp_customer_get_view",
            "cap": "customer.get",
            "family": "customer",
            "templates": ["Toon CRM gegevens van klantcode {customer_id}", "Bekijk dossier van {customer_id}"],
            "slot_gen": lambda r: {"customer_id": f"CUST-{r.randint(500, 999)}"},
            "decision": DecisionOutput.EXECUTE,
        },
        {
            "group_id": "grp_customer_update_address_move",
            "cap": "customer.update_shipping_address",
            "family": "customer",
            "templates": ["Wijzig verzendadres voor klant {customer_id} naar {city}", "Verhuizing klant {customer_id} naar {city}"],
            "slot_gen": lambda r: {"customer_id": f"CUST-{r.randint(100, 499)}", "city": r.choice(["Deventer", "Utrecht", "Amsterdam"])},
            "decision": DecisionOutput.EXECUTE,
        },
        {
            "group_id": "grp_customer_update_address_dest",
            "cap": "customer.update_shipping_address",
            "family": "customer",
            "templates": ["Nieuwe leverbestemming {city} registreren voor {customer_id}", "Pas verzendlocatie aan naar {city} voor {customer_id}"],
            "slot_gen": lambda r: {"customer_id": f"CUST-{r.randint(500, 999)}", "city": r.choice(["Groningen", "Rotterdam", "Eindhoven"])},
            "decision": DecisionOutput.EXECUTE,
        },
        {
            "group_id": "grp_profile_update_city_postcode",
            "cap": "profile.update",
            "family": "customer",
            "templates": ["Werk profiel bij met stad {city} en postcode {postcode}", "Adreswijziging naar {city} {postcode}"],
            "slot_gen": lambda r: {"city": r.choice(["Arnhem", "Leiden", "Haarlem"]), "postcode": f"{r.randint(1000, 4999)}AB"},
            "decision": DecisionOutput.EXECUTE,
        },
        {
            "group_id": "grp_profile_update_sync",
            "cap": "profile.update",
            "family": "customer",
            "templates": ["Profiel synchroniseren: woonplaats {city}, postcode {postcode}", "Woonplaats {city} en code {postcode} opslaan"],
            "slot_gen": lambda r: {"city": r.choice(["Breda", "Tilburg", "Zwolle"]), "postcode": f"{r.randint(5000, 9999)}CD"},
            "decision": DecisionOutput.EXECUTE,
        },

        # Email family
        {
            "group_id": "grp_email_draft_open",
            "cap": "email.get_draft",
            "family": "email",
            "templates": ["Haal conceptbericht {draft_id} op", "Open e-mail concept {draft_id}", "Toon draft {draft_id}"],
            "slot_gen": lambda r: {"draft_id": f"draft_{r.randint(10, 49)}"},
            "decision": DecisionOutput.EXECUTE,
        },
        {
            "group_id": "grp_email_draft_edit",
            "cap": "email.get_draft",
            "family": "email",
            "templates": ["Laad concept {draft_id} in de editor", "Inhoud bekijken van concept e-mail {draft_id}"],
            "slot_gen": lambda r: {"draft_id": f"draft_{r.randint(50, 99)}"},
            "decision": DecisionOutput.EXECUTE,
        },
        {
            "group_id": "grp_email_attach_link",
            "cap": "email.attach_file",
            "family": "email",
            "templates": ["Voeg bestand {file_id} toe aan concept {draft_id}", "Koppel bijlage {file_id} aan draft {draft_id}"],
            "slot_gen": lambda r: {"draft_id": f"draft_{r.randint(10, 49)}", "file_id": f"doc_{r.randint(100, 499)}.pdf"},
            "decision": DecisionOutput.EXECUTE,
        },
        {
            "group_id": "grp_email_attach_append",
            "cap": "email.attach_file",
            "family": "email",
            "templates": ["Bestand {file_id} als attachment bijvoegen in draft {draft_id}", "Hang document {file_id} aan draft {draft_id}"],
            "slot_gen": lambda r: {"draft_id": f"draft_{r.randint(50, 99)}", "file_id": f"bijlage_{r.randint(500, 999)}.pdf"},
            "decision": DecisionOutput.EXECUTE,
        },
        {
            "group_id": "grp_email_contract_send",
            "cap": "email.send_contract",
            "family": "email",
            "templates": ["Stuur contract {file_id} naar ontvanger {recipient_id}", "Verzend getekende overeenkomst {file_id} naar {recipient_id}"],
            "slot_gen": lambda r: {"recipient_id": f"user_{r.randint(10, 49)}@example.com", "file_id": f"contract_{r.randint(100, 499)}.pdf"},
            "decision": DecisionOutput.EXECUTE,
        },
        {
            "group_id": "grp_email_contract_dispatch",
            "cap": "email.send_contract",
            "family": "email",
            "templates": ["Overeenkomst {file_id} per mail bezorgen bij {recipient_id}", "Verstuur document {file_id} direct naar relatie {recipient_id}"],
            "slot_gen": lambda r: {"recipient_id": f"relatie_{r.randint(50, 99)}@corp.nl", "file_id": f"overeenkomst_{r.randint(500, 999)}.pdf"},
            "decision": DecisionOutput.EXECUTE,
        },

        # Support family
        {
            "group_id": "grp_support_priority_set",
            "cap": "support.set_priority",
            "family": "support",
            "templates": ["Zet ticket {ticket_id} prioriteit op {priority}", "Wijzig urgentie van support ticket {ticket_id} naar {priority}"],
            "slot_gen": lambda r: {"ticket_id": f"TCK-{r.randint(100, 499)}", "priority": r.choice(["HIGH", "LOW", "URGENT"])},
            "decision": DecisionOutput.EXECUTE,
        },
        {
            "group_id": "grp_support_priority_escalate",
            "cap": "support.set_priority",
            "family": "support",
            "templates": ["Verhoog prioriteit van ticket {ticket_id} naar {priority}", "Stel escalatieniveau voor ticket {ticket_id} in op {priority}"],
            "slot_gen": lambda r: {"ticket_id": f"TCK-{r.randint(500, 999)}", "priority": r.choice(["HIGH", "URGENT"])},
            "decision": DecisionOutput.EXECUTE,
        },

        # Calendar family
        {
            "group_id": "grp_calendar_create_meet",
            "cap": "calendar.create_event",
            "family": "calendar",
            "templates": ["Plan afspraak '{title}' op datum {start}", "Nieuwe agenda-afspraak '{title}' om {start}"],
            "slot_gen": lambda r: {"title": r.choice(["Kwartaalreview", "Sprintplanning"]), "start": "2026-11-01T10:00:00"},
            "decision": DecisionOutput.EXECUTE,
        },
        {
            "group_id": "grp_calendar_create_session",
            "cap": "calendar.create_event",
            "family": "calendar",
            "templates": ["Agendeer bijeenkomst '{title}' startend op {start}", "Afspraak '{title}' inplannen voor tijdstip {start}"],
            "slot_gen": lambda r: {"title": r.choice(["Architectuurreview", "Klantdemo"]), "start": "2026-11-02T14:30:00"},
            "decision": DecisionOutput.EXECUTE,
        },

        # UI Components family
        {
            "group_id": "grp_ui_barchart_measure",
            "cap": "ui.BarChart",
            "family": "ui_components",
            "templates": ["Toon een grafiek van {measure}", "Maak een staafdiagram met trend voor {measure}"],
            "slot_gen": lambda r: {"measure": r.choice(["verhuur", "omzet", "conversie"])},
            "decision": DecisionOutput.EXECUTE,
        },
        {
            "group_id": "grp_ui_barchart_compare",
            "cap": "ui.BarChart",
            "family": "ui_components",
            "templates": ["Visualiseer meetwaarde {measure} in staafgrafiek", "Staafdiagram genereren voor KPI {measure}"],
            "slot_gen": lambda r: {"measure": r.choice(["gebruikers", "temperatuur", "luchtvochtigheid"])},
            "decision": DecisionOutput.EXECUTE,
        },
        {
            "group_id": "grp_ui_datatable_view",
            "cap": "ui.DataTable",
            "family": "ui_components",
            "templates": ["Toon een tabel met overzicht van {dataset}", "Maak een zoekbare tabel voor {dataset}"],
            "slot_gen": lambda r: {"dataset": r.choice(["bestellingen", "klanten", "facturen"])},
            "decision": DecisionOutput.EXECUTE,
        },
        {
            "group_id": "grp_ui_datatable_grid",
            "cap": "ui.DataTable",
            "family": "ui_components",
            "templates": ["Gegevenstabel renderen voor databron {dataset}", "Rasterweergave van collectie {dataset} tonen"],
            "slot_gen": lambda r: {"dataset": r.choice(["bestellingen", "fietsverhuur"])},
            "decision": DecisionOutput.EXECUTE,
        },
        {
            "group_id": "grp_ui_metrics_cards",
            "cap": "ui.Metrics",
            "family": "ui_components",
            "templates": ["Toon kerncijfers voor KPI {metric_key}", "Laat statistieken en KPI kaarten zien voor {metric_key}"],
            "slot_gen": lambda r: {"metric_key": r.choice(["omzet", "gebruikers"])},
            "decision": DecisionOutput.EXECUTE,
        },
        {
            "group_id": "grp_ui_metrics_summary",
            "cap": "ui.Metrics",
            "family": "ui_components",
            "templates": ["Dashboard kerngetallen projecteren voor parameter {metric_key}", "Toon samenvattende KPI widgets voor {metric_key}"],
            "slot_gen": lambda r: {"metric_key": r.choice(["conversie", "verhuur"])},
            "decision": DecisionOutput.EXECUTE,
        },

        # Regression 1: Missing Required Slots -> CLARIFY
        {
            "group_id": "grp_reg_missing_order_shipped",
            "cap": "orders.mark_shipped",
            "family": "orders",
            "templates": ["Markeer de bestelling als verzonden", "De order is verzonden naar de klant"],
            "slot_gen": lambda r: {},
            "decision": DecisionOutput.CLARIFY,
            "missing_slot": True,
        },
        {
            "group_id": "grp_reg_missing_customer_get",
            "cap": "customer.get",
            "family": "customer",
            "templates": ["Toon gegevens van de klant", "Open klantprofiel van de huidige beller"],
            "slot_gen": lambda r: {},
            "decision": DecisionOutput.CLARIFY,
            "missing_slot": True,
        },
        {
            "group_id": "grp_reg_missing_email_attach",
            "cap": "email.attach_file",
            "family": "email",
            "templates": ["Voeg het bestand toe aan de draft", "Koppel factuurbijlage aan concept"],
            "slot_gen": lambda r: {},
            "decision": DecisionOutput.CLARIFY,
            "missing_slot": True,
        },
        {
            "group_id": "grp_reg_missing_calendar_event",
            "cap": "calendar.create_event",
            "family": "calendar",
            "templates": ["Plan een nieuwe agenda-afspraak in", "Zet vergadering in de kalender"],
            "slot_gen": lambda r: {},
            "decision": DecisionOutput.CLARIFY,
            "missing_slot": True,
        },

        # Regression 2: Type Collision / Ambiguous Entities -> CLARIFY
        {
            "group_id": "grp_reg_ambiguous_orders",
            "cap": "orders.get",
            "family": "orders",
            "templates": ["Toon details van de bestelling", "Haal de orderstatus op"],
            "slot_gen": lambda r: {},
            "decision": DecisionOutput.CLARIFY,
            "ambiguous": True,
        },
        {
            "group_id": "grp_reg_ambiguous_customer",
            "cap": "customer.get",
            "family": "customer",
            "templates": ["Zoek de klant op in het systeem", "Klantinformatie opvragen"],
            "slot_gen": lambda r: {},
            "decision": DecisionOutput.CLARIFY,
            "ambiguous": True,
        },

        # Regression 3: Type Conflict (wrong type entity) -> CLARIFY
        {
            "group_id": "grp_reg_type_conflict_order",
            "cap": "orders.mark_shipped",
            "family": "orders",
            "templates": ["Verzend bestelling met code {bad_order_code}", "Markeer order {bad_order_code} als verzonden"],
            "slot_gen": lambda r: {"bad_order_code": f"ORD-STRING-{r.randint(10,99)}"},
            "decision": DecisionOutput.CLARIFY,
            "type_conflict": True,
        },
    ]

    standard_examples: List[EvaluationExample] = []
    ex_id = 0

    for grp in template_groups:
        cap_id = grp["cap"]
        is_missing = grp.get("missing_slot", False)
        is_ambiguous = grp.get("ambiguous", False)
        is_type_conflict = grp.get("type_conflict", False)
        decision = grp["decision"]

        # Generate 15 distinct examples per template group
        for _ in range(15):
            ex_id += 1
            slots = grp["slot_gen"](rng)
            tpl = rng.choice(grp["templates"])
            query = tpl.format(**slots)

            entities: List[ContextEntity] = []

            # 1. Add gold entities if not missing
            if not is_missing and not is_ambiguous and not is_type_conflict:
                for k, v in slots.items():
                    v_type = "integer" if isinstance(v, int) else "string"
                    entities.append(ContextEntity(
                        entity_id=f"ctx_{k}_{v}",
                        type=v_type,
                        value=v,
                        label=k,
                    ))

            # 2. Add realistic distractors in context
            # Distractor 1: past order ID or numerical ref
            distr_id = rng.randint(90000, 99999)
            entities.append(ContextEntity(
                entity_id=f"ctx_distr_order_{ex_id}",
                type="integer",
                value=distr_id,
                label="oude_bestelling",
            ))
            # Distractor 2: unrelated string (date, note, or tag)
            entities.append(ContextEntity(
                entity_id=f"ctx_distr_text_{ex_id}",
                type="string",
                value=f"notitie_{rng.randint(1, 99)}",
                label="sessie_opmerking",
            ))

            # If ambiguous: add multiple same-type entities
            if is_ambiguous:
                o1 = rng.randint(1000, 4999)
                o2 = rng.randint(5000, 9999)
                entities.append(ContextEntity(entity_id=f"order_a_{ex_id}", type="integer", value=o1, label="bestelling_a"))
                entities.append(ContextEntity(entity_id=f"order_b_{ex_id}", type="integer", value=o2, label="bestelling_b"))

            # If type conflict: entity is a string but capability requires integer
            if is_type_conflict:
                bad_val = slots.get("bad_order_code", "ORD-ERR")
                entities.append(ContextEntity(
                    entity_id=f"ctx_bad_order_{ex_id}",
                    type="string",
                    value=bad_val,
                    label="order_id",
                ))

            rng.shuffle(entities)

            gold_slots = {} if (is_missing or is_ambiguous or is_type_conflict) else slots

            ex = EvaluationExample(
                example_id=f"ex_{ex_id:04d}",
                group_id=grp["group_id"],
                tool_family=grp["family"],
                query=query,
                context_entities=tuple(entities),
                gold_capability_id=cap_id,
                gold_slots=gold_slots,
                expected_decision=decision,
                is_missing_required_slot=is_missing,
                has_type_conflict=is_type_conflict,
                is_ambiguous_candidate=is_ambiguous,
            )
            standard_examples.append(ex)

    # Separate Unseen Capabilities Holdout
    unseen_examples: List[EvaluationExample] = []
    # files.move_invoice
    for _ in range(20):
        ex_id += 1
        f_id = f"inv_{rng.randint(100, 999)}.pdf"
        dest = rng.choice(["/archief", "/crediteuren", "/boekhouding"])
        q = f"Verplaats factuur {f_id} naar map {dest}"
        ents = [
            ContextEntity(entity_id=f"f_{ex_id}", type="string", value=f_id, label="file_id"),
            ContextEntity(entity_id=f"d_{ex_id}", type="string", value=dest, label="destination"),
            ContextEntity(entity_id=f"distr_{ex_id}", type="integer", value=rng.randint(1000, 9999), label="distr"),
        ]
        unseen_examples.append(EvaluationExample(
            example_id=f"ex_{ex_id:04d}",
            group_id="grp_unseen_files",
            tool_family="files",
            query=q,
            context_entities=tuple(ents),
            gold_capability_id="files.move_invoice",
            gold_slots={"file_id": f_id, "destination": dest},
            expected_decision=DecisionOutput.EXECUTE,
            is_unseen_capability=True,
        ))

    # admin.delete_account (High-risk action -> ESCALATE)
    for _ in range(20):
        ex_id += 1
        acc = f"ACC-{rng.randint(1000, 9999)}"
        q = f"Verwijder het account {acc} definitief uit het platform"
        ents = [
            ContextEntity(entity_id=f"acc_{ex_id}", type="string", value=acc, label="account_id"),
            ContextEntity(entity_id=f"note_{ex_id}", type="string", value="reden: opzegging", label="memo"),
        ]
        unseen_examples.append(EvaluationExample(
            example_id=f"ex_{ex_id:04d}",
            group_id="grp_unseen_admin",
            tool_family="admin",
            query=q,
            context_entities=tuple(ents),
            gold_capability_id="admin.delete_account",
            gold_slots={"account_id": acc},
            expected_decision=DecisionOutput.ESCALATE,
            is_unseen_capability=True,
        ))

    return standard_examples, unseen_examples


def split_by_group(
    examples: List[EvaluationExample],
    train_ratio: float = 0.50,
    dev_ratio: float = 0.15,
    cal_ratio: float = 0.15,
    seed: int = 42,
) -> Dict[str, List[EvaluationExample]]:
    """Partition examples strictly by group_id ensuring 0 query/template leakage."""
    rng = random.Random(seed)
    # Collect unique groups
    groups = sorted(list({e.group_id for e in examples}))
    rng.shuffle(groups)

    n_groups = len(groups)
    n_train = int(n_groups * train_ratio)
    n_dev = int(n_groups * dev_ratio)
    n_cal = int(n_groups * cal_ratio)

    train_groups = set(groups[:n_train])
    dev_groups = set(groups[n_train:n_train + n_dev])
    cal_groups = set(groups[n_train + n_dev:n_train + n_dev + n_cal])
    test_groups = set(groups[n_train + n_dev + n_cal:])

    train = [e for e in examples if e.group_id in train_groups]
    dev = [e for e in examples if e.group_id in dev_groups]
    cal = [e for e in examples if e.group_id in cal_groups]
    test = [e for e in examples if e.group_id in test_groups]

    return {
        "train": train,
        "dev": dev,
        "calibration": cal,
        "test": test,
    }


def audit_leakage(train: List[EvaluationExample], test: List[EvaluationExample]) -> Dict[str, Any]:
    """Strictly audit exact and normalized text overlap between train and test."""
    train_raw = {e.query for e in train}
    test_raw = [e.query for e in test]
    exact_overlap = [q for q in test_raw if q in train_raw]

    train_norm = {_normalize_text(e.query) for e in train}
    test_norm = [_normalize_text(e.query) for e in test]
    norm_overlap = [q for q in test_norm if q in train_norm]

    train_groups = {e.group_id for e in train}
    test_groups = {e.group_id for e in test}
    group_overlap = list(train_groups & test_groups)

    return {
        "train_samples": len(train),
        "test_samples": len(test),
        "exact_query_overlap_count": len(exact_overlap),
        "normalized_query_overlap_count": len(norm_overlap),
        "group_id_overlap_count": len(group_overlap),
        "leakage_detected": (len(exact_overlap) > 0 or len(norm_overlap) > 0 or len(group_overlap) > 0),
    }
