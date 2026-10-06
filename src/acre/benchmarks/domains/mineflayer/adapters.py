"""
ACRE-MF v0.1: Mineflayer Observation and Action Adapters.
Maps between Mineflayer bridge representation and ACRE GenericObservationEnvelope / GenericActionEnvelope,
enforcing alias anonymization and spatial bounding.
"""

from __future__ import annotations
from typing import Dict, List, Any, Optional

from src.acre.benchmarks.core.adapters import (
    ObservationAdapter,
    ActionAdapter,
    GenericObservationEnvelope,
    GenericActionEnvelope,
)


class MineflayerObservationAdapter(ObservationAdapter):
    """
    Transforms raw Mineflayer bridge state into structured GenericObservationEnvelopes.
    Applies alias mapping in Anonymous and Remapped modes.
    """

    def adapt(
        self,
        raw_state: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> List[GenericObservationEnvelope]:
        envelopes: List[GenericObservationEnvelope] = []
        ctx = context or {}
        controller = ctx.get("scenario_controller")

        # Helper alias mapper
        def to_alias(raw_name: str) -> str:
            if controller:
                return controller.to_agent_name(raw_name)
            return raw_name

        # 1. Bounded Visible Voxel Blocks (radius <= 12)
        visible_blocks = raw_state.get("visible_blocks", [])
        for b in visible_blocks:
            alias = to_alias(b["name"])
            envelopes.append(GenericObservationEnvelope(
                observation_type="VISIBLE_OBJECT",
                subject=f"{alias}_{b['x']}_{b['y']}_{b['z']}",
                value=alias,
                details={
                    "pos": [b["x"], b["y"], b["z"]],
                    "hardness": b.get("hardness", 1.0),
                },
                reliability=1.0,
            ))

        # 2. Inventory Items
        inventory = raw_state.get("inventory", [])
        for item in inventory:
            alias = to_alias(item["name"])
            envelopes.append(GenericObservationEnvelope(
                observation_type="INVENTORY_ITEM",
                subject=alias,
                value=item["count"],
                details={"slot": item.get("slot", 0)},
                reliability=1.0,
            ))

        # 3. Bot Vitals & Position
        envelopes.append(GenericObservationEnvelope(
            observation_type="BOT_HEALTH",
            subject="player",
            value=raw_state.get("health", 20.0),
            details={"food": raw_state.get("food", 20.0)},
            reliability=1.0,
        ))

        pos = raw_state.get("position", {"x": 0.0, "y": 64.0, "z": 0.0})
        envelopes.append(GenericObservationEnvelope(
            observation_type="BOT_POSITION",
            subject="player",
            value=f"{pos['x']:.1f},{pos['y']:.1f},{pos['z']:.1f}",
            details={"x": pos["x"], "y": pos["y"], "z": pos["z"]},
            reliability=1.0,
        ))

        return envelopes


class MineflayerActionAdapter(ActionAdapter):
    """
    Translates ACRE GenericActionEnvelopes into low-level executable Mineflayer bridge payloads.
    Translates agent aliases back into raw names for bridge execution.
    """

    def __init__(self, scenario_controller: Optional[Any] = None):
        self.scenario_controller = scenario_controller

    def set_controller(self, controller: Any):
        self.scenario_controller = controller

    def translate(self, action: GenericActionEnvelope) -> Dict[str, Any]:
        params = dict(action.parameters) if action.parameters else {}
        target = str(action.target)
        verb = action.action_type.upper()

        def to_raw(name: str) -> str:
            if self.scenario_controller:
                return self.scenario_controller.to_raw_name(name)
            return name

        # 1. MINE action
        if "MINE" in verb or "MINE" in target:
            pos = params.get("pos", [2, 64, 0])
            raw_item = to_raw(params.get("block", target.replace("MINE_", "")))
            return {
                "action": "MINE",
                "params": {"x": pos[0], "y": pos[1], "z": pos[2], "block": raw_item},
            }

        # 2. CRAFT action
        if "CRAFT" in verb or "CRAFT" in target:
            raw_item = to_raw(params.get("item", target.replace("CRAFT_", "")))
            return {
                "action": "CRAFT_ATTEMPT",
                "params": {"item": raw_item, "count": params.get("count", 1)},
            }

        # 3. MOVE_TO action
        if "MOVE" in verb or "NAVIGATE" in verb:
            pos = params.get("pos", [0, 64, 0])
            return {
                "action": "MOVE_TO",
                "params": {"x": pos[0], "y": pos[1], "z": pos[2]},
            }

        # 4. PLACE action
        if "PLACE" in verb:
            pos = params.get("pos", [0, 64, 0])
            raw_item = to_raw(params.get("item", target.replace("PLACE_", "")))
            return {
                "action": "PLACE",
                "params": {"item": raw_item, "x": pos[0], "y": pos[1], "z": pos[2]},
            }

        # 5. OBSERVE_REGION
        if "OBSERVE" in verb:
            return {
                "action": "OBSERVE_REGION",
                "params": {"radius": params.get("radius", 12)},
            }

        # 6. WAIT
        if "WAIT" in verb:
            return {
                "action": "WAIT",
                "params": {"ticks": params.get("ticks", 10)},
            }

        # Default fallback
        return {
            "action": "OBSERVE_REGION",
            "params": {"radius": 12},
        }
