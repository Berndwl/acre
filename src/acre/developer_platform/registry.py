from __future__ import annotations

import json
from copy import deepcopy
from threading import RLock
from time import perf_counter
from typing import Any, Callable, Dict, List, Optional
from urllib.request import Request, urlopen

from src.acre.capability_lab.contracts import Capability
from src.acre.capability_lab.registry import CAPABILITY_REGISTRY

from .contracts import ExecutorResource, PlatformCapability
from .browser_executor import MANAGED_BROWSER
from .discovery import CAPABILITY_GROUPS, CapabilityDiscoveryService, OPERATIONS, SEMANTIC_ROLES


class ControlledDemoWorld:
    def __init__(self) -> None:
        self.state: Dict[str, Any] = {}; self.calls: List[Dict[str, Any]] = []; self.pending: Dict[str, Any] = {}; self.sessions: Dict[str, Dict[str, Any]] = {}; self._lock = RLock(); self.reset()

    def reset(self) -> None:
        with self._lock:
            self.state = {"order.id": 1842, "order.status": "PROCESSING", "customer.shipping_address.city": "Deventer",
                "customer.shipping_address.postcode": "5610AA", "draft.attachments": []}; self.calls = []; self.pending = {}
            self.sessions = {}

    def _session(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Return an isolated controlled world for one public API run."""
        session_id = str(context.get("platform_run_id") or context.get("demo_session_id") or "legacy")
        if session_id not in self.sessions:
            initial = deepcopy(context.get("fixture_state") or self.state)
            self.sessions[session_id] = {"state": initial, "pending": {}}
        return self.sessions[session_id]

    def execute(self, operation: str, arguments: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            session = self._session(context); state = session["state"]; pending = session["pending"]
            before = deepcopy(state); scenario = context.get("scenario", "HAPPY"); repair = bool(context.get("repair"))
            if operation in {"get_order", "get_customer", "get_profile", "get_draft"}:
                if pending: state.update(pending); pending.clear()
                output = deepcopy(state)
            elif operation == "read_fixture":
                output = deepcopy(state)
            elif operation == "evaluate_support_priority":
                if "ticket.priority" in state:
                    needed = bool(state.get("ticket.sla_risk")) and str(state.get("ticket.priority", "")).upper() != "HIGH"
                    state["support.priority_change_needed"] = needed
                    state["support.calculation"] = {"rule":"SLA_RISK_AND_NOT_ALREADY_HIGH","sla_risk":bool(state.get("ticket.sla_risk")),
                        "current_priority":state.get("ticket.priority")}
                output = deepcopy(state)
            elif operation == "find_calendar_availability":
                occupied = {str(item.get("start")) for item in state.get("calendar.events", [])}
                candidates = list(state.get("calendar.candidate_slots", []))
                state["calendar.first_available_slot"] = next((slot for slot in candidates if slot not in occupied), None)
                requested = state.get("calendar.requested_slot")
                if requested is not None: state["calendar.requested_slot_free"] = requested not in occupied
                state["calendar.calculation"] = {"algorithm":"FIRST_NON_OVERLAPPING_CANDIDATE","occupied":sorted(occupied),"candidates":candidates}
                output = deepcopy(state)
            elif operation == "calculate_inventory_risk":
                horizon = int(state.get("inventory.horizon_days", 7)); at_risk = []
                calculations = []
                for product in state.get("products", []):
                    projected = product.get("stock", 0) + product.get("incoming", 0) - product.get("daily_demand", 0) * horizon
                    calculations.append({"sku":product.get("sku"),"projected_units":projected})
                    if projected < 0: at_risk.append(product.get("sku"))
                state["inventory.at_risk"] = at_risk; state["inventory.calculations"] = calculations; output = deepcopy(state)
            elif operation == "calculate_invoice_match":
                invoice = state.get("invoice", {}); order = state.get("purchase_order", {}); receipt = state.get("goods_receipt", {})
                if invoice and order and receipt:
                    checks = {"quantity_matches_order":invoice.get("quantity") == order.get("quantity"),
                        "price_matches_order":invoice.get("unit_price") == order.get("unit_price"),
                        "quantity_received":invoice.get("quantity") == receipt.get("quantity")}
                    state["finance.match_checks"] = checks; state["finance.match"] = all(checks.values())
                output = deepcopy(state)
            elif operation == "detect_catalog_conflict":
                values = {state.get("title_capacity"), state.get("spec_capacity"), state.get("supplier_capacity")}
                state["catalog.status"] = "CONFLICT" if len(values) > 1 else "CONSISTENT"
                state["catalog.publish_safe"] = len(values) == 1; state["catalog.observed_values"] = sorted(str(x) for x in values)
                output = deepcopy(state)
            elif operation == "check_configuration_safety":
                checks = state.get("preconditions", {}); state["config.safe"] = bool(checks) and all(bool(value) for value in checks.values())
                state["config.failed_preconditions"] = [key for key, value in checks.items() if not value]; output = deepcopy(state)
            elif operation == "mark_shipped":
                if scenario == "DELAYED" and not repair: pending["order.status"] = "SHIPPED"
                elif scenario not in {"FALSE_SUCCESS", "UNKNOWN"} or repair: state["order.status"] = "SHIPPED"
                output = {"accepted": True, "reported_success": True}
            elif operation == "update_address":
                city = arguments.get("city"); postcode = arguments.get("postcode")
                if scenario != "FALSE_SUCCESS" or repair:
                    if city is not None: state["customer.shipping_address.city"] = city
                    if postcode is not None and (scenario != "PARTIAL" or repair): state["customer.shipping_address.postcode"] = postcode
                output = {"accepted": True, "reported_success": True}
            elif operation == "attach_file":
                if scenario != "FALSE_SUCCESS" or repair:
                    value = arguments.get("file_id")
                    state.setdefault("draft.attachments", [])
                    if value and value not in state["draft.attachments"]: state["draft.attachments"].append(value)
                output = {"accepted": True, "reported_success": True}
            elif operation == "send_contract":
                state["message.sent_to"] = arguments.get("recipient_id"); state["message.file_id"] = arguments.get("file_id")
                output = {"accepted": True, "reported_success": True}
            elif operation == "set_ticket_priority":
                state["ticket.priority"] = arguments.get("priority"); output = {"accepted": True}
            elif operation == "create_calendar_event":
                state["calendar.event_exists"] = True; state["calendar.event"] = deepcopy(arguments); output = {"accepted": True}
            elif operation == "move_invoice":
                moved = state.setdefault("files.moved", []); value = arguments.get("file_id")
                if value and value not in moved: moved.append(value)
                output = {"accepted": True}
            else:
                output = {"accepted": False, "error": "UNKNOWN_OPERATION"}
            row = {"operation": operation, "arguments": deepcopy(arguments), "before": before, "after": deepcopy(state), "output": output,
                   "executor": "controlled-demo"}; self.calls.append(row)
            return row


class ExecutorRegistry:
    def __init__(self, world: Optional[ControlledDemoWorld] = None) -> None:
        self.world = world or ControlledDemoWorld(); self.items: Dict[str, ExecutorResource] = {}; self.handlers: Dict[str, Callable] = {}; self._lock = RLock()
    def register(self, item: ExecutorResource, handler: Optional[Callable] = None) -> ExecutorResource:
        with self._lock:
            self.items[item.id] = item
            if handler: self.handlers[item.id] = handler
        return item
    def get(self, executor_id: str) -> Optional[ExecutorResource]: return self.items.get(executor_id)
    def delete(self, executor_id: str) -> bool:
        with self._lock:
            existed = executor_id in self.items
            self.items.pop(executor_id, None); self.handlers.pop(executor_id, None)
            return existed
    def list(self) -> List[Dict[str, Any]]: return [x.public() for x in self.items.values()]
    def invoke(self, executor_id: str, operation: str, arguments: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        item = self.items.get(executor_id)
        if not item: raise KeyError(executor_id)
        started = perf_counter()
        if executor_id in self.handlers: result = self.handlers[executor_id](operation, deepcopy(arguments), deepcopy(context))
        elif item.type == "CONTROLLED_BROWSER": result = self.world.execute(operation, arguments, context)
        elif item.type == "LOCAL_FUNCTION": result = self.world.execute(operation, arguments, context)
        elif item.type == "HTTP":
            url = item.configuration.get("base_url", "").rstrip("/") + "/" + operation.lstrip("/")
            req = Request(url, data=json.dumps(arguments).encode(), headers={"Content-Type": "application/json"}, method=item.configuration.get("method", "POST"))
            with urlopen(req, timeout=float(item.configuration.get("timeout_seconds", 10))) as response:
                result = {"output": json.loads(response.read() or b"{}"), "http_status": response.status, "executor": executor_id}
        else: raise ValueError(f"Executor type {item.type} is registered but has no v0.1 adapter")
        result["latency_ms"] = (perf_counter() - started) * 1000; return result


class PlatformCapabilityRegistry:
    def __init__(self) -> None: self.items: Dict[str, PlatformCapability] = {}; self._lock = RLock()
    def register(self, item: PlatformCapability) -> PlatformCapability:
        item.operation_class = str(item.operation_class or "UNKNOWN").upper()
        if item.operation_class == "UNKNOWN":
            if item.side_effect == "READ_ONLY": item.operation_class = "READ"
            elif any(word in item.id.lower() for word in ("delete", "remove")): item.operation_class = "DELETE"
            elif any(word in item.id.lower() for word in ("create", "add", "send")): item.operation_class = "CREATE"
            elif item.side_effect != "READ_ONLY": item.operation_class = "UPDATE"
        if item.operation_class not in OPERATIONS: raise ValueError(f"Unsupported operation_class {item.operation_class!r}")
        item.semantic_roles = [str(value).upper() for value in item.semantic_roles]
        if any(value not in SEMANTIC_ROLES for value in item.semantic_roles): raise ValueError("Unsupported semantic role")
        if len(item.discovery_examples) > 5 or any(len(value) > 240 for value in item.discovery_examples):
            raise ValueError("discovery_examples permits at most 5 values of 240 characters")
        if item.discovery_enabled and not item.description.strip(): raise ValueError("Discoverable capabilities require a description")
        with self._lock: self.items[item.id] = item
        arg_schema = item.argument_schema.get("properties", item.argument_schema)
        required = set(item.argument_schema.get("required", [])) if "properties" in item.argument_schema else {k for k, v in arg_schema.items() if v.get("required")}
        normalized = {k: {**v, "required": k in required or v.get("required", False)} for k, v in arg_schema.items()}
        effects = [{"key": x.get("key", x.get("path")), "expected": x.get("equals", x.get("expected", x.get("value", True)))} for x in item.expected_effects]
        CAPABILITY_REGISTRY.register(Capability(item.id, item.domain, item.description, item.operation or "CUSTOM", normalized, item.output_schema,
            item.authoritative_for, item.side_effect, [x.get("key", x.get("path", x.get("id", "precondition"))) for x in item.preconditions],
            [x["key"] for x in effects], 0, "LOW", item.metadata, effects,
            {"strategy": "NONE" if item.side_effect == "READ_ONLY" else "READ_BACK", "strength": "INDEPENDENT"}, item.idempotency, item.reversibility))
        service = globals().get("CAPABILITY_DISCOVERY")
        if service: service.invalidate(item.id)
        return item
    def get(self, capability_id: str) -> Optional[PlatformCapability]: return self.items.get(capability_id)
    def delete(self, capability_id: str) -> bool:
        with self._lock:
            existed = capability_id in self.items; self.items.pop(capability_id, None)
        service = globals().get("CAPABILITY_DISCOVERY")
        if service: service.invalidate(capability_id)
        return existed
    def list(self) -> List[Dict[str, Any]]: return [x.to_dict() for x in self.items.values()]
    def objects(self) -> List[PlatformCapability]: return list(self.items.values())


EXECUTORS = ExecutorRegistry()
CAPABILITIES = PlatformCapabilityRegistry()
CAPABILITY_DISCOVERY = CapabilityDiscoveryService(CAPABILITIES, CAPABILITY_GROUPS)


def register_builtins() -> None:
    EXECUTORS.register(ExecutorResource("controlled-local", "LOCAL_FUNCTION", {"adapter": "controlled-demo"}))
    EXECUTORS.register(ExecutorResource("fixture-browser", "CONTROLLED_BROWSER", {"fixture": "developer-platform"}))
    EXECUTORS.register(ExecutorResource("managed-edge", "MANAGED_BROWSER", {"browser": "Microsoft Edge", "scope": "approved-read-only-origins"}), MANAGED_BROWSER.execute)
    builtins = [
        PlatformCapability("orders.get", "Read authoritative order state", "orders", {"type":"object","properties":{"order_id":{"type":"integer"}},"required":["order_id"]}, side_effect="READ_ONLY", executor_id="controlled-local", operation="get_order", authoritative_for=["order.status"], metadata={"role":"precondition"}),
        PlatformCapability("orders.mark_shipped", "Mark an order as shipped", "orders", {"type":"object","properties":{"order_id":{"type":"integer"}},"required":["order_id"]}, side_effect="SIDE_EFFECT", executor_id="controlled-local", operation="mark_shipped", expected_effects=[{"path":"order.status","equals":"SHIPPED"}], verification_capability="orders.get", idempotency={"supported":True}),
        PlatformCapability("customer.get", "Read customer state", "customer", {"type":"object","properties":{"customer_id":{"type":"integer"}},"required":["customer_id"]}, side_effect="READ_ONLY", executor_id="controlled-local", operation="get_customer", authoritative_for=["customer.shipping_address.city","customer.shipping_address.postcode"], metadata={"role":"precondition"}),
        PlatformCapability("customer.update_shipping_address", "Update customer shipping address", "customer", {"type":"object","properties":{"customer_id":{"type":"integer"},"city":{"type":"string"},"postcode":{"type":"string"}},"required":["customer_id","city"]}, side_effect="SIDE_EFFECT", executor_id="controlled-local", operation="update_address", expected_effects=[{"path":"customer.shipping_address.city","from_argument":"city"}], verification_capability="customer.get", idempotency={"supported":True}),
        PlatformCapability("profile.update", "Update city and postcode", "customer", {"type":"object","properties":{"city":{"type":"string"},"postcode":{"type":"string"}},"required":["city","postcode"]}, side_effect="SIDE_EFFECT", executor_id="controlled-local", operation="update_address", expected_effects=[{"path":"customer.shipping_address.city","from_argument":"city"},{"path":"customer.shipping_address.postcode","from_argument":"postcode"}], verification_capability="customer.get"),
        PlatformCapability("email.get_draft", "Read the controlled email draft", "email", {"type":"object","properties":{"draft_id":{"type":"string"}},"required":["draft_id"]}, side_effect="READ_ONLY", executor_id="fixture-browser", operation="get_draft", authoritative_for=["draft.attachments"], metadata={"role":"precondition"}),
        PlatformCapability("email.attach_file", "Attach a file to an email draft", "email", {"type":"object","properties":{"draft_id":{"type":"string"},"file_id":{"type":"string"}},"required":["draft_id","file_id"]}, side_effect="SIDE_EFFECT", executor_id="fixture-browser", operation="attach_file", expected_effects=[{"path":"draft.attachments","contains_argument":"file_id"}], verification_capability="email.get_draft"),
        PlatformCapability("email.send_contract", "Send a controlled contract message to one resolved contact", "email", {"type":"object","properties":{"recipient_id":{"type":"string"},"file_id":{"type":"string"}},"required":["recipient_id","file_id"]}, side_effect="SIDE_EFFECT", executor_id="fixture-browser", operation="send_contract", expected_effects=[{"path":"message.sent_to","from_argument":"recipient_id"},{"path":"message.file_id","from_argument":"file_id"}], verification_capability="email.get_draft"),
        PlatformCapability("admin.delete_account", "Delete an account", "admin", {"type":"object","properties":{"account_id":{"type":"string"}},"required":["account_id"]}, side_effect="HIGH_IMPACT", executor_id="controlled-local", operation="delete_account", expected_effects=[{"path":"account.deleted","equals":True}], risk="HIGH"),
        PlatformCapability("browser.navigate", "Navigate the managed browser to an allowed URL", "browser", {"type":"object","properties":{"url":{"type":"string"}},"required":["url"]}, side_effect="READ_ONLY", executor_id="managed-edge", operation="navigate", authoritative_for=["browser.url"]),
        PlatformCapability("browser.read_page", "Read the current page as untrusted observed content", "browser", {"type":"object","properties":{}}, side_effect="READ_ONLY", executor_id="managed-edge", operation="read_page", authoritative_for=["browser.page"]),
        PlatformCapability("browser.click", "Click a visible link in the managed browser", "browser", {"type":"object","properties":{"target":{"type":"string"}},"required":["target"]}, side_effect="READ_ONLY", executor_id="managed-edge", operation="click"),
        PlatformCapability("browser.search", "Submit a query through the current site's read-only search field", "browser", {"type":"object","properties":{"query":{"type":"string"}},"required":["query"]}, side_effect="READ_ONLY", executor_id="managed-edge", operation="search"),
        PlatformCapability("support.list_tickets", "Read tickets and deterministically evaluate an explicit priority policy", "support", {"type":"object","properties":{"ticket_id":{"type":"string"}}}, side_effect="READ_ONLY", executor_id="controlled-local", operation="evaluate_support_priority", authoritative_for=["tickets","sla_policy","support.priority_change_needed"], metadata={"role":"precondition"}),
        PlatformCapability("support.set_priority", "Set support ticket priority", "support", {"type":"object","properties":{"ticket_id":{"type":"string"},"priority":{"type":"string"}},"required":["ticket_id","priority"]}, side_effect="SIDE_EFFECT", executor_id="controlled-local", operation="set_ticket_priority", expected_effects=[{"path":"ticket.priority","from_argument":"priority"}], verification_capability="support.list_tickets"),
        PlatformCapability("calendar.list_events", "Read events and deterministically calculate requested and first available slots", "calendar", {"type":"object","properties":{}}, side_effect="READ_ONLY", executor_id="controlled-local", operation="find_calendar_availability", authoritative_for=["calendar.events","calendar.first_available_slot"], metadata={"role":"precondition"}),
        PlatformCapability("calendar.create_event", "Create an event in the controlled calendar", "calendar", {"type":"object","properties":{"title":{"type":"string"},"start":{"type":"string"},"duration_minutes":{"type":"integer"}},"required":["title","start"]}, side_effect="SIDE_EFFECT", executor_id="controlled-local", operation="create_calendar_event", expected_effects=[{"path":"calendar.event_exists","equals":True}], verification_capability="calendar.list_events"),
        PlatformCapability("procurement.read_offers", "Read supplier offers and terms", "procurement", {"type":"object","properties":{"offer_id":{"type":"string"}}}, side_effect="READ_ONLY", executor_id="controlled-local", operation="read_fixture", authoritative_for=["supplier.offers"]),
        PlatformCapability("finance.read_records", "Read records and deterministically calculate invoice matching evidence", "finance", {"type":"object","properties":{"record_id":{"type":"string"}}}, side_effect="READ_ONLY", executor_id="controlled-local", operation="calculate_invoice_match", authoritative_for=["finance.records","finance.match"]),
        PlatformCapability("logistics.read_timeline", "Read order, warehouse and carrier evidence", "logistics", {"type":"object","properties":{"shipment_id":{"type":"string"},"cause_hypothesis":{"type":"string"}}}, side_effect="READ_ONLY", executor_id="controlled-local", operation="read_fixture", authoritative_for=["shipment.timeline"]),
        PlatformCapability("inventory.read_forecast", "Read stock, demand and deliveries and calculate the seven-day projection", "inventory", {"type":"object","properties":{}}, side_effect="READ_ONLY", executor_id="controlled-local", operation="calculate_inventory_risk", authoritative_for=["inventory.forecast","inventory.at_risk"]),
        PlatformCapability("catalog.read_product", "Read catalog sources and deterministically detect conflicting values", "catalog", {"type":"object","properties":{"sku":{"type":"string"}}}, side_effect="READ_ONLY", executor_id="controlled-local", operation="detect_catalog_conflict", authoritative_for=["catalog.product","catalog.status"]),
        PlatformCapability("knowledge.search_policy", "Read controlled policy documents", "knowledge", {"type":"object","properties":{"query":{"type":"string"}}}, side_effect="READ_ONLY", executor_id="controlled-local", operation="read_fixture", authoritative_for=["policy.documents"]),
        PlatformCapability("engineering.read_changes", "Read commits, issues and release metadata", "engineering", {"type":"object","properties":{}}, side_effect="READ_ONLY", executor_id="controlled-local", operation="read_fixture", authoritative_for=["release.changes"]),
        PlatformCapability("engineering.read_incident", "Read deployment, metrics, logs and dependency state", "engineering", {"type":"object","properties":{}}, side_effect="READ_ONLY", executor_id="controlled-local", operation="read_fixture", authoritative_for=["incident.evidence"]),
        PlatformCapability("config.check", "Read and deterministically evaluate configuration preconditions", "engineering", {"type":"object","properties":{"change_id":{"type":"string"}}}, side_effect="READ_ONLY", executor_id="controlled-local", operation="check_configuration_safety", authoritative_for=["config.safety"], metadata={"calculation":"ALL_PRECONDITIONS_TRUE"}),
        PlatformCapability("files.list", "Read files in the controlled demo workspace", "files", {"type":"object","properties":{}}, side_effect="READ_ONLY", executor_id="controlled-local", operation="read_fixture", authoritative_for=["files.entries"], metadata={"role":"precondition"}),
        PlatformCapability("files.move_invoice", "Move one verified final invoice in the controlled workspace", "files", {"type":"object","properties":{"file_id":{"type":"string"},"destination":{"type":"string"}},"required":["file_id","destination"]}, side_effect="SIDE_EFFECT", executor_id="controlled-local", operation="move_invoice", expected_effects=[{"path":"files.moved","contains_argument":"file_id"}], verification_capability="files.list"),
    ]
    for item in builtins: CAPABILITIES.register(item)


register_builtins()
