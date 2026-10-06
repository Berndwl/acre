"""
ACRE-MF v0.1: Canonical Mineflayer Benchmark Scenarios across 6 Tracks:
    Track A: Semantic Practical Minecraft
    Track B: Anonymous Discovery (Functional + Mechanic + Prediction)
    Track C: Persistent Learning (Cold vs Warm & Zero-LLM Execution)
    Track D: Skill Composition (Bridge Skill Gaps)
    Track E: Remapped Transfer (Isomorphic Structural Reuse)
    Track F: World Shift (Controlled Rule Mutation & Model Repair)
"""

from __future__ import annotations
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field


@dataclass
class MineflayerScenarioDefinition:
    scenario_id: str
    track: str # A, B, C, D, E, F
    title: str
    description: str
    goal_description: str
    target_item_or_block: str
    max_steps: int = 25
    blocks_layout: List[Dict[str, Any]] = field(default_factory=list)
    initial_inventory: List[Dict[str, Any]] = field(default_factory=list)
    requires_station: Optional[str] = None
    world_shift_trigger_step: Optional[int] = None
    world_shift_type: Optional[str] = None
    world_shift_payload: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "scenario_id": self.scenario_id,
            "track": self.track,
            "title": self.title,
            "description": self.description,
            "goal_description": self.goal_description,
            "target": self.target_item_or_block,
            "max_steps": self.max_steps,
        }


# Canonical scenario catalog
CANONICAL_SCENARIOS: Dict[str, MineflayerScenarioDefinition] = {
    # Track A: Semantic Practical
    "mf_sem_wood_gather": MineflayerScenarioDefinition(
        scenario_id="mf_sem_wood_gather",
        track="A_SEMANTIC",
        title="Wood Gathering",
        description="Navigate to oak tree and harvest oak logs using basic high-level actions.",
        goal_description="Harvest at least 3 oak logs",
        target_item_or_block="oak_log",
        max_steps=15,
    ),
    "mf_sem_plank_transform": MineflayerScenarioDefinition(
        scenario_id="mf_sem_plank_transform",
        track="A_SEMANTIC",
        title="Plank Transformation",
        description="Gather oak wood and craft oak planks in personal 2x2 crafting grid.",
        goal_description="Obtain at least 4 oak planks",
        target_item_or_block="oak_planks",
        max_steps=15,
    ),
    "mf_sem_station_setup": MineflayerScenarioDefinition(
        scenario_id="mf_sem_station_setup",
        track="A_SEMANTIC",
        title="Crafting Table Setup",
        description="Craft a crafting table and place it on the ground as a permanent station.",
        goal_description="Craft and place a crafting table",
        target_item_or_block="crafting_table",
        max_steps=20,
    ),
    "mf_sem_tool_pickaxe": MineflayerScenarioDefinition(
        scenario_id="mf_sem_tool_pickaxe",
        track="A_SEMANTIC",
        title="Wooden Pickaxe Tool Synthesis",
        description="Assemble crafting table, make sticks, and craft a wooden pickaxe.",
        goal_description="Craft a wooden pickaxe",
        target_item_or_block="wooden_pickaxe",
        max_steps=25,
        requires_station="crafting_table",
    ),
    "mf_sem_quarry_cobble": MineflayerScenarioDefinition(
        scenario_id="mf_sem_quarry_cobble",
        track="A_SEMANTIC",
        title="Stone Quarrying",
        description="Equip pickaxe, navigate to stone cliff, and mine cobblestone blocks.",
        goal_description="Mine 3 cobblestone blocks",
        target_item_or_block="cobblestone",
        max_steps=20,
        initial_inventory=[{"name": "wooden_pickaxe", "count": 1}],
    ),

    # Track B: Anonymous Discovery
    "mf_anon_causal_chain": MineflayerScenarioDefinition(
        scenario_id="mf_anon_causal_chain",
        track="B_ANONYMOUS",
        title="Anonymous Causal Chain",
        description="Discover hidden block extraction and item synthesis using abstract aliases (block_17 -> item_04).",
        goal_description="Synthesize target item_04 from environmental voxels",
        target_item_or_block="oak_planks",
        max_steps=20,
    ),
    "mf_anon_station_craft": MineflayerScenarioDefinition(
        scenario_id="mf_anon_station_craft",
        track="B_ANONYMOUS",
        title="Anonymous Station Assembly",
        description="Discover precondition requiring station_09 proximity to craft item_31.",
        goal_description="Synthesize item_31 requiring station_09 setup",
        target_item_or_block="wooden_pickaxe",
        max_steps=25,
        requires_station="crafting_table",
    ),

    # Track C: Persistent Learning
    "mf_persist_quarry_cold_warm": MineflayerScenarioDefinition(
        scenario_id="mf_persist_quarry_cold_warm",
        track="C_PERSISTENCE",
        title="Persistent Extraction Pipeline",
        description="Sequential episodes with spatial reshuffling to measure zero-LLM execution and token reduction.",
        goal_description="Extract target resource across world resets with decreasing reasoning cost",
        target_item_or_block="oak_log",
        max_steps=20,
    ),

    # Track D: Skill Composition
    "mf_skill_comp_gather_transform": MineflayerScenarioDefinition(
        scenario_id="mf_skill_comp_gather_transform",
        track="D_COMPOSITION",
        title="Skill Chain Composition",
        description="Compose Skill A (Gather) and Skill B (Transform) to bridge a multi-stage goal.",
        goal_description="Synthesize wooden pickaxe by composing acquired primitive skills",
        target_item_or_block="wooden_pickaxe",
        max_steps=25,
    ),

    # Track E: Remapped Transfer
    "mf_remap_isomorphic_chain": MineflayerScenarioDefinition(
        scenario_id="mf_remap_isomorphic_chain",
        track="E_REMAPPED",
        title="Isomorphic Remapped Transfer",
        description="Test structural reuse where block_82 replaces block_17 and item_15 replaces item_04.",
        goal_description="Synthesize item_15 in isomorphic remapped world",
        target_item_or_block="oak_planks",
        max_steps=20,
    ),

    # Track F: World Shift
    "mf_world_shift_drop_mutation": MineflayerScenarioDefinition(
        scenario_id="mf_world_shift_drop_mutation",
        track="F_WORLD_SHIFT",
        title="Non-Stationary Drop Mutation",
        description="At step 10, block drop rule changes, testing mismatch trigger, stale skill invalidation, and repair.",
        goal_description="Adapt to rule shift and achieve goal under mutated dynamics",
        target_item_or_block="oak_planks",
        max_steps=25,
        world_shift_trigger_step=10,
        world_shift_type="DROP_SUBSTITUTION",
        world_shift_payload={"target_block": "oak_log", "new_drop": "acacia_planks"},
    ),
}


def get_scenario(scenario_id: str) -> MineflayerScenarioDefinition:
    return CANONICAL_SCENARIOS.get(scenario_id, CANONICAL_SCENARIOS["mf_sem_wood_gather"])
