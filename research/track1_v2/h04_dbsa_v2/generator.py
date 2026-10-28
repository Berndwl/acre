"""Benchmark dataset generator producing strictly independent source and target data populations.

Guarantees:
- Zero profile cloning or fingerprint copying: target profiles are computed from
  separate, independently generated data samples with distribution shifts.
- Schema families and seed tables remain strictly partitioned within their splits.
- Generates confusing twin distributions (e.g. birth_date vs hire_date; unit_price vs tax_amount).
- Supports unmatched columns and many-to-one relationships.
"""

from __future__ import annotations

import random
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from research.track1_v2.h04_dbsa_v2.contracts import (
    ColumnDataType,
    ColumnMatchGroundTruth,
    ColumnProfile,
    ForeignKeyRelation,
    PerturbationType,
    SchemaMatchingProblem,
    TableSchema,
)
from research.track1_v2.h04_dbsa_v2.features import profile_column_from_raw_values


SYNONYMS_MAP = {
    # Ecommerce
    "customer_id": "client_number",
    "first_name": "given_name",
    "last_name": "family_name",
    "email": "contact_email",
    "billing_postal_code": "bill_zip",
    "shipping_postal_code": "ship_zip",
    "order_id": "purchase_ref",
    "order_timestamp": "placed_at",
    "unit_price": "item_cost",
    "discount_amount": "rebate_val",
    "tax_amount": "vat_fee",
    "shipping_fee": "delivery_charge",
    "payment_method": "tender_type",
    # HR
    "employee_id": "staff_code",
    "full_name": "worker_name",
    "birth_date": "dob",
    "hire_date": "start_date",
    "termination_date": "end_date",
    "base_salary": "annual_comp",
    "bonus_amount": "incentive_pay",
    "department_id": "dept_ref",
    "job_title": "designation",
    # Financial
    "account_number": "iban_code",
    "ledger_balance": "current_balance",
    "credit_limit": "overdraft_limit",
    "interest_rate": "apr_percentage",
    "transaction_amount": "wire_sum",
    "fee_amount": "bank_charge",
    "currency": "curr_code",
    # Healthcare
    "patient_id": "mrn_number",
    "admission_datetime": "intake_time",
    "discharge_datetime": "checkout_time",
    "systolic_bp": "bp_high",
    "diastolic_bp": "bp_low",
    "dosage_mg": "prescribed_mg",
    "medication_name": "drug_title",
    # Logistics
    "vehicle_id": "chassis_code",
    "license_plate": "reg_plate",
    "odometer_km": "mileage_km",
    "payload_capacity_kg": "max_load_kg",
    "fuel_consumption_rate": "l_per_100km",
}


def _generate_column_raw_data(
    col_name: str,
    data_type: ColumnDataType,
    n_rows: int,
    rng: random.Random,
    np_rng: np.random.Generator,
    shift_factor: float = 1.0,
    null_rate: float = 0.05,
) -> List[Any]:
    """Generate raw sample values for a column with configurable distribution parameters."""
    vals: List[Any] = []

    # Apply nulls
    def maybe_null(val: Any) -> Any:
        return None if rng.random() < null_rate else val

    # Identifiers
    if "id" in col_name or "code" in col_name or "number" in col_name or data_type == ColumnDataType.IDENTIFIER:
        prefix = col_name.split("_")[0].upper()[:3]
        base = int(1000 * shift_factor)
        for i in range(n_rows):
            vals.append(maybe_null(f"{prefix}-{base + rng.randint(1, int(n_rows * 1.5))}"))

    # Confusing Twins: Dates
    elif "date" in col_name or "time" in col_name or data_type == ColumnDataType.DATETIME:
        if "birth" in col_name or "dob" in col_name:
            # Birth dates: 1960 - 2000
            for _ in range(n_rows):
                year = rng.randint(1960, 2000)
                month = rng.randint(1, 12)
                day = rng.randint(1, 28)
                vals.append(maybe_null(f"{year:04d}-{month:02d}-{day:02d}"))
        elif "hire" in col_name or "admission" in col_name or "placed" in col_name or "order" in col_name:
            # Active operational dates: 2020 - 2024
            for _ in range(n_rows):
                year = rng.randint(2020, 2024)
                month = rng.randint(1, 12)
                day = rng.randint(1, 28)
                hour = rng.randint(8, 18)
                vals.append(maybe_null(f"{year:04d}-{month:02d}-{day:02d}T{hour:02d}:00:00Z"))
        elif "termination" in col_name or "discharge" in col_name:
            # Exit dates: 2024 - 2026 (higher null rate!)
            for _ in range(n_rows):
                if rng.random() < 0.65:
                    vals.append(None)
                else:
                    year = rng.randint(2024, 2026)
                    month = rng.randint(1, 12)
                    day = rng.randint(1, 28)
                    vals.append(f"{year:04d}-{month:02d}-{day:02d}")
        else:
            for _ in range(n_rows):
                year = rng.randint(2022, 2025)
                vals.append(maybe_null(f"{year:04d}-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}"))

    # Confusing Twins: Monetary & Numerical floats
    elif data_type == ColumnDataType.FLOAT:
        if "unit_price" in col_name or "cost" in col_name:
            # Mean ~45, std ~25
            arr = np_rng.normal(loc=45.0 * shift_factor, scale=20.0, size=n_rows)
            for v in np.clip(arr, 2.50, 250.0):
                vals.append(maybe_null(float(round(v, 2))))
        elif "discount" in col_name or "rebate" in col_name:
            # Mean ~8, std ~5 (often null/0)
            arr = np_rng.exponential(scale=6.0 * shift_factor, size=n_rows)
            for v in np.clip(arr, 0.0, 50.0):
                vals.append(None if rng.random() < 0.40 else float(round(v, 2)))
        elif "tax" in col_name or "vat" in col_name or "fee" in col_name:
            # Mean ~9, std ~4
            arr = np_rng.normal(loc=9.5 * shift_factor, scale=3.5, size=n_rows)
            for v in np.clip(arr, 0.50, 40.0):
                vals.append(maybe_null(float(round(v, 2))))
        elif "shipping_fee" in col_name or "delivery" in col_name:
            # Categorical float: 0.0, 4.99, 9.99, 14.99
            opts = [0.0, 4.99 * shift_factor, 9.99 * shift_factor, 14.99 * shift_factor]
            for _ in range(n_rows):
                vals.append(maybe_null(float(round(rng.choice(opts), 2))))
        elif "salary" in col_name or "comp" in col_name or "balance" in col_name:
            # High numerical
            arr = np_rng.normal(loc=85000.0 * shift_factor, scale=25000.0, size=n_rows)
            for v in np.clip(arr, 32000.0, 250000.0):
                vals.append(maybe_null(float(round(v, 2))))
        elif "bp" in col_name or "systolic" in col_name or "diastolic" in col_name:
            mean_bp = 120.0 if "sys" in col_name else 80.0
            arr = np_rng.normal(loc=mean_bp * shift_factor, scale=12.0, size=n_rows)
            for v in np.clip(arr, 50.0, 200.0):
                vals.append(maybe_null(float(round(v, 1))))
        else:
            arr = np_rng.uniform(low=1.0, high=100.0 * shift_factor, size=n_rows)
            for v in arr:
                vals.append(maybe_null(float(round(v, 2))))

    # Integers
    elif data_type == ColumnDataType.INTEGER:
        low, high = (1, 10) if "qty" in col_name or "quantity" in col_name else (100, 9999)
        for _ in range(n_rows):
            vals.append(maybe_null(rng.randint(low, int(high * shift_factor))))

    # Categorical / String
    elif data_type in (ColumnDataType.CATEGORICAL, ColumnDataType.STRING):
        if "name" in col_name or "given" in col_name:
            names = ["Emma", "Liam", "Sophia", "Noah", "Olivia", "Lucas", "Ava", "Oliver", "Isabella", "David"]
            for _ in range(n_rows):
                vals.append(maybe_null(rng.choice(names)))
        elif "last" in col_name or "family" in col_name:
            surnames = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Miller", "Davis", "Wilson"]
            for _ in range(n_rows):
                vals.append(maybe_null(rng.choice(surnames)))
        elif "email" in col_name:
            domains = ["example.com", "corp.org", "mail.net", "tech.io"]
            users = ["user", "contact", "support", "sales", "client", "member"]
            for i in range(n_rows):
                vals.append(maybe_null(f"{rng.choice(users)}{rng.randint(10, 99)}@{rng.choice(domains)}"))
        elif "zip" in col_name or "postal" in col_name:
            for _ in range(n_rows):
                vals.append(maybe_null(f"{rng.randint(1000, 9999)}{rng.choice(['AA', 'BK', 'CL', 'DX'])}"))
        elif "currency" in col_name:
            curr = ["EUR", "USD", "GBP", "JPY", "CHF"]
            for _ in range(n_rows):
                vals.append(maybe_null(rng.choice(curr)))
        elif "method" in col_name or "tender" in col_name:
            methods = ["CREDIT_CARD", "DEBIT", "PAYPAL", "WIRE", "APPLE_PAY"]
            for _ in range(n_rows):
                vals.append(maybe_null(rng.choice(methods)))
        else:
            words = ["alpha", "beta", "gamma", "delta", "standard", "express", "priority", "direct"]
            for _ in range(n_rows):
                vals.append(maybe_null(rng.choice(words)))

    elif data_type == ColumnDataType.BOOLEAN:
        for _ in range(n_rows):
            vals.append(maybe_null(rng.random() > 0.35))
    else:
        for i in range(n_rows):
            vals.append(maybe_null(f"val_{i}"))

    return vals


def create_schema_family_definitions() -> Dict[str, Dict[str, Any]]:
    """Return schema blueprints for the 5 independent families."""
    families = {
        "Ecommerce_Retail": {
            "split": "train",
            "tables": {
                "orders": {
                    "columns": [
                        ("order_id", ColumnDataType.IDENTIFIER),
                        ("customer_id", ColumnDataType.IDENTIFIER),
                        ("order_timestamp", ColumnDataType.DATETIME),
                        ("unit_price", ColumnDataType.FLOAT),
                        ("discount_amount", ColumnDataType.FLOAT),
                        ("tax_amount", ColumnDataType.FLOAT),
                        ("shipping_fee", ColumnDataType.FLOAT),
                    ],
                    "confusing_twins": ["unit_price", "discount_amount", "tax_amount", "shipping_fee"],
                    "fks": [ForeignKeyRelation("orders", "customer_id", "customers", "customer_id")],
                },
                "customers": {
                    "columns": [
                        ("customer_id", ColumnDataType.IDENTIFIER),
                        ("first_name", ColumnDataType.STRING),
                        ("last_name", ColumnDataType.STRING),
                        ("email", ColumnDataType.STRING),
                        ("billing_postal_code", ColumnDataType.STRING),
                        ("shipping_postal_code", ColumnDataType.STRING),
                    ],
                    "confusing_twins": ["billing_postal_code", "shipping_postal_code"],
                    "fks": [],
                },
            },
        },
        "HR_Enterprise": {
            "split": "train",
            "tables": {
                "employees": {
                    "columns": [
                        ("employee_id", ColumnDataType.IDENTIFIER),
                        ("full_name", ColumnDataType.STRING),
                        ("birth_date", ColumnDataType.DATETIME),
                        ("hire_date", ColumnDataType.DATETIME),
                        ("termination_date", ColumnDataType.DATETIME),
                        ("base_salary", ColumnDataType.FLOAT),
                        ("bonus_amount", ColumnDataType.FLOAT),
                        ("department_id", ColumnDataType.IDENTIFIER),
                    ],
                    "confusing_twins": ["birth_date", "hire_date", "termination_date"],
                    "fks": [ForeignKeyRelation("employees", "department_id", "departments", "department_id")],
                },
            },
        },
        "Financial_Banking": {
            "split": "dev",
            "tables": {
                "bank_accounts": {
                    "columns": [
                        ("account_number", ColumnDataType.IDENTIFIER),
                        ("ledger_balance", ColumnDataType.FLOAT),
                        ("credit_limit", ColumnDataType.FLOAT),
                        ("interest_rate", ColumnDataType.FLOAT),
                        ("currency", ColumnDataType.CATEGORICAL),
                    ],
                    "confusing_twins": ["ledger_balance", "credit_limit"],
                    "fks": [],
                },
            },
        },
        "Healthcare_Clinical": {
            "split": "test_in_domain",
            "tables": {
                "clinical_visits": {
                    "columns": [
                        ("patient_id", ColumnDataType.IDENTIFIER),
                        ("admission_datetime", ColumnDataType.DATETIME),
                        ("discharge_datetime", ColumnDataType.DATETIME),
                        ("systolic_bp", ColumnDataType.FLOAT),
                        ("diastolic_bp", ColumnDataType.FLOAT),
                        ("dosage_mg", ColumnDataType.FLOAT),
                    ],
                    "confusing_twins": ["admission_datetime", "discharge_datetime"],
                    "fks": [ForeignKeyRelation("clinical_visits", "patient_id", "patients", "patient_id")],
                },
            },
        },
        "Logistics_Fleet": {
            "split": "test_out_of_domain",
            "tables": {
                "fleet_vehicles": {
                    "columns": [
                        ("vehicle_id", ColumnDataType.IDENTIFIER),
                        ("license_plate", ColumnDataType.STRING),
                        ("odometer_km", ColumnDataType.FLOAT),
                        ("payload_capacity_kg", ColumnDataType.FLOAT),
                        ("fuel_consumption_rate", ColumnDataType.FLOAT),
                    ],
                    "confusing_twins": ["odometer_km", "payload_capacity_kg"],
                    "fks": [],
                },
            },
        },
    }
    return families


def generate_independent_schema_problem(
    family_name: str,
    table_name: str,
    table_def: Dict[str, Any],
    perturbation: PerturbationType,
    split: str,
    seed: int,
) -> SchemaMatchingProblem:
    """Generate a truly independent source and target problem instance."""
    rng_src = random.Random(seed * 1000 + 1)
    rng_tgt = random.Random(seed * 1000 + 2)
    np_src = np.random.default_rng(seed * 1000 + 1)
    np_tgt = np.random.default_rng(seed * 1000 + 2)

    col_defs = table_def["columns"]
    confusing_twins = set(table_def.get("confusing_twins", []))
    base_fks = table_def.get("fks", [])

    src_cols: Dict[str, ColumnProfile] = {}
    tgt_cols: Dict[str, ColumnProfile] = {}
    ground_truth: List[ColumnMatchGroundTruth] = []

    # Generate source profiles from 500 rows
    for c_name, c_type in col_defs:
        raw_src = _generate_column_raw_data(c_name, c_type, 500, rng_src, np_src, shift_factor=1.0, null_rate=0.04)
        src_cols[c_name] = profile_column_from_raw_values(c_name, table_name, c_type, raw_src)

    # Shift factors for target
    shift_factor = 1.25 if perturbation == PerturbationType.DISTRIBUTION_SHIFT else 1.05
    target_null_rate = 0.15 if perturbation == PerturbationType.DISTRIBUTION_SHIFT else 0.06

    # Perturbation handling
    if perturbation == PerturbationType.CLEAN_SYNONYMS:
        for c_name, c_type in col_defs:
            tgt_name = SYNONYMS_MAP.get(c_name, f"{c_name}_alt")
            raw_tgt = _generate_column_raw_data(c_name, c_type, 600, rng_tgt, np_tgt, shift_factor=shift_factor, null_rate=target_null_rate)
            tgt_cols[tgt_name] = profile_column_from_raw_values(tgt_name, f"{table_name}_tgt", c_type, raw_tgt)
            ground_truth.append(
                ColumnMatchGroundTruth(
                    source_table=table_name,
                    source_column=c_name,
                    target_table=f"{table_name}_tgt",
                    target_column=tgt_name,
                    match_type="1-to-1",
                    is_relationally_ambiguous=(c_name in confusing_twins),
                )
            )

    elif perturbation == PerturbationType.OPAQUE_STRIPPED:
        # Headers replaced with col_0, col_1, ... shuffled
        shuffled_cols = list(col_defs)
        rng_tgt.shuffle(shuffled_cols)
        name_map = {orig[0]: f"col_{idx}" for idx, orig in enumerate(shuffled_cols)}
        for c_name, c_type in col_defs:
            tgt_name = name_map[c_name]
            raw_tgt = _generate_column_raw_data(c_name, c_type, 600, rng_tgt, np_tgt, shift_factor=shift_factor, null_rate=target_null_rate)
            tgt_cols[tgt_name] = profile_column_from_raw_values(tgt_name, f"{table_name}_tgt", c_type, raw_tgt)
            ground_truth.append(
                ColumnMatchGroundTruth(
                    source_table=table_name,
                    source_column=c_name,
                    target_table=f"{table_name}_tgt",
                    target_column=tgt_name,
                    match_type="1-to-1",
                    is_relationally_ambiguous=(c_name in confusing_twins),
                )
            )

    elif perturbation == PerturbationType.DISTRIBUTION_SHIFT:
        for c_name, c_type in col_defs:
            tgt_name = SYNONYMS_MAP.get(c_name, c_name)
            raw_tgt = _generate_column_raw_data(c_name, c_type, 600, rng_tgt, np_tgt, shift_factor=1.40, null_rate=0.22)
            tgt_cols[tgt_name] = profile_column_from_raw_values(tgt_name, f"{table_name}_tgt", c_type, raw_tgt)
            ground_truth.append(
                ColumnMatchGroundTruth(
                    source_table=table_name,
                    source_column=c_name,
                    target_table=f"{table_name}_tgt",
                    target_column=tgt_name,
                    match_type="1-to-1",
                    is_relationally_ambiguous=(c_name in confusing_twins),
                )
            )

    elif perturbation == PerturbationType.CONFUSING_TWINS:
        # Focus on columns with identical distributions
        for c_name, c_type in col_defs:
            tgt_name = SYNONYMS_MAP.get(c_name, c_name)
            raw_tgt = _generate_column_raw_data(c_name, c_type, 600, rng_tgt, np_tgt, shift_factor=shift_factor, null_rate=target_null_rate)
            tgt_cols[tgt_name] = profile_column_from_raw_values(tgt_name, f"{table_name}_tgt", c_type, raw_tgt)
            ground_truth.append(
                ColumnMatchGroundTruth(
                    source_table=table_name,
                    source_column=c_name,
                    target_table=f"{table_name}_tgt",
                    target_column=tgt_name,
                    match_type="1-to-1",
                    is_relationally_ambiguous=(c_name in confusing_twins),
                )
            )

    elif perturbation == PerturbationType.STRUCTURAL_UNMATCHED:
        # 1 source column is dropped in target (unmatched)
        # 1 extra dummy column is added to target (unmatched)
        dropped_src = col_defs[-1][0]
        for c_name, c_type in col_defs[:-1]:
            tgt_name = SYNONYMS_MAP.get(c_name, c_name)
            raw_tgt = _generate_column_raw_data(c_name, c_type, 600, rng_tgt, np_tgt, shift_factor=shift_factor, null_rate=target_null_rate)
            tgt_cols[tgt_name] = profile_column_from_raw_values(tgt_name, f"{table_name}_tgt", c_type, raw_tgt)
            ground_truth.append(
                ColumnMatchGroundTruth(
                    source_table=table_name,
                    source_column=c_name,
                    target_table=f"{table_name}_tgt",
                    target_column=tgt_name,
                    match_type="1-to-1",
                    is_relationally_ambiguous=(c_name in confusing_twins),
                )
            )
        # Unmatched source column
        ground_truth.append(
            ColumnMatchGroundTruth(
                source_table=table_name,
                source_column=dropped_src,
                target_table=f"{table_name}_tgt",
                target_column=None,
                match_type="unmatched",
            )
        )
        # Extra target column
        raw_dummy = _generate_column_raw_data("etl_system_hash", ColumnDataType.IDENTIFIER, 600, rng_tgt, np_tgt)
        tgt_cols["etl_system_hash"] = profile_column_from_raw_values("etl_system_hash", f"{table_name}_tgt", ColumnDataType.IDENTIFIER, raw_dummy)

    elif perturbation == PerturbationType.MANY_TO_ONE:
        # Composite mapping: first_name and last_name map to full_name (if customer/employee)
        for c_name, c_type in col_defs:
            if c_name in ("first_name", "last_name"):
                tgt_name = "full_name"
                if tgt_name not in tgt_cols:
                    raw_tgt = _generate_column_raw_data("full_name", ColumnDataType.STRING, 600, rng_tgt, np_tgt)
                    tgt_cols[tgt_name] = profile_column_from_raw_values("full_name", f"{table_name}_tgt", ColumnDataType.STRING, raw_tgt)
                ground_truth.append(
                    ColumnMatchGroundTruth(
                        source_table=table_name,
                        source_column=c_name,
                        target_table=f"{table_name}_tgt",
                        target_column=tgt_name,
                        match_type="many-to-one",
                        notes="Composite decomposition",
                    )
                )
            else:
                tgt_name = SYNONYMS_MAP.get(c_name, c_name)
                raw_tgt = _generate_column_raw_data(c_name, c_type, 600, rng_tgt, np_tgt, shift_factor=shift_factor, null_rate=target_null_rate)
                tgt_cols[tgt_name] = profile_column_from_raw_values(tgt_name, f"{table_name}_tgt", c_type, raw_tgt)
                ground_truth.append(
                    ColumnMatchGroundTruth(
                        source_table=table_name,
                        source_column=c_name,
                        target_table=f"{table_name}_tgt",
                        target_column=tgt_name,
                        match_type="1-to-1",
                    )
                )

    src_table = TableSchema(name=table_name, domain=family_name, columns=src_cols, foreign_keys=base_fks)
    # Target foreign keys reflect the mapped names
    tgt_fks = []
    for fk in base_fks:
        tgt_src_col = SYNONYMS_MAP.get(fk.source_column, fk.source_column)
        tgt_tgt_col = SYNONYMS_MAP.get(fk.target_column, fk.target_column)
        if tgt_src_col in tgt_cols:
            tgt_fks.append(ForeignKeyRelation(f"{fk.source_table}_tgt", tgt_src_col, f"{fk.target_table}_tgt", tgt_tgt_col))

    tgt_table = TableSchema(name=f"{table_name}_tgt", domain=family_name, columns=tgt_cols, foreign_keys=tgt_fks)

    return SchemaMatchingProblem(
        problem_id=f"{family_name.lower()}__{table_name}__{perturbation.value.lower()}",
        domain=family_name,
        perturbation=perturbation,
        source_table=src_table,
        target_table=tgt_table,
        ground_truth=ground_truth,
        split=split,
        metadata={"confusing_twins": list(confusing_twins)},
    )


def build_v2_benchmark_suite() -> List[SchemaMatchingProblem]:
    """Generate the full benchmark suite across all 5 independent families and 6 challenge types."""
    families = create_schema_family_definitions()
    problems: List[SchemaMatchingProblem] = []

    perturbations = [
        PerturbationType.CLEAN_SYNONYMS,
        PerturbationType.OPAQUE_STRIPPED,
        PerturbationType.DISTRIBUTION_SHIFT,
        PerturbationType.CONFUSING_TWINS,
        PerturbationType.STRUCTURAL_UNMATCHED,
        PerturbationType.MANY_TO_ONE,
    ]

    seed_idx = 100
    for fam_name, fam_meta in families.items():
        split = fam_meta["split"]
        for t_name, t_def in fam_meta["tables"].items():
            for pert in perturbations:
                prob = generate_independent_schema_problem(
                    family_name=fam_name,
                    table_name=t_name,
                    table_def=t_def,
                    perturbation=pert,
                    split=split,
                    seed=seed_idx,
                )
                problems.append(prob)
                seed_idx += 1

    return problems
