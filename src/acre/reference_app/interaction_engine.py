"""Interactive State & Action Dispatcher for ACRE Generative UI (v7.0-GA).

Implements the standard interaction event contract:
{
  "componentId": str,
  "action": str,
  "payload": dict
}

Handles:
- Component-local state transformations (checking tasks, advancing wizards, toggling tabs/accordions, cart updates, sorting tables)
- Conversational scene updates using IncrementalGraphPatcher
- Component swapping, reordering, and removal while preserving stable identities
"""

from __future__ import annotations

import copy
import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from acre.advanced_ui.scene_graph import SceneEdge, SceneGraph, SceneNode
from acre.reference_app.component_registry import UNIVERSAL_COMPONENT_REGISTRY
from acre.reference_app.universal_grounder import GroundedSceneResult, UNIVERSAL_GROUNDER
from acre.structured_semantics.action_guardrail import StructuredActionGuardrail
from acre.structured_semantics.canonical_graph import ActionPolarity, CanonicalSemanticGraph, SemanticNodeType, ValidationState
from acre.structured_semantics.graph_patcher import IncrementalGraphPatcher


@dataclass
class InteractionEvent:
    """Standardized component interaction event contract."""
    component_id: str
    action: str
    payload: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> InteractionEvent:
        return cls(
            component_id=data.get("componentId") or data.get("component_id") or "",
            action=data.get("action") or "",
            payload=data.get("payload") or {},
        )


class ReferenceInteractionEngine:
    """Dispatches user actions on rendered UI components and applies conversational corrections."""

    def __init__(self) -> None:
        self.patcher = IncrementalGraphPatcher()
        self.registry = UNIVERSAL_COMPONENT_REGISTRY
        self.action_guardrail = StructuredActionGuardrail()

    def dispatch_action(self, scene_graph: SceneGraph, event: InteractionEvent) -> Tuple[SceneGraph, Dict[str, Any]]:
        """Applies a user action event to the matching component in the scene graph."""
        sg = copy.deepcopy(scene_graph)
        action_name = event.action.lower()
        payload = event.payload

        # Find matching node by id or component_id
        target_node: Optional[SceneNode] = None
        for n in sg.nodes.values():
            if n.id == event.component_id or n.component_id == event.component_id:
                target_node = n
                break

        if not target_node:
            return sg, {"status": "error", "message": f"Component '{event.component_id}' not found in scene."}

        props = target_node.properties
        updated_fields: Dict[str, Any] = {}

        # 1. Checklist & Task List Toggle
        if action_name in ["toggle_item", "check_task", "toggle"]:
            item_id = payload.get("itemId") or payload.get("id")
            completed_override = payload.get("completed")
            items = props.get("items", [])
            for item in items:
                if item.get("id") == item_id or item.get("title") == item_id:
                    if completed_override is not None:
                        item["completed"] = bool(completed_override)
                    else:
                        item["completed"] = not item.get("completed", False)
                    updated_fields["toggled_item"] = item
                    break

        # 2. Add New Task / Item
        elif action_name in ["add_item", "create_task"]:
            new_title = payload.get("title") or payload.get("text") or "New Item"
            items = props.get("items", [])
            new_item = {"id": f"item_{len(items)+1}", "title": new_title, "completed": False}
            items.append(new_item)
            props["items"] = items
            updated_fields["added_item"] = new_item

        # 3. Tab Navigation
        elif action_name in ["select_tab", "switch_tab"]:
            tab_id = payload.get("tabId") or payload.get("id") or payload.get("active_tab")
            props["active_tab_id"] = tab_id
            props["active_tab"] = tab_id
            updated_fields["active_tab_id"] = tab_id
            updated_fields["active_tab"] = tab_id

        # 4. Stepper & Wizard Navigation
        elif action_name in ["step_forward", "next_step"]:
            current = props.get("current_step", 1)
            total = props.get("total_steps", len(props.get("steps", [])) or 4)
            if current < total:
                props["current_step"] = current + 1
            updated_fields["current_step"] = props["current_step"]

        elif action_name in ["step_back", "prev_step"]:
            current = props.get("current_step", 1)
            if current > 1:
                props["current_step"] = current - 1
            updated_fields["current_step"] = props["current_step"]

        # 5. Accordion Expand/Collapse
        elif action_name in ["toggle_accordion", "expand", "collapse"]:
            idx = payload.get("index", 0)
            props["active_index"] = idx
            updated_fields["active_index"] = idx

        # 6. Data Table Sorting
        elif action_name in ["sort", "sort_table"]:
            col_key = payload.get("column")
            direction = payload.get("direction", "asc")
            rows = props.get("rows", [])
            if col_key and rows:
                reverse = (direction == "desc")
                try:
                    rows.sort(key=lambda r: r.get(col_key, ""), reverse=reverse)
                except Exception:
                    pass
            props["rows"] = rows
            updated_fields["sorted_by"] = col_key

        # 7. Shopping Cart Quantity Update
        elif action_name in ["edit_quantity", "update_qty"]:
            item_id = payload.get("itemId")
            qty_delta = payload.get("delta", 0)
            items = props.get("items", [])
            for itm in items:
                if itm.get("id") == item_id:
                    new_qty = max(0, itm.get("quantity", 1) + qty_delta)
                    itm["quantity"] = new_qty
                    break
            # Filter out 0 qty items
            props["items"] = [itm for itm in items if itm.get("quantity", 0) > 0]
            # Recalculate totals
            subtotal = sum(
                float(itm.get("price", "0").replace("€", "").replace(",", "").strip()) * itm.get("quantity", 1)
                for itm in props["items"]
            )
            props["subtotal"] = f"€ {subtotal:.2f}"
            props["tax"] = f"€ {subtotal * 0.21:.2f}"
            props["total"] = f"€ {subtotal * 1.21:.2f}"
            updated_fields["cart_total"] = props["total"]

        # 8. Add to Cart from Product Card
        elif action_name in ["add_to_cart"]:
            for n in sg.nodes.values():
                if n.component_id == "shopping_cart":
                    c_props = n.properties
                    c_items = c_props.get("items", [])
                    p_name = props.get("name", "Product Item")
                    p_price = props.get("price", "€ 50.00")
                    c_items.append({"id": f"ci_{len(c_items)+1}", "name": p_name, "price": p_price, "quantity": 1})
                    c_props["items"] = c_items
                    updated_fields["added_to_cart"] = p_name
                    break

        # 9. File List Actions (add_file, remove_file)
        elif action_name in ["add_file", "create_file"]:
            name = payload.get("name", "new_file.pdf")
            size = payload.get("size", "1.5 MB")
            ftype = name.split(".")[-1].upper() if "." in name else "FILE"
            files = list(props.get("files", []))
            new_f = {"name": name, "size": size, "type": ftype, "modified": "Just now"}
            files.append(new_f)
            props["files"] = files
            updated_fields["added_file"] = new_f

        elif action_name in ["remove_file", "delete_file"]:
            name = payload.get("name")
            props["files"] = [f for f in props.get("files", []) if f.get("name") != name]
            updated_fields["removed_file"] = name

        # 10. Contact List Actions (add_contact, remove_contact)
        elif action_name in ["add_contact", "create_contact"]:
            name = payload.get("name", "New Contact")
            role = payload.get("role", "Team Member")
            email = payload.get("email") or f"{name.lower().replace(' ', '.')}@example.com"
            dept = payload.get("dept", "Operations")
            contacts = list(props.get("contacts", []))
            new_c = {"name": name, "role": role, "email": email, "dept": dept}
            contacts.append(new_c)
            props["contacts"] = contacts
            updated_fields["added_contact"] = new_c

        elif action_name in ["remove_contact", "delete_contact"]:
            name = payload.get("name")
            props["contacts"] = [c for c in props.get("contacts", []) if c.get("name") != name]
            updated_fields["removed_contact"] = name

        # 11. Gauge Card Action (update_gauge)
        elif action_name in ["update_gauge", "set_gauge"]:
            try:
                val = float(payload.get("value", 50))
                props["value"] = val
                updated_fields["gauge_value"] = val
            except (ValueError, TypeError):
                pass

        # 12. Budget Tracker Actions (update_budget)
        elif action_name in ["update_budget", "adjust_budget"]:
            if "allocated" in payload:
                try:
                    props["allocated"] = float(payload["allocated"])
                except (ValueError, TypeError):
                    pass
            if "spent" in payload:
                try:
                    props["spent"] = float(payload["spent"])
                except (ValueError, TypeError):
                    pass
            if "delta_spent" in payload:
                try:
                    props["spent"] = max(0.0, float(props.get("spent", 0)) + float(payload["delta_spent"]))
                except (ValueError, TypeError):
                    pass
            updated_fields["budget"] = props

        # 13. Notes Editor Actions (update_notes)
        elif action_name in ["update_notes", "save_notes"]:
            body = payload.get("content") or payload.get("body", "")
            props["body"] = body
            props["content"] = body
            props["last_modified"] = "Updated just now"
            updated_fields["notes"] = body

        # 14. Timeline Events (add_timeline_event, remove_timeline_event)
        elif action_name in ["add_timeline_event", "add_event"]:
            ev_time = payload.get("time") or payload.get("timestamp") or "12:00"
            ev_title = payload.get("title", "New Event")
            events = list(props.get("events", []))
            events.append({"timestamp": ev_time, "title": ev_title, "status": "in_progress"})
            props["events"] = events
            updated_fields["added_event"] = ev_title

        elif action_name in ["remove_timeline_event"]:
            idx = payload.get("index")
            events = list(props.get("events", []))
            if idx is not None and 0 <= idx < len(events):
                events.pop(idx)
                props["events"] = events

        # 15. Key-Value Details (add_entry)
        elif action_name in ["add_entry", "add_key_value"]:
            k = payload.get("label") or payload.get("key", "New Key")
            v = payload.get("value", "Value")
            entries = list(props.get("entries") or props.get("items") or [])
            entries.append({"label": k, "value": v, "key": k})
            props["entries"] = entries
            props["items"] = entries
            updated_fields["added_entry"] = {k: v}

        # 16. Universal Props Update (Live Inspector & Data Editor)
        elif action_name in ["update_all_props", "edit_props"]:
            new_props = payload.get("properties") or {}
            for k, v in new_props.items():
                props[k] = v
            updated_fields["updated_props"] = list(new_props.keys())

        # 17. Generic Field Edit
        elif action_name in ["edit_field", "update_value"]:
            field_name = payload.get("field")
            val = payload.get("value")
            if field_name:
                props[field_name] = val
                updated_fields[field_name] = val

        return sg, {"status": "success", "action": action_name, "updated_fields": updated_fields}

    def apply_conversational_correction(
        self,
        current_scene: SceneGraph,
        prior_graph: CanonicalSemanticGraph,
        correction_query: str,
    ) -> GroundedSceneResult:
        """Applies a conversational modification to the scene (replaces, adds, removes, or patches components)."""
        q_low = correction_query.lower()
        sg = copy.deepcopy(current_scene)

        # Case A: Component Replacement via declarative schema intents (multilingual)
        for schema in self.registry.list_all():
            if any(intent in q_low or intent.replace("_", " ") in q_low for intent in schema.supported_intents):
                if schema.id == "bar_chart":
                    for n in list(sg.nodes.values()):
                        if n.component_id in ["line_chart", "area_chart"]:
                            old_data = n.properties
                            n.component_id = "bar_chart"
                            n.label = schema.title
                            if "labels" in old_data and "series" in old_data:
                                n.properties["categories"] = old_data.get("labels", [])
                                n.properties["values"] = old_data.get("series", [{}])[0].get("data", [])
                            return GroundedSceneResult(
                                query=correction_query,
                                canonical_graph=prior_graph,
                                scene_graph=sg,
                                bound_components=[n.component_id for n in sg.get_components()],
                                props_per_component={n.component_id: n.properties for n in sg.get_components()},
                                action_polarity=prior_graph.action_polarity,
                                execution_policy=prior_graph.execution_policy,
                                validation_state=ValidationState.VALID,
                                is_valid_dag=sg.validate_dag(),
                                latency_breakdown_ms={"patcher": 0.04},
                                total_latency_ms=0.04,
                            )

        # Case B: Component Removal via Action Polarity & Graph Exclusions
        action_analysis = self.action_guardrail.analyze_action(correction_query)
        patch_res = self.patcher.apply_correction(prior_graph, correction_query)
        patched_graph = patch_res.patched_graph

        if action_analysis.is_selective_exclusion:
            patched_graph.action_polarity = ActionPolarity.SELECTIVE_EXCLUSION
        elif action_analysis.is_negated:
            patched_graph.action_polarity = ActionPolarity.NEGATED

        if patched_graph.action_polarity in (ActionPolarity.NEGATED, ActionPolarity.SELECTIVE_EXCLUSION):
            excluded_items = [str(e).lower().strip() for e in action_analysis.excluded_items]
            excluded_items += [str(itm.value).lower().strip() for itm in patched_graph.get_nodes_by_type(SemanticNodeType.ITEM) if itm.attributes.get("is_excluded")]
            removed_types = set()
            for rem_id in patch_res.modified_nodes:
                prior_node = prior_graph.get_node(rem_id)
                if prior_node:
                    if prior_node.node_type == SemanticNodeType.REMINDER:
                        removed_types.add("reminder_item")
                    elif prior_node.node_type == SemanticNodeType.EVENT:
                        removed_types.add("calendar_card")

            for schema in self.registry.list_all():
                schema_name_words = set(schema.id.split("_") + schema.title.lower().split())
                for ex in excluded_items:
                    ex_clean = ex.replace("_", " ").strip()
                    if any(w in ex_clean for w in schema_name_words if len(w) > 3) or any(intent in ex_clean or ex_clean in intent for intent in schema.supported_intents):
                        removed_types.add(schema.id)

            node_ids_to_del = [n.id for n in sg.nodes.values() if n.component_id in removed_types]
            for nid in node_ids_to_del:
                sg.nodes.pop(nid, None)
                sg.edges = [e for e in sg.edges if e.source_id != nid and e.target_id != nid]
            if node_ids_to_del:
                return GroundedSceneResult(
                    query=correction_query,
                    canonical_graph=patched_graph,
                    scene_graph=sg,
                    bound_components=[n.component_id for n in sg.get_components() if n.component_id],
                    props_per_component={n.component_id: n.properties for n in sg.get_components() if n.component_id},
                    action_polarity=patched_graph.action_polarity,
                    execution_policy=patched_graph.execution_policy,
                    validation_state=ValidationState.VALID,
                    is_valid_dag=sg.validate_dag(),
                    latency_breakdown_ms={"patcher": 0.05},
                    total_latency_ms=0.05,
                )

        # Case C: Slot-level Graph Patch (e.g. "No, 13:30 is the reminder time")

        # Update matching component props from the patched graph
        for node in sg.get_components():
            if not node.component_id:
                continue
            schema = self.registry.get(node.component_id)
            if not schema:
                continue
            # Re-ground props with updated graph (zero query string dependency!)
            g_res = UNIVERSAL_GROUNDER.ground(patched_graph, schema)
            updated_props = g_res.bound_props
            
            # If the component already had dynamic lists, merge additions
            if "files" in node.properties and "files" in updated_props and updated_props["files"] != schema.default_props.get("files"):
                existing_names = {f.get("name") for f in node.properties["files"]}
                for f in updated_props["files"]:
                    if f.get("name") not in existing_names:
                        node.properties["files"].append(f)
            elif "contacts" in node.properties and "contacts" in updated_props and updated_props["contacts"] != schema.default_props.get("contacts"):
                existing_names = {c.get("name") for c in node.properties["contacts"]}
                for c in updated_props["contacts"]:
                    if c.get("name") not in existing_names:
                        node.properties["contacts"].append(c)
            elif "items" in node.properties and "items" in updated_props and updated_props["items"] != schema.default_props.get("items"):
                existing_titles = {i.get("title") for i in node.properties["items"] if isinstance(i, dict)}
                for itm in updated_props["items"]:
                    if isinstance(itm, dict) and itm.get("title") not in existing_titles:
                        node.properties["items"].append(itm)
            else:
                node.properties.update(updated_props)

            node.data.update(node.properties)

        return GroundedSceneResult(
            query=correction_query,
            canonical_graph=patched_graph,
            scene_graph=sg,
            bound_components=[n.component_id for n in sg.get_components() if n.component_id],
            props_per_component={n.component_id: n.properties for n in sg.get_components() if n.component_id},
            action_polarity=patched_graph.action_polarity,
            execution_policy=patched_graph.execution_policy,
            validation_state=ValidationState.VALID,
            is_valid_dag=sg.validate_dag(),
            latency_breakdown_ms={"patcher": patch_res.latency_ms},
            total_latency_ms=patch_res.latency_ms,
        )


# Singleton interaction engine
INTERACTION_ENGINE = ReferenceInteractionEngine()
