"""
Epistemic NPC World: Multi-Agent World Simulator.
Maintains ground truth event logs and coordinates communication between NPCs.
STRICT PRIVACY: Truth state is completely encapsulated.
"""

from __future__ import annotations
import time
from typing import Dict, List, Any, Optional, Tuple

from src.acre.environments.npc_world.model import NPCWorldModel, RumourNode
from src.acre.core.types import Observation, Action


class NPCWorldSimulator:
    """
    Physical simulation of characters, locations, and sensory events.
    Characters: Alice, Bob, Charlie, Diana
    Locations: office, warehouse, hallway, parking_lot
    """

    PRESETS = [
        "Missing Package",
        "Conflicting Witnesses",
        "Rumour Chain",
        "False Accusation",
        "Hidden Witness",
    ]

    def __init__(self, preset_name: str = "Missing Package", seed: int = 42):
        self.preset_name = preset_name
        self.seed = seed
        self.characters: Dict[str, NPCWorldModel] = {}
        self.locations = ["office", "warehouse", "hallway", "parking_lot"]
        self.char_locations: Dict[str, str] = {
            "Alice": "office",
            "Bob": "hallway",
            "Charlie": "warehouse",
            "Diana": "parking_lot",
        }

        # Private Ground Truth (Inaccessible to agent models directly)
        self._ground_truth_events: List[Dict[str, Any]] = []
        self._culprit = "Bob"
        self._stolen_item = "quantum_processor_package"
        self._package_location = "parking_lot_trunk"

        self._setup_scenario(preset_name)

    def _setup_scenario(self, preset_name: str):
        """Initializes NPC private models and seeds initial private observations."""
        self.characters = {
            "Alice": NPCWorldModel("alice", "Alice", "Security Officer"),
            "Bob": NPCWorldModel("bob", "Bob", "Logistics Specialist"),
            "Charlie": NPCWorldModel("charlie", "Charlie", "Warehouse Clerk"),
            "Diana": NPCWorldModel("diana", "Diana", "Systems Admin"),
        }

        if preset_name in ("Missing Package", "False Accusation"):
            self._ground_truth_events = [
                {"time": "20:55", "event": "Bob swiped digital keycard to Warehouse", "actor": "Bob"},
                {"time": "20:58", "event": "Charlie walked through Hallway carrying paperwork", "actor": "Charlie"},
                {"time": "21:00", "event": "Warehouse door found wide open", "actor": "Alice"},
                {"time": "21:02", "event": "Bob carried package to Parking Lot", "actor": "Bob"},
            ]
            # Seed Alice's observation
            self.characters["Alice"].witness_event("warehouse_door_was_open", True, source="direct_sight")
            # Seed Bob's observation
            self.characters["Bob"].witness_event("charlie_seen_in_hallway", True, source="direct_sight")
            # Seed Charlie's observation
            self.characters["Charlie"].witness_event("delivery_truck_arrived", True, source="direct_sound")
            # Seed Diana's observation (holds the digital keycard log)
            self.characters["Diana"].witness_event("access_log_records_bob_entry", True, source="access_log")

        elif preset_name == "Conflicting Witnesses":
            # Direct contradiction setup
            self._ground_truth_events = [
                {"time": "21:00", "event": "Warehouse camera records Charlie entering warehouse", "actor": "Camera"},
                {"time": "21:05", "event": "Bob claims Charlie was at home the entire evening", "actor": "Bob"},
            ]
            self.characters["Alice"].witness_event("camera_feed_shows_charlie_in_warehouse", True, source="camera_feed")
            # Bob tells Alice that Charlie was at home -> triggers CONFLICT in Alice!
            self.characters["Alice"].receive_statement(
                sender_id="Bob",
                fact_var="charlie_at_home",
                value=True,
                original_source="Bob",
                hop_count=0,
                provenance_chain=["Bob (TESTIMONY)"],
            )

        elif preset_name == "Rumour Chain":
            # Diana -> Alice -> Charlie -> Bob diffusion
            self._ground_truth_events = [
                {"time": "20:50", "event": "Diana noticed server room alarm triggered", "actor": "Diana"},
            ]
            self.characters["Diana"].witness_event("server_alarm_triggered", True, source="direct_sight")
            # Diana shares with Alice
            self.communicate("Diana", "Alice", "server_alarm_triggered", True)

        else: # "Hidden Witness"
            self._ground_truth_events = [
                {"time": "21:02", "event": "Diana in parking lot witnessed Bob hiding package in trunk", "actor": "Diana"},
            ]
            self.characters["Diana"].witness_event("bob_hid_package_in_trunk", True, source="direct_sight")
            self.characters["Alice"].witness_event("warehouse_door_was_open", True, source="direct_sight")

    def communicate(self, sender_id: str, receiver_id: str, fact_var: str, value: Any):
        """Transfers information from one NPC to another with provenance propagation."""
        sender = self.characters.get(sender_id)
        receiver = self.characters.get(receiver_id)
        if not sender or not receiver:
            return

        # Check existing rumour provenance
        if fact_var in sender.heard_rumours:
            r = sender.heard_rumours[fact_var]
            orig_src = r.original_source
            hops = r.hop_count
            chain = r.provenance_chain
        else:
            orig_src = sender_id
            hops = 0
            chain = [f"{sender.name} (DIRECT_OBSERVATION)"]

        receiver.receive_statement(
            sender_id=sender_id,
            fact_var=fact_var,
            value=value,
            original_source=orig_src,
            hop_count=hops,
            provenance_chain=chain,
        )

    def execute_npc_action(self, acting_char: str, action: Action) -> Tuple[List[Observation], Dict[str, Any]]:
        """Executes a curiosity or investigation action on behalf of an NPC."""
        npc = self.characters.get(acting_char)
        if not npc:
            return [], {"error": f"Character {acting_char} not found"}

        act_type = action.action_type
        target = action.target
        new_obs: List[Observation] = []

        if act_type == "observe_location":
            # NPC moves to location and inspects
            self.char_locations[acting_char] = target
            if target == "warehouse":
                npc.witness_event("warehouse_package_missing", True, source="location_inspection")
                new_obs.extend(npc.observations[-1:])
            elif target == "parking_lot":
                npc.witness_event("parking_lot_vehicle_present", True, source="location_inspection")
                new_obs.extend(npc.observations[-1:])

        elif act_type == "inspect_log":
            # Check digital access logs
            npc.witness_event("access_log_records_bob_entry", True, source="system_audit_terminal")
            new_obs.extend(npc.observations[-1:])

        elif act_type == "ask_npc":
            # Interrogate another NPC
            target_npc = self.characters.get(target)
            if target_npc:
                # Share known truths from target NPC
                for fact, belief in target_npc.reasoner.beliefs.items():
                    if belief.state == "TRUE":
                        self.communicate(target, acting_char, fact, True)
                        new_obs.extend(npc.observations[-1:])
                        break

        elif act_type == "inspect_object":
            if "door" in target.lower():
                npc.witness_event("warehouse_door_was_open", True, source="object_inspection")
                new_obs.extend(npc.observations[-1:])
            elif "package" in target.lower() or "pallet" in target.lower():
                npc.witness_event("warehouse_package_missing", True, source="object_inspection")
                new_obs.extend(npc.observations[-1:])

        meta = {
            "actor": acting_char,
            "action": action.action_type,
            "target": action.target,
            "actor_location": self.char_locations.get(acting_char),
            "observations_yielded_count": len(new_obs),
        }
        return new_obs, meta

    # --- Developer Only: Show True World ---
    def get_ground_truth_for_developer(self) -> Dict[str, Any]:
        """Strictly for Developer Inspect Mode / Evaluation. Inaccessible to NPC agents."""
        return {
            "preset_name": self.preset_name,
            "actual_culprit": self._culprit,
            "stolen_item": self._stolen_item,
            "actual_item_location": self._package_location,
            "ground_truth_timeline": list(self._ground_truth_events),
            "actual_character_locations": dict(self.char_locations),
        }
