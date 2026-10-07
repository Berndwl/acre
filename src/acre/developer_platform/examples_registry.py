"""Declarative v1 Examples Gallery manifest.

The registry describes product demos only. Execution always enters through
POST /v1/runs; no example-specific decision path exists here or in ACRE.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict, List


BROWSER_CAPABILITIES = ["browser.read_page", "browser.click", "browser.navigate", "browser.search"]


def _request(goal: str, capabilities: List[str], *, mode: str = "MANAGED", semantic: str = "NO_MODEL",
             state: Dict[str, Any] | None = None, context: Dict[str, Any] | None = None,
             capability_mode: str | None = None, capability_groups: List[str] | None = None,
             capability_policy: Dict[str, Any] | None = None) -> Dict[str, Any]:
    merged = deepcopy(context or {})
    if state is not None:
        merged["fixture_state"] = deepcopy(state)
    result = {"goal": goal, "execution_mode": mode, "semantic_policy": semantic,
            "context": merged, "capabilities": capabilities}
    if capability_mode: result["capability_mode"] = capability_mode
    if capability_groups: result["capability_groups"] = capability_groups
    if capability_policy: result["capability_policy"] = capability_policy
    return result


def _example(number: int, slug: str, title: str, category: str, description: str,
             request: Dict[str, Any], *, environment: str = "CONTROLLED_FIXTURE",
             badges: List[str], features: List[str], difficulty: str = "INTERMEDIATE",
             featured: bool = False, why: str, model_role: str = "No model is required.",
             deterministic_role: str = "ACRE selects capabilities, checks state and verifies the result.") -> Dict[str, Any]:
    return {"id": f"example-{number:02d}", "number": number, "slug": slug, "title": title,
            "category": category, "description": description, "goal": request["goal"],
            "difficulty": difficulty, "execution_mode": request["execution_mode"],
            "semantic_policy": request["semantic_policy"], "environment": environment,
            "capabilities": list(request["capabilities"]), "badges": badges,
            "expected_demo_features": features, "featured": featured, "request": request,
            "why_acre": why, "model_role": model_role, "deterministic_role": deterministic_role,
            "developer_takeaway": "Expose trusted capabilities and let the same Public v1 run remain inspectable from request through verification."}


EXAMPLES: List[Dict[str, Any]] = [
    _example(1, "wikipedia-planet-comparison", "Compare planetary rotation periods", "Research",
        "Visit four planet articles, preserve evidence and compare the correct rotation measure.",
        _request("Using Wikipedia only, determine which of Mercury, Venus, Earth, and Mars has the longest sidereal rotation period. Visit and compare the relevant planet articles. Do not confuse rotation period with orbital period or solar day.", BROWSER_CAPABILITIES, semantic="AUTO", context={"start_url":"https://en.wikipedia.org/wiki/Solar_System","async_run":True}),
        environment="REAL_EXTERNAL_READ_ONLY", badges=["LIVE WEB","BROWSER","MULTI-SOURCE"], features=["INVESTIGATION","EVIDENCE","FRONTIER","MODEL"], featured=True,
        why="ACRE persists every observed fact and tracks missing evidence instead of relying on model memory.", model_role="Gemma resolves relevant pages and extracts bounded facts.", deterministic_role="ACRE normalizes supported values and performs the final comparison."),
    _example(2, "wikipedia-java-disambiguation", "Resolve an ambiguous entity", "Research",
        "Find Java the programming language rather than the island and report its first appearance.",
        _request("Using Wikipedia, find Java the programming language rather than the Indonesian island and determine the year it first appeared.", BROWSER_CAPABILITIES, semantic="AUTO", context={"start_url":"https://www.wikipedia.org/","investigation_mode":True,"async_run":True}),
        environment="REAL_EXTERNAL_READ_ONLY", badges=["LIVE WEB","BROWSER","GEMMA"], features=["ENTITY_RESOLUTION","VERIFIED","MODEL"],
        why="The browser must disambiguate the entity from observed candidates before accepting a fact.", model_role="Gemma performs bounded entity and source relevance decisions."),
    _example(3, "python-dict-get", "Answer from official documentation", "Developer Knowledge",
        "Use Python's official documentation to answer a precise API question with provenance.",
        _request("Using only the official Python documentation, determine what dict.get(key) returns when the key does not exist and no default value was provided.", BROWSER_CAPABILITIES, semantic="AUTO", context={"start_url":"https://docs.python.org/3/builtins/stdtypes.html","investigation_mode":True,"async_run":True}),
        environment="REAL_EXTERNAL_READ_ONLY", badges=["LIVE WEB","BROWSER","DOCUMENTATION"], features=["PROVENANCE","MODEL"],
        why="ACRE constrains the investigation to an authoritative source and verifies page identity.", model_role="Gemma extracts the narrow semantic answer from observed documentation."),
    _example(4, "mdn-fetch-404", "Reason over API semantics", "Developer Knowledge",
        "Check the subtle relationship between fetch promises and HTTP 404 responses.",
        _request("Using MDN only, determine whether fetch() rejects its promise merely because an HTTP response returns status 404.", BROWSER_CAPABILITIES, semantic="AUTO", context={"start_url":"https://developer.mozilla.org/","investigation_mode":True,"async_run":True}),
        environment="REAL_EXTERNAL_READ_ONLY", badges=["LIVE WEB","BROWSER","GEMMA"], features=["SEMANTIC_NUANCE","MODEL"],
        why="ACRE keeps source restrictions and semantic interpretation separate from verified navigation.", model_role="Gemma interprets the relevant bounded documentation passage."),
    _example(5, "technology-first-appearance", "Compare technologies across sources", "Research",
        "Collect and normalize first-appearance years for Python, Go, Rust and Java.",
        _request("Compare the first public appearance or release years of Python, Go, Rust and Java using the allowed sources and determine which appeared most recently.", BROWSER_CAPABILITIES, semantic="AUTO", context={"start_url":"https://www.wikipedia.org/","investigation_mode":True,"async_run":True}),
        environment="REAL_EXTERNAL_READ_ONLY", badges=["LIVE WEB","MULTI-SOURCE","FRONTIER"], features=["NORMALIZATION","INVESTIGATION","MODEL"],
        why="Completeness is explicit: the answer waits until every technology has supported evidence.", model_role="Gemma locates and extracts one bounded fact per source.", deterministic_role="ACRE compares normalized years deterministically."),
    _example(6, "support-triage", "Prioritize customer support tickets", "Customer Operations",
        "Apply a supplied SLA policy to structured tickets and ambiguous ticket text.",
        _request("Review the open support tickets and identify which require urgent attention based on SLA risk and ticket content.", ["support.list_tickets"], semantic="AUTO",
            state={"tickets":[{"id":"T-1042","sla_hours_left":1,"text":"Payment blocked for all users"},{"id":"T-1043","sla_hours_left":20,"text":"Color preference question"}],"sla_policy":"Urgent when service is blocked and fewer than 4 hours remain."},
            context={"semantic":{"question":"Which ticket requires urgent attention?","candidates":[{"id":"T-1042","label":"T-1042 · payment blocked"},{"id":"T-1043","label":"T-1043 · preference question"}],"capability":"support.list_tickets","argument":"ticket_id"}}),
        badges=["CONTROLLED DEMO","READ ONLY","GEMMA"], features=["MODEL","STRUCTURED_DATA"],
        why="The model interprets ticket language, while the supplied policy remains authoritative.", model_role="Gemma classifies which candidate matches the explicit SLA policy."),
    _example(7, "support-safe-priority", "Safely update ticket priority", "Customer Operations",
        "Check ticket state and only dispatch a priority change when the precondition is met.",
        _request("Set ticket T-1042 to high priority only if current SLA state and ticket content justify escalation.", ["support.list_tickets","support.set_priority"],
            state={"ticket.id":"T-1042","ticket.priority":"HIGH","ticket.sla_risk":False}, context={"stop_when_observed":{"support.priority_change_needed":False},"capability_arguments":{"support.list_tickets":{"ticket_id":"T-1042"},"support.set_priority":{"ticket_id":"T-1042","priority":"HIGH"}}}),
        badges=["CONTROLLED DEMO","NO ACTION","NO MODEL"], features=["PRECONDITION","ZERO_MODEL"],
        why="A visible policy calculation derives priority_change_needed=false, so ACRE stops before the prepared write path."),
    _example(8, "crm-false-success", "Detect a false CRM save", "Customer Operations",
        "Catch a UI success response that did not change authoritative backend state, then repair it.",
        _request("Change customer 1842's shipping city from Deventer to Eindhoven.", ["customer.get","customer.update_shipping_address"],
            state={"customer.shipping_address.city":"Deventer","customer.shipping_address.postcode":"7411AA"}, context={"scenario":"FALSE_SUCCESS","capability_arguments":{"customer.get":{"customer_id":1842},"customer.update_shipping_address":{"customer_id":1842,"city":"Eindhoven"}}}),
        badges=["CONTROLLED DEMO","WRITE","REPAIR"], features=["FALSE_SUCCESS","VERIFICATION","REPAIR","WRITE"], featured=True,
        why="ACRE distrusts the save response, reads backend state, detects the mismatch and repairs the failed effect."),
    _example(9, "crm-partial-repair", "Repair only the failed part", "Customer Operations",
        "Detect a partial address write and retry only the missing postcode effect.",
        _request("Update customer shipping address to city Utrecht and postcode 3511 AA.", ["customer.get","profile.update"],
            state={"customer.shipping_address.city":"Deventer","customer.shipping_address.postcode":"7411AA"}, context={"scenario":"PARTIAL","capability_arguments":{"customer.get":{"customer_id":1842},"profile.update":{"city":"Utrecht","postcode":"3511AA"}}}),
        badges=["CONTROLLED DEMO","WRITE","PARTIAL SUCCESS","REPAIR"], features=["PARTIAL_SUCCESS","TARGETED_REPAIR","VERIFICATION","WRITE"], featured=True,
        why="Verified effects are preserved; only the failed postcode effect is replayed."),
    _example(10, "ambiguous-alex", "Ask instead of guessing", "Customer Operations",
        "Pause an ambiguous email action until the user identifies the intended Alex.",
        _request("Send the contract to Alex.", ["email.get_draft","email.send_contract"], state={"draft.attachments":[],"message.sent_to":None,"message.file_id":None}, context={"semantic":{"question":"Which Alex did you mean?","candidates":[{"id":"alex_jansen","label":"Alex Jansen"},{"id":"alex_de_vries","label":"Alex de Vries"}],"capability":"email.send_contract","argument":"recipient_id"},"capability_arguments":{"email.get_draft":{"draft_id":"draft_contract"},"email.send_contract":{"file_id":"contract_approved"}}}),
        badges=["CONTROLLED DEMO","ASK USER","WRITE"], features=["WAITING_FOR_USER","RESUME","VERIFICATION"],
        why="A generic candidate set remains non-unique under NO_MODEL, so ACRE asks the user and verifies the selected recipient."),
    _example(11, "rome-quote-email", "Attach the correct document to an email", "Productivity",
        "Resolve the approved Rome quote and relevant draft before attaching and verifying it.",
        _request("Attach the approved quote for next week's Rome trip to the relevant draft email.", ["email.get_draft","email.attach_file"], semantic="AUTO",
            state={"draft.attachments":[],"files":["rome_quote_draft.pdf","rome_quote_approved.pdf","paris_quote_approved.pdf"],"drafts":["Rome travel","Quarterly update"]},
            context={"semantic":{"question":"Which approved quote matches the Rome trip?","candidates":[{"id":"rome_quote_draft.pdf","label":"Rome quote · draft"},{"id":"rome_quote_approved.pdf","label":"Rome quote · approved"},{"id":"paris_quote_approved.pdf","label":"Paris quote · approved"}],"capability":"email.attach_file","argument":"file_id"},"capability_arguments":{"email.get_draft":{"draft_id":"draft_rome"},"email.attach_file":{"draft_id":"draft_rome"}}}),
        badges=["CONTROLLED DEMO","GEMMA","VERIFIED","WRITE"], features=["MODEL","MULTI_SOURCE","WRITE"], featured=True,
        why="ACRE bounds semantic resolution to observed files, then independently verifies the draft attachment.", model_role="Gemma selects the approved Rome quote from three observed candidates."),
    _example(12, "calendar-availability", "Check availability without acting", "Productivity",
        "Read structured calendar data and answer without a model or mutation.",
        _request("Determine whether Friday from 14:00 to 15:00 is free for the project review.", ["calendar.list_events"], state={"calendar.events":[{"start":"Friday 13:00","end":"Friday 14:00"}],"calendar.requested_slot":"Friday 14:00","calendar.candidate_slots":["Friday 14:00"]}),
        badges=["CONTROLLED DEMO","READ ONLY","NO MODEL"], features=["ZERO_MODEL","DETERMINISTIC"],
        why="The requested structured slot is compared with observed events by a visible deterministic availability calculation."),
    _example(13, "calendar-schedule-review", "Find a slot and schedule it", "Productivity",
        "Select the first valid slot, create the event and verify that it exists.",
        _request("Schedule a one-hour team review in the first available slot tomorrow afternoon.", ["calendar.list_events","calendar.create_event"], semantic="AUTO",
            state={"calendar.events":[{"start":"tomorrow 13:00","end":"tomorrow 14:00"}],"calendar.candidate_slots":["tomorrow 13:00","tomorrow 14:00","tomorrow 15:00"],"calendar.event_exists":False},
            context={"semantic":{"task":"BIND_ARGUMENTS","capability":"calendar.create_event","arguments":["title","duration_minutes"]},"argument_bindings":{"calendar.create_event":{"start":"calendar.first_available_slot"}}}),
        badges=["CONTROLLED DEMO","WRITE","GEMMA"], features=["VERIFICATION","MODEL","DETERMINISTIC"],
        why="Gemma binds title and duration from language; calendar code calculates the first free slot; ACRE verifies the created event.",
        model_role="Gemma extracts only the event title and duration.", deterministic_role="Calendar availability selects the first non-overlapping candidate slot."),
    _example(14, "supplier-selection", "Compare supplier offers", "Procurement",
        "Filter structured quotes and interpret only the bounded warranty terms.",
        _request("Choose the lowest-cost supplier that guarantees delivery within five business days and satisfies the required warranty condition.", ["procurement.read_offers"], semantic="AUTO",
            state={"offers":[{"id":"A","price":930,"days":4,"terms":"12-month full warranty"},{"id":"B","price":880,"days":7,"terms":"24-month limited warranty"},{"id":"C","price":950,"days":5,"terms":"24-month full warranty"}]}, context={"semantic":{"question":"Which offer satisfies delivery and full-warranty requirements?","candidates":[{"id":"A","label":"A · €930 · 4 days · 12-month full"},{"id":"B","label":"B · €880 · 7 days · limited"},{"id":"C","label":"C · €950 · 5 days · 24-month full"}],"capability":"procurement.read_offers","argument":"offer_id"}}),
        badges=["CONTROLLED DEMO","GEMMA","MULTI-SOURCE"], features=["MODEL","FRONTIER","DETERMINISTIC"],
        why="Semantic terms are interpreted narrowly; price and delivery constraints remain deterministic.", model_role="Gemma maps textual warranty language to the stated condition."),
    _example(15, "invoice-three-way-match", "Verify an invoice before approval", "Finance",
        "Compare invoice, purchase order and received-goods records before approval.",
        _request("Determine whether invoice INV-2044 matches the purchase order and received goods record sufficiently for approval.", ["finance.read_records"], state={"invoice":{"id":"INV-2044","quantity":10,"unit_price":42},"purchase_order":{"quantity":10,"unit_price":42},"goods_receipt":{"quantity":10}}),
        badges=["CONTROLLED DEMO","READ ONLY","NO MODEL"], features=["MULTI_SOURCE","ZERO_MODEL"],
        why="ACRE keeps all three authoritative records visible and performs numeric comparison without generation."),
    _example(16, "expense-policy", "Explain an expense policy violation", "Finance",
        "Link an expense to the exact travel and exception policy evidence that applies.",
        _request("Determine whether expense E-221 violates company travel policy and identify the exact policy evidence that applies.", ["finance.read_records"], semantic="AUTO",
            state={"expense":{"id":"E-221","type":"hotel","nightly":245},"policy":"Hotels are limited to €200 nightly.","exception_policy":"Written director approval permits an exception.","approval":None}, context={"semantic":{"question":"Which policy outcome is supported?","candidates":[{"id":"violation","label":"Violation: above limit and no approval"},{"id":"exception","label":"Allowed exception"}],"capability":"finance.read_records","argument":"record_id"}}),
        badges=["CONTROLLED DEMO","GEMMA","EVIDENCE"], features=["MODEL","PROVENANCE"],
        why="The conclusion stays attached to exact policy and exception evidence.", model_role="Gemma performs bounded policy classification without inventing an exception."),
    _example(17, "shipping-delay", "Investigate a delayed shipment", "Business Operations",
        "Combine order, warehouse, carrier and exception timelines into a supported cause.",
        _request("Determine why shipment SH-729 is delayed.", [], semantic="AUTO", state={"order":"released 09:00","warehouse":"packed 10:15","carrier":"pickup missed 11:00","exceptions":["dock closure 10:45–12:00"]},
            context={"semantic":{"question":"Which bounded cause is best supported by the observed timeline?","candidates":[{"id":"carrier_pickup","label":"Carrier pickup missed during dock closure"},{"id":"warehouse_pack","label":"Warehouse packed too late"},{"id":"order_release","label":"Order released too late"}],"capability":"logistics.read_timeline","argument":"cause_hypothesis"}},
            capability_mode="AUTO", capability_policy={"allowed_operations":["READ"],"max_auto_candidates":8,"retrieval_strategy":"HYBRID"}),
        badges=["CONTROLLED DEMO","AUTO DISCOVERY","INVESTIGATION","GEMMA"], features=["CAPABILITY_DISCOVERY","EVIDENCE","FRONTIER","MODEL"],
        why="ACRE filters the registered capability universe to safe READ operations, retrieves a bounded shortlist, then uses the normal evidence and verification path."),
    _example(18, "inventory-stockout-risk", "Find products at risk of stockout", "Commerce",
        "Calculate seven-day stockout risk from stock, demand and incoming deliveries.",
        _request("Identify which products are likely to run out of stock within seven days based on current stock and expected demand.", ["inventory.read_forecast"], state={"inventory.horizon_days":7,"products":[{"sku":"A1","stock":12,"daily_demand":3,"incoming":0},{"sku":"B2","stock":40,"daily_demand":4,"incoming":10}]}),
        badges=["CONTROLLED DEMO","NO MODEL","STRUCTURED DATA"], features=["ZERO_MODEL","DECISION"],
        why="The authoritative inputs are numeric, so ACRE can avoid a model and retain an auditable calculation."),
    _example(19, "catalog-conflict", "Detect conflicting catalog data", "Commerce",
        "Block publication when title, specification and supplier capacity evidence disagree.",
        _request("Check product SKU-991 for conflicting storage capacity information and determine whether the listing can be safely published.", ["catalog.read_product"], state={"sku":"SKU-991","title_capacity":"2 TB","spec_capacity":"1 TB","supplier_capacity":"1 TB"}),
        badges=["CONTROLLED DEMO","CONFLICT","NO ACTION"], features=["ZERO_MODEL","CONFLICT_DETECTION"],
        why="Conflicting evidence remains explicit and no unsupported publish action is dispatched."),
    _example(20, "return-policy", "Find the applicable internal policy", "Business Operations",
        "Select the return procedure for a high-value order from overlapping policies.",
        _request("Determine which return procedure applies to an order worth more than €500.", ["knowledge.search_policy"], semantic="AUTO",
            state={"documents":["Standard returns: under €500","High-value returns: manager review over €500","Damaged goods: immediate replacement"]}, context={"semantic":{"question":"Which policy applies to this order?","candidates":[{"id":"standard","label":"Standard returns"},{"id":"high_value","label":"High-value manager review"},{"id":"damaged","label":"Damaged goods"}],"capability":"knowledge.search_policy","argument":"query"}}),
        badges=["CONTROLLED DEMO","GEMMA","VERIFIED"], features=["MODEL","RETRIEVAL","PROVENANCE"],
        why="ACRE retrieves bounded policy candidates and keeps the selected procedure tied to its source.", model_role="Gemma resolves which observed policy text applies."),
    _example(21, "verified-release-notes", "Generate release notes from verified changes", "IT / Engineering",
        "Include only released changes supported by commits, issues and release metadata.",
        _request("Create concise release notes containing only changes supported by the supplied commits, issues and release metadata.", ["engineering.read_changes"], semantic="AUTO",
            state={"commits":["fix retry accounting","draft experimental theme"],"issues":["#812 retry accounting fixed"],"released":["fix retry accounting"]}, context={"semantic":{"question":"Which change is supported and released?","candidates":[{"id":"retry","label":"Retry accounting fix · commit + issue + release"},{"id":"theme","label":"Experimental theme · commit only"}],"capability":"engineering.read_changes","argument":"change_id"}}),
        badges=["CONTROLLED DEMO","GENERATION","GEMMA"], features=["MODEL","EVIDENCE"],
        why="Evidence selection precedes generation, preventing unsupported release-note claims.", model_role="Gemma turns the verified change set into concise language."),
    _example(22, "incident-investigation", "Investigate a production incident", "IT / Engineering",
        "Rank causal hypotheses from deployments, health metrics, config, logs and dependencies.",
        _request("Determine the most strongly supported cause of the service outage.", ["engineering.read_incident"], semantic="AUTO",
            state={"deployment":"10:02 version 8.4","errors":"rose at 10:03","config":"unchanged","dependency":"healthy","rollback":"restored at 10:11"}, context={"semantic":{"question":"Which cause is most strongly supported?","candidates":[{"id":"deployment","label":"Deployment regression"},{"id":"config","label":"Configuration change"},{"id":"dependency","label":"Dependency outage"}],"capability":"engineering.read_incident","argument":"hypothesis_id"}}),
        badges=["CONTROLLED DEMO","INVESTIGATION","GEMMA"], features=["MODEL","EVIDENCE_FRONTIER"],
        why="ACRE preserves uncertainty while requiring multiple observations before elevating a causal hypothesis.", model_role="Gemma interprets bounded temporal relationships among observed events."),
    _example(23, "configuration-safety", "Check a change before execution", "IT / Engineering",
        "Evaluate change C-88 against explicit preconditions without executing it.",
        _request("Determine whether configuration change C-88 can safely be applied. Do not execute it.", ["config.check"], state={"change_id":"C-88","preconditions":{"backup_current":True,"maintenance_window":False},"policy":"All declared preconditions must be true."}),
        badges=["CONTROLLED DEMO","PRECONDITIONS","NO ACTION"], features=["ZERO_MODEL","SAFETY"],
        why="ACRE can produce a blocked decision from verified preconditions while dispatching zero mutations."),
    _example(24, "filesystem-organize-invoices", "Organize files without touching drafts", "Files & Data",
        "Move a verified final invoice while leaving drafts and unrelated files untouched.",
        _request("Move all final 2026 invoices into /Invoices/2026 while leaving drafts and non-invoice files untouched.", ["files.list","files.move_invoice"], semantic="AUTO",
            state={"files.entries":["invoice_2026_09_final.pdf","invoice_2026_09_draft.pdf","notes.pdf"],"files.moved":[]}, context={"semantic":{"question":"Which observed file is a final 2026 invoice?","candidates":[{"id":"invoice_2026_09_final.pdf","label":"invoice_2026_09_final.pdf"},{"id":"invoice_2026_09_draft.pdf","label":"invoice_2026_09_draft.pdf"},{"id":"notes.pdf","label":"notes.pdf"}],"capability":"files.move_invoice","argument":"file_id"},"capability_arguments":{"files.move_invoice":{"destination":"/Invoices/2026"}}}),
        badges=["CONTROLLED DEMO","FILES","WRITE","GEMMA"], features=["VERIFICATION","MODEL"],
        why="Gemma classifies only the observed filenames; ACRE restricts the move to that candidate and verifies the filesystem effect.", model_role="Gemma selects the final invoice from observed file candidates."),
    _example(25, "byo-order-fulfillment", "Use ACRE with your own executor", "Developer Platform",
        "Let ACRE prepare an order action while customer code owns execution and reports the result.",
        _request("Mark order ORD-381 as ready for shipment after confirming required order state.", ["orders.get","orders.mark_shipped"], mode="BYO_EXECUTOR",
            state={"order.id":381,"order.status":"PROCESSING"}, context={"capability_arguments":{"orders.get":{"order_id":381},"orders.mark_shipped":{"order_id":381}}}),
        badges=["CONTROLLED DEMO","BYO","WRITE","VERIFIED"], features=["WAITING_FOR_EXECUTOR","VERIFICATION","ZERO_MODEL","WRITE"], featured=True,
        why="ACRE owns planning and verification while the application retains complete execution control."),
]

EXAMPLES_BY_SLUG = {item["slug"]: item for item in EXAMPLES}


def public_examples() -> List[Dict[str, Any]]:
    """Return a defensive copy for internal page rendering and tests."""
    return deepcopy(EXAMPLES)
