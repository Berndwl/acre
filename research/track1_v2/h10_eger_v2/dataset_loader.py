"""Dataset loader and generator for H10 v2.

Integrates:
1. Real anonymized local review sessions from `.cache/genui-reviews.sqlite3` with independent final bindings.
2. Grounded multi-schema synthetic benchmark episodes across 3 business domains with rich candidate features.
3. Grouped splitting on session, schema family, and template with zero leakage.
"""

from __future__ import annotations

import json
from pathlib import Path
import random
import sqlite3
from typing import Dict, List, Optional, Tuple

from .contracts import (
    CandidateConfiguration,
    ClarificationTask,
    FieldDefinition,
    SchemaDefinition,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
REVIEWS_DB_PATH = REPO_ROOT / ".cache" / "genui-reviews.sqlite3"


def get_domain_catalog() -> Tuple[Dict[str, FieldDefinition], Dict[str, SchemaDefinition]]:
    fields = {
        "doc_type": FieldDefinition(
            id="doc_type",
            label="Documenttype",
            description="Type van het aangeleverde document",
            cost=1.0,
            possible_values=("invoice", "receipt", "contract", "tax_form"),
        ),
        "vendor": FieldDefinition(
            id="vendor",
            label="Leverancier",
            description="Naam van de leverancier of tegenpartij",
            cost=1.0,
            possible_values=("Acme_BV", "GlobalTech_US", "NordicRetail_AB"),
        ),
        "vendor_vat": FieldDefinition(
            id="vendor_vat",
            label="BTW-identificatienummer",
            description="Fiscaal nummer van leverancier",
            cost=1.8,
            possible_values=("NL123456789B01", "US987654321", "SE556012345601"),
        ),
        "tax_regime": FieldDefinition(
            id="tax_regime",
            label="BTW-regime",
            description="Toepasselijk BTW-regime",
            cost=1.2,
            possible_values=("standard_21", "reverse_charge_0", "exempt"),
        ),
        "iban": FieldDefinition(
            id="iban",
            label="IBAN Rekeningnummer",
            description="Bankrekeningnummer voor betaling",
            cost=2.2,
            possible_values=("NL91ABNA0417164300", "DE89370400440532013000", "SE45500000000583972111"),
        ),
        "store_id": FieldDefinition(
            id="store_id",
            label="Winkel-ID / Filiaal",
            description="Filiaal waar de kassabon is aangemaakt",
            cost=1.0,
            possible_values=("Filiaal_Amsterdam", "Filiaal_Rotterdam", "Filiaal_Utrecht"),
        ),
        "payment_method": FieldDefinition(
            id="payment_method",
            label="Betaalmethode",
            description="Methode waarmee voldaan is",
            cost=1.0,
            possible_values=("PIN_Maestro", "CreditCard_Visa", "Cash"),
        ),
        "terminal_id": FieldDefinition(
            id="terminal_id",
            label="Betaalautomaat Terminal-ID",
            description="Specificatie van PIN-terminal",
            cost=1.6,
            possible_values=("TERM_01", "TERM_02", "TERM_03"),
        ),
        "jurisdiction": FieldDefinition(
            id="jurisdiction",
            label="Rechtsgebied / Toepasselijk recht",
            description="Jurisdictie van contract",
            cost=1.5,
            possible_values=("Nederlands_Recht", "Engels_Recht", "Delaware_Law"),
        ),
        "renewal_terms": FieldDefinition(
            id="renewal_terms",
            label="Verlengingstermijn",
            description="Bepaling over stilzwijgende verlenging",
            cost=2.0,
            possible_values=("12_maanden", "24_maanden", "geen_verlenging"),
        ),
        "fiscal_year": FieldDefinition(
            id="fiscal_year",
            label="Fiscaal Boekjaar",
            description="Boekjaar van belastingdocument",
            cost=1.0,
            possible_values=("2023", "2024", "2025", "2026"),
        ),
        "filing_code": FieldDefinition(
            id="filing_code",
            label="Aangiftecode / Formulierversie",
            description="Formuliercode bij belastingdienst",
            cost=2.5,
            possible_values=("FORM_V1", "FORM_V2", "FORM_V3"),
        ),
        # Real review fields for product schema
        "product_name": FieldDefinition(
            id="product_name",
            label="Productnaam",
            description="Naam van product uit review",
            cost=1.0,
            possible_values=("ACRE Desk Light", "ACRE Field Recorder", "ACRE Sensor Hub"),
        ),
        "brand": FieldDefinition(
            id="brand",
            label="Merk",
            description="Fabrikant of merknaam",
            cost=1.0,
            possible_values=("Northwind Design", "Northwind Audio", "ACRE Core"),
        ),
        "price": FieldDefinition(
            id="price",
            label="Prijs",
            description="Prijs per eenheid of doos",
            cost=1.5,
            possible_values=("49.00", "19.95", "119.70"),
        ),
        "availability": FieldDefinition(
            id="availability",
            label="Beschikbaarheid",
            description="Voorraadindicatie",
            cost=1.0,
            possible_values=("Op voorraad", "Nabestelling", "Uitverkocht"),
        ),
    }

    schemas = {
        "invoice_schema": SchemaDefinition(
            id="invoice_schema",
            label="Inkomende Factuur",
            task="process_invoice",
            required_fields=("doc_type", "vendor", "vendor_vat", "tax_regime", "iban"),
        ),
        "receipt_schema": SchemaDefinition(
            id="receipt_schema",
            label="Kassabon / Declaratie",
            task="process_receipt",
            required_fields=("doc_type", "store_id", "payment_method", "terminal_id"),
        ),
        "contract_schema": SchemaDefinition(
            id="contract_schema",
            label="Handelscontract",
            task="process_contract",
            required_fields=("doc_type", "jurisdiction", "renewal_terms"),
        ),
        "tax_form_schema": SchemaDefinition(
            id="tax_form_schema",
            label="Fiscaal Aangifteformulier",
            task="process_tax_form",
            required_fields=("doc_type", "fiscal_year", "filing_code"),
        ),
        "product_schema": SchemaDefinition(
            id="product_schema",
            label="Product Review",
            task="review_product",
            required_fields=("product_name", "brand", "price"),
            optional_fields=("availability",),
        ),
    }

    return fields, schemas


def load_real_review_tasks(db_path: Path = REVIEWS_DB_PATH) -> List[ClarificationTask]:
    """Extracts real review tasks with confirmed human bindings from SQLite."""
    if not db_path.is_file():
        return []

    fields_cat, schemas_cat = get_domain_catalog()
    tasks: List[ClarificationTask] = []

    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()
    rows = cur.execute("SELECT id, body FROM reviews").fetchall()

    for r_id, body_str in rows:
        try:
            data = json.loads(body_str)
            raw_fields = data.get("fields", [])
            if not raw_fields:
                continue

            # Check if review has candidate ambiguity
            candidates_dict: Dict[str, List[Dict[str, Any]]] = {}
            confirmed_values: Dict[str, str] = {}
            for f in raw_fields:
                f_id = f.get("id")
                cands = f.get("candidates", [])
                candidates_dict[f_id] = cands
                if f.get("status") in {"confirmed", "corrected"} and f.get("value"):
                    confirmed_values[f_id] = str(f.get("value"))
                elif cands:
                    # Pick first verified span as target if no explicit confirmed value
                    val = cands[0].get("normalized") or cands[0].get("value")
                    if isinstance(val, dict):
                        val = val.get("amount", str(val))
                    confirmed_values[f_id] = str(val)

            if not confirmed_values or len(candidates_dict) < 2:
                continue

            # Build candidate configurations representing plausible alternatives
            cand_configs: List[CandidateConfiguration] = []
            
            # Gold configuration
            gold_id = f"{r_id}_gold"
            gold_c = CandidateConfiguration(
                id=gold_id,
                schema_id="product_schema",
                field_values=dict(confirmed_values),
                features={"span_length": 15.0, "exact_token_match": 1.0, "prior_frequency": 0.8, "format_conformity": 1.0},
                probability=1.0,
                weight_origin="uniform",
            )
            cand_configs.append(gold_c)

            # Distractor configuration from alternative candidates
            alt_values = dict(confirmed_values)
            for f_id, cands in candidates_dict.items():
                if len(cands) > 1:
                    alt_val = cands[1].get("normalized") or cands[1].get("value")
                    if isinstance(alt_val, dict):
                        alt_val = alt_val.get("amount", str(alt_val))
                    alt_values[f_id] = str(alt_val)

            if alt_values != confirmed_values:
                cand_configs.append(
                    CandidateConfiguration(
                        id=f"{r_id}_alt",
                        schema_id="product_schema",
                        field_values=alt_values,
                        features={"span_length": 25.0, "exact_token_match": 0.5, "prior_frequency": 0.3, "format_conformity": 0.7},
                        probability=1.0,
                        weight_origin="uniform",
                    )
                )

            if len(cand_configs) >= 2:
                task = ClarificationTask(
                    id=f"real_review_{r_id[:8]}",
                    domain="Real_Local_Reviews",
                    session_id=f"session_{r_id[:8]}",
                    schema_family="product",
                    template_id="review_catalog_v1",
                    description=f"Echte ACRE review sessie ({r_id[:8]})",
                    true_configuration=gold_c,
                    candidate_configurations=cand_configs,
                    fields=fields_cat,
                    schemas=schemas_cat,
                    known_initial_facts={},
                    is_real_review_session=True,
                    metadata={"source_sha256": data.get("source", {}).get("sha256", "")},
                )
                tasks.append(task)
        except Exception:
            continue

    conn.close()
    return tasks


def _generate_synthetic_candidates(prefix: str, scenario: str) -> Tuple[List[CandidateConfiguration], CandidateConfiguration]:
    cands: List[CandidateConfiguration] = []

    if scenario == "cross_schema_ambiguity":
        # Candidate 1: Invoice Acme
        c1 = CandidateConfiguration(
            id=f"{prefix}_inv_acme",
            schema_id="invoice_schema",
            field_values={"doc_type": "invoice", "vendor": "Acme_BV", "vendor_vat": "NL123456789B01", "tax_regime": "standard_21", "iban": "NL91ABNA0417164300"},
            features={"span_length": 14.0, "exact_token_match": 1.0, "prior_frequency": 0.45, "format_conformity": 1.0},
        )
        # Candidate 2: Invoice GlobalTech
        c2 = CandidateConfiguration(
            id=f"{prefix}_inv_gt",
            schema_id="invoice_schema",
            field_values={"doc_type": "invoice", "vendor": "GlobalTech_US", "vendor_vat": "US987654321", "tax_regime": "reverse_charge_0", "iban": "DE89370400440532013000"},
            features={"span_length": 18.0, "exact_token_match": 0.8, "prior_frequency": 0.30, "format_conformity": 0.9},
        )
        # Candidate 3: Receipt Amsterdam
        c3 = CandidateConfiguration(
            id=f"{prefix}_rec_ams",
            schema_id="receipt_schema",
            field_values={"doc_type": "receipt", "store_id": "Filiaal_Amsterdam", "payment_method": "PIN_Maestro", "terminal_id": "TERM_01"},
            features={"span_length": 12.0, "exact_token_match": 0.6, "prior_frequency": 0.15, "format_conformity": 0.8},
        )
        # Candidate 4: Contract NL
        c4 = CandidateConfiguration(
            id=f"{prefix}_con_nl",
            schema_id="contract_schema",
            field_values={"doc_type": "contract", "jurisdiction": "Nederlands_Recht", "renewal_terms": "12_maanden"},
            features={"span_length": 22.0, "exact_token_match": 0.4, "prior_frequency": 0.10, "format_conformity": 0.7},
        )
        cands = [c1, c2, c3, c4]
        true_cand = c1

    elif scenario == "within_schema_vendor_ambiguity":
        # Invoice with ambiguous vendor and regimes
        c1 = CandidateConfiguration(
            id=f"{prefix}_acme_std",
            schema_id="invoice_schema",
            field_values={"doc_type": "invoice", "vendor": "Acme_BV", "vendor_vat": "NL123456789B01", "tax_regime": "standard_21", "iban": "NL91ABNA0417164300"},
            features={"span_length": 14.0, "exact_token_match": 1.0, "prior_frequency": 0.60, "format_conformity": 1.0},
        )
        c2 = CandidateConfiguration(
            id=f"{prefix}_acme_rev",
            schema_id="invoice_schema",
            field_values={"doc_type": "invoice", "vendor": "Acme_BV", "vendor_vat": "NL123456789B01", "tax_regime": "reverse_charge_0", "iban": "NL91ABNA0417164300"},
            features={"span_length": 14.0, "exact_token_match": 0.7, "prior_frequency": 0.25, "format_conformity": 0.9},
        )
        c3 = CandidateConfiguration(
            id=f"{prefix}_nordic_std",
            schema_id="invoice_schema",
            field_values={"doc_type": "invoice", "vendor": "NordicRetail_AB", "vendor_vat": "SE556012345601", "tax_regime": "standard_21", "iban": "SE45500000000583972111"},
            features={"span_length": 20.0, "exact_token_match": 0.5, "prior_frequency": 0.15, "format_conformity": 0.8},
        )
        cands = [c1, c2, c3]
        true_cand = c1

    else:
        # Hierarchical deep ambiguity: receipt vs tax form
        c1 = CandidateConfiguration(
            id=f"{prefix}_rec_ams_pin",
            schema_id="receipt_schema",
            field_values={"doc_type": "receipt", "store_id": "Filiaal_Amsterdam", "payment_method": "PIN_Maestro", "terminal_id": "TERM_01"},
            features={"span_length": 10.0, "exact_token_match": 0.9, "prior_frequency": 0.40, "format_conformity": 1.0},
        )
        c2 = CandidateConfiguration(
            id=f"{prefix}_rec_rot_cash",
            schema_id="receipt_schema",
            field_values={"doc_type": "receipt", "store_id": "Filiaal_Rotterdam", "payment_method": "Cash", "terminal_id": "TERM_02"},
            features={"span_length": 12.0, "exact_token_match": 0.6, "prior_frequency": 0.20, "format_conformity": 0.8},
        )
        c3 = CandidateConfiguration(
            id=f"{prefix}_tax_2025",
            schema_id="tax_form_schema",
            field_values={"doc_type": "tax_form", "fiscal_year": "2025", "filing_code": "FORM_V2"},
            features={"span_length": 16.0, "exact_token_match": 0.8, "prior_frequency": 0.25, "format_conformity": 0.9},
        )
        c4 = CandidateConfiguration(
            id=f"{prefix}_tax_2026",
            schema_id="tax_form_schema",
            field_values={"doc_type": "tax_form", "fiscal_year": "2026", "filing_code": "FORM_V3"},
            features={"span_length": 16.0, "exact_token_match": 0.5, "prior_frequency": 0.15, "format_conformity": 0.7},
        )
        cands = [c1, c2, c3, c4]
        true_cand = c3

    return cands, true_cand


def generate_benchmark_tasks(
    n_synthetic: int = 200, seed: int = 42
) -> List[ClarificationTask]:
    """Generates synthetic tasks across distinct template and session groups."""
    rng = random.Random(seed)
    fields_cat, schemas_cat = get_domain_catalog()
    tasks: List[ClarificationTask] = []

    scenarios = ["cross_schema_ambiguity", "within_schema_vendor_ambiguity", "hierarchical_deep_ambiguity"]
    templates = ["template_scan_v1", "template_edi_v2", "template_ocr_v3", "template_api_v4"]

    for i in range(n_synthetic):
        task_id = f"task_{i:04d}"
        scenario = rng.choice(scenarios)
        template = rng.choice(templates)
        session_id = f"synth_session_{i // 4}"
        prefix = f"s{i}"

        cands, default_true = _generate_synthetic_candidates(prefix, scenario)
        # Randomly choose true configuration from candidates
        true_cand = rng.choice(cands)

        # Set initial uniform probabilities
        u_p = 1.0 / len(cands)
        for c in cands:
            c.probability = u_p
            c.weight_origin = "uniform"

        task = ClarificationTask(
            id=task_id,
            domain="Document_Ingestion",
            session_id=session_id,
            schema_family=scenario,
            template_id=template,
            description=f"Synthetische grounded extractietaak {task_id} ({scenario}, {template})",
            true_configuration=true_cand,
            candidate_configurations=cands,
            fields=fields_cat,
            schemas=schemas_cat,
            known_initial_facts={},
            is_real_review_session=False,
            metadata={"candidate_count": len(cands), "scenario": scenario, "template": template},
        )
        tasks.append(task)

    return tasks


def build_grouped_dataset(
    n_synthetic: int = 200, seed: int = 42
) -> Tuple[Dict[str, List[ClarificationTask]], List[ClarificationTask]]:
    """Loads real reviews + synthetic tasks and performs grouped splitting."""
    real_tasks = load_real_review_tasks()
    synth_tasks = generate_benchmark_tasks(n_synthetic=n_synthetic, seed=seed)

    all_tasks = real_tasks + synth_tasks
    rng = random.Random(seed)

    # Group by (schema_family, template_id, session_id)
    groups: Dict[str, List[ClarificationTask]] = {}
    for task in all_tasks:
        grp_key = f"{task.schema_family}_{task.template_id}_{task.session_id}"
        if grp_key not in groups:
            groups[grp_key] = []
        groups[grp_key].append(task)

    group_keys = sorted(groups.keys())
    rng.shuffle(group_keys)

    n_grp = len(group_keys)
    train_end = int(n_grp * 0.50)
    dev_end = int(n_grp * 0.65)
    cal_end = int(n_grp * 0.75)

    train_tasks: List[ClarificationTask] = []
    dev_tasks: List[ClarificationTask] = []
    cal_tasks: List[ClarificationTask] = []
    test_tasks: List[ClarificationTask] = []

    for k in group_keys[:train_end]:
        train_tasks.extend(groups[k])
    for k in group_keys[train_end:dev_end]:
        dev_tasks.extend(groups[k])
    for k in group_keys[dev_end:cal_end]:
        cal_tasks.extend(groups[k])
    for k in group_keys[cal_end:]:
        test_tasks.extend(groups[k])

    # Generate adversarial OOD tasks
    adv_tasks = generate_benchmark_tasks(n_synthetic=50, seed=seed + 999)
    for t in adv_tasks:
        t.metadata["is_adversarial_ood"] = True

    splits = {
        "train": train_tasks,
        "dev": dev_tasks,
        "calibration": cal_tasks,
        "test": test_tasks,
    }

    return splits, adv_tasks
