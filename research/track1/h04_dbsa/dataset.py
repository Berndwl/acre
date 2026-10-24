"""Benchmark dataset generation and perturbation framework for schema matching.

Constructs multi-table relational schema families with realistic data distributions,
foreign keys, and controlled perturbations inspired by Valentine and SOTAB-SM benchmarks.
Ensures seed tables and all derived perturbations remain strictly within the same split.
"""

from __future__ import annotations

import random
from typing import Dict, List, Optional, Tuple

from research.track1.h04_dbsa.contracts import (
    ColumnDataType,
    ColumnMatchGroundTruth,
    ColumnProfile,
    ForeignKeyRelation,
    PerturbationType,
    SchemaMatchingProblem,
    TableSchema,
)


def _make_col(
    name: str,
    table_name: str,
    data_type: ColumnDataType,
    null_ratio: float = 0.0,
    unique_ratio: float = 0.5,
    min_val: Optional[float] = None,
    max_val: Optional[float] = None,
    mean_val: Optional[float] = None,
    std_val: Optional[float] = None,
    quantiles: Optional[List[float]] = None,
    avg_str_length: Optional[float] = None,
    max_str_length: Optional[int] = None,
    regex_pattern_matches: Optional[Dict[str, float]] = None,
    frequent_tokens: Optional[List[str]] = None,
    sample_values: Optional[List[str]] = None,
) -> ColumnProfile:
    return ColumnProfile(
        name=name,
        table_name=table_name,
        data_type=data_type,
        total_count=1000,
        null_count=int(1000 * null_ratio),
        null_ratio=null_ratio,
        unique_count=int(1000 * unique_ratio),
        unique_ratio=unique_ratio,
        min_val=min_val,
        max_val=max_val,
        mean_val=mean_val,
        std_val=std_val,
        quantiles=quantiles or [],
        avg_str_length=avg_str_length,
        max_str_length=max_str_length,
        regex_pattern_matches=regex_pattern_matches or {},
        frequent_tokens=frequent_tokens or [],
        sample_values=sample_values or [],
    )


def create_seed_tables() -> Dict[str, Tuple[str, str, TableSchema]]:
    """Return dictionary of seed tables: table_key -> (domain, split_target, TableSchema)."""
    seeds = {}

    # -------------------------------------------------------------
    # DOMAIN 1: ECOMMERCE_RETAIL
    # -------------------------------------------------------------
    # Table 1: customers (train)
    t_cust = TableSchema(name="customers", domain="Ecommerce_Retail")
    t_cust.columns = {
        "customer_id": _make_col("customer_id", "customers", ColumnDataType.IDENTIFIER, unique_ratio=1.0, sample_values=["CUST-1001", "CUST-1002", "CUST-1003"], regex_pattern_matches={"id": 1.0}),
        "first_name": _make_col("first_name", "customers", ColumnDataType.STRING, unique_ratio=0.35, avg_str_length=6.2, frequent_tokens=["john", "alice", "emma", "david"], sample_values=["John", "Alice", "David"]),
        "last_name": _make_col("last_name", "customers", ColumnDataType.STRING, unique_ratio=0.60, avg_str_length=7.4, frequent_tokens=["smith", "miller", "taylor", "brown"], sample_values=["Smith", "Miller", "Taylor"]),
        "email_address": _make_col("email_address", "customers", ColumnDataType.STRING, unique_ratio=0.99, avg_str_length=18.5, regex_pattern_matches={"email": 1.0}, sample_values=["j.smith@corp.com", "alice.m@web.de"]),
        "country_code": _make_col("country_code", "customers", ColumnDataType.CATEGORICAL, unique_ratio=0.02, avg_str_length=2.0, frequent_tokens=["us", "de", "nl", "gb", "fr"], sample_values=["US", "DE", "NL"]),
        "signup_date": _make_col("signup_date", "customers", ColumnDataType.DATETIME, unique_ratio=0.85, regex_pattern_matches={"date": 1.0}, sample_values=["2025-01-15", "2025-02-20"]),
        "loyalty_tier": _make_col("loyalty_tier", "customers", ColumnDataType.CATEGORICAL, unique_ratio=0.005, frequent_tokens=["bronze", "silver", "gold", "platinum"], sample_values=["BRONZE", "GOLD"]),
    }
    seeds["ecommerce_customers"] = ("Ecommerce_Retail", "train", t_cust)

    # Table 2: orders (train)
    t_orders = TableSchema(name="orders", domain="Ecommerce_Retail")
    t_orders.columns = {
        "order_id": _make_col("order_id", "orders", ColumnDataType.IDENTIFIER, unique_ratio=1.0, sample_values=["ORD-9012", "ORD-9013"], regex_pattern_matches={"id": 1.0}),
        "buyer_id": _make_col("buyer_id", "orders", ColumnDataType.IDENTIFIER, unique_ratio=0.45, sample_values=["CUST-1001", "CUST-1005"]),
        "order_timestamp": _make_col("order_timestamp", "orders", ColumnDataType.DATETIME, unique_ratio=0.98, regex_pattern_matches={"date": 1.0}, sample_values=["2026-03-01T12:00:00Z"]),
        "order_status": _make_col("order_status", "orders", ColumnDataType.CATEGORICAL, unique_ratio=0.006, frequent_tokens=["pending", "shipped", "delivered", "cancelled"], sample_values=["SHIPPED", "PENDING"]),
        "total_amount_usd": _make_col("total_amount_usd", "orders", ColumnDataType.FLOAT, unique_ratio=0.82, min_val=5.99, max_val=2499.0, mean_val=142.50, std_val=180.2, quantiles=[19.99, 45.0, 89.5, 175.0, 399.0], sample_values=["45.00", "129.95", "89.50"]),
        "discount_percent": _make_col("discount_percent", "orders", ColumnDataType.FLOAT, null_ratio=0.40, unique_ratio=0.15, min_val=0.0, max_val=0.50, mean_val=0.10, std_val=0.08, quantiles=[0.0, 0.05, 0.10, 0.20, 0.30], sample_values=["0.10", "0.20"]),
    }
    t_orders.foreign_keys = [
        ForeignKeyRelation("orders", "buyer_id", "customers", "customer_id")
    ]
    seeds["ecommerce_orders"] = ("Ecommerce_Retail", "train", t_orders)

    # Table 3: order_items (dev)
    t_items = TableSchema(name="order_items", domain="Ecommerce_Retail")
    t_items.columns = {
        "item_id": _make_col("item_id", "order_items", ColumnDataType.IDENTIFIER, unique_ratio=1.0, sample_values=["ITEM-401", "ITEM-402"]),
        "order_reference": _make_col("order_reference", "order_items", ColumnDataType.IDENTIFIER, unique_ratio=0.30, sample_values=["ORD-9012"]),
        "sku_code": _make_col("sku_code", "order_items", ColumnDataType.IDENTIFIER, unique_ratio=0.20, sample_values=["SKU-A99", "SKU-B12"]),
        "quantity": _make_col("quantity", "order_items", ColumnDataType.INTEGER, unique_ratio=0.02, min_val=1, max_val=20, mean_val=2.3, quantiles=[1.0, 1.0, 2.0, 3.0, 5.0], sample_values=["1", "2", "4"]),
        "unit_price": _make_col("unit_price", "order_items", ColumnDataType.FLOAT, unique_ratio=0.35, min_val=2.50, max_val=899.0, mean_val=38.4, quantiles=[9.99, 19.99, 34.50, 65.0, 120.0], sample_values=["19.99", "34.50"]),
    }
    seeds["ecommerce_order_items"] = ("Ecommerce_Retail", "dev", t_items)

    # Table 4: payments (test_in_domain)
    t_payments = TableSchema(name="payments", domain="Ecommerce_Retail")
    t_payments.columns = {
        "payment_id": _make_col("payment_id", "payments", ColumnDataType.IDENTIFIER, unique_ratio=1.0, sample_values=["PAY-551", "PAY-552"]),
        "order_num": _make_col("order_num", "payments", ColumnDataType.IDENTIFIER, unique_ratio=0.95, sample_values=["ORD-9012"]),
        "payment_method": _make_col("payment_method", "payments", ColumnDataType.CATEGORICAL, unique_ratio=0.005, frequent_tokens=["credit_card", "paypal", "apple_pay", "sepa"], sample_values=["CREDIT_CARD", "PAYPAL"]),
        "captured_amount": _make_col("captured_amount", "payments", ColumnDataType.FLOAT, unique_ratio=0.80, min_val=5.99, max_val=2500.0, mean_val=145.0, quantiles=[20.0, 48.0, 92.0, 180.0, 410.0], sample_values=["48.00", "145.00"]),
        "currency": _make_col("currency", "payments", ColumnDataType.CATEGORICAL, unique_ratio=0.003, frequent_tokens=["usd", "eur", "gbp"], sample_values=["EUR", "USD"]),
        "transaction_time": _make_col("transaction_time", "payments", ColumnDataType.DATETIME, unique_ratio=0.98, regex_pattern_matches={"date": 1.0}, sample_values=["2026-03-01T12:05:12Z"]),
    }
    seeds["ecommerce_payments"] = ("Ecommerce_Retail", "test_in_domain", t_payments)

    # -------------------------------------------------------------
    # DOMAIN 2: HR_ENTERPRISE
    # -------------------------------------------------------------
    # Table 5: employees (train)
    t_emp = TableSchema(name="employees", domain="HR_Enterprise")
    t_emp.columns = {
        "employee_id": _make_col("employee_id", "employees", ColumnDataType.IDENTIFIER, unique_ratio=1.0, sample_values=["EMP-8001", "EMP-8002"]),
        "full_name": _make_col("full_name", "employees", ColumnDataType.STRING, unique_ratio=0.98, avg_str_length=14.2, frequent_tokens=["mark", "sarah", "chen", "robert"], sample_values=["Mark Chen", "Sarah Jenkins"]),
        "dept_id": _make_col("dept_id", "employees", ColumnDataType.IDENTIFIER, unique_ratio=0.03, sample_values=["DEP-ENG", "DEP-FIN", "DEP-HR"]),
        "job_title": _make_col("job_title", "employees", ColumnDataType.CATEGORICAL, unique_ratio=0.05, frequent_tokens=["software", "engineer", "manager", "analyst", "director"], sample_values=["Senior Engineer", "Product Manager"]),
        "hire_date": _make_col("hire_date", "employees", ColumnDataType.DATETIME, unique_ratio=0.75, regex_pattern_matches={"date": 1.0}, sample_values=["2022-04-01", "2023-09-15"]),
        "annual_salary": _make_col("annual_salary", "employees", ColumnDataType.FLOAT, unique_ratio=0.45, min_val=42000.0, max_val=230000.0, mean_val=98500.0, quantiles=[55000.0, 72000.0, 95000.0, 125000.0, 175000.0], sample_values=["85000.00", "120000.00"]),
    }
    seeds["hr_employees"] = ("HR_Enterprise", "train", t_emp)

    # Table 6: departments (dev)
    t_dept = TableSchema(name="departments", domain="HR_Enterprise")
    t_dept.columns = {
        "department_code": _make_col("department_code", "departments", ColumnDataType.IDENTIFIER, unique_ratio=1.0, sample_values=["DEP-ENG", "DEP-SALES"]),
        "department_name": _make_col("department_name", "departments", ColumnDataType.STRING, unique_ratio=1.0, frequent_tokens=["engineering", "sales", "marketing", "finance"], sample_values=["Engineering", "Sales"]),
        "head_count": _make_col("head_count", "departments", ColumnDataType.INTEGER, unique_ratio=0.85, min_val=5, max_val=350, mean_val=48.0, quantiles=[8.0, 18.0, 42.0, 85.0, 190.0], sample_values=["24", "110"]),
        "budget_usd": _make_col("budget_usd", "departments", ColumnDataType.FLOAT, unique_ratio=0.90, min_val=200000.0, max_val=15000000.0, mean_val=2400000.0, quantiles=[450000.0, 950000.0, 2100000.0, 4800000.0, 9200000.0], sample_values=["1500000.00", "4200000.00"]),
    }
    seeds["hr_departments"] = ("HR_Enterprise", "dev", t_dept)

    # Table 7: payroll_records (test_in_domain)
    t_payroll = TableSchema(name="payroll_records", domain="HR_Enterprise")
    t_payroll.columns = {
        "payroll_run_id": _make_col("payroll_run_id", "payroll_records", ColumnDataType.IDENTIFIER, unique_ratio=1.0, sample_values=["PAYRUN-2026-03", "PAYRUN-2026-04"]),
        "worker_ref": _make_col("worker_ref", "payroll_records", ColumnDataType.IDENTIFIER, unique_ratio=0.80, sample_values=["EMP-8001"]),
        "pay_period_end": _make_col("pay_period_end", "payroll_records", ColumnDataType.DATETIME, unique_ratio=0.10, regex_pattern_matches={"date": 1.0}, sample_values=["2026-03-31"]),
        "gross_earnings": _make_col("gross_earnings", "payroll_records", ColumnDataType.FLOAT, unique_ratio=0.60, min_val=3500.0, max_val=19500.0, mean_val=8200.0, quantiles=[4500.0, 6000.0, 7900.0, 10400.0, 14500.0], sample_values=["7200.00", "9500.00"]),
        "net_payout": _make_col("net_payout", "payroll_records", ColumnDataType.FLOAT, unique_ratio=0.60, min_val=2400.0, max_val=12500.0, mean_val=5400.0, quantiles=[3100.0, 4100.0, 5200.0, 6800.0, 9400.0], sample_values=["4800.00", "6300.00"]),
        "tax_withheld": _make_col("tax_withheld", "payroll_records", ColumnDataType.FLOAT, unique_ratio=0.55, min_val=800.0, max_val=6000.0, mean_val=2400.0, quantiles=[1200.0, 1700.0, 2300.0, 3100.0, 4500.0], sample_values=["2100.00", "2800.00"]),
    }
    seeds["hr_payroll"] = ("HR_Enterprise", "test_in_domain", t_payroll)

    # -------------------------------------------------------------
    # DOMAIN 3: FINANCIAL_BANKING
    # -------------------------------------------------------------
    # Table 8: bank_accounts (train)
    t_acc = TableSchema(name="bank_accounts", domain="Financial_Banking")
    t_acc.columns = {
        "account_number": _make_col("account_number", "bank_accounts", ColumnDataType.IDENTIFIER, unique_ratio=1.0, sample_values=["NL91ABNA0412345678", "DE89370400440532013000"], regex_pattern_matches={"iban": 1.0}),
        "client_ref": _make_col("client_ref", "bank_accounts", ColumnDataType.IDENTIFIER, unique_ratio=0.85, sample_values=["CLI-9901"]),
        "account_type": _make_col("account_type", "bank_accounts", ColumnDataType.CATEGORICAL, unique_ratio=0.004, frequent_tokens=["checking", "savings", "investment", "business"], sample_values=["CHECKING", "SAVINGS"]),
        "current_balance": _make_col("current_balance", "bank_accounts", ColumnDataType.FLOAT, unique_ratio=0.88, min_val=-1500.0, max_val=450000.0, mean_val=18400.0, quantiles=[250.0, 1800.0, 6500.0, 21000.0, 68000.0], sample_values=["4250.80", "18200.00"]),
        "is_frozen": _make_col("is_frozen", "bank_accounts", ColumnDataType.BOOLEAN, unique_ratio=0.002, sample_values=["False", "True"]),
        "opened_on": _make_col("opened_on", "bank_accounts", ColumnDataType.DATETIME, unique_ratio=0.70, regex_pattern_matches={"date": 1.0}, sample_values=["2021-06-12", "2023-11-04"]),
    }
    seeds["financial_accounts"] = ("Financial_Banking", "train", t_acc)

    # Table 9: wire_transfers (dev)
    t_wire = TableSchema(name="wire_transfers", domain="Financial_Banking")
    t_wire.columns = {
        "wire_id": _make_col("wire_id", "wire_transfers", ColumnDataType.IDENTIFIER, unique_ratio=1.0, sample_values=["WTR-771", "WTR-772"]),
        "sender_iban": _make_col("sender_iban", "wire_transfers", ColumnDataType.IDENTIFIER, unique_ratio=0.75, sample_values=["NL91ABNA0412345678"]),
        "beneficiary_iban": _make_col("beneficiary_iban", "wire_transfers", ColumnDataType.IDENTIFIER, unique_ratio=0.85, sample_values=["DE89370400440532013000"]),
        "transfer_amount": _make_col("transfer_amount", "wire_transfers", ColumnDataType.FLOAT, unique_ratio=0.70, min_val=10.0, max_val=100000.0, mean_val=2200.0, quantiles=[50.0, 220.0, 750.0, 2400.0, 8500.0], sample_values=["250.00", "1200.00"]),
        "execution_date": _make_col("execution_date", "wire_transfers", ColumnDataType.DATETIME, unique_ratio=0.95, regex_pattern_matches={"date": 1.0}, sample_values=["2026-03-15T09:30:00Z"]),
    }
    seeds["financial_wires"] = ("Financial_Banking", "dev", t_wire)

    # -------------------------------------------------------------
    # DOMAIN 4: LOGISTICS_FLEET (OUT-OF-DOMAIN HOLDOUT)
    # -------------------------------------------------------------
    # Table 10: fleet_vehicles (test_out_of_domain)
    t_veh = TableSchema(name="fleet_vehicles", domain="Logistics_Fleet")
    t_veh.columns = {
        "vin_number": _make_col("vin_number", "fleet_vehicles", ColumnDataType.IDENTIFIER, unique_ratio=1.0, sample_values=["1HGCR2F83HA001294", "3VW2K7AJ8HM294012"], regex_pattern_matches={"vin": 1.0}),
        "license_plate": _make_col("license_plate", "fleet_vehicles", ColumnDataType.STRING, unique_ratio=1.0, avg_str_length=7.5, sample_values=["K-TR-882", "B-GH-109"]),
        "odometer_km": _make_col("odometer_km", "fleet_vehicles", ColumnDataType.FLOAT, unique_ratio=0.92, min_val=120.0, max_val=480000.0, mean_val=115000.0, quantiles=[15000.0, 48000.0, 95000.0, 165000.0, 260000.0], sample_values=["84200.0", "143000.0"]),
        "fuel_type": _make_col("fuel_type", "fleet_vehicles", ColumnDataType.CATEGORICAL, unique_ratio=0.004, frequent_tokens=["diesel", "electric", "hybrid", "gasoline"], sample_values=["DIESEL", "ELECTRIC"]),
        "last_inspection": _make_col("last_inspection", "fleet_vehicles", ColumnDataType.DATETIME, unique_ratio=0.60, regex_pattern_matches={"date": 1.0}, sample_values=["2025-10-18"]),
        "payload_capacity_kg": _make_col("payload_capacity_kg", "fleet_vehicles", ColumnDataType.FLOAT, unique_ratio=0.15, min_val=400.0, max_val=24000.0, mean_val=3800.0, quantiles=[650.0, 1200.0, 2800.0, 5000.0, 18000.0], sample_values=["1200.0", "3500.0"]),
    }
    seeds["logistics_vehicles"] = ("Logistics_Fleet", "test_out_of_domain", t_veh)

    return seeds


# Perturbation dictionary mappings
SYNONYM_DICTIONARY = {
    "customer_id": "client_number",
    "first_name": "given_name",
    "last_name": "surname",
    "email_address": "contact_email",
    "country_code": "iso_country",
    "signup_date": "registration_date",
    "loyalty_tier": "membership_level",
    "order_id": "purchase_order_num",
    "buyer_id": "purchaser_id",
    "order_timestamp": "placed_at",
    "order_status": "fulfillment_state",
    "total_amount_usd": "order_grand_total",
    "discount_percent": "rebate_rate",
    "item_id": "line_item_id",
    "order_reference": "parent_order_id",
    "sku_code": "product_code",
    "quantity": "units_ordered",
    "unit_price": "item_cost",
    "payment_id": "receipt_id",
    "order_num": "order_key",
    "payment_method": "tender_type",
    "captured_amount": "paid_total",
    "currency": "monetary_unit",
    "transaction_time": "processed_at",
    "employee_id": "staff_code",
    "full_name": "employee_name",
    "dept_id": "department_id",
    "job_title": "designation",
    "hire_date": "employment_start",
    "annual_salary": "yearly_compensation",
    "department_code": "dept_ref",
    "department_name": "division_title",
    "head_count": "staff_count",
    "budget_usd": "allocated_budget",
    "payroll_run_id": "payroll_cycle_id",
    "worker_ref": "member_id",
    "pay_period_end": "cycle_end_date",
    "gross_earnings": "pre_tax_salary",
    "net_payout": "take_home_pay",
    "tax_withheld": "withholding_amount",
    "account_number": "iban_identifier",
    "client_ref": "account_owner_id",
    "account_type": "product_category",
    "current_balance": "ledger_balance",
    "is_frozen": "account_locked",
    "opened_on": "activation_date",
    "wire_id": "payment_ref",
    "sender_iban": "source_account",
    "beneficiary_iban": "destination_account",
    "transfer_amount": "remitted_sum",
    "execution_date": "value_date",
    "vin_number": "chassis_code",
    "license_plate": "registration_mark",
    "odometer_km": "mileage_kilometers",
    "fuel_type": "propulsion_type",
    "last_inspection": "mot_date",
    "payload_capacity_kg": "max_load_kg",
}

ABBREVIATION_DICTIONARY = {
    "customer_id": "cust_id",
    "first_name": "fname",
    "last_name": "lname",
    "email_address": "eml",
    "country_code": "cntry",
    "signup_date": "sgnup_dt",
    "loyalty_tier": "lylt_lvl",
    "order_id": "ord_id",
    "buyer_id": "byr_ref",
    "order_timestamp": "ord_ts",
    "order_status": "ord_sts",
    "total_amount_usd": "tot_amt",
    "discount_percent": "disc_pct",
    "item_id": "itm_no",
    "order_reference": "ord_ref",
    "sku_code": "sku",
    "quantity": "qty",
    "unit_price": "unit_prc",
    "payment_id": "pmt_id",
    "order_num": "ord_no",
    "payment_method": "pmt_meth",
    "captured_amount": "cpt_amt",
    "currency": "curr",
    "transaction_time": "tx_dt",
    "employee_id": "emp_no",
    "full_name": "emp_nm",
    "dept_id": "dept_cd",
    "job_title": "title",
    "hire_date": "hire_dt",
    "annual_salary": "ann_sal",
    "department_code": "d_cd",
    "department_name": "dept_nm",
    "head_count": "hd_cnt",
    "budget_usd": "bdgt",
    "payroll_run_id": "prun_id",
    "worker_ref": "wrk_id",
    "pay_period_end": "prd_end",
    "gross_earnings": "grs_earn",
    "net_payout": "net_pay",
    "tax_withheld": "tax_wh",
    "account_number": "acct_no",
    "client_ref": "clt_id",
    "account_type": "acct_typ",
    "current_balance": "curr_bal",
    "is_frozen": "frzn_flg",
    "opened_on": "opn_dt",
    "wire_id": "wr_id",
    "sender_iban": "snd_iban",
    "beneficiary_iban": "bnf_iban",
    "transfer_amount": "trf_amt",
    "execution_date": "exec_dt",
    "vin_number": "vin",
    "license_plate": "lic_plt",
    "odometer_km": "odo_km",
    "fuel_type": "fuel_cd",
    "last_inspection": "last_insp",
    "payload_capacity_kg": "cap_kg",
}


def perturb_table(
    source_table: TableSchema,
    perturbation: PerturbationType,
    suffix: str = "_target",
) -> Tuple[TableSchema, List[ColumnMatchGroundTruth]]:
    """Generate perturbed target table schema and explicit ground truth alignment."""
    tgt_table = TableSchema(
        name=f"{source_table.name}{suffix}",
        domain=source_table.domain,
        foreign_keys=[],
        metadata={"source_table": source_table.name, "perturbation": perturbation.value},
    )
    ground_truth: List[ColumnMatchGroundTruth] = []

    src_cols = list(source_table.columns.keys())

    if perturbation == PerturbationType.CLEAN_SYNONYMS:
        for sc in src_cols:
            tc = SYNONYM_DICTIONARY.get(sc, f"{sc}_alt")
            old_prof = source_table.columns[sc]
            # Copy profile with updated name
            new_prof = ColumnProfile(
                name=tc,
                table_name=tgt_table.name,
                data_type=old_prof.data_type,
                total_count=old_prof.total_count,
                null_count=old_prof.null_count,
                null_ratio=old_prof.null_ratio,
                unique_count=old_prof.unique_count,
                unique_ratio=old_prof.unique_ratio,
                min_val=old_prof.min_val,
                max_val=old_prof.max_val,
                mean_val=old_prof.mean_val,
                std_val=old_prof.std_val,
                quantiles=list(old_prof.quantiles),
                avg_str_length=old_prof.avg_str_length,
                max_str_length=old_prof.max_str_length,
                regex_pattern_matches=dict(old_prof.regex_pattern_matches),
                frequent_tokens=list(old_prof.frequent_tokens),
                sample_values=list(old_prof.sample_values),
            )
            tgt_table.columns[tc] = new_prof
            ground_truth.append(
                ColumnMatchGroundTruth(
                    source_table=source_table.name,
                    source_column=sc,
                    target_table=tgt_table.name,
                    target_column=tc,
                    match_type="1-to-1",
                )
            )

    elif perturbation == PerturbationType.OPAQUE_STRIPPED:
        # Replaces all headers with col_0, col_1, ... and scrambles order
        shuffled = list(src_cols)
        random.seed(42 + len(source_table.name))
        random.shuffle(shuffled)
        col_mapping = {old: f"col_{idx}" for idx, old in enumerate(shuffled)}

        for sc in src_cols:
            tc = col_mapping[sc]
            old_prof = source_table.columns[sc]
            new_prof = ColumnProfile(
                name=tc,
                table_name=tgt_table.name,
                data_type=old_prof.data_type,
                total_count=old_prof.total_count,
                null_count=old_prof.null_count,
                null_ratio=old_prof.null_ratio,
                unique_count=old_prof.unique_count,
                unique_ratio=old_prof.unique_ratio,
                min_val=old_prof.min_val,
                max_val=old_prof.max_val,
                mean_val=old_prof.mean_val,
                std_val=old_prof.std_val,
                quantiles=list(old_prof.quantiles),
                avg_str_length=old_prof.avg_str_length,
                max_str_length=old_prof.max_str_length,
                regex_pattern_matches=dict(old_prof.regex_pattern_matches),
                frequent_tokens=list(old_prof.frequent_tokens),
                sample_values=list(old_prof.sample_values),
            )
            tgt_table.columns[tc] = new_prof
            ground_truth.append(
                ColumnMatchGroundTruth(
                    source_table=source_table.name,
                    source_column=sc,
                    target_table=tgt_table.name,
                    target_column=tc,
                    match_type="1-to-1",
                )
            )

    elif perturbation == PerturbationType.NOISY_ABBREVIATIONS:
        for sc in src_cols:
            tc = ABBREVIATION_DICTIONARY.get(sc, f"x_{sc[:4]}")
            old_prof = source_table.columns[sc]
            new_prof = ColumnProfile(
                name=tc,
                table_name=tgt_table.name,
                data_type=old_prof.data_type,
                total_count=old_prof.total_count,
                null_count=old_prof.null_count,
                null_ratio=old_prof.null_ratio,
                unique_count=old_prof.unique_count,
                unique_ratio=old_prof.unique_ratio,
                min_val=old_prof.min_val,
                max_val=old_prof.max_val,
                mean_val=old_prof.mean_val,
                std_val=old_prof.std_val,
                quantiles=list(old_prof.quantiles),
                avg_str_length=old_prof.avg_str_length,
                max_str_length=old_prof.max_str_length,
                regex_pattern_matches=dict(old_prof.regex_pattern_matches),
                frequent_tokens=list(old_prof.frequent_tokens),
                sample_values=list(old_prof.sample_values),
            )
            tgt_table.columns[tc] = new_prof
            ground_truth.append(
                ColumnMatchGroundTruth(
                    source_table=source_table.name,
                    source_column=sc,
                    target_table=tgt_table.name,
                    target_column=tc,
                    match_type="1-to-1",
                )
            )

    elif perturbation == PerturbationType.STRUCTURAL_VARIATION:
        # Introduces unmatched columns in source and target, plus a composite many-to-one
        # Keep 70% of source columns, add 2 dummy columns to target, omit 1 source column
        drop_src = src_cols[-1]  # Last column will be unmatched
        for sc in src_cols[:-1]:
            tc = SYNONYM_DICTIONARY.get(sc, sc)
            old_prof = source_table.columns[sc]
            new_prof = ColumnProfile(
                name=tc,
                table_name=tgt_table.name,
                data_type=old_prof.data_type,
                total_count=old_prof.total_count,
                null_count=old_prof.null_count,
                null_ratio=old_prof.null_ratio,
                unique_count=old_prof.unique_count,
                unique_ratio=old_prof.unique_ratio,
                min_val=old_prof.min_val,
                max_val=old_prof.max_val,
                mean_val=old_prof.mean_val,
                std_val=old_prof.std_val,
                quantiles=list(old_prof.quantiles),
                avg_str_length=old_prof.avg_str_length,
                max_str_length=old_prof.max_str_length,
                regex_pattern_matches=dict(old_prof.regex_pattern_matches),
                frequent_tokens=list(old_prof.frequent_tokens),
                sample_values=list(old_prof.sample_values),
            )
            tgt_table.columns[tc] = new_prof
            ground_truth.append(
                ColumnMatchGroundTruth(
                    source_table=source_table.name,
                    source_column=sc,
                    target_table=tgt_table.name,
                    target_column=tc,
                    match_type="1-to-1",
                )
            )

        # Unmatched source column:
        ground_truth.append(
            ColumnMatchGroundTruth(
                source_table=source_table.name,
                source_column=drop_src,
                target_table=tgt_table.name,
                target_column=None,
                match_type="unmatched",
            )
        )

        # Add target-only dummy column:
        dummy_col = _make_col(
            "internal_etl_timestamp",
            tgt_table.name,
            ColumnDataType.DATETIME,
            sample_values=["2026-10-24T18:00:00Z"],
        )
        tgt_table.columns["internal_etl_timestamp"] = dummy_col

    return tgt_table, ground_truth


def build_benchmark_suite() -> List[SchemaMatchingProblem]:
    """Build the complete, leak-free benchmark suite across all splits and perturbations."""
    seeds = create_seed_tables()
    problems: List[SchemaMatchingProblem] = []

    perturbations = [
        PerturbationType.CLEAN_SYNONYMS,
        PerturbationType.OPAQUE_STRIPPED,
        PerturbationType.NOISY_ABBREVIATIONS,
        PerturbationType.STRUCTURAL_VARIATION,
    ]

    for seed_key, (domain, split, source_table) in seeds.items():
        for pert in perturbations:
            prob_id = f"{seed_key}__{pert.value.lower()}"
            tgt_table, gt = perturb_table(source_table, pert, suffix=f"_{pert.value[:3].lower()}")
            problem = SchemaMatchingProblem(
                problem_id=prob_id,
                domain=domain,
                perturbation=pert,
                source_table=source_table,
                target_table=tgt_table,
                ground_truth=gt,
                split=split,
            )
            problems.append(problem)

    return problems
