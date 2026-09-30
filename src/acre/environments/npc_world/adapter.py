"""
Epistemic NPC World Adapter: Connects NPC World Simulator to ACRE Core.
Exposes individual NPC epistemic models, curiosity-driven investigation actions,
and rumour diffusion tracking.
"""

from __future__ import annotations
from typing import Dict, List, Any, Optional, Tuple

from src.acre.environments.base import AcreEnvironment
from src.acre.environments.npc_world.simulator import NPCWorldSimulator
from src.acre.core.types import Observation, Action, ProvenanceRecord
from src.acre.core.statuses import ProvenanceType


class NPCWorldAdapter(AcreEnvironment):
    """
    Adapter exposing individual NPC epistemic perspectives to ACRE.
    """

    PRESETS = [
        "Missing Package",
        "Conflicting Witnesses",
        "Rumour Chain",
        "False Accusation",
        "Hidden Witness",
    ]

    def __init__(self, preset_name: str = "Missing Package", active_npc: str = "Alice", seed: int = 42):
        super().__init__(name=f"NPCWorld_{preset_name}", domain="Multi_Agent_Epistemics")
        self.preset_name = preset_name
        self.active_npc_name = active_npc
        self.seed = seed
        self._simulator = NPCWorldSimulator(preset_name=preset_name, seed=seed)

    def select_active_npc(self, npc_name: str):
        """Switches the perspective to another NPC."""
        if npc_name in self._simulator.characters:
            self.active_npc_name = npc_name

    def reset(self, seed: Optional[int] = None) -> Dict[str, Any]:
        if seed is not None:
            self.seed = seed
        self._simulator = NPCWorldSimulator(preset_name=self.preset_name, seed=self.seed)
        return self.public_state()

    def initial_observations(self) -> List[Observation]:
        active_model = self._simulator.characters.get(self.active_npc_name)
        if not active_model:
            return []
        return list(active_model.observations)

    def available_actions(self) -> List[Action]:
        actions: List[Action] = []
        locs = self._simulator.locations
        chars = [c for c in self._simulator.characters.keys() if c != self.active_npc_name]

        # 1. Investigate Locations (Cost 1)
        for loc in locs:
            actions.append(Action(
                id=f"act_obs_loc_{loc}",
                action_type="observe_location",
                target=loc,
                cost=1,
                rationale=f"{self.active_npc_name} moves to {loc} to visually inspect the area",
            ))

        # 2. Interrogate / Ask other NPCs (Cost 2)
        for other_npc in chars:
            actions.append(Action(
                id=f"act_ask_{other_npc}",
                action_type="ask_npc",
                target=other_npc,
                cost=2,
                rationale=f"Ask {other_npc} about recent movements and sightings",
            ))

        # 3. Inspect Digital Logs (Cost 3)
        actions.append(Action(
            id="act_inspect_access_log",
            action_type="inspect_log",
            target="access_log",
            cost=3,
            rationale="Query secure warehouse digital access badge terminal",
        ))

        # 4. Inspect specific scene object (Cost 1)
        actions.append(Action(
            id="act_inspect_warehouse_door",
            action_type="inspect_object",
            target="warehouse_door",
            cost=1,
            rationale="Inspect lock mechanism and hinges on warehouse door",
        ))

        return actions

    def execute(self, action: Action) -> Tuple[List[Observation], Dict[str, Any]]:
        new_obs, meta = self._simulator.execute_npc_action(self.active_npc_name, action)
        return new_obs, meta

    def public_state(self) -> Dict[str, Any]:
        """Returns the public multi-agent world overview and the selected NPC's perspective."""
        active_model = self._simulator.characters.get(self.active_npc_name)
        active_summary = active_model.get_public_model_summary() if active_model else {}

        all_npcs_meta = {
            name: {
                "name": name,
                "role": model.role,
                "location": self._simulator.char_locations.get(name, "unknown"),
                "knows_count": len([b for b in model.reasoner.beliefs.values() if b.state == "TRUE"]),
                "conflicts_count": len([b for b in model.reasoner.beliefs.values() if b.state == "CONFLICT"]),
            }
            for name, model in self._simulator.characters.items()
        }

        # Collect information diffusion nodes
        diffusion_records = []
        for name, model in self._simulator.characters.items():
            for fact, r in model.heard_rumours.items():
                diffusion_records.append(r.to_dict())

        return {
            "selected_npc": self.active_npc_name,
            "selected_npc_perspective": active_summary,
            "all_characters": all_npcs_meta,
            "locations": list(self._simulator.locations),
            "diffusion_records": diffusion_records,
            "variables": list(active_model.reasoner.beliefs.keys()) if active_model else [],
        }

    def evaluation_state(self) -> Dict[str, Any]:
        """Evaluation only: returns ground truth timeline and actual culprit."""
        return self._simulator.get_ground_truth_for_developer()
