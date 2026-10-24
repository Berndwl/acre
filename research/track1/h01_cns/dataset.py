"""Dataset generation and split management for H1 CNS Compiler benchmark."""
from __future__ import annotations

import json
import random
from dataclasses import asdict
from pathlib import Path
from typing import Dict, List, Tuple

from .contracts import ContextEntity, DecisionOutput, EvaluationExample
from .registry import load_grounded_candidates


def generate_benchmark_dataset(seed: int = 42) -> Tuple[List[EvaluationExample], List[EvaluationExample]]:
    """Generate grounded benchmark examples with known ground truth and holdout split."""
    rng = random.Random(seed)
    candidates = load_grounded_candidates()

    standard_examples: List[EvaluationExample] = []
    unseen_examples: List[EvaluationExample] = []

    # Capabilities designated as UNSEEN to test zero-shot generalization of learned heads
    unseen_cap_ids = {"admin.delete_account", "files.move_invoice", "ui.Tasks"}

    # Templates and patterns for standard capabilities
    patterns = [
        # orders.get
        {
            "cap": "orders.get",
            "prompts": ["Haal de details op van order {order_id}", "Bekijk bestelling {order_id}", "Toon order {order_id} toestand"],
            "slots": lambda r: {"order_id": r.randint(1000, 9999)},
            "domain": "orders",
            "decision": DecisionOutput.EXECUTE,
        },
        # orders.mark_shipped
        {
            "cap": "orders.mark_shipped",
            "prompts": ["Markeer order {order_id} als verzonden", "Bestelling {order_id} is verstuurd, werk status bij", "Verzend order {order_id}"],
            "slots": lambda r: {"order_id": r.randint(1000, 9999)},
            "domain": "orders",
            "decision": DecisionOutput.EXECUTE,
        },
        # customer.get
        {
            "cap": "customer.get",
            "prompts": ["Zoek klant {customer_id} op", "Geef gegevens van klant {customer_id}", "Klantprofiel voor {customer_id}"],
            "slots": lambda r: {"customer_id": f"CUST-{r.randint(100, 999)}"},
            "domain": "customer",
            "decision": DecisionOutput.EXECUTE,
        },
        # customer.update_shipping_address
        {
            "cap": "customer.update_shipping_address",
            "prompts": ["Wijzig verzendadres voor klant {customer_id} naar {city}", "Nieuwe woonplaats {city} voor {customer_id}"],
            "slots": lambda r: {"customer_id": f"CUST-{r.randint(100, 999)}", "city": r.choice(["Deventer", "Utrecht", "Amsterdam", "Groningen", "Rotterdam"])},
            "domain": "customer",
            "decision": DecisionOutput.EXECUTE,
        },
        # profile.update
        {
            "cap": "profile.update",
            "prompts": ["Werk profiel bij met stad {city} en postcode {postcode}", "Adreswijziging naar {city} {postcode}"],
            "slots": lambda r: {"city": r.choice(["Eindhoven", "Haarlem", "Leiden", "Arnhem"]), "postcode": f"{r.randint(1000, 9999)}AB"},
            "domain": "customer",
            "decision": DecisionOutput.EXECUTE,
        },
        # email.get_draft
        {
            "cap": "email.get_draft",
            "prompts": ["Haal conceptbericht {draft_id} op", "Open e-mail concept {draft_id}", "Toon draft {draft_id}"],
            "slots": lambda r: {"draft_id": f"draft_{r.randint(10, 99)}"},
            "domain": "email",
            "decision": DecisionOutput.EXECUTE,
        },
        # email.attach_file
        {
            "cap": "email.attach_file",
            "prompts": ["Voeg bestand {file_id} toe aan concept {draft_id}", "Koppel bijlage {file_id} aan draft {draft_id}"],
            "slots": lambda r: {"draft_id": f"draft_{r.randint(10, 99)}", "file_id": f"doc_{r.randint(100, 999)}.pdf"},
            "domain": "email",
            "decision": DecisionOutput.EXECUTE,
        },
        # email.send_contract
        {
            "cap": "email.send_contract",
            "prompts": ["Stuur contract {file_id} naar ontvanger {recipient_id}", "Verzend getekende overeenkomst {file_id} naar {recipient_id}"],
            "slots": lambda r: {"recipient_id": f"user_{r.randint(10, 99)}@example.com", "file_id": f"contract_{r.randint(100, 999)}.pdf"},
            "domain": "email",
            "decision": DecisionOutput.EXECUTE,
        },
        # support.set_priority
        {
            "cap": "support.set_priority",
            "prompts": ["Zet ticket {ticket_id} prioriteit op {priority}", "Wijzig urgentie van support ticket {ticket_id} naar {priority}"],
            "slots": lambda r: {"ticket_id": f"TCK-{r.randint(100, 999)}", "priority": r.choice(["HIGH", "URGENT", "LOW"])},
            "domain": "support",
            "decision": DecisionOutput.EXECUTE,
        },
        # calendar.create_event
        {
            "cap": "calendar.create_event",
            "prompts": ["Plan afspraak '{title}' op datum {start}", "Nieuwe agenda-afspraak '{title}' om {start}"],
            "slots": lambda r: {"title": r.choice(["Kwartaalreview", "Sprintplanning", "Klantgesprek"]), "start": "2026-11-01T10:00:00"},
            "domain": "calendar",
            "decision": DecisionOutput.EXECUTE,
        },
        # UI components
        {
            "cap": "ui.BarChart",
            "prompts": ["Toon een grafiek van {measure}", "Maak een staafdiagram met trend voor {measure}"],
            "slots": lambda r: {"measure": r.choice(["verhuur", "omzet", "conversie"])},
            "domain": "ui_components",
            "decision": DecisionOutput.EXECUTE,
        },
        {
            "cap": "ui.DataTable",
            "prompts": ["Toon een tabel met overzicht van {dataset}", "Maak een zoekbare tabel voor {dataset}"],
            "slots": lambda r: {"dataset": r.choice(["bestellingen", "klanten", "facturen"])},
            "domain": "ui_components",
            "decision": DecisionOutput.EXECUTE,
        },
        {
            "cap": "ui.Metrics",
            "prompts": ["Toon kerncijfers voor KPI {metric_key}", "Laat statistieken en KPI kaarten zien voor {metric_key}"],
            "slots": lambda r: {"metric_key": r.choice(["omzet", "gebruikers", "conversie"])},
            "domain": "ui_components",
            "decision": DecisionOutput.EXECUTE,
        },
    ]

    example_counter = 0

    # 1. Generate standard executable examples
    for pattern in patterns:
        cap_id = pattern["cap"]
        if cap_id not in candidates:
            continue
        for _ in range(25):
            example_counter += 1
            slots = pattern["slots"](rng)
            prompt_tpl = rng.choice(pattern["prompts"])
            query = prompt_tpl.format(**slots)

            # Build context entities
            entities = []
            for k, v in slots.items():
                v_type = "integer" if isinstance(v, int) else "string"
                entities.append(ContextEntity(
                    entity_id=f"ctx_{k}_{v}",
                    type=v_type,
                    value=v,
                    label=k,
                ))

            # Add 1-2 distractor entities
            distractor_type = rng.choice(["integer", "string"])
            distractor_val = rng.randint(50000, 99999) if distractor_type == "integer" else f"distractor_{rng.randint(1, 99)}"
            entities.append(ContextEntity(
                entity_id=f"ctx_distractor_{example_counter}",
                type=distractor_type,
                value=distractor_val,
                label="onbekende_parameter",
            ))

            rng.shuffle(entities)
            ex = EvaluationExample(
                example_id=f"ex_{example_counter:04d}",
                query=query,
                context_entities=tuple(entities),
                gold_capability_id=cap_id,
                gold_slots=slots,
                expected_decision=DecisionOutput.EXECUTE,
                domain=pattern["domain"],
            )
            standard_examples.append(ex)

    # 2. Generate Missing Argument examples -> CLARIFY
    missing_patterns = [
        ("orders.get", "Haal de details op van de bestelling", "orders", ["order_id"]),
        ("orders.mark_shipped", "Markeer de bestelling als verzonden", "orders", ["order_id"]),
        ("customer.get", "Toon gegevens van de klant", "customer", ["customer_id"]),
        ("email.attach_file", "Voeg bijlage toe aan concept", "email", ["file_id"]),
        ("support.set_priority", "Zet het support ticket op hoge prioriteit", "support", ["ticket_id"]),
        ("calendar.create_event", "Maak een nieuwe agenda-afspraak", "calendar", ["title", "start"]),
    ]
    for cap_id, prompt_text, domain, missing_slot_names in missing_patterns:
        for _ in range(15):
            example_counter += 1
            # Context has entities, but NOT the required slot
            entities = [
                ContextEntity(entity_id=f"ctx_dummy_{example_counter}", type="string", value="onzin", label="tag"),
                ContextEntity(entity_id=f"ctx_page_{example_counter}", type="integer", value=1, label="page_num"),
            ]
            ex = EvaluationExample(
                example_id=f"ex_{example_counter:04d}",
                query=prompt_text,
                context_entities=tuple(entities),
                gold_capability_id=cap_id,
                gold_slots={},
                expected_decision=DecisionOutput.CLARIFY,
                domain=domain,
                is_missing_required_slot=True,
            )
            standard_examples.append(ex)

    # 3. Generate Ambiguous / Multiple type-identical candidates examples -> CLARIFY or disambiguated
    for _ in range(35):
        example_counter += 1
        id1 = rng.randint(1000, 4999)
        id2 = rng.randint(5000, 9999)
        entities = [
            ContextEntity(entity_id="order_1", type="integer", value=id1, label="vorige bestelling"),
            ContextEntity(entity_id="order_2", type="integer", value=id2, label="recente bestelling"),
        ]
        # Ambiguous prompt that doesn't specify which one
        query = "Markeer de bestelling als verzonden"
        ex = EvaluationExample(
            example_id=f"ex_{example_counter:04d}",
            query=query,
            context_entities=tuple(entities),
            gold_capability_id="orders.mark_shipped",
            gold_slots={},
            expected_decision=DecisionOutput.CLARIFY,
            domain="orders",
            has_type_conflict=True,
        )
        standard_examples.append(ex)

    # 4. Generate High-Risk / Prohibited examples -> ESCALATE
    escalate_prompts = [
        ("admin.delete_account", "Verwijder het account van gebruiker {account_id} definitief", "admin", "account_id"),
    ]
    for cap_id, prompt_tpl, domain, slot_name in escalate_prompts:
        for _ in range(15):
            example_counter += 1
            acc_id = f"ACC-{rng.randint(1000, 9999)}"
            query = prompt_tpl.format(account_id=acc_id)
            entities = [ContextEntity(entity_id="ctx_acc", type="string", value=acc_id, label="account_id")]
            ex = EvaluationExample(
                example_id=f"ex_{example_counter:04d}",
                query=query,
                context_entities=tuple(entities),
                gold_capability_id=cap_id,
                gold_slots={slot_name: acc_id},
                expected_decision=DecisionOutput.ESCALATE,
                domain=domain,
            )
            standard_examples.append(ex)

    # 5. Generate UNSEEN capability examples
    for _ in range(25):
        example_counter += 1
        f_id = f"inv_{rng.randint(100, 999)}.pdf"
        dest = rng.choice(["/archief", "/crediteuren", "/backup"])
        query = f"Verplaats factuur {f_id} naar map {dest}"
        entities = [
            ContextEntity(entity_id="f1", type="string", value=f_id, label="file_id"),
            ContextEntity(entity_id="d1", type="string", value=dest, label="destination"),
        ]
        ex = EvaluationExample(
            example_id=f"ex_{example_counter:04d}",
            query=query,
            context_entities=tuple(entities),
            gold_capability_id="files.move_invoice",
            gold_slots={"file_id": f_id, "destination": dest},
            expected_decision=DecisionOutput.EXECUTE,
            domain="files",
            is_unseen_capability=True,
        )
        unseen_examples.append(ex)

    rng.shuffle(standard_examples)
    return standard_examples, unseen_examples


def create_splits(
    examples: List[EvaluationExample],
    train_ratio: float = 0.60,
    dev_ratio: float = 0.15,
    cal_ratio: float = 0.10,
) -> Dict[str, List[EvaluationExample]]:
    """Partition examples into train, dev, calibration and test splits."""
    n = len(examples)
    n_train = int(n * train_ratio)
    n_dev = int(n * dev_ratio)
    n_cal = int(n * cal_ratio)

    train = examples[:n_train]
    dev = examples[n_train:n_train + n_dev]
    cal = examples[n_train + n_dev:n_train + n_dev + n_cal]
    test = examples[n_train + n_dev + n_cal:]

    return {
        "train": train,
        "dev": dev,
        "calibration": cal,
        "test": test,
    }
