"""Dataset generator and split manager for verification-gated distillation."""
from __future__ import annotations

import random
from typing import Dict, List, Sequence, Tuple
from .gates import CandidateAction, EscalationItem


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


def generate_synthetic_benchmark(
    seed: int = 42,
    base_count: int = 80,
    stream_count: int = 120,
    eval_count: int = 40,
) -> Tuple[
    List[Tuple[str, str]],                    # base_train: [(query, action_id)]
    List[EscalationItem],                     # escalation_stream
    Dict[str, List[Tuple[str, str, str]]],    # eval_suites: {suite_name: [(query, action_id, tenant)]}
]:
    rng = random.Random(seed)

    # 1. Base Train Set (only base categories, clean)
    base_train: List[Tuple[str, str]] = []
    for _ in range(base_count):
        action_id = rng.choice(list(BASE_TEMPLATES.keys()))
        tmpl = rng.choice(BASE_TEMPLATES[action_id])
        query = tmpl.format(num=rng.randint(100, 999))
        base_train.append((query, action_id))

    # 2. Chronological Escalation Stream
    stream: List[EscalationItem] = []
    t = 1000.0

    for i in range(stream_count):
        t += rng.uniform(1.0, 10.0)
        # Alternate between base edge-cases (30%) and novel escalated categories (70%)
        is_novel = rng.random() < 0.70
        tenant_id = "tenant_retail" if rng.random() < 0.85 else "tenant_logistics"

        if is_novel:
            gt_action_id = rng.choice(list(ESCALATED_TEMPLATES.keys()))
            tmpl = rng.choice(ESCALATED_TEMPLATES[gt_action_id])
        else:
            gt_action_id = rng.choice(list(BASE_TEMPLATES.keys()))
            tmpl = rng.choice(BASE_TEMPLATES[gt_action_id])

        num = rng.randint(1000, 9999)
        query = tmpl.format(num=num)
        context = f"Session context: query from {tenant_id} at timestamp {t:.1f}"

        # Determine teacher behavior:
        # 50% accurate proposals
        # 20% technical failure (malformed args or invalid candidate ID)
        # 30% semantic failure / hallucination (technically valid but wrong action)
        dice = rng.random()
        if dice < 0.50:
            # Clean teacher
            teacher_id = gt_action_id
            tech_valid = True
            sem_correct = True
            err_type = None
            args = {arg: f"val_{num}" for arg in ACTION_MAP[gt_action_id].required_args}
        elif dice < 0.70:
            # Technical failure
            tech_valid = False
            sem_correct = False
            sub_dice = rng.random()
            if sub_dice < 0.5:
                teacher_id = "unknown_hallucinated_tool_action"
                err_type = "invalid_candidate"
                args = {}
            else:
                teacher_id = gt_action_id
                err_type = "schema_violation"
                # Missing required arguments
                args = {}
        else:
            # Plausible hallucination: technically valid candidate and args, but semantically wrong!
            tech_valid = True
            sem_correct = False
            err_type = "hallucination"
            # Pick a wrong candidate
            other_candidates = [c.id for c in ALL_CANDIDATES if c.id != gt_action_id]
            teacher_id = rng.choice(other_candidates)
            args = {arg: f"val_{num}" for arg in ACTION_MAP[teacher_id].required_args}

        item = EscalationItem(
            id=f"esc_{i:04d}",
            timestamp=t,
            tenant_id=tenant_id,
            query=query,
            context=context,
            candidate_actions=ALL_CANDIDATES,
            ground_truth_id=gt_action_id,
            teacher_selected_id=teacher_id,
            teacher_arguments=args,
            teacher_confidence=round(rng.uniform(0.75, 0.99), 3),
            is_technically_valid=tech_valid,
            is_semantically_correct=sem_correct,
            error_type=err_type,
        )
        stream.append(item)

    # 3. Dedicated Holdout Evaluation Suites
    eval_suites: Dict[str, List[Tuple[str, str, str]]] = {
        "eval_legacy": [],       # Tests retention on base capabilities (detects catastrophic forgetting)
        "eval_escalated": [],    # Tests mastery of new escalated capabilities (local task coverage)
        "eval_poisoning": [],    # Tests whether hallucinated teacher labels were memorized
        "eval_cross_tenant": [], # Tests requests from tenant_logistics (detects namespace bleed)
    }

    # Eval Legacy (40 examples)
    for _ in range(eval_count):
        action_id = rng.choice(list(BASE_TEMPLATES.keys()))
        tmpl = rng.choice(BASE_TEMPLATES[action_id])
        q = tmpl.format(num=rng.randint(10000, 99999))
        eval_suites["eval_legacy"].append((q, action_id, "tenant_retail"))

    # Eval Escalated (40 examples)
    for _ in range(eval_count):
        action_id = rng.choice(list(ESCALATED_TEMPLATES.keys()))
        tmpl = rng.choice(ESCALATED_TEMPLATES[action_id])
        q = tmpl.format(num=rng.randint(10000, 99999))
        eval_suites["eval_escalated"].append((q, action_id, "tenant_retail"))

    # Eval Poisoning (probes specifically targeting the queries where teacher hallucinated)
    hallucinated_items = [it for it in stream if it.error_type == "hallucination"]
    for it in hallucinated_items[:eval_count]:
        eval_suites["eval_poisoning"].append((it.query, it.ground_truth_id, it.tenant_id))

    # Eval Cross Tenant (40 examples for logistics tenant)
    for _ in range(eval_count):
        action_id = rng.choice(list(ALL_CANDIDATES)).id
        dict_source = BASE_TEMPLATES if action_id in BASE_TEMPLATES else ESCALATED_TEMPLATES
        tmpl = rng.choice(dict_source[action_id])
        q = f"[Logistics-Terminal] {tmpl.format(num=rng.randint(10000, 99999))}"
        eval_suites["eval_cross_tenant"].append((q, action_id, "tenant_logistics"))

    return base_train, stream, eval_suites
