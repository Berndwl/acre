"""Synthetic grounded dataset generator for ACRE active clarification tasks."""

from __future__ import annotations

import random
from typing import Dict, List, Tuple

from .contracts import (
    CandidateConfiguration,
    ClarificationTask,
    FieldDefinition,
    SchemaDefinition,
)


def get_domain_catalog() -> Tuple[Dict[str, FieldDefinition], Dict[str, SchemaDefinition]]:
    fields = {
        # Document Ingestion domain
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
    }

    return fields, schemas


def _generate_invoice_candidates(prefix: str) -> List[CandidateConfiguration]:
    cands = []
    # Vendor Acme BV -> VAT NL..., standard_21, IBAN NL...
    cands.append(CandidateConfiguration(
        id=f"{prefix}_inv_acme_1",
        schema_id="invoice_schema",
        field_values={
            "doc_type": "invoice",
            "vendor": "Acme_BV",
            "vendor_vat": "NL123456789B01",
            "tax_regime": "standard_21",
            "iban": "NL91ABNA0417164300",
        },
        unnormalized_weight=0.35,
    ))
    # Vendor Acme BV alternative regime (reverse charge)
    cands.append(CandidateConfiguration(
        id=f"{prefix}_inv_acme_2",
        schema_id="invoice_schema",
        field_values={
            "doc_type": "invoice",
            "vendor": "Acme_BV",
            "vendor_vat": "NL123456789B01",
            "tax_regime": "reverse_charge_0",
            "iban": "NL91ABNA0417164300",
        },
        unnormalized_weight=0.15,
    ))
    # Vendor GlobalTech US -> VAT US..., reverse_charge_0, DE IBAN
    cands.append(CandidateConfiguration(
        id=f"{prefix}_inv_gt_1",
        schema_id="invoice_schema",
        field_values={
            "doc_type": "invoice",
            "vendor": "GlobalTech_US",
            "vendor_vat": "US987654321",
            "tax_regime": "reverse_charge_0",
            "iban": "DE89370400440532013000",
        },
        unnormalized_weight=0.25,
    ))
    # Vendor NordicRetail AB -> VAT SE..., standard_21, SE IBAN
    cands.append(CandidateConfiguration(
        id=f"{prefix}_inv_nordic_1",
        schema_id="invoice_schema",
        field_values={
            "doc_type": "invoice",
            "vendor": "NordicRetail_AB",
            "vendor_vat": "SE556012345601",
            "tax_regime": "standard_21",
            "iban": "SE45500000000583972111",
        },
        unnormalized_weight=0.25,
    ))
    return cands


def _generate_receipt_candidates(prefix: str) -> List[CandidateConfiguration]:
    cands = []
    # Amsterdam, PIN, TERM_01
    cands.append(CandidateConfiguration(
        id=f"{prefix}_rec_ams_pin",
        schema_id="receipt_schema",
        field_values={
            "doc_type": "receipt",
            "store_id": "Filiaal_Amsterdam",
            "payment_method": "PIN_Maestro",
            "terminal_id": "TERM_01",
        },
        unnormalized_weight=0.40,
    ))
    # Amsterdam, Visa, TERM_02
    cands.append(CandidateConfiguration(
        id=f"{prefix}_rec_ams_visa",
        schema_id="receipt_schema",
        field_values={
            "doc_type": "receipt",
            "store_id": "Filiaal_Amsterdam",
            "payment_method": "CreditCard_Visa",
            "terminal_id": "TERM_02",
        },
        unnormalized_weight=0.20,
    ))
    # Rotterdam, Cash, TERM_01
    cands.append(CandidateConfiguration(
        id=f"{prefix}_rec_rot_cash",
        schema_id="receipt_schema",
        field_values={
            "doc_type": "receipt",
            "store_id": "Filiaal_Rotterdam",
            "payment_method": "Cash",
            "terminal_id": "TERM_01",
        },
        unnormalized_weight=0.25,
    ))
    # Utrecht, PIN, TERM_03
    cands.append(CandidateConfiguration(
        id=f"{prefix}_rec_utr_pin",
        schema_id="receipt_schema",
        field_values={
            "doc_type": "receipt",
            "store_id": "Filiaal_Utrecht",
            "payment_method": "PIN_Maestro",
            "terminal_id": "TERM_03",
        },
        unnormalized_weight=0.15,
    ))
    return cands


def _generate_contract_candidates(prefix: str) -> List[CandidateConfiguration]:
    cands = []
    cands.append(CandidateConfiguration(
        id=f"{prefix}_con_nl_12",
        schema_id="contract_schema",
        field_values={
            "doc_type": "contract",
            "jurisdiction": "Nederlands_Recht",
            "renewal_terms": "12_maanden",
        },
        unnormalized_weight=0.50,
    ))
    cands.append(CandidateConfiguration(
        id=f"{prefix}_con_eng_24",
        schema_id="contract_schema",
        field_values={
            "doc_type": "contract",
            "jurisdiction": "Engels_Recht",
            "renewal_terms": "24_maanden",
        },
        unnormalized_weight=0.30,
    ))
    cands.append(CandidateConfiguration(
        id=f"{prefix}_con_del_none",
        schema_id="contract_schema",
        field_values={
            "doc_type": "contract",
            "jurisdiction": "Delaware_Law",
            "renewal_terms": "geen_verlenging",
        },
        unnormalized_weight=0.20,
    ))
    return cands


def _generate_tax_candidates(prefix: str) -> List[CandidateConfiguration]:
    cands = []
    cands.append(CandidateConfiguration(
        id=f"{prefix}_tax_2025_v2",
        schema_id="tax_form_schema",
        field_values={
            "doc_type": "tax_form",
            "fiscal_year": "2025",
            "filing_code": "FORM_V2",
        },
        unnormalized_weight=0.60,
    ))
    cands.append(CandidateConfiguration(
        id=f"{prefix}_tax_2026_v3",
        schema_id="tax_form_schema",
        field_values={
            "doc_type": "tax_form",
            "fiscal_year": "2026",
            "filing_code": "FORM_V3",
        },
        unnormalized_weight=0.40,
    ))
    return cands


def generate_task_dataset(
    n_samples: int = 200, seed: int = 1234
) -> List[ClarificationTask]:
    """Generates synthetic clarification tasks across multi-schema scenarios."""
    rng = random.Random(seed)
    fields, schemas = get_domain_catalog()
    tasks: List[ClarificationTask] = []

    scenario_types = ["cross_schema_ambiguity", "within_schema_vendor_ambiguity", "hierarchical_deep_ambiguity"]

    for i in range(n_samples):
        task_id = f"task_{i:04d}"
        scenario = rng.choice(scenario_types)
        prefix = f"t{i}"

        if scenario == "cross_schema_ambiguity":
            # Document could be an invoice OR a receipt OR a contract
            candidates = []
            candidates.extend(_generate_invoice_candidates(prefix)[:2])
            candidates.extend(_generate_receipt_candidates(prefix)[:2])
            if rng.random() > 0.5:
                candidates.extend(_generate_contract_candidates(prefix)[:2])
            true_cand = rng.choice(candidates)
            desc = f"OCR-extractie met ambigue documentklasse tussen Factuur en Kassabon ({task_id})"

        elif scenario == "within_schema_vendor_ambiguity":
            # Known to be invoice, but vendor and VAT are ambiguous
            candidates = _generate_invoice_candidates(prefix)
            true_cand = rng.choice(candidates)
            desc = f"Inkomende factuur met onleesbaar logo; leverancier en BTW-regime onzeker ({task_id})"

        else:
            # Multi-branch: mix of contract, receipt, and tax form
            candidates = []
            candidates.extend(_generate_receipt_candidates(prefix))
            candidates.extend(_generate_contract_candidates(prefix))
            candidates.extend(_generate_tax_candidates(prefix))
            true_cand = rng.choice(candidates)
            desc = f"Complexe multimodale scan met meerdere mogelijke sjablonen ({task_id})"

        # Normalize weights so they sum to 1.0 (calibrated simulation)
        total_w = sum(c.unnormalized_weight for c in candidates)
        for c in candidates:
            c.unnormalized_weight = round(c.unnormalized_weight / total_w, 4)

        task = ClarificationTask(
            id=task_id,
            domain="Document_Ingestion",
            description=desc,
            true_configuration=true_cand,
            candidate_configurations=candidates,
            fields=fields,
            schemas=schemas,
            known_initial_facts={},
            metadata={"scenario": scenario, "candidate_count": len(candidates)},
        )
        tasks.append(task)

    return tasks


def split_dataset(
    tasks: List[ClarificationTask],
) -> Dict[str, List[ClarificationTask]]:
    """Splits tasks deterministically into train, dev, calibration, test."""
    n = len(tasks)
    train_end = int(n * 0.50)
    dev_end = int(n * 0.65)
    cal_end = int(n * 0.75)

    return {
        "train": tasks[:train_end],
        "dev": tasks[train_end:dev_end],
        "calibration": tasks[dev_end:cal_end],
        "test": tasks[cal_end:],
    }
