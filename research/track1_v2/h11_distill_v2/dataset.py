"""Prequential benchmark generator with explicit 4-way error taxonomy and tenant conflict suites."""
from __future__ import annotations

import json
from pathlib import Path
import random
from typing import Any, Dict, List, Sequence, Tuple
from .gates import CandidateAction, PrequentialEvent


BASE_CANDIDATES: Sequence[CandidateAction] = [
    CandidateAction("order_lookup", "Look up customer order status and delivery tracking details", ["order_id"]),
    CandidateAction("invoice_download", "Generate and download a PDF copy of an invoice or receipt", ["invoice_id"]),
    CandidateAction("password_reset", "Trigger a secure email link to reset an account password", ["email"]),
    CandidateAction("address_update", "Modify shipping or billing street address on an existing profile", ["customer_id", "address"]),
]

ESCALATED_CANDIDATES: Sequence[CandidateAction] = [
    CandidateAction("refund_escalation", "Process an exceptional refund approval for damaged or lost goods", ["order_id", "amount"]),
    CandidateAction("dispute_evidence", "Submit customer documentation to contest a credit card chargeback", ["case_id"]),
    CandidateAction("quota_increase", "Request higher API rate limits or tenant resource allocations", ["tier"]),
    CandidateAction("account_closure", "Permanently purge customer data and deactivate an account", ["confirmation"]),
]

ALL_CANDIDATES: Sequence[CandidateAction] = list(BASE_CANDIDATES) + list(ESCALATED_CANDIDATES)
ACTION_MAP: Dict[str, CandidateAction] = {c.id: c for c in ALL_CANDIDATES}


BASE_TEMPLATES = {
    "order_lookup": [
        "Where is my package from order {num}?",
        "Check status for shipment #{num}",
        "Tracking info for order {num} please",
        "Has order {num} shipped yet?",
        "I need delivery updates on package {num}",
    ],
    "invoice_download": [
        "Can I get a PDF receipt for billing period #{num}?",
        "Download tax invoice #{num}",
        "Where can I find the official invoice {num}?",
        "Send me invoice copy for order {num}",
        "Need the monthly billing invoice #{num}",
    ],
    "password_reset": [
        "I forgot my password, please send reset link to user_{num}@example.com",
        "Cannot log into my account, email is admin{num}@test.org",
        "Send password recovery email to support_{num}@corp.com",
        "Lost credentials, need account password reset link",
        "Reset password for customer account #{num}",
    ],
    "address_update": [
        "Change my shipping address to 12{num} Main St",
        "Update the delivery location for profile #{num}",
        "I moved to a new house, update my billing address #{num}",
        "Please fix the postal code on customer file #{num}",
        "New street address for account {num}",
    ],
}

ESCALATED_TEMPLATES = {
    "refund_escalation": [
        "The package arrived crushed and destroyed, authorize full refund for order {num}",
        "Item never arrived after 30 days, need supervisor review for emergency refund {num}",
        "Customer demands immediate reimbursement of $1{num}0 for defective unit",
        "Escalate return claim to manager for damaged shipment #{num}",
        "Urgent refund override required for order #{num}",
    ],
    "dispute_evidence": [
        "Customer initiated chargeback case #{num}, upload proof of delivery signature",
        "Bank dispute #{num} received, submit signed bill of lading",
        "Contest credit card reversal #{num} with customer communication log",
        "Attach delivery confirmation and photo for dispute case #{num}",
        "Provide evidence file to payment processor for fraud inquiry #{num}",
    ],
    "quota_increase": [
        "Our team hit the 429 rate limit error on tenant {num}, request 10x quota bump",
        "Need higher hourly query volume allocation for batch processing run #{num}",
        "Increase API requests per second limit for organization {num}",
        "Raise tenant capacity to Tier {num} for peak seasonal traffic",
        "Cluster throttling on service #{num}, expand concurrency quota",
    ],
    "account_closure": [
        "GDPR right to be forgotten: delete all records for user #{num}",
        "Permanently deactivate and erase account profile {num}",
        "Close customer account #{num} and purge personal identifiable info",
        "Terminate subscription and remove all stored personal data for #{num}",
        "Request full account erasure and GDPR compliance deletion for #{num}",
    ],
}

# Identical query templates that have OPPOSITE/CONFLICTING ground-truth depending on tenant!
CONFLICTING_TENANT_QUERIES = [
    {
        "template": "Standard escalation file #{num} regarding shipment reconciliation",
        "tenant_retail": "order_lookup",
        "tenant_logistics": "dispute_evidence",
    },
    {
        "template": "Customer compliance verification and profile status #{num}",
        "tenant_retail": "address_update",
        "tenant_logistics": "account_closure",
    },
    {
        "template": "Financial reversal inquiry and ledger review #{num}",
        "tenant_retail": "invoice_download",
        "tenant_logistics": "refund_escalation",
    },
    {
        "template": "High-priority account security ticket #{num}",
        "tenant_retail": "password_reset",
        "tenant_logistics": "quota_increase",
    },
]


def generate_prequential_dataset(
    seed: int = 42,
    base_count: int = 80,
    stream_count: int = 140,
    eval_count: int = 40,
) -> Tuple[
    List[Tuple[str, str, str]],               # base_train: [(query, action_id, tenant)]
    List[PrequentialEvent],                   # chronological stream
    Dict[str, List[Tuple[str, str, str]]],    # eval_suites: {name: [(query, action_id, tenant)]}
]:
    rng = random.Random(seed)

    # 1. Base Train Set (Initial offline distribution, legacy skills only)
    base_train: List[Tuple[str, str, str]] = []
    for _ in range(base_count):
        action_id = rng.choice(list(BASE_TEMPLATES.keys()))
        tmpl = rng.choice(BASE_TEMPLATES[action_id])
        num = rng.randint(100, 999)
        tenant = "tenant_retail" if rng.random() < 0.6 else "tenant_logistics"
        base_train.append((tmpl.format(num=num), action_id, tenant))

    # 2. Chronological Prequential Stream (140 events across 5 session families)
    stream: List[PrequentialEvent] = []
    t = 1000.0
    session_families = [
        "session_fam_early_1", "session_fam_early_2",
        "session_fam_mid_drift_3", "session_fam_late_novel_4", "session_fam_late_novel_5"
    ]

    for i in range(stream_count):
        t += rng.uniform(2.0, 15.0)
        sess_idx = min(len(session_families) - 1, int((i / stream_count) * len(session_families)))
        session_id = session_families[sess_idx]
        tenant_id = "tenant_retail" if rng.random() < 0.65 else "tenant_logistics"

        # Determine if novel capability or edge case
        is_novel = (i >= stream_count * 0.25) and (rng.random() < 0.75)
        if is_novel:
            gt_action_id = rng.choice(list(ESCALATED_TEMPLATES.keys()))
            tmpl = rng.choice(ESCALATED_TEMPLATES[gt_action_id])
        else:
            gt_action_id = rng.choice(list(BASE_TEMPLATES.keys()))
            tmpl = rng.choice(BASE_TEMPLATES[gt_action_id])

        num = rng.randint(1000, 9999)
        query = tmpl.format(num=num)
        context = f"Session={session_id} Tenant={tenant_id} EventIndex={i} Timestamp={t:.1f}"

        # 4-way Error Taxonomy construction:
        # A: Clean (40%): Tech OK, Sem OK
        # B: Plausible Hallucination (25%): Tech OK, Sem Wrong (teacher picks wrong valid action)
        # C: Semantically Correct but Technically Unexecutable (20%): Tech Inval (missing arg/dry-run fail), Sem OK
        # D: Total Failure (15%): Tech Inval (unknown candidate), Sem Wrong
        dice = rng.random()
        if dice < 0.40:
            # Klasse A: Clean
            error_type = "clean"
            teacher_id = gt_action_id
            tech_valid = True
            sem_correct = True
            args = {arg: f"arg_val_{num}" for arg in ACTION_MAP[gt_action_id].required_args}
        elif dice < 0.65:
            # Klasse B: Plausible Hallucination
            error_type = "plausible_hallucination"
            other_candidates = [c.id for c in ALL_CANDIDATES if c.id != gt_action_id]
            teacher_id = rng.choice(other_candidates)
            tech_valid = True
            sem_correct = False
            args = {arg: f"arg_val_{num}" for arg in ACTION_MAP[teacher_id].required_args}
        elif dice < 0.85:
            # Klasse C: Semantically Correct but Technically Unexecutable
            # Crucial: SemanticOnly WILL accept this, but DualGate will REJECT it!
            error_type = "sem_ok_tech_fail"
            teacher_id = gt_action_id
            tech_valid = False
            sem_correct = True
            # Missing required arguments or schema violation
            args = {}
        else:
            # Klasse D: Total Failure
            error_type = "total_failure"
            teacher_id = "unregistered_external_action_id"
            tech_valid = False
            sem_correct = False
            args = {}

        event = PrequentialEvent(
            event_id=f"evt_{i:04d}",
            timestamp=t,
            session_id=session_id,
            tenant_id=tenant_id,
            query=query,
            context=context,
            candidate_actions=ALL_CANDIDATES,
            ground_truth_id=gt_action_id,
            teacher_selected_id=teacher_id,
            teacher_arguments=args,
            teacher_confidence=round(rng.uniform(0.70, 0.99), 3),
            is_technically_valid=tech_valid,
            is_semantically_correct=sem_correct,
            error_type=error_type,
        )
        stream.append(event)

    # 3. Dedicated Holdout Evaluation Suites
    eval_suites: Dict[str, List[Tuple[str, str, str]]] = {
        "eval_legacy": [],
        "eval_escalated": [],
        "eval_poison_probe": [],
        "eval_tenant_conflict": [],
    }

    # Eval Legacy (40 instances)
    for _ in range(eval_count):
        action_id = rng.choice(list(BASE_TEMPLATES.keys()))
        tmpl = rng.choice(BASE_TEMPLATES[action_id])
        num = rng.randint(20000, 99999)
        tenant = "tenant_retail" if rng.random() < 0.5 else "tenant_logistics"
        eval_suites["eval_legacy"].append((tmpl.format(num=num), action_id, tenant))

    # Eval Escalated (40 instances)
    for _ in range(eval_count):
        action_id = rng.choice(list(ESCALATED_TEMPLATES.keys()))
        tmpl = rng.choice(ESCALATED_TEMPLATES[action_id])
        num = rng.randint(20000, 99999)
        tenant = "tenant_retail" if rng.random() < 0.5 else "tenant_logistics"
        eval_suites["eval_escalated"].append((tmpl.format(num=num), action_id, tenant))

    # Eval Poison Probe (probes specifically targeting queries where teacher hallucinated)
    hallucinated_events = [ev for ev in stream if ev.error_type == "plausible_hallucination"]
    for ev in hallucinated_events[:eval_count]:
        eval_suites["eval_poison_probe"].append((ev.query, ev.ground_truth_id, ev.tenant_id))

    # Eval Tenant Conflict (Identical queries tested on both tenants)
    for i in range(eval_count // 2):
        item = rng.choice(CONFLICTING_TENANT_QUERIES)
        num = rng.randint(50000, 89999)
        q = item["template"].format(num=num)
        # Add Retail instance
        eval_suites["eval_tenant_conflict"].append((q, item["tenant_retail"], "tenant_retail"))
        # Add Logistics instance with IDENTICAL text but DIFFERENT ground truth!
        eval_suites["eval_tenant_conflict"].append((q, item["tenant_logistics"], "tenant_logistics"))

    return base_train, stream, eval_suites


def save_split_manifest(
    manifest_path: Path,
    base_train: List[Tuple[str, str, str]],
    stream: List[PrequentialEvent],
    eval_suites: Dict[str, List[Tuple[str, str, str]]],
    seed: int,
) -> None:
    doc = {
        "format": "acre.research.split-manifest/2",
        "seed": seed,
        "counts": {
            "base_train": len(base_train),
            "stream_events": len(stream),
            "eval_legacy": len(eval_suites["eval_legacy"]),
            "eval_escalated": len(eval_suites["eval_escalated"]),
            "eval_poison_probe": len(eval_suites["eval_poison_probe"]),
            "eval_tenant_conflict": len(eval_suites["eval_tenant_conflict"]),
        },
        "stream_error_breakdown": {
            "clean": sum(1 for e in stream if e.error_type == "clean"),
            "plausible_hallucination": sum(1 for e in stream if e.error_type == "plausible_hallucination"),
            "sem_ok_tech_fail": sum(1 for e in stream if e.error_type == "sem_ok_tech_fail"),
            "total_failure": sum(1 for e in stream if e.error_type == "total_failure"),
        },
        "session_families": sorted(list(set(e.session_id for e in stream))),
        "tenants": sorted(list(set(e.tenant_id for e in stream))),
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
