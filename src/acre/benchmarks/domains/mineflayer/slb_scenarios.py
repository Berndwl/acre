import random
from dataclasses import dataclass
from typing import Tuple, List, Dict, Optional, Any

@dataclass
class SLBBlock:
    alias: str              # e.g. 'block_01'
    physical_type: str      # e.g. 'dandelion'
    position: Tuple[int, int, int]  # (x, y, z)
    drop_item: str          # physical item name dropped when mined
    drop_alias: str         # e.g. 'item_01'
    requires_tool: Optional[str] = None  # physical tool needed, or None

@dataclass
class SLBStation:
    alias: str              # e.g. 'station_01'
    physical_type: str      # e.g. 'crafting_table'
    position: Tuple[int, int, int]
    recipes: List['SLBRecipe']  # what transformations this station supports

@dataclass
class SLBRecipe:
    recipe_id: str
    inputs: Dict[str, int]   # {physical_item_name: count}
    outputs: Dict[str, int]  # {physical_item_name: count}
    requires_scoreboard: Optional[str] = None  # scoreboard condition
    scoreboard_threshold: int = 0

@dataclass 
class SLBWorldShift:
    trigger_step: int
    description: str
    scoreboard_commands: List[str]  # commands to execute on server
    invalidates_mechanic: str       # which mechanic this breaks
    new_requirement: Dict[str, Any] # what changes

@dataclass
class SLBDistractor:
    alias: str
    physical_type: str
    position: Tuple[int, int, int]
    drop_item: str
    drop_alias: str

@dataclass
class SLBScenario:
    level: int              # 1-5
    seed: int               # 101-105
    scenario_id: str        # e.g. 'slb_L3_s103'
    blocks: List[SLBBlock]
    stations: List[SLBStation]
    distractors: List[SLBDistractor]
    world_shifts: List[SLBWorldShift]
    goal_item: str          # physical item name
    goal_alias: str         # e.g. 'item_06'
    max_steps: int
    oracle_solution: List[Dict[str, Any]]  # optimal action sequence
    alias_map: Dict[str, str]  # anonymous -> physical mapping
    reverse_alias_map: Dict[str, str]  # physical -> anonymous
    mechanic_count: int
    region_count: int
    region_boundary_x: int  # x coordinate separating REGION_A and REGION_B

# Pools for physical mappings
FLORA_BLOCKS = ['dandelion', 'poppy', 'blue_orchid', 'allium', 'azure_bluet']
STRUCTURAL_BLOCKS = ['cobblestone', 'granite', 'diorite', 'andesite', 'sandstone']
MINERAL_BLOCKS = ['iron_ore', 'gold_ore', 'copper_ore', 'coal_ore', 'lapis_ore']
CARRIER_ITEMS = ['iron_nugget', 'gold_nugget', 'copper_ingot', 'brick', 'quartz']
REFINED_ITEMS = ['flint', 'charcoal', 'clay_ball', 'prismarine_shard', 'glowstone_dust']
TOOLS = ['iron_pickaxe', 'stone_pickaxe', 'golden_pickaxe', 'diamond_pickaxe']
RARE_ITEMS = ['amethyst_shard', 'echo_shard', 'heart_of_the_sea', 'phantom_membrane']
GOAL_ITEMS = ['nether_star', 'beacon', 'dragon_breath', 'totem_of_undying', 'enchanted_golden_apple']
DISTRACTOR_BLOCKS = ['red_mushroom', 'brown_mushroom', 'dead_bush', 'fern', 'tall_grass']
DISTRACTOR_ITEMS = ['stick', 'bone', 'feather', 'string', 'leather']
STATION_TYPES = ['crafting_table', 'blast_furnace', 'smoker', 'stonecutter', 'smithing_table']

def generate_slb_scenario(level: int, seed: int) -> SLBScenario:
    """Generate a deterministic SLB scenario for the given level and seed."""
    rng = random.Random(level * 1000 + seed)
    scenario_id = f"slb_L{level}_s{seed}"
    
    # 1. Block positions pool
    region_a_positions = [(x, 81, z) for x in range(96, 106) for z in range(96, 106)]
    region_b_positions = [(x, 81, z) for x in range(108, 116) for z in range(108, 116)]
    rng.shuffle(region_a_positions)
    rng.shuffle(region_b_positions)
    
    # 2. Map aliases to physical types
    alias_map = {}
    
    def map_aliases(aliases, pool):
        chosen = rng.sample(pool, len(aliases))
        for a, p in zip(aliases, chosen):
            alias_map[a] = p

    # Depending on level we need different items
    map_aliases(['block_01', 'block_02'], FLORA_BLOCKS)
    map_aliases(['block_03', 'block_04'], MINERAL_BLOCKS)
    map_aliases(['block_05'], STRUCTURAL_BLOCKS)
    
    map_aliases(['item_01', 'item_02'], CARRIER_ITEMS)
    map_aliases(['item_03', 'item_07'], REFINED_ITEMS)
    map_aliases(['item_04', 'item_05', 'item_08', 'item_09'], RARE_ITEMS)
    map_aliases(['item_06', 'item_10'], GOAL_ITEMS)
    
    map_aliases(['tool_01', 'tool_02'], TOOLS)
    map_aliases(['station_01', 'station_02', 'station_03', 'station_04'], STATION_TYPES)
    
    # Reverse map for quick lookup
    reverse_map = {v: k for k, v in alias_map.items()}
    
    # Default scenario parameters
    blocks = []
    stations = []
    distractors = []
    world_shifts = []
    oracle = []
    
    # 3. Build Level Specific Mechanics
    if level >= 1:
        # L1: MINE(block_01)->item_01, MINE(block_02)->item_02, TRANSFORM(station_01, 2x item_01)->item_03
        b1_pos = region_a_positions.pop()
        b1_2_pos = region_a_positions.pop() # need at least two block_01
        b2_pos = region_a_positions.pop()
        s1_pos = region_a_positions.pop()
        
        blocks.append(SLBBlock('block_01', alias_map['block_01'], b1_pos, alias_map['item_01'], 'item_01'))
        blocks.append(SLBBlock('block_01', alias_map['block_01'], b1_2_pos, alias_map['item_01'], 'item_01'))
        blocks.append(SLBBlock('block_02', alias_map['block_02'], b2_pos, alias_map['item_02'], 'item_02'))
        
        transform_threshold = rng.choice([2, 3]) if level >= 3 else 2
        
        recipe1 = SLBRecipe(
            recipe_id='transform_01',
            inputs={alias_map['item_01']: transform_threshold},
            outputs={alias_map['item_03']: 1}
        )
        stations.append(SLBStation('station_01', alias_map['station_01'], s1_pos, [recipe1]))
        
        oracle.extend([
            {"action": "MINE", "target": "block_01", "params": {}},
            {"action": "MINE", "target": "block_01", "params": {}},
            {"action": "MINE", "target": "block_02", "params": {}},
            {"action": "TRANSFORM", "target": "station_01", "params": {"recipe": "transform_01"}}
        ])
        if transform_threshold == 3:
            b1_3_pos = region_a_positions.pop()
            blocks.append(SLBBlock('block_01', alias_map['block_01'], b1_3_pos, alias_map['item_01'], 'item_01'))
            oracle.insert(2, {"action": "MINE", "target": "block_01", "params": {}})
            
        goal_alias = 'item_03'
        max_steps = 15
        mechanic_count = 3
        region_count = 1
        
    if level >= 2:
        # L2: + CRAFT(station_01, item_03+item_01)->tool_01, MINE(block_03, requires tool_01)->item_04
        # add one more block_01 for the tool craft
        b1_extra = region_a_positions.pop()
        blocks.append(SLBBlock('block_01', alias_map['block_01'], b1_extra, alias_map['item_01'], 'item_01'))
        
        recipe_tool = SLBRecipe(
            recipe_id='craft_tool_01',
            inputs={alias_map['item_03']: 1, alias_map['item_01']: 1},
            outputs={alias_map['tool_01']: 1}
        )
        stations[0].recipes.append(recipe_tool)
        
        b3_pos = region_b_positions.pop()
        blocks.append(SLBBlock('block_03', alias_map['block_03'], b3_pos, alias_map['item_04'], 'item_04', requires_tool=alias_map['tool_01']))
        
        # distractor
        dist_pos = region_b_positions.pop()
        d_type = rng.choice(DISTRACTOR_BLOCKS)
        d_item = rng.choice(DISTRACTOR_ITEMS)
        distractors.append(SLBDistractor('distractor_01', d_type, dist_pos, d_item, 'dist_item_01'))
        
        oracle.extend([
            {"action": "MINE", "target": "block_01", "params": {}}, # extra item_01
            {"action": "CRAFT", "target": "station_01", "params": {"recipe": "craft_tool_01"}},
            {"action": "MINE", "target": "block_03", "params": {"tool": "tool_01"}}
        ])
        
        goal_alias = 'item_04'
        max_steps = 20
        mechanic_count = 5
        region_count = 2

    if level >= 3:
        # L3: + FUSE(station_02, item_04+item_02)->item_05, FINAL_SYNTHESIS(station_02, item_05+item_03)->item_06
        s2_pos = region_b_positions.pop()
        
        recipe_fuse = SLBRecipe('fuse_01', {alias_map['item_04']: 1, alias_map['item_02']: 1}, {alias_map['item_05']: 1})
        
        # Add another transform to get an extra item_03 for the final synthesis
        b1_4_pos = region_a_positions.pop()
        b1_5_pos = region_a_positions.pop()
        blocks.append(SLBBlock('block_01', alias_map['block_01'], b1_4_pos, alias_map['item_01'], 'item_01'))
        blocks.append(SLBBlock('block_01', alias_map['block_01'], b1_5_pos, alias_map['item_01'], 'item_01'))
        if transform_threshold == 3:
            b1_6_pos = region_a_positions.pop()
            blocks.append(SLBBlock('block_01', alias_map['block_01'], b1_6_pos, alias_map['item_01'], 'item_01'))
            oracle.append({"action": "MINE", "target": "block_01", "params": {}})
            
        recipe_synth = SLBRecipe('synth_01', {alias_map['item_05']: 1, alias_map['item_03']: 1}, {alias_map['item_06']: 1})
        stations.append(SLBStation('station_02', alias_map['station_02'], s2_pos, [recipe_fuse, recipe_synth]))
        
        ws = SLBWorldShift(
            trigger_step=8,
            description="Requirement increased",
            scoreboard_commands=["/scoreboard players set @a craft_req 3"],
            invalidates_mechanic="transform_01",
            new_requirement={"item_01": 3}
        )
        world_shifts.append(ws)
        
        # distractor 2
        d2_pos = region_b_positions.pop()
        distractors.append(SLBDistractor('distractor_02', rng.choice(DISTRACTOR_BLOCKS), d2_pos, rng.choice(DISTRACTOR_ITEMS), 'dist_item_02'))
        
        oracle.extend([
            {"action": "MINE", "target": "block_01", "params": {}},
            {"action": "MINE", "target": "block_01", "params": {}},
            {"action": "TRANSFORM", "target": "station_01", "params": {"recipe": "transform_01"}},
            {"action": "FUSE", "target": "station_02", "params": {"recipe": "fuse_01"}},
            {"action": "FINAL_SYNTHESIS", "target": "station_02", "params": {"recipe": "synth_01"}}
        ])
        
        goal_alias = 'item_06'
        max_steps = 25
        mechanic_count = 7

    if level >= 4:
        # L4: + SMELT(station_03, item_02)->item_07, ASSEMBLE(station_01, item_07+item_05)->item_08
        s3_pos = region_b_positions.pop()
        
        # need extra block_02 for item_02 to smelt
        b2_2_pos = region_a_positions.pop()
        blocks.append(SLBBlock('block_02', alias_map['block_02'], b2_2_pos, alias_map['item_02'], 'item_02'))
        
        recipe_smelt = SLBRecipe('smelt_01', {alias_map['item_02']: 1}, {alias_map['item_07']: 1})
        stations.append(SLBStation('station_03', alias_map['station_03'], s3_pos, [recipe_smelt]))
        
        recipe_assemble = SLBRecipe('assemble_01', {alias_map['item_07']: 1, alias_map['item_06']: 1}, {alias_map['item_08']: 1})
        stations[0].recipes.append(recipe_assemble) # added to station 01
        
        # unknown-unknown shift
        ws2 = SLBWorldShift(
            trigger_step=15,
            description="Item instability",
            scoreboard_commands=["/scoreboard players set @a item_decay 5"],
            invalidates_mechanic="item_08_stability",
            new_requirement={"assemble_within_steps": 5}
        )
        world_shifts.append(ws2)
        
        distractors.append(SLBDistractor('distractor_03', rng.choice(DISTRACTOR_BLOCKS), region_b_positions.pop(), rng.choice(DISTRACTOR_ITEMS), 'dist_item_03'))
        
        oracle.extend([
            {"action": "MINE", "target": "block_02", "params": {}},
            {"action": "SMELT", "target": "station_03", "params": {"recipe": "smelt_01"}},
            {"action": "ASSEMBLE", "target": "station_01", "params": {"recipe": "assemble_01"}}
        ])
        
        goal_alias = 'item_08'
        max_steps = 30
        mechanic_count = 9
        
    if level >= 5:
        # L5: Full stress. + branching path
        s4_pos = region_a_positions.pop()
        b5_pos = region_b_positions.pop()
        blocks.append(SLBBlock('block_05', alias_map['block_05'], b5_pos, alias_map['item_09'], 'item_09', requires_tool=alias_map['tool_01']))
        
        recipe_stress = SLBRecipe('stress_01', {alias_map['item_09']: 1, alias_map['item_08']: 1}, {alias_map['item_10']: 1})
        stations.append(SLBStation('station_04', alias_map['station_04'], s4_pos, [recipe_stress]))
        
        distractors.append(SLBDistractor('distractor_04', rng.choice(DISTRACTOR_BLOCKS), region_b_positions.pop(), rng.choice(DISTRACTOR_ITEMS), 'dist_item_04'))
        
        oracle.extend([
            {"action": "MINE", "target": "block_05", "params": {"tool": "tool_01"}},
            {"action": "CRAFT", "target": "station_04", "params": {"recipe": "stress_01"}}
        ])
        
        goal_alias = 'item_10'
        max_steps = 35
        mechanic_count = 11
        
    return SLBScenario(
        level=level,
        seed=seed,
        scenario_id=scenario_id,
        blocks=blocks,
        stations=stations,
        distractors=distractors,
        world_shifts=world_shifts,
        goal_item=alias_map[goal_alias],
        goal_alias=goal_alias,
        max_steps=max_steps,
        oracle_solution=oracle,
        alias_map=alias_map,
        reverse_alias_map=reverse_map,
        mechanic_count=mechanic_count,
        region_count=region_count,
        region_boundary_x=rng.randint(105, 108)
    )

def get_all_slb_scenarios() -> List[SLBScenario]:
    """Generate all 25 scenarios (5 levels x 5 seeds)."""
    return [generate_slb_scenario(level, seed) 
            for level in range(1, 6) 
            for seed in [101, 102, 103, 104, 105]]

def get_arena_commands(scenario: SLBScenario) -> List[str]:
    """Return the list of /setblock, /scoreboard, /fill, /clear commands to set up this scenario."""
    cmds = [
        "/fill 95 80 95 115 80 115 smooth_stone",
        "/fill 95 81 95 115 85 115 air",
        "/clear @a"
    ]
    
    # Place blocks
    for b in scenario.blocks:
        cmds.append(f"/setblock {b.position[0]} {b.position[1]} {b.position[2]} {b.physical_type}")
        
    # Place stations
    for s in scenario.stations:
        cmds.append(f"/setblock {s.position[0]} {s.position[1]} {s.position[2]} {s.physical_type}")
        
    # Place distractors
    for d in scenario.distractors:
        cmds.append(f"/setblock {d.position[0]} {d.position[1]} {d.position[2]} {d.physical_type}")
        
    return cmds

if __name__ == "__main__":
    scenarios = get_all_slb_scenarios()
    print(f"Generated {len(scenarios)} scenarios.")
    for s in scenarios:
        print(f"[{s.scenario_id}] Level {s.level} Seed {s.seed} | Goal: {s.goal_alias} ({s.goal_item}) | Steps: {s.max_steps} | Mechanics: {s.mechanic_count}")
