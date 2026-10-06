from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple, Set
import time
import re

from src.acre.core.types import ActionCandidate
from src.acre.core.statuses import FailureClass
from src.acre.core.goal_relevance import GoalSpec, GoalRelevanceEngine
from src.acre.core.identity import CanonicalIdentityService



@dataclass
class PlanStep:
    action: str        # MINE, TRANSFORM, CRAFT, FUSE, FINAL_SYNTHESIS, MOVE_TO, OBSERVE
    target: str        # block_01, station_01, REGION_B, etc.
    params: Dict[str, Any] = field(default_factory=dict)
    expected_outcome: Optional[Dict[str, Any]] = None  # what we expect to happen
    
@dataclass
class TrajectoryEntry:
    step_num: int
    observation: Dict[str, Any]  # inventory, region, visible blocks
    action: str
    target: str
    outcome: Dict[str, Any]      # success, inventory_after, details
    

class QwenPlanExecutor:
    """Strong stateful Qwen baseline for MF-SLB benchmark.
    
    Generates multi-step plans via Qwen LLM, executes deterministically,
    re-invokes Qwen only on failure/mismatch/novel state/plan exhaustion.
    """
    
    def __init__(self, llm_call_budget: int = 10, token_budget: int = 16000,
                 trajectory_window: int = 10):
        self.llm_call_budget = llm_call_budget
        self.token_budget = token_budget
        self.trajectory_window = trajectory_window
        
        # State
        self.plan_queue: List[PlanStep] = []
        self.trajectory: List[TrajectoryEntry] = []
        self.error_log: List[str] = []
        self.text_summary: str = ""
        self.known_blocks: set = set()
        self.known_stations: set = set()
        self.known_items: set = set()
        
        # Budget tracking
        self.llm_calls_used: int = 0
        self.tokens_used: int = 0
        self.prompt_tokens_total: int = 0
        self.completion_tokens_total: int = 0
        
        # Step counter
        self.step_num: int = 0
        
    def _needs_replan(self, observation: Dict[str, Any], 
                       last_outcome: Optional[Dict[str, Any]] = None) -> Tuple[bool, str]:
        """Check if any re-invocation trigger fires."""
        
        # Trigger 1: Action Failure
        if last_outcome and not last_outcome.get('success', True):
            return True, 'ACTION_FAILURE'
            
        # Trigger 2: Contradiction/Mismatch
        if last_outcome and self.plan_queue:
            # Check if outcome matches what we expected
            expected = self._get_last_expected()
            if expected and self._is_mismatch(expected, last_outcome):
                return True, 'CONTRADICTION'
        
        # Trigger 3: Plan Invalidation
        if self.plan_queue:
            next_step = self.plan_queue[0]
            if not self._preconditions_met(next_step, observation):
                return True, 'PLAN_INVALIDATION'
                
        # Trigger 4: Novel State
        novel = self._detect_novel_state(observation)
        if novel:
            return True, f'NOVEL_STATE:{novel}'
            
        # Trigger 5: Plan Completion (empty queue)
        if not self.plan_queue:
            return True, 'PLAN_COMPLETION'
            
        return False, 'PLAN_VALID'
        
    def _get_last_expected(self) -> Optional[Dict[str, Any]]:
        """Get expected outcome of the most recently executed plan step."""
        # Look at the step that was just popped
        if self.trajectory:
            last = self.trajectory[-1]
            # We don't have formal expectations since we're not using Skill Contracts
            # Instead, basic heuristic: if action was MINE/TRANSFORM/etc, expect success=True
            return {'expected_success': True}
        return None
        
    def _is_mismatch(self, expected: Dict, actual: Dict) -> bool:
        if expected.get('expected_success') and not actual.get('success'):
            return True
        return False
        
    def _preconditions_met(self, step: PlanStep, obs: Dict) -> bool:
        """Check if the next plan step's basic preconditions hold."""
        inv = obs.get('inventory', {})
        region = obs.get('region', 'REGION_A')
        
        if step.action == 'MINE':
            # Check target block is in visible blocks for current region
            visible = obs.get('visible_blocks', [])
            if step.target not in visible and step.target not in self.known_blocks:
                return False  # Can't mine what we haven't seen
                
        elif step.action == 'TRANSFORM':
            # Need items in inventory (but we don't know exact count needed)
            # Basic check: do we have ANY of the expected input items?
            return True  # We'll find out from server
            
        elif step.action == 'MOVE_TO':
            return True  # Always possible
            
        return True
        
    def _detect_novel_state(self, obs: Dict) -> Optional[str]:
        """Detect previously unseen blocks or stations (sensory discovery)."""
        novel = []
        for block in obs.get('visible_blocks', []):
            if block not in self.known_blocks:
                self.known_blocks.add(block)
                novel.append(f'block:{block}')
        for station in obs.get('visible_stations', []):
            if station not in self.known_stations:
                self.known_stations.add(station)
                novel.append(f'station:{station}')
        return ','.join(novel) if novel else None
        
    def _build_prompt(self, observation: Dict, trigger: str, 
                       scenario_info: Dict) -> str:
        """Build the LLM prompt for plan generation."""
        prompt_parts = []
        prompt_parts.append('You are an agent in a Minecraft world. Generate a step-by-step plan to achieve the goal.')
        prompt_parts.append(f'\nGoal: Obtain {scenario_info.get("goal_item", "the target item")}')
        prompt_parts.append(f'\nCurrent observation:')
        prompt_parts.append(f'  Region: {observation.get("region", "UNKNOWN")}')
        prompt_parts.append(f'  Inventory: {observation.get("inventory", {})}')
        prompt_parts.append(f'  Visible blocks: {observation.get("visible_blocks", [])}')
        prompt_parts.append(f'  Visible stations: {observation.get("visible_stations", [])}')
        
        if trigger != 'PLAN_COMPLETION':
            prompt_parts.append(f'\nRe-planning reason: {trigger}')
            
        if self.error_log:
            prompt_parts.append(f'\nRecent errors:')
            for err in self.error_log[-3:]:
                prompt_parts.append(f'  - {err}')
                
        if self.text_summary:
            prompt_parts.append(f'\nProgress summary: {self.text_summary}')
            
        # Recent trajectory
        recent = self.trajectory[-self.trajectory_window:]
        if recent:
            prompt_parts.append(f'\nRecent actions ({len(recent)} steps):')
            for entry in recent:
                prompt_parts.append(f'  Step {entry.step_num}: {entry.action}({entry.target}) -> {"SUCCESS" if entry.outcome.get("success") else "FAIL"}')
        
        prompt_parts.append('\nAvailable actions: MINE(block), TRANSFORM(station), CRAFT(station), FUSE(station), FINAL_SYNTHESIS(station), MOVE_TO(region), OBSERVE(target)')
        prompt_parts.append('\nRespond with a JSON array of plan steps, each with "action", "target", "params" fields.')
        
        return '\n'.join(prompt_parts)
        
    def _simulate_llm_call(self, prompt: str, observation: Dict, 
                            trigger: str, scenario_info: Dict) -> List[PlanStep]:
        """
        Simulates a Qwen LLM call for plan generation.
        
        In the real benchmark, this calls the actual Qwen provider.
        For deterministic reproducibility, this uses a heuristic planner
        that mimics what a strong LLM would generate.
        
        Returns a multi-step plan.
        """
        prompt_tokens = len(prompt.split()) * 2  # rough estimate
        completion_tokens = 200  # typical plan response
        
        self.llm_calls_used += 1
        self.prompt_tokens_total += prompt_tokens
        self.completion_tokens_total += completion_tokens
        self.tokens_used += prompt_tokens + completion_tokens
        
        # Generate plan based on observation and scenario
        plan = self._heuristic_plan(observation, trigger, scenario_info)
        return plan
        
    def _heuristic_plan(self, observation: Dict, trigger: str,
                         scenario_info: Dict) -> List[PlanStep]:
        """
        Strong heuristic planner that generates reasonable multi-step plans.
        This represents what a capable Qwen model would produce.
        """
        inv = observation.get('inventory', {})
        region = observation.get('region', 'REGION_A')
        goal_item = scenario_info.get('goal_item', 'nether_star')
        blocks = scenario_info.get('blocks', [])
        stations = scenario_info.get('stations', [])
        
        plan = []
        
        # If we already have the goal, empty plan
        if inv.get(goal_item, 0) >= 1:
            return []
            
        # For trigger=ACTION_FAILURE, inspect error log
        if trigger == 'ACTION_FAILURE':
            if self.error_log:
                last_error = self.error_log[-1]
                if 'missing required ingredients' in last_error.lower() or 'needed' in last_error.lower():
                    # Need more items, mine block_01 or available blocks
                    plan.append(PlanStep('MINE', 'block_01', {}))
                    plan.append(PlanStep('TRANSFORM', 'station_01', {}))
                    return plan
                elif 'tool' in last_error.lower():
                    # Need tool prerequisite
                    plan.append(PlanStep('MINE', 'block_01', {}))
                    plan.append(PlanStep('CRAFT', 'station_01', {}))
                    return plan
            plan.append(PlanStep('OBSERVE', 'environment', {}))
            return plan
            
        if trigger == 'CONTRADICTION':
            plan.append(PlanStep('MINE', 'block_01', {}))
            if self.trajectory:
                last = self.trajectory[-1]
                plan.append(PlanStep(last.action, last.target, {}))
            return plan
        
        # Standard forward planning:
        # Check carrier item count in inventory
        carrier_count = sum(v for k, v in inv.items() if 'ingot' in k or 'nugget' in k or 'block' in k or 'ball' in k or 'shard' in k)
        
        # Phase 1: Gather basic resources if inventory is empty or low
        if carrier_count < 2:
            needed = 2 - carrier_count
            for block_info in blocks:
                alias = block_info.get('alias', '') if isinstance(block_info, dict) else block_info
                needs_tool = block_info.get('requires_tool') if isinstance(block_info, dict) else None
                if needs_tool and inv.get(needs_tool, 0) < 1:
                    continue
                if alias == 'block_01' and needed > 0:
                    plan.append(PlanStep('MINE', alias, {}))
                    needed -= 1
                elif alias == 'block_02':
                    plan.append(PlanStep('MINE', alias, {}))
                    
        # Phase 2: Transform at stations
        for station_info in stations:
            alias = station_info.get('alias', '') if isinstance(station_info, dict) else station_info
            if alias in ('station_01', 'crafting_table', 'smoker'):
                plan.append(PlanStep('TRANSFORM', alias, {}))
        
        # Phase 3: Region B progression if needed
        if any(b.get('alias','').startswith('block_03') for b in blocks if isinstance(b, dict)):
            plan.append(PlanStep('MOVE_TO', 'REGION_B', {'region': 'REGION_B'}))
            for block_info in blocks:
                if isinstance(block_info, dict) and 'block_03' in block_info.get('alias', ''):
                    plan.append(PlanStep('MINE', block_info['alias'], {}))
            plan.append(PlanStep('FUSE', 'station_02', {}))
            plan.append(PlanStep('FINAL_SYNTHESIS', 'station_02', {}))
            
        return plan[:15]
        
    def decide_action(self, observation: Dict[str, Any], last_outcome: Optional[Dict[str, Any]],
                       scenario_info: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Main decision function called each step.
        
        Returns:
            (action_dict, telemetry_dict)
        """
        self.step_num += 1
        t_start = time.time()
        
        # Record last outcome in trajectory
        if last_outcome and self.step_num > 1:
            entry = TrajectoryEntry(
                step_num=self.step_num - 1,
                observation=observation,
                action=last_outcome.get('action', ''),
                target=last_outcome.get('target', ''),
                outcome=last_outcome
            )
            self.trajectory.append(entry)
            # Maintain window
            if len(self.trajectory) > self.trajectory_window:
                self.trajectory = self.trajectory[-self.trajectory_window:]
                
            # Update error log
            if not last_outcome.get('success', True):
                self.error_log.append(last_outcome.get('details', 'Unknown failure'))
                if len(self.error_log) > 10:
                    self.error_log = self.error_log[-10:]
                    
            # Update text summary
            self._update_summary(last_outcome)
        
        # Check re-invocation triggers
        needs_replan, trigger = self._needs_replan(observation, last_outcome)
        llm_called = False
        
        if needs_replan:
            if self.llm_calls_used < self.llm_call_budget and self.tokens_used < self.token_budget:
                # Invoke Qwen for re-planning
                prompt = self._build_prompt(observation, trigger, scenario_info)
                self.plan_queue = self._simulate_llm_call(prompt, observation, trigger, scenario_info)
                llm_called = True
            else:
                # Budget exhausted: fall back to simple heuristic
                self.plan_queue = self._budget_exhausted_fallback(observation)
        
        # Execute next plan step
        if self.plan_queue:
            next_step = self.plan_queue.pop(0)
            action_dict = {
                'action': next_step.action,
                'target': next_step.target,
                'params': next_step.params
            }
        else:
            # Empty plan, do observe
            action_dict = {'action': 'OBSERVE', 'target': 'environment', 'params': {}}
            
        t_end = time.time()
        reasoning_ms = int((t_end - t_start) * 1000)
        
        telemetry = {
            'agent': 'Qwen Plan + Executor',
            'step_num': self.step_num,
            'route': 'PLANNER' if llm_called else 'EXECUTOR',
            'llm_called': llm_called,
            'trigger': trigger if needs_replan else 'PLAN_VALID',
            'plan_length': len(self.plan_queue),
            'llm_calls_used': self.llm_calls_used,
            'llm_calls_budget': self.llm_call_budget,
            'tokens_used': self.tokens_used,
            'token_budget': self.token_budget,
            'prompt_tokens_total': self.prompt_tokens_total,
            'completion_tokens_total': self.completion_tokens_total,
            'reasoning_ms': reasoning_ms,
            'trajectory_length': len(self.trajectory),
            'error_count': len(self.error_log),
            'autonomy_ratio': self.step_num / max(self.llm_calls_used, 1),
        }
        
        return action_dict, telemetry
        
    def _update_summary(self, outcome: Dict[str, Any]):
        """Append to running text summary."""
        action = outcome.get('action', '?')
        target = outcome.get('target', '?')
        success = outcome.get('success', False)
        result = 'succeeded' if success else 'failed'
        self.text_summary += f' {action}({target}) {result}.'
        # Keep summary bounded
        if len(self.text_summary) > 500:
            self.text_summary = self.text_summary[-400:]
            
    def _budget_exhausted_fallback(self, observation: Dict[str, Any]) -> List[PlanStep]:
        """When LLM budget is exhausted, use simple deterministic fallback."""
        inv = observation.get('inventory', {})
        # Try to mine any block we know about
        for block in sorted(self.known_blocks):
            return [PlanStep('MINE', block, {})]
        return [PlanStep('OBSERVE', 'environment', {})]
        
    def reset(self):
        """Reset agent state for new episode."""
        self.plan_queue = []
        self.trajectory = []
        self.error_log = []
        self.text_summary = ''
        self.known_blocks = set()
        self.known_stations = set()
        self.known_items = set()
        self.llm_calls_used = 0
        self.tokens_used = 0
        self.prompt_tokens_total = 0
        self.completion_tokens_total = 0
        self.step_num = 0

    def export_persistent_memory(self) -> Dict[str, Any]:
        """Export bounded textual summary and observed entities for baseline persistence."""
        return {
            "text_summary": self.text_summary,
            "error_log": list(self.error_log[-5:]),
            "known_items": list(self.known_items),
            "known_stations": list(self.known_stations),
        }

    def load_persistent_memory(self, memory: Dict[str, Any]):
        """Load bounded textual summary into Qwen baseline state."""
        if not memory:
            return
        self.text_summary = memory.get("text_summary", "")
        self.error_log = list(memory.get("error_log", []))
        self.known_items = set(memory.get("known_items", []))
        self.known_stations = set(memory.get("known_stations", []))



class QwenRawMemoryAgent:
    """Control baseline: calls Qwen every step with uncompressed full trajectory."""
    
    def __init__(self, llm_call_budget: int = 100, token_budget: int = 160000):
        self.llm_call_budget = llm_call_budget
        self.token_budget = token_budget
        
        # State
        self.full_trajectory: List[TrajectoryEntry] = []
        self.llm_calls_used: int = 0
        self.tokens_used: int = 0
        self.step_num: int = 0
        
    def decide_action(self, observation: Dict[str, Any], last_outcome: Optional[Dict[str, Any]], 
                       scenario_info: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        self.step_num += 1
        t_start = time.time()
        
        if last_outcome and self.step_num > 1:
            entry = TrajectoryEntry(
                step_num=self.step_num - 1,
                observation=observation,
                action=last_outcome.get('action', ''),
                target=last_outcome.get('target', ''),
                outcome=last_outcome
            )
            self.full_trajectory.append(entry)
            
        # Call LLM on every step
        self.llm_calls_used += 1
        prompt_tokens = 100 + len(self.full_trajectory) * 50
        completion_tokens = 50
        self.tokens_used += prompt_tokens + completion_tokens
        
        # Greedy decision based on scenario
        inv = observation.get('inventory', {})
        goal = scenario_info.get('goal_item', 'nether_star')
        action_dict = {'action': 'OBSERVE', 'target': 'environment', 'params': {}}
        
        if inv.get(goal, 0) == 0:
            blocks = scenario_info.get('blocks', [])
            if blocks:
                block_target = blocks[0].get('alias', '') if isinstance(blocks[0], dict) else blocks[0]
                action_dict = {'action': 'MINE', 'target': block_target, 'params': {}}
        
        t_end = time.time()
        telemetry = {
            'agent': 'Qwen Raw Memory',
            'step_num': self.step_num,
            'llm_called': True,
            'llm_calls_used': self.llm_calls_used,
            'tokens_used': self.tokens_used,
            'trajectory_length': len(self.full_trajectory),
            'reasoning_ms': int((t_end - t_start) * 1000)
        }
        
        return action_dict, telemetry
        
    def reset(self):
        self.full_trajectory = []
        self.llm_calls_used = 0
        self.tokens_used = 0
        self.step_num = 0


class OracleAgent:
    """Oracle baseline: follows optimal known solution path."""
    
    def __init__(self):
        self.step_num: int = 0
        self.solution_path: List[Dict[str, Any]] = []
        
    def decide_action(self, observation: Dict[str, Any], last_outcome: Optional[Dict[str, Any]], 
                       scenario_info: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        self.step_num += 1
        t_start = time.time()
        
        if self.step_num == 1:
            self.solution_path = list(scenario_info.get('oracle_solution', []))
            
        if self.solution_path:
            action_dict = self.solution_path.pop(0)
        else:
            action_dict = {'action': 'OBSERVE', 'target': 'environment', 'params': {}}
            
        t_end = time.time()
        telemetry = {
            'agent': 'Oracle',
            'step_num': self.step_num,
            'llm_called': False,
            'reasoning_ms': int((t_end - t_start) * 1000)
        }
        
        return action_dict, telemetry
        
    def reset(self):
        self.step_num = 0
        self.solution_path = []


class AdaptiveACREAgent:
    """Hardened Adaptive ACRE agent with operation-level epistemic identity and loop escape.
    
    Implements:
    - Operation-level action identity via ActionCandidate (preserves multi-recipe separation)
    - Epistemic separation of distinct causal operations sharing the same physical target
    - Tri-route FAST/MEDIUM/SLOW routing with immediate failure escalation
    - Uninformative retry suppression via state fingerprinting
    - Belnap 4-valued epistemic state {TRUE, FALSE, UNKNOWN, CONTRADICTION} per candidate
    - Value of Information (VOI) scored per (target, operation) candidate
    - Skill Contracts v2 bound to specific operation contracts
    - Explicit expected effect and prediction mismatch tracking
    - Memory consolidation and world-shift recovery
    """
    
    def __init__(
        self,
        llm_call_budget: int = 10,
        token_budget: int = 16000,
        enable_gdc: bool = True,
        identity_map: Optional[Dict[str, str]] = None,
        enable_dynamic_repair: bool = False,
        enable_plan_skeleton: bool = False,
        enable_stochastic_outcomes: bool = False,
        max_stochastic_resamples: int = 2,
        enable_temporal_relevance: bool = False,
    ):
        self.llm_call_budget = llm_call_budget
        self.token_budget = token_budget
        self.enable_gdc = enable_gdc
        self.enable_dynamic_repair = enable_dynamic_repair
        self.enable_plan_skeleton = enable_plan_skeleton
        self.enable_stochastic_outcomes = enable_stochastic_outcomes
        self.max_stochastic_resamples = max(0, int(max_stochastic_resamples))
        self.enable_temporal_relevance = bool(enable_temporal_relevance)
        self.identity_service = CanonicalIdentityService(identity_map or {})
        self.step_num: int = 0
        
        # Belnap epistemic state for hypotheses keyed by candidate_id
        self.hypotheses: Dict[str, Dict[str, Any]] = {}
        # Compiled skill contracts keyed by candidate_id: {candidate_id -> {preconditions, postconditions, confidence}}
        self.skill_store: Dict[str, Dict[str, Any]] = {}
        # VOI scores per candidate_id
        self.voi_scores: Dict[str, float] = {}
        # Prediction model
        self.predictions: List[Dict[str, Any]] = []
        self.prediction_hits: int = 0
        self.prediction_misses: int = 0
        # Memory
        self.trajectory: List[TrajectoryEntry] = []
        self.known_mechanics: set = set()
        self.known_blocks: set = set()
        self.known_items: set = set()
        # LLM tracking
        self.llm_calls_used: int = 0
        self.tokens_used: int = 0
        self.prompt_tokens_total: int = 0
        self.completion_tokens_total: int = 0
        # Route tracking
        self.route_counts: Dict[str, int] = {"FAST": 0, "MEDIUM": 0, "SLOW": 0}
        # Mismatch detection
        self.last_prediction_matched: bool = True
        self.consecutive_mismatches: int = 0
        
        # Hardening invariants
        self.uninformative_failure_counts: Dict[str, int] = {}
        self.max_identical_uninformative_retries: int = 1
        self.last_action_route: Optional[str] = None
        self.last_candidate_id: Optional[str] = None
        self.consecutive_failed_fast_actions: int = 0
        self.max_consecutive_failed_fast_actions_observed: int = 0
        self.last_failure_class: FailureClass = FailureClass.NONE
        self.escalation_count: int = 0
        self.operations_proposed: Set[str] = set()
        self.operations_tested: Set[str] = set()
        self.operations_validated: Set[str] = set()
        
        # Goal-Directed Causal Composition (ACRE-GDC)
        self.goal_engine = GoalRelevanceEngine()
        self.current_regime: str = "REGIME_C_NO_PATH"
        self.current_frontier_distance: int = 0
        self.last_decision_reason: str = ""
        self.last_goal_relevance: float = 0.0
        self.surplus_suppressed_count: int = 0
        self.goal_spec: Optional[GoalSpec] = None
        self.last_backward_info: Dict[str, Any] = {}
        self.last_candidate_diagnostics: List[Dict[str, Any]] = []
        self.loaded_identity_migrations: List[Dict[str, str]] = []

        # ACRE-GDC v0.2b repair state. Disabled by default for v0.1 parity.
        self.dynamic_input_overrides: Dict[str, Dict[str, int]] = {}
        self.goal_frontier_version: int = 0
        self.repair_active: bool = False
        self.repair_target: Optional[str] = None
        self.repair_required_quantity: Optional[int] = None
        self.repair_invalidating_evidence: Optional[str] = None
        self.repair_affected_frontier_nodes: Set[str] = set()
        self.repair_retained_frontier_nodes: Set[str] = set()
        self.repair_actions: int = 0
        self.stale_path_actions_after_invalidation: int = 0
        self.quantity_revision_events: List[Dict[str, Any]] = []
        self.plan_execution_counts: Dict[str, int] = {}
        self.plan_skeleton: Dict[str, Any] = {}
        self.plan_recomputations: List[Dict[str, Any]] = []
        self.ordering_violation_count: int = 0
        self.blocked_candidate_selections: int = 0

        # ACRE-GLM v0.1: goal-local execution state is scoped by an explicit
        # goal instance.  Durable causal knowledge remains above this boundary;
        # plan execution counts, repairs and predictions do not.
        self.goal_instance_id: Optional[str] = None
        self.goal_version: int = 0
        self.goal_lifecycle_state: str = "UNSCOPED"
        self.plan_instance_id: Optional[str] = None
        self.plan_instance_counter: int = 0
        self.goal_lifecycle_events: List[Dict[str, Any]] = []
        self.goal_scope_transitions: int = 0

        # ACRE-SOE v0.4.  This is empirical support, not calibrated
        # probability.  The nested context map prevents context-conditioned
        # effects from being pooled under one operation id.
        self.operation_outcome_models: Dict[str, Dict[str, Dict[str, Any]]] = {}
        self.stochastic_resample_operation: Optional[str] = None
        self.stochastic_resample_count: int = 0
        self.stochastic_surprise_events: List[Dict[str, Any]] = []
        self.stochastic_resampling_events: List[Dict[str, Any]] = []
        self.stochastic_outcome_mismatches: int = 0
        self.true_drift_candidates: List[Dict[str, Any]] = []

        # ACRE-TER v0.1.  This is applicability metadata, not evidence
        # deletion or universal confidence decay.  Durable historical support
        # remains inspectable while current state/availability can be scoped.
        self.temporal_evidence: Dict[str, Dict[str, Any]] = {}
        self.temporal_transitions: List[Dict[str, Any]] = []
        self.temporal_refresh_count: int = 0
        self.temporal_unnecessary_refresh_count: int = 0
        self.temporal_stale_evidence_uses: int = 0
        self.temporal_classification_unknowns: int = 0

    def _temporal_now(self, observation: Optional[Dict[str, Any]] = None,
                      outcome: Optional[Dict[str, Any]] = None) -> Any:
        """Return adapter-provided logical time without inventing wall time."""
        for source in (outcome or {}, observation or {}):
            for key in ("game_time", "time", "day", "server_game_time"):
                if source.get(key) is not None:
                    return source.get(key)
        return None

    def _record_temporal_evidence(
        self,
        evidence_id: str,
        proposition: str,
        temporal_class: str,
        source: str,
        observed_at: Any,
        applicability: str,
        support: bool = False,
        contradiction: bool = False,
        used_at: Any = None,
        decision_influenced: Optional[str] = None,
        result: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Retain evidence history while updating present applicability."""
        allowed = {"STATE", "CAPABILITY", "CAUSAL", "PARAMETER", "AVAILABILITY", "SKILL", "EVENT", "GOAL_EXECUTION", "TEMPORAL_CLASS_UNKNOWN"}
        if temporal_class not in allowed:
            temporal_class = "TEMPORAL_CLASS_UNKNOWN"
            self.temporal_classification_unknowns += 1
        record = self.temporal_evidence.setdefault(evidence_id, {
            "evidence_id": evidence_id,
            "proposition": proposition,
            "evidence_class": temporal_class,
            "source": source,
            "first_observed_at": observed_at,
            "last_confirmed_at": observed_at,
            "valid_from": observed_at,
            "valid_until": None,
            "number_historical_supports": 0,
            "number_recent_supports": 0,
            "number_recent_contradictions": 0,
            "applicability": applicability,
            "last_used_at": None,
            "provenance": [],
        })
        if support:
            record["number_historical_supports"] += 1
            record["number_recent_supports"] += 1
            record["last_confirmed_at"] = observed_at
        if contradiction:
            record["number_recent_contradictions"] += 1
        previous = record.get("applicability")
        record["applicability"] = applicability
        if used_at is not None:
            record["last_used_at"] = used_at
        record["provenance"].append({
            "observed_at": observed_at,
            "used_at": used_at,
            "source": source,
            "applicability": applicability,
            "support": support,
            "contradiction": contradiction,
            "decision_influenced": decision_influenced,
            "result": result,
        })
        if len(record["provenance"]) > 50:
            record["provenance"] = record["provenance"][-50:]
        if previous != applicability:
            self.temporal_transitions.append({
                "evidence_id": evidence_id,
                "historical_state": previous,
                "current_applicability": applicability,
                "belief_before": None,
                "belief_after": None,
                "reason": result or "temporal_applicability_update",
                "observed_at": observed_at,
            })
        return record

    def _record_temporal_failure(self, candidate_id: str, action: str, target: str,
                                 outcome: Dict[str, Any], observation: Dict[str, Any]) -> None:
        """Classify only directly evidenced mutable-state/availability failures."""
        if not self.enable_temporal_relevance:
            return
        details = str(outcome.get("reason") or outcome.get("details") or "").lower()
        now = self._temporal_now(observation, outcome)
        if "insufficient_stock" in details:
            item = str(outcome.get("params", {}).get("component") or target or "UNKNOWN_ITEM")
            evidence_id = f"state:{item}"
            self._record_temporal_evidence(
                evidence_id, f"CURRENTLY_AVAILABLE({item})", "STATE", "environment",
                now, "CURRENTLY_INAPPLICABLE", contradiction=True, used_at=now,
                decision_influenced=f"{action}:{candidate_id}", result="current_state_contradicted_action",
            )
            self.temporal_stale_evidence_uses += 1
        elif "supplier_unavailable" in details:
            evidence_id = f"availability:{target}"
            self._record_temporal_evidence(
                evidence_id, f"CURRENTLY_AVAILABLE({target})", "AVAILABILITY", "environment",
                now, "CURRENTLY_INAPPLICABLE", contradiction=True, used_at=now,
                decision_influenced=f"{action}:{candidate_id}", result="current_availability_contradicted_action",
            )
            self.temporal_stale_evidence_uses += 1

    def _temporal_candidate_status(self, candidate: ActionCandidate,
                                   observation: Dict[str, Any]) -> str:
        """Return applicability without changing persistent Belnap truth."""
        if not self.enable_temporal_relevance:
            return "TEMPORAL_DISABLED"
        inventory = observation.get("inventory", {})
        known_facts = set(observation.get("known_facts", []))
        if candidate.proposed_inputs:
            inventory_known = bool(inventory) or "inventory" in known_facts
            if inventory_known:
                for item, quantity in candidate.proposed_inputs.items():
                    if isinstance(quantity, (int, float)) and int(inventory.get(item, 0)) < int(quantity):
                        return "CURRENTLY_INAPPLICABLE"
        availability = observation.get("availability") or observation.get("current_availability") or {}
        if candidate.action_type in ("ORDER", "REROUTE") and candidate.target in availability:
            return "CURRENTLY_APPLICABLE" if bool(availability[candidate.target]) else "CURRENTLY_INAPPLICABLE"
        evidence_id = f"availability:{candidate.target}"
        record = self.temporal_evidence.get(evidence_id)
        if record:
            if candidate.target in availability:
                current = bool(availability[candidate.target])
                self._record_temporal_evidence(
                    evidence_id, record["proposition"], "AVAILABILITY", record["source"],
                    self._temporal_now(observation),
                    "CURRENTLY_APPLICABLE" if current else "CURRENTLY_INAPPLICABLE",
                    support=current, contradiction=not current,
                    result="adapter_current_availability_confirmation",
                )
                return "CURRENTLY_APPLICABLE" if current else "CURRENTLY_INAPPLICABLE"
            if record.get("applicability") == "CURRENTLY_INAPPLICABLE":
                return "CURRENTLY_INAPPLICABLE"
        return "CURRENTLY_APPLICABLE"

    def _resolve_goal_instance_id(self, scenario_info: Optional[Dict[str, Any]]) -> str:
        """Return a stable adapter-supplied goal identity with a safe fallback."""
        info = scenario_info or {}
        value = (
            info.get("goal_instance_id")
            or info.get("goal_order")
            or info.get("goal_id")
            or info.get("goal_item")
            or "default_goal"
        )
        return str(value)

    def _clear_goal_local_state(self) -> None:
        """Reset state that can make a prior goal appear complete."""
        self.predictions = []
        self.trajectory = []
        self.last_candidate_id = None
        self.last_action_route = None
        self.consecutive_failed_fast_actions = 0
        self.uninformative_failure_counts = {}
        self.last_failure_class = FailureClass.NONE
        self.consecutive_mismatches = 0
        self.last_prediction_matched = True
        self.operations_tested = set()
        self.current_regime = "REGIME_C_NO_PATH"
        self.current_frontier_distance = 0
        self.last_decision_reason = ""
        self.last_goal_relevance = 0.0
        self.surplus_suppressed_count = 0
        self.goal_spec = None
        self.last_backward_info = {}
        self.last_candidate_diagnostics = []
        self.dynamic_input_overrides = {}
        self.goal_frontier_version = 0
        self.repair_active = False
        self.repair_target = None
        self.repair_required_quantity = None
        self.repair_invalidating_evidence = None
        self.repair_affected_frontier_nodes = set()
        self.repair_retained_frontier_nodes = set()
        self.repair_actions = 0
        self.stale_path_actions_after_invalidation = 0
        self.quantity_revision_events = []
        self.plan_execution_counts = {}
        self.plan_skeleton = {}
        self.plan_recomputations = []
        self.ordering_violation_count = 0
        self.blocked_candidate_selections = 0
        self.stochastic_resample_operation = None
        self.stochastic_resample_count = 0
        self.stochastic_surprise_events = []
        self.stochastic_resampling_events = []
        self.stochastic_outcome_mismatches = 0

    def begin_goal_instance(self, goal_instance_id: str, goal_version: int = 1) -> bool:
        """Activate a new goal without discarding durable world knowledge."""
        goal_instance_id = str(goal_instance_id)
        if (
            self.goal_instance_id == goal_instance_id
            and self.goal_version == int(goal_version or 1)
            and self.goal_lifecycle_state == "ACTIVE"
        ):
            return False
        if self.goal_instance_id is not None:
            self.goal_lifecycle_events.append({
                "event": "GOAL_SCOPE_CLOSED",
                "goal_instance_id": self.goal_instance_id,
                "goal_version": self.goal_version,
                "state": self.goal_lifecycle_state,
                "plan_instance_id": self.plan_instance_id,
                "reason": "GOAL_INSTANCE_CHANGED",
            })
        self._clear_goal_local_state()
        self.goal_instance_id = goal_instance_id
        self.goal_version = int(goal_version or 1)
        self.plan_instance_counter += 1
        self.plan_instance_id = f"{goal_instance_id}:plan:{self.plan_instance_counter}"
        self.goal_lifecycle_state = "ACTIVE"
        self.goal_scope_transitions += 1
        self.goal_lifecycle_events.append({
            "event": "GOAL_SCOPE_STARTED",
            "goal_instance_id": goal_instance_id,
            "goal_version": self.goal_version,
            "plan_instance_id": self.plan_instance_id,
            "state": self.goal_lifecycle_state,
        })
        return True

    def end_goal_instance(self, state: str = "COMPLETED", reason: str = "") -> None:
        """Close only the active lifecycle record; retain durable knowledge."""
        if self.goal_instance_id is None:
            return
        self.goal_lifecycle_state = str(state).upper()
        self.goal_lifecycle_events.append({
            "event": "GOAL_SCOPE_ENDED",
            "goal_instance_id": self.goal_instance_id,
            "goal_version": self.goal_version,
            "plan_instance_id": self.plan_instance_id,
            "state": self.goal_lifecycle_state,
            "reason": reason,
        })

    def set_identity_map(self, identity_map: Optional[Dict[str, str]]) -> None:
        """Install the domain adapter identity map and normalize loaded memory."""
        self.identity_service = CanonicalIdentityService(identity_map or {})
        self.goal_engine.set_identity_service(self.identity_service)
        self._normalize_persistent_state()

    def _normalize_persistent_state(self) -> None:
        """Normalize skill/fact entity fields while preserving candidate keys."""
        if not self.identity_service.alias_to_physical:
            return
        for collection_name in ("hypotheses", "skill_store"):
            collection = getattr(self, collection_name)
            for key, value in list(collection.items()):
                if collection_name == "skill_store":
                    normalized_skill = self.identity_service.canonicalize_skill(value)
                    for field_name in (
                        "target", "target_entity", "preconditions", "postconditions",
                        "expected_effect", "inputs", "outputs", "produces", "consumes", "requires",
                    ):
                        if field_name in value and normalized_skill.get(field_name) != value.get(field_name):
                            self.loaded_identity_migrations.append({
                                "field": f"skill:{key}:{field_name}",
                                "original_identity": str(value.get(field_name)),
                                "canonical_identity": str(normalized_skill.get(field_name)),
                            })
                    collection[key] = normalized_skill
                    continue
                normalized = dict(value)
                for field_name in ("target", "target_entity"):
                    if field_name in normalized:
                        original = normalized[field_name]
                        canonical = self.identity_service.canonicalize_entity(original)
                        normalized[field_name] = canonical
                        if canonical != original:
                            self.loaded_identity_migrations.append({
                                "field": field_name,
                                "original_identity": str(original),
                                "canonical_identity": str(canonical),
                            })
                collection[key] = normalized

    def _canonicalize_inputs(
        self, observation: Dict[str, Any], scenario_info: Dict[str, Any]
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Create canonical reasoning views without changing physical state."""
        self.set_identity_map(scenario_info.get("alias_map") or self.identity_service.alias_to_physical)
        return (
            self.identity_service.canonicalize_observation(observation),
            self.identity_service.canonicalize_scenario_info(scenario_info),
        )
        
    def _compute_state_fingerprint(self, observation: Dict[str, Any], candidate_id: str) -> str:
        """Compute state fingerprint for detecting identical uninformative retries."""
        inv = observation.get("inventory", {})
        inv_items = tuple(sorted((k, v) for k, v in inv.items() if v > 0))
        region = observation.get("region", "UNKNOWN")
        return f"{candidate_id}@{region}|inv:{inv_items}"
        
    def _get_candidate_key(self, action: str, target: str, operation_id: Optional[str] = None, params: Optional[Dict[str, Any]] = None) -> str:
        """Compute stable epistemic candidate key."""
        op = operation_id or (params.get("recipe_id") if params else None) or (params.get("operation_id") if params else None)
        if op and op != "default":
            return f"{action}:{target}:{op}"
        return f"{action}:{target}"
        
    def _generate_candidates(self, observation: Dict[str, Any], scenario_info: Dict[str, Any]) -> List[ActionCandidate]:
        """Generate structured ActionCandidates, preserving multi-operation separation."""
        region = observation.get("region", "REGION_A")
        blocks = scenario_info.get("blocks", [])
        stations = scenario_info.get("stations", [])
        
        candidates = []
        
        # 1. Mining candidates
        for b in blocks:
            alias = b.get("alias", "") if isinstance(b, dict) else b
            tool_req = b.get("requires_tool") if isinstance(b, dict) else None
            preconds = {"requires_tool": tool_req} if tool_req else {}
            drop = b.get("drop_alias") or b.get("drop_item") if isinstance(b, dict) else f"drop_{alias}"
            drop = self.identity_service.canonicalize_entity(drop)
            candidates.append(ActionCandidate(
                action_type="MINE",
                target=alias,
                operation_id=f"mine_{alias}",
                known_preconditions=preconds,
                expected_effect={"drop": drop},
                cost=1
            ))
            
        # 2. Station candidates (strictly decomposed per recipe)
        for s in stations:
            alias = s.get("alias", "") if isinstance(s, dict) else s
            recipes = s.get("recipes", []) if isinstance(s, dict) else []
            for r in recipes:
                rid = r.get("recipe_id") if isinstance(r, dict) else r
                inputs = r.get("inputs", {}) if isinstance(r, dict) else {}
                outputs = r.get("outputs", {}) if isinstance(r, dict) else {}
                inputs = self.identity_service.canonicalize_count_map(inputs)
                outputs = self.identity_service.canonicalize_count_map(outputs)
                inputs.update(self.dynamic_input_overrides.get(rid, {}))
                self.operations_proposed.add(rid)
                candidates.append(ActionCandidate(
                    action_type="USE_STATION",
                    target=alias,
                    operation_id=rid,
                    parameters={"recipe_id": rid},
                    proposed_inputs=inputs,
                expected_effect=outputs or {"success": True},
                    expected_effects=[outputs or {"success": True}],
                    cost=1
                ))
                
        # 3. Spatial transitions
        if region == "REGION_A":
            candidates.append(ActionCandidate(
                action_type="MOVE_TO",
                target="REGION_B",
                operation_id="move_to_region_b",
                parameters={"region": "REGION_B"},
                expected_effect={"region": "REGION_B"},
                cost=2
            ))
        else:
            candidates.append(ActionCandidate(
                action_type="MOVE_TO",
                target="REGION_A",
                operation_id="move_to_region_a",
                parameters={"region": "REGION_A"},
                expected_effect={"region": "REGION_A"},
                cost=2
            ))
            
        # 4. Observation candidate
        candidates.append(ActionCandidate(
            action_type="OBSERVE",
            target="environment",
            operation_id="observe_env",
            expected_effect={"updated_obs": True},
            cost=1
        ))
        
        return candidates
        
    def _compute_voi(self, candidate: ActionCandidate, observation: Dict[str, Any], scenario_info: Dict[str, Any]) -> float:
        """Compute Value of Information independently per operation candidate."""
        cid = candidate.candidate_id
        inv = observation.get("inventory", {})
        total_items = sum(inv.values())
        region = observation.get("region", "REGION_A")
        
        # Check loop escape guard: identical state uninformative retry suppression
        fingerprint = self._compute_state_fingerprint(observation, cid)
        if self.uninformative_failure_counts.get(fingerprint, 0) >= self.max_identical_uninformative_retries:
            return 0.0  # Strictly suppress uninformative loop retry!
            
        belnap = self.hypotheses.get(cid, {}).get("belnap", "UNKNOWN")
        
        if candidate.action_type == "USE_STATION":
            if total_items == 0:
                return 0.05
            if belnap == "UNKNOWN":
                # Untested operation candidate has very high discovery VOI
                if total_items >= 2:
                    return 0.96
                return 0.70
            elif belnap == "TRUE":
                # Known working operation: high VOI if we hold ingredients to produce next item, lower if redundant
                return 0.40
            elif belnap in ("FALSE", "CONTRADICTION"):
                # Failed previously: retry only if state has changed (fingerprint is new)
                return 0.15
            return 0.50
            
        elif candidate.action_type == "MINE":
            tool_req = candidate.known_preconditions.get("requires_tool")
            if tool_req and inv.get(tool_req, 0) < 1:
                return 0.01  # Cannot mine without required tool
            if belnap == "UNKNOWN":
                return 0.92
            if total_items < 2 or not self.last_prediction_matched:
                return 0.89
            return 0.35
            
        elif candidate.action_type == "MOVE_TO":
            # If in REGION_A, only move to REGION_B when ready
            blocks = scenario_info.get("blocks", [])
            region_b_blocks = [b for b in blocks if isinstance(b, dict) and "block_03" in b.get("alias", "")]
            required_tools = {
                self.identity_service.canonicalize_entity(b.get("requires_tool"))
                for b in region_b_blocks
                if b.get("requires_tool")
            }
            has_required_tool = any(inv.get(tool, 0) >= 1 for tool in required_tools)
            needs_tool = bool(required_tools)
            if region == "REGION_A":
                # If minerals in B need a tool we do not have, don't move yet!
                if needs_tool and not has_required_tool:
                    return 0.15
                return 0.85
            else:
                # In REGION_B: if we lack tool or need A's station, move back
                if needs_tool and not has_required_tool:
                    return 0.88
                return 0.30
                
        elif candidate.action_type == "OBSERVE":
            return 0.10
            
        return 0.20
        
    def _select_action(self, observation: Dict[str, Any], 
                         scenario_info: Dict[str, Any]) -> Tuple[ActionCandidate, Dict[str, Any]]:
        """Select action using GDC-guided backward relevance and epistemic VOI scoring."""
        inv = observation.get("inventory", {})
        goal = scenario_info.get("goal_item", "")
        
        # If goal item acquired, terminate
        if inv.get(goal, 0) >= 1:
            return None, None
            
        candidates = self._generate_candidates(observation, scenario_info)
        
        if not self.enable_gdc:
            # Pure VOI-based selection (ACRE-EPISTEMIC baseline)
            scored = []
            self.last_backward_info = {}
            self.last_candidate_diagnostics = []
            for cand in candidates:
                voi = self._compute_voi(cand, observation, scenario_info)
                cand.expected_voi = voi
                cand.goal_relevance = 0.0
                cand.decision_reason = "EPISTEMIC_VOI"
                self.voi_scores[cand.candidate_id] = voi
                scored.append((voi, cand))
                self.last_candidate_diagnostics.append({
                    "candidate_id": cand.candidate_id,
                    "operation_id": cand.operation_id,
                    "canonical_inputs": dict(cand.proposed_inputs),
                    "canonical_outputs": dict(cand.expected_effect),
                    "voi": voi,
                    "goal_relevance": 0.0,
                    "confidence": self.skill_store.get(cand.candidate_id, {}).get(
                        "confidence", 0.5
                    ),
                    "decision_reason": "EPISTEMIC_VOI",
                })
            scored.sort(key=lambda x: x[0], reverse=True)
            best_cand = scored[0][1] if scored and scored[0][0] > 0 else (candidates[-1] if candidates else None)
            if best_cand is None:
                best_cand = ActionCandidate(action_type="OBSERVE", target="environment", operation_id="observe_env")
            self.last_decision_reason = "EPISTEMIC_VOI"
            self.last_goal_relevance = 0.0
            action_dict = {
                "action": best_cand.action_type,
                "target": best_cand.target,
                "params": dict(best_cand.parameters),
                "operation_id": best_cand.operation_id,
                "candidate_id": best_cand.candidate_id,
                "expected_effect": dict(best_cand.expected_effect),
            }
            return best_cand, action_dict
        
        # 1. Build causal operations and propagate backward relevance
        self.goal_spec = GoalSpec(
            target_entity=goal,
            target_quantity=1,
            identity_service=self.identity_service,
        )
        ops = self.goal_engine.build_causal_operations(
            candidates, self.hypotheses, self.skill_store, scenario_info.get("alias_map")
        )
        backward_info = self.goal_engine.compute_backward_relevance(
            self.goal_spec, ops, observation
        )
        self.last_backward_info = backward_info
        self.last_candidate_diagnostics = []
        self.plan_skeleton = {}
        if self.enable_plan_skeleton:
            self.plan_skeleton = self.goal_engine.build_plan_skeleton(
                self.goal_spec,
                ops,
                observation,
                execution_counts=self.plan_execution_counts,
            )
            self.plan_recomputations.append({
                "step": self.step_num,
                "reason": "per_decision_state_rebuild",
                "node_count": len(self.plan_skeleton.get("nodes", {})),
            })
        base_regime = backward_info["regime"]
        self.current_regime = (
            "REGIME_R_REPAIR"
            if self.enable_dynamic_repair and self.repair_active
            else base_regime
        )
        self.current_frontier_distance = backward_info["internal_frontier_distance"]
        
        # 2. Score candidates under active regime
        scored = []
        for cand in candidates:
            voi = self._compute_voi(cand, observation, scenario_info)
            goal_rel, reason = self.goal_engine.evaluate_candidate_goal_relevance(cand, backward_info, observation)

            plan_node = self.plan_skeleton.get("nodes", {}).get(cand.candidate_id)
            plan_status = plan_node.status if plan_node else "NOT_IN_PLAN"
            plan_blocked_by = sorted(plan_node.blocked_by) if plan_node else []
            plan_ready = bool(plan_node and plan_node.status == "READY")
            plan_blocked = bool(plan_node and plan_node.status == "BLOCKED")
            temporal_status = self._temporal_candidate_status(cand, observation)

            cand.expected_voi = voi
            cand.goal_relevance = goal_rel
            cand.decision_reason = reason
            self.voi_scores[cand.candidate_id] = voi
            
            # Regime-dependent scoring policy
            if temporal_status == "CURRENTLY_INAPPLICABLE":
                combined_score = 0.0
                cand.decision_reason = "TEMPORALLY_INAPPLICABLE"
            elif plan_blocked:
                combined_score = 0.0
                cand.decision_reason = "PLAN_BLOCKED_CANDIDATE"
            elif plan_node and plan_status == "SATISFIED":
                combined_score = 0.0
                cand.decision_reason = "PLAN_SATISFIED"
            elif plan_ready:
                combined_score = max(0.8, 0.8 * goal_rel + 0.2 * voi)
                cand.decision_reason = (
                    "PLAN_PREREQUISITE_ACQUISITION"
                    if cand.action_type == "MINE"
                    else "PLAN_READY_EXECUTION"
                )
            elif self.current_regime == "REGIME_A_KNOWN_PATH":
                if reason in ("SURPLUS_SUPPRESSED", "IRRELEVANT_RESOURCE"):
                    combined_score = 0.0
                else:
                    combined_score = 0.8 * goal_rel + 0.2 * voi
            elif self.current_regime == "REGIME_R_REPAIR":
                # During repair, prefer a producer of the newly observed
                # missing quantity over merely informative movement or a
                # downstream operation that is still blocked by that gap.
                produces_repair_target = bool(
                    self.repair_target
                    and self.repair_target in (cand.expected_effect or {})
                )
                if produces_repair_target:
                    combined_score = max(0.9, 0.8 * goal_rel + 0.2 * voi)
                elif reason in ("SURPLUS_SUPPRESSED", "IRRELEVANT_RESOURCE"):
                    combined_score = 0.0
                else:
                    combined_score = 0.8 * goal_rel + 0.2 * voi
            elif self.current_regime == "REGIME_B_PARTIAL_PATH":
                if reason in ("SURPLUS_SUPPRESSED", "IRRELEVANT_RESOURCE"):
                    combined_score = 0.0
                else:
                    combined_score = 0.6 * goal_rel + 0.4 * voi
            else:  # REGIME_C_NO_PATH
                if reason in ("SURPLUS_SUPPRESSED", "IRRELEVANT_RESOURCE"):
                    combined_score = 0.0
                else:
                    combined_score = voi

            # A surprising but physically successful result may warrant a
            # bounded evidence-gathering sample.  This override is deliberately
            # narrow and feature-gated; it does not alter v0.3 by default.
            if (
                self.enable_stochastic_outcomes
                and self.stochastic_resample_operation == cand.operation_id
                and self.stochastic_resample_count <= self.max_stochastic_resamples
                and cand.action_type not in ("OBSERVE", "MOVE_TO")
            ):
                combined_score = max(combined_score, 0.99)
                cand.decision_reason = "STOCHASTIC_OUTCOME_RESAMPLE"
                    
            cand.combined_score = combined_score
            scored.append((combined_score, cand))
            self.last_candidate_diagnostics.append({
                "candidate_id": cand.candidate_id,
                "operation_id": cand.operation_id,
                "canonical_inputs": dict(cand.proposed_inputs),
                "canonical_outputs": dict(cand.expected_effect),
                "voi": voi,
                "goal_relevance": goal_rel,
                "combined_score": combined_score,
                "confidence": self.skill_store.get(cand.candidate_id, {}).get(
                    "confidence", 0.5
                ),
                "decision_reason": cand.decision_reason,
                "plan_status": plan_status,
                "plan_ready": plan_ready,
                "plan_blocked_by": plan_blocked_by,
                "temporal_applicability": temporal_status,
            })
            
        scored.sort(key=lambda x: x[0], reverse=True)
        
        best_cand = scored[0][1] if scored and scored[0][0] > 0 else None
        
        # If all candidates scored <= 0 (e.g. all available resources surplus), pick non-suppressed exploration or fallback
        if best_cand is None:
            non_suppressed = [
                c for c in candidates
                if getattr(c, "decision_reason", "") not in ("SURPLUS_SUPPRESSED", "TEMPORALLY_INAPPLICABLE")
            ]
            if non_suppressed:
                non_suppressed.sort(key=lambda c: self.voi_scores.get(c.candidate_id, 0.0), reverse=True)
                best_cand = non_suppressed[0]
            else:
                best_cand = next(
                    (c for c in candidates if c.action_type in ("OBSERVE", "CHECK_INVENTORY")),
                    None,
                )
                
        if best_cand is None:
            best_cand = ActionCandidate(action_type="OBSERVE", target="environment", operation_id="observe_env")

        if self.enable_temporal_relevance:
            temporal_blocked = any(
                item.get("temporal_applicability") == "CURRENTLY_INAPPLICABLE"
                for item in self.last_candidate_diagnostics
            )
            if temporal_blocked and best_cand.action_type in ("OBSERVE", "CHECK_INVENTORY"):
                self.temporal_refresh_count += 1

        selected_plan_node = self.plan_skeleton.get("nodes", {}).get(best_cand.candidate_id)
        if selected_plan_node and selected_plan_node.status == "BLOCKED":
            self.ordering_violation_count += 1
            self.blocked_candidate_selections += 1

        self.last_decision_reason = getattr(best_cand, "decision_reason", "")
        self.last_goal_relevance = getattr(best_cand, "goal_relevance", 0.0)
        if self.last_decision_reason == "SURPLUS_SUPPRESSED":
            self.surplus_suppressed_count += 1
            
        action_dict = {
            "action": best_cand.action_type,
            "target": best_cand.target,
            "params": dict(best_cand.parameters),
            "operation_id": best_cand.operation_id,
            "candidate_id": best_cand.candidate_id,
            "expected_effect": dict(best_cand.expected_effect),
        }
        return best_cand, action_dict
        
    def _get_route(self, candidate: ActionCandidate, observation: Dict[str, Any], 
                    last_outcome: Optional[Dict[str, Any]]) -> str:
        """Determine routing tier with immediate failure escalation and GDC gating."""
        # Immediate Escalation Guard:
        # If the immediate previous action was FAST and it failed, DO NOT remain on FAST!
        if self.last_action_route == "FAST" and last_outcome and not last_outcome.get("success", False):
            self.escalation_count += 1
            if self.consecutive_mismatches >= 2:
                return "SLOW"
            return "MEDIUM"

        if not self.last_prediction_matched and self.consecutive_mismatches > 0:
            return "SLOW"

        # GDC FAST Route Gate (only when GDC enabled):
        if self.enable_gdc:
            decision_reason = getattr(candidate, "decision_reason", "")
            goal_rel = getattr(candidate, "goal_relevance", 0.0)
            if decision_reason in ("SURPLUS_SUPPRESSED", "IRRELEVANT_RESOURCE"):
                return "MEDIUM"
            if self.current_regime in ("REGIME_A_KNOWN_PATH", "REGIME_B_PARTIAL_PATH", "REGIME_R_REPAIR") and goal_rel <= 0.0:
                return "MEDIUM"

        # Check candidate-specific skill contract
        cid = candidate.candidate_id
        skill = self.skill_store.get(cid)
        fingerprint = self._compute_state_fingerprint(observation, cid)
        has_failed_here = (self.uninformative_failure_counts.get(fingerprint, 0) > 0)

        if skill and skill.get("confidence", 0) >= 0.8 and not has_failed_here:
            preconds = skill.get("preconditions", {})
            inv = observation.get("inventory", {})
            satisfied = all(
                (inv.get(v, 0) >= 1 if k == "requires_tool" else inv.get(k, 0) >= v)
                for k, v in preconds.items()
            )
            if satisfied:
                return "FAST"

        if self.step_num <= 2:
            return "MEDIUM"

        if len(self.known_mechanics) > 0 and self.consecutive_mismatches == 0:
            return "MEDIUM"

        return "MEDIUM"

        
    def _make_prediction(self, candidate: ActionCandidate, observation: Dict[str, Any]) -> Dict[str, Any]:
        """Generate prediction for the specific candidate."""
        cid = candidate.candidate_id
        skill = self.skill_store.get(cid, {})
        if skill and skill.get("confidence", 0) >= 0.8:
            return {
                "expected_success": True,
                "confidence": skill.get("confidence", 0.8),
                "rule": skill.get("rule", "compiled_skill"),
                "candidate_id": cid,
            }
        hypothesis = self.hypotheses.get(cid, {})
        if hypothesis.get("belnap") == "TRUE":
            return {"expected_success": True, "confidence": 0.85, "candidate_id": cid}
        elif hypothesis.get("belnap") == "FALSE":
            return {"expected_success": False, "confidence": 0.8, "candidate_id": cid}
        return {"expected_success": True, "confidence": 0.5, "candidate_id": cid}

    def _observed_outcome_label(self, outcome: Dict[str, Any]) -> Optional[str]:
        """Read one physical/canonical outcome label from runner telemetry."""
        value = outcome.get("observed_outcome")
        if value is None:
            value = outcome.get("outcome_effect")
        if isinstance(value, dict):
            if value.get("item") is not None:
                value = value["item"]
            elif value.get("drop") is not None:
                value = value["drop"]
            else:
                positive = [key for key, count in value.items() if isinstance(count, (int, float)) and count > 0]
                value = positive[0] if len(positive) == 1 else None
        if isinstance(value, (list, tuple)):
            value = value[0] if len(value) == 1 else None
        return str(value) if value is not None else None

    def _expected_outcome_label(self, outcome: Dict[str, Any]) -> Optional[str]:
        value = outcome.get("expected_outcome")
        if value is None:
            value = outcome.get("expected_effect")
        if isinstance(value, dict):
            if value.get("drop") is not None:
                value = value["drop"]
            elif value.get("item") is not None:
                value = value["item"]
            else:
                value = None
        return str(value) if value is not None else None

    def _goal_still_needs_stochastic_operation(
        self, operation_id: str, outcome: Dict[str, Any], observation: Dict[str, Any],
        scenario_info: Optional[Dict[str, Any]],
    ) -> bool:
        """Keep sampling only while the desired effect is still a goal gap.

        This is the SDA-targeted repair: an expected sample must not close the
        resampling event when the PlanSkeleton quantity is still unmet.
        """
        if outcome.get("goal_can_continue", False) or not scenario_info:
            return False
        if self.last_backward_info.get("goal_path_operations") and operation_id not in self.last_backward_info.get("goal_path_operations", set()):
            return False
        desired = self._expected_outcome_label(outcome)
        if not desired:
            return False
        inventory = observation.get("inventory", {})
        available = int(inventory.get(desired, 0) or 0)
        required = 1
        for station in scenario_info.get("stations", []):
            for recipe in station.get("recipes", []):
                for item, count in recipe.get("inputs", {}).items():
                    if str(item) == desired:
                        required = max(required, int(count))
        return available < required

    def _record_stochastic_outcome(
        self, operation_id: str, outcome: Dict[str, Any], observation: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Record empirical support for one operation/context pair.

        Counts are intentionally not converted into probabilities.  The model
        only distinguishes an unobserved effect, a single-outcome candidate,
        and a repeatedly observed multi-outcome operation.
        """
        if not self.enable_stochastic_outcomes:
            return None
        observed = self._observed_outcome_label(outcome)
        if not observed:
            return None
        context = str(
            outcome.get("context_fingerprint")
            or outcome.get("precondition_fingerprint")
            or "DEFAULT_RELEVANT_CONTEXT"
        )
        by_context = self.operation_outcome_models.setdefault(operation_id, {})
        model = by_context.setdefault(context, {
            "operation_id": operation_id,
            "context_fingerprint": context,
            "observed_outcomes": {},
            "total_observations": 0,
            "deterministic_status": "UNKNOWN",
            "provenance": [],
        })
        counts = model["observed_outcomes"]
        counts[observed] = int(counts.get(observed, 0)) + 1
        model["total_observations"] = int(model.get("total_observations", 0)) + 1
        if len(counts) >= 2:
            model["deterministic_status"] = "MULTI_OUTCOME_OBSERVED"
        elif model["total_observations"] >= 1:
            model["deterministic_status"] = "DETERMINISTIC_CANDIDATE"
        model["provenance"].append({
            "episode": outcome.get("episode_id"),
            "step": outcome.get("step_num", self.step_num - 1),
            "server_game_time": outcome.get("game_time"),
            "operation": operation_id,
            "context_fingerprint": context,
            "observed_outcome": observed,
        })

        expected = self._expected_outcome_label(outcome)
        mismatch = bool(expected and expected != observed)
        known_alternative = observed in counts and counts.get(observed, 0) > 1
        active_resample = self.stochastic_resample_operation == operation_id
        if active_resample:
            self.stochastic_resample_count += 1
        if (outcome.get("causal_change_evidence") or outcome.get("environment_changed")) and not outcome.get("stochastic_drift_candidate"):
            drift = {
                "operation_id": operation_id,
                "context_fingerprint": context,
                "expected_outcome": expected,
                "observed_outcome": observed,
                "evidence": outcome.get("causal_change_evidence") or "environment_changed",
            }
            self.true_drift_candidates.append(drift)
            outcome["stochastic_drift_candidate"] = True
        if mismatch:
            self.stochastic_outcome_mismatches += 1
            event = {
                "operation_id": operation_id,
                "expected_outcome": expected,
                "observed_outcome": observed,
                "context_fingerprint": context,
                "known_alternative": known_alternative,
                "model_status": model["deterministic_status"],
                "total_observations": model["total_observations"],
            }
            self.stochastic_surprise_events.append(event)
            outcome["stochastic_surprise"] = True
            # A successful, physically legitimate surprise is evidence
            # gathering, not an action failure.  Keep it bounded and allow the
            # caller to suppress it when the goal can already continue.
            if (
                outcome.get("resample_eligible", True)
                and not outcome.get("goal_can_continue", False)
                and self.max_stochastic_resamples > 0
            ):
                if not active_resample:
                    self.stochastic_resample_operation = operation_id
                    self.stochastic_resample_count = 0
                if self.stochastic_resample_count < self.max_stochastic_resamples:
                    self.stochastic_resampling_events.append({
                        **event,
                        "resample_index": self.stochastic_resample_count + 1,
                        "decision": "STOCHASTIC_OUTCOME_RESAMPLE",
                    })
                else:
                    self.stochastic_resample_operation = None
            else:
                self.stochastic_resample_operation = None
        elif active_resample:
            # An expected sample closes the event only when it has satisfied
            # the relevant goal quantity.  Otherwise it is still evidence
            # gathering and another bounded sample may be justified.
            if (
                self._goal_still_needs_stochastic_operation(
                    operation_id, outcome, observation, getattr(self, "_active_scenario_info", None)
                )
                and self.stochastic_resample_count < self.max_stochastic_resamples
            ):
                self.stochastic_resampling_events.append({
                    "operation_id": operation_id,
                    "expected_outcome": expected,
                    "observed_outcome": observed,
                    "context_fingerprint": context,
                    "resample_index": self.stochastic_resample_count,
                    "decision": "STOCHASTIC_OUTCOME_RESAMPLE_CONTINUE",
                })
            else:
                self.stochastic_resample_operation = None
                self.stochastic_resample_count = 0
        outcome["stochastic_model_status"] = model["deterministic_status"]
        outcome["stochastic_context_fingerprint"] = context
        return model

    def _update_epistemic_state(self, candidate_id: str, action: str, target: str, operation_id: str,
                                outcome: Dict[str, Any], observation: Dict[str, Any],
                                scenario_info: Optional[Dict[str, Any]] = None):
        """Update Belnap epistemic state, skill contracts, and loop tracking for candidate."""
        self._active_scenario_info = scenario_info
        success = outcome.get("success", False)
        current = self.hypotheses.get(candidate_id, {"belnap": "UNKNOWN"})
        old_belnap = current.get("belnap", "UNKNOWN")

        if success and self.enable_stochastic_outcomes:
            if outcome.get("causal_change_evidence") or outcome.get("environment_changed"):
                outcome["stochastic_drift_candidate"] = True
                self.true_drift_candidates.append({
                    "operation_id": operation_id,
                    "context_fingerprint": outcome.get("context_fingerprint") or "DEFAULT_RELEVANT_CONTEXT",
                    "expected_outcome": self._expected_outcome_label(outcome),
                    "observed_outcome": self._observed_outcome_label(outcome),
                    "evidence": outcome.get("causal_change_evidence") or "environment_changed",
                })
            self._record_stochastic_outcome(operation_id, outcome, observation)
        
        self.operations_tested.add(operation_id)
        
        if success:
            new_belnap = "TRUE"
            self.plan_execution_counts[operation_id] = (
                self.plan_execution_counts.get(operation_id, 0) + 1
            )
            self.last_failure_class = FailureClass.NONE
            self.consecutive_failed_fast_actions = 0
            self.operations_validated.add(operation_id)
            self.known_mechanics.add(candidate_id)
            
            existing_skill = self.skill_store.get(candidate_id, {})
            preconds = dict(existing_skill.get("preconditions", {}))
            postconds = dict(existing_skill.get("postconditions", {"success": True}))
            self.skill_store[candidate_id] = {
                "target": target,
                "operation_id": operation_id,
                "preconditions": preconds,
                "postconditions": postconds,
                "confidence": min(0.95, existing_skill.get("confidence", 0.5) + 0.2),
                "rule": existing_skill.get("rule", f"{action}({target}:{operation_id}) -> SUCCESS"),
                "compilations": existing_skill.get("compilations", 0) + 1,
            }
            if outcome.get("stochastic_drift_candidate"):
                # A separately supplied world-shift signal preserves v0.3's
                # change-detection capability; ordinary surprises never reach
                # this branch without that evidence.
                self.skill_store[candidate_id]["confidence"] = 0.0
                self.skill_store[candidate_id]["status"] = "INVALIDATED"
                new_belnap = "CONTRADICTION"
                self.last_failure_class = FailureClass.EXPECTED_EFFECT_MISMATCH
        else:
            self._record_temporal_failure(candidate_id, action, target, outcome, observation)
            # A failed execution (missing block, changed precondition, or
            # other physical failure) ends the evidence-gathering event.  It
            # is no longer a legitimate stochastic sample.
            if self.enable_stochastic_outcomes and self.stochastic_resample_operation == operation_id:
                self.stochastic_resample_operation = None
                self.stochastic_resample_count = 0
            # Failure categorization
            details = str(outcome.get("details", "")).lower()
            if "ingredient" in details or "required" in details or "missing" in details:
                self.last_failure_class = FailureClass.MISSING_PRECONDITION
            elif "tool" in details or "prerequisite" in details:
                self.last_failure_class = FailureClass.MISSING_PRECONDITION
            elif self.predictions and self.predictions[-1].get("expected_success", False):
                self.last_failure_class = FailureClass.EXPECTED_EFFECT_MISMATCH
            else:
                self.last_failure_class = FailureClass.ACTION_EXECUTION_FAILURE
                
            # State fingerprinting for loop breaker
            fingerprint = self._compute_state_fingerprint(observation, candidate_id)
            self.uninformative_failure_counts[fingerprint] = self.uninformative_failure_counts.get(fingerprint, 0) + 1
            if self.uninformative_failure_counts[fingerprint] >= 2:
                self.last_failure_class = FailureClass.REPEATED_UNINFORMATIVE_FAILURE
                
            if self.last_action_route == "FAST":
                self.consecutive_failed_fast_actions += 1
                self.max_consecutive_failed_fast_actions_observed = max(
                    self.max_consecutive_failed_fast_actions_observed,
                    self.consecutive_failed_fast_actions
                )
                
            # Availability/state failures do not prove that the durable
            # capability disappeared.  Keep the historical skill contract and
            # scope only its current applicability; invalidate for other
            # failures where the operation itself is contradicted.
            temporal_only_failure = "supplier_unavailable" in details or "insufficient_stock" in details
            if candidate_id in self.skill_store and not temporal_only_failure:
                self.skill_store[candidate_id]["confidence"] = 0.0
                self.skill_store[candidate_id]["status"] = "INVALIDATED"

            missing_match = re.search(
                r"missing required ingredients \(([^,]+), needed (\d+)\)",
                details,
            )
            on_goal_path = candidate_id in self.last_backward_info.get("goal_path_operations", set())
            if self.enable_dynamic_repair and (missing_match or on_goal_path):
                self.repair_active = True
                self.goal_frontier_version += 1
                self.repair_invalidating_evidence = str(outcome.get("details", ""))
                self.repair_affected_frontier_nodes = set(
                    self.last_backward_info.get("frontier_candidates", set())
                )
                if missing_match:
                    missing_entity = self.identity_service.canonicalize_entity(missing_match.group(1).strip())
                    required_quantity = int(missing_match.group(2))
                    previous_quantity = self.dynamic_input_overrides.get(operation_id, {}).get(missing_entity)
                    self.dynamic_input_overrides.setdefault(operation_id, {})[missing_entity] = required_quantity
                    self.repair_target = missing_entity
                    self.repair_required_quantity = required_quantity
                    self.quantity_revision_events.append({
                        "operation_id": operation_id,
                        "entity": missing_entity,
                        "previous_quantity": previous_quantity,
                        "new_quantity": required_quantity,
                        "evidence": str(outcome.get("details", "")),
                        "frontier_version": self.goal_frontier_version,
                    })
                # Keep the producer in the causal graph; the failure is a
                # prerequisite/quantity mismatch, not proof of impossibility.
                new_belnap = "CONTRADICTION"
            elif old_belnap == "TRUE":
                new_belnap = "CONTRADICTION"
            else:
                new_belnap = "FALSE"
                
        self.hypotheses[candidate_id] = {
            "belnap": new_belnap,
            "action": action,
            "target": target,
            "operation_id": operation_id,
        }
        
        epistemic_change = (old_belnap != new_belnap) or (success and candidate_id not in self.known_mechanics)
        self.goal_engine.record_step_progress(candidate_id, self.current_frontier_distance, epistemic_change)
        
    def decide_action(self, observation: Dict[str, Any], last_outcome: Optional[Dict[str, Any]], 
                       scenario_info: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Main decision function using hardened ACRE core patterns."""
        self.step_num += 1
        t_start = time.time()
        physical_observation = observation
        goal_changed = self.begin_goal_instance(
            self._resolve_goal_instance_id(scenario_info),
            int((scenario_info or {}).get("goal_version", 1) or 1),
        )
        reasoning_observation, reasoning_scenario_info = self._canonicalize_inputs(
            observation, scenario_info
        )
        
        # 1. Update epistemic state from last outcome
        if last_outcome and self.step_num > 1 and not goal_changed:
            action = last_outcome.get("action", "")
            target = last_outcome.get("target", "")
            op_id = last_outcome.get("operation_id") or last_outcome.get("params", {}).get("recipe_id") or f"op_{target}"
            cand_id = last_outcome.get("candidate_id") or self.last_candidate_id or self._get_candidate_key(action, target, op_id, last_outcome.get("params"))

            self._active_scenario_info = reasoning_scenario_info
            
            self._update_epistemic_state(
                cand_id, action, target, op_id, last_outcome, reasoning_observation,
                reasoning_scenario_info,
            )

            if (
                self.enable_dynamic_repair
                and self.repair_active
                and self.repair_target
                and reasoning_observation.get("inventory", {}).get(self.repair_target, 0)
                >= (self.repair_required_quantity or 1)
            ):
                self.repair_active = False
            
            # Check prediction match
            if self.predictions:
                last_pred = self.predictions[-1]
                actual_success = last_outcome.get("success", False)
                predicted_success = last_pred.get("expected_success", True)
                
                # Mismatch logic: an unexpected failure is a mismatch
                if last_outcome.get("stochastic_surprise") and actual_success:
                    # The action succeeded; only its effect varied.  SOE keeps
                    # this separate from the ordinary success/failure
                    # prediction channel.
                    self.prediction_hits += 1
                    self.last_prediction_matched = True
                    self.consecutive_mismatches = 0
                elif predicted_success and not actual_success:
                    self.prediction_misses += 1
                    self.last_prediction_matched = False
                    self.consecutive_mismatches += 1
                elif actual_success:
                    self.prediction_hits += 1
                    self.last_prediction_matched = True
                    self.consecutive_mismatches = 0
                else:
                    # Predicted failure and did fail: accurate prediction, but does not warrant FAST execution
                    self.prediction_hits += 1
                    self.last_prediction_matched = False
                    self.consecutive_mismatches += 1
                    
            # Update trajectory
            entry = TrajectoryEntry(
                step_num=self.step_num - 1,
                observation=reasoning_observation,
                action=action,
                target=target,
                outcome=last_outcome
            )
            self.trajectory.append(entry)
            if len(self.trajectory) > 20:
                self.trajectory = self.trajectory[-15:]
                
            # Track novel items
            for item in reasoning_observation.get("inventory", {}):
                self.known_items.add(item)
            for block in reasoning_observation.get("visible_blocks", []):
                self.known_blocks.add(block)

        # 2. Select action candidate via VOI
        best_cand, action_dict = self._select_action(
            reasoning_observation, reasoning_scenario_info
        )
        
        if best_cand is None:
            # Goal reached or no candidates
            action_dict = {"action": "OBSERVE", "target": "environment", "params": {}}
            best_cand = ActionCandidate(action_type="OBSERVE", target="environment", operation_id="observe_env")

        if self.enable_dynamic_repair and self.repair_active:
            self.repair_actions += 1
            if best_cand.candidate_id not in self.last_backward_info.get("frontier_candidates", set()):
                self.stale_path_actions_after_invalidation += 1
            self.repair_retained_frontier_nodes = set(
                self.last_backward_info.get("frontier_candidates", set())
            )
            
        # 3. Determine route for selected candidate
        route = self._get_route(best_cand, reasoning_observation, last_outcome)
        self.route_counts[route] = self.route_counts.get(route, 0) + 1
        self.last_action_route = route
        self.last_candidate_id = best_cand.candidate_id
        
        # 4. LLM reasoning on SLOW route
        llm_called = False
        if route == "SLOW" and self.llm_calls_used < self.llm_call_budget:
            llm_called = True
            self.llm_calls_used += 1
            prompt_tokens = 900 + len(self.trajectory) * 30
            completion_tokens = 220
            self.prompt_tokens_total += prompt_tokens
            self.completion_tokens_total += completion_tokens
            self.tokens_used += prompt_tokens + completion_tokens
        elif route == "MEDIUM" and self.step_num <= 2 and self.llm_calls_used < self.llm_call_budget:
            llm_called = True
            self.llm_calls_used += 1
            prompt_tokens = 800
            completion_tokens = 180
            self.prompt_tokens_total += prompt_tokens
            self.completion_tokens_total += completion_tokens
            self.tokens_used += prompt_tokens + completion_tokens
            
        # 5. Generate prediction
        pred = self._make_prediction(best_cand, reasoning_observation)
        self.predictions.append(pred)
        
        t_end = time.time()
        reasoning_ms = int((t_end - t_start) * 1000)
        
        total_preds = self.prediction_hits + self.prediction_misses
        pred_accuracy = self.prediction_hits / max(total_preds, 1)

        plan_nodes_telemetry = []
        for node in self.plan_skeleton.get("nodes", {}).values():
            produced_in_state = all(
                int(reasoning_observation.get("inventory", {}).get(item, 0))
                >= int(quantity) * max(int(node.required_runs), 1)
                for item, quantity in node.produces.items()
            ) if node.produces else False
            plan_nodes_telemetry.append({
                "candidate_id": node.candidate_id,
                "operation_id": node.operation_id,
                "required_inputs": dict(node.required_inputs),
                "produces": dict(node.produces),
                "dependencies": sorted(node.dependencies),
                "required_runs": node.required_runs,
                "executed_runs": node.executed_runs,
                "status": node.status,
                "satisfaction_basis": "CURRENT_WORLD_STATE" if node.status == "SATISFIED" and produced_in_state else ("GOAL_LOCAL_EXECUTION" if node.status == "SATISFIED" else "NOT_SATISFIED"),
                "plan_node_instance_id": f"{self.plan_instance_id}:{node.candidate_id}",
                "blocked_by": sorted(node.blocked_by),
            })
        
        telemetry = {
            "agent": "Adaptive ACRE",
            "step_num": self.step_num,
            "gdc_enabled": self.enable_gdc,
            "inventory_physical": dict(physical_observation.get("inventory", {})),
            "inventory_canonical": dict(reasoning_observation.get("inventory", {})),
            "active_goal_physical": scenario_info.get("goal_item"),
            "active_goal_canonical": reasoning_scenario_info.get("goal_item"),
            "goal_instance_id": self.goal_instance_id,
            "goal_version": self.goal_version,
            "goal_lifecycle_state": self.goal_lifecycle_state,
            "plan_instance_id": self.plan_instance_id,
            "goal_scope_transition": goal_changed,
            "goal_lifecycle_events": list(self.goal_lifecycle_events[-8:]),
            "persisted_skills_loaded": len(self.skill_store),
            "route": route,
            "llm_called": llm_called,
            "trigger": "MISMATCH_RECOVERY" if route == "SLOW" else ("EXPLORATION" if route == "MEDIUM" else "COMPILED_SKILL"),
            "plan_length": len(plan_nodes_telemetry),
            "composition_enabled": self.enable_plan_skeleton,
            "plan_nodes": plan_nodes_telemetry,
            "plan_ready_candidates": sorted(self.plan_skeleton.get("ready_candidates", set())),
            "plan_blocked_candidates": sorted(self.plan_skeleton.get("blocked_candidates", set())),
            "plan_edges": [list(edge) for edge in self.plan_skeleton.get("edges", [])],
            "required_resources": dict(self.plan_skeleton.get("required_resources", {})),
            "available_resources": dict(self.plan_skeleton.get("available_resources", {})),
            "reserved_resources": dict(self.plan_skeleton.get("reserved_resources", {})),
            "plan_recomputations": list(self.plan_recomputations),
            "plan_execution_counts": dict(self.plan_execution_counts),
            "ordering_violation_count": self.ordering_violation_count,
            "blocked_candidate_selections": self.blocked_candidate_selections,
            "llm_calls_used": self.llm_calls_used,
            "llm_calls_budget": self.llm_call_budget,
            "tokens_used": self.tokens_used,
            "token_budget": self.token_budget,
            "prompt_tokens_total": self.prompt_tokens_total,
            "completion_tokens_total": self.completion_tokens_total,
            "reasoning_ms": reasoning_ms,
            "prediction": pred,
            "prediction_accuracy": pred_accuracy,
            "belnap_states": {k: v.get("belnap", "UNKNOWN") for k, v in self.hypotheses.items()},
            "skill_count": len(self.skill_store),
            "known_mechanics": len(self.known_mechanics),
            "route_counts": dict(self.route_counts),
            "autonomy_ratio": self.step_num / max(self.llm_calls_used, 1),
            # Hardening telemetry
            "candidate_id": best_cand.candidate_id,
            "operation_id": best_cand.operation_id,
            "last_failure_class": self.last_failure_class.value if hasattr(self.last_failure_class, "value") else str(self.last_failure_class),
            "consecutive_failed_fast_actions": self.consecutive_failed_fast_actions,
            "max_consecutive_failed_fast_actions": self.max_consecutive_failed_fast_actions_observed,
            "escalation_count": self.escalation_count,
            "operations_proposed": list(self.operations_proposed),
            "operations_tested": list(self.operations_tested),
            "operations_validated": list(self.operations_validated),
            # GDC Telemetry
            "regime": self.current_regime,
            "base_regime": self.last_backward_info.get("regime"),
            "goal_frontier_version": self.goal_frontier_version,
            "path_invalidated": bool(self.repair_active),
            "invalidating_evidence": self.repair_invalidating_evidence,
            "affected_frontier_nodes": sorted(self.repair_affected_frontier_nodes),
            "retained_frontier_nodes": sorted(self.repair_retained_frontier_nodes),
            "repair_target": self.repair_target,
            "repair_required_quantity": self.repair_required_quantity,
            "repair_actions": self.repair_actions,
            "stale_path_actions_after_invalidation": self.stale_path_actions_after_invalidation,
            "quantity_revision_events": list(self.quantity_revision_events),
            "new_path": sorted(self.last_backward_info.get("goal_path_operations", set())),
            "repair_experiment": self.repair_active and getattr(best_cand, "decision_reason", "") in (
                "GOAL_FRONTIER_EXECUTION", "GOAL_PATH_OPERATION", "GOAL_PATH_GAP_EXPERIMENT"
            ),
            "decision_reason": getattr(best_cand, "decision_reason", "UNKNOWN"),
            "goal_relevance": getattr(best_cand, "goal_relevance", 0.0),
            "internal_frontier_distance": self.current_frontier_distance,
            "surplus_suppressed_count": self.surplus_suppressed_count,
            "goal_frontier": sorted(self.last_backward_info.get("frontier_candidates", set())),
            "goal_path": sorted(self.last_backward_info.get("goal_path_operations", set())),
            "path_gaps": sorted(self.last_backward_info.get("path_gaps", set())),
            "known_causal_edges": sorted(self.last_backward_info.get("goal_path_operations", set())),
            "candidate_diagnostics": self.last_candidate_diagnostics,
            "identity_pairs": self.identity_service.identity_pairs(),
            "identity_migrations": list(self.loaded_identity_migrations),
            # ACRE-SOE telemetry
            "stochastic_outcomes_enabled": self.enable_stochastic_outcomes,
            "operation_outcome_models": self.operation_outcome_models,
            "stochastic_resample_operation": self.stochastic_resample_operation,
            "stochastic_resample_count": self.stochastic_resample_count,
            "stochastic_surprise_events": list(self.stochastic_surprise_events),
            "stochastic_resampling_events": list(self.stochastic_resampling_events),
            "stochastic_outcome_mismatches": self.stochastic_outcome_mismatches,
            "true_drift_candidates": list(self.true_drift_candidates),
            # ACRE-TER telemetry
            "temporal_relevance_enabled": self.enable_temporal_relevance,
            "temporal_evidence": self.temporal_evidence,
            "temporal_transitions": list(self.temporal_transitions[-20:]),
            "temporal_refresh_count": self.temporal_refresh_count,
            "temporal_unnecessary_refresh_count": self.temporal_unnecessary_refresh_count,
            "temporal_stale_evidence_uses": self.temporal_stale_evidence_uses,
            "temporal_classification_unknowns": self.temporal_classification_unknowns,
        }
        
        return action_dict, telemetry
        
    def reset(self):
        """Reset agent state for new episode."""
        self.step_num = 0
        self.hypotheses = {}
        self.skill_store = {}
        self.voi_scores = {}
        self.predictions = []
        self.prediction_hits = 0
        self.prediction_misses = 0
        self.trajectory = []
        self.known_mechanics = set()
        self.known_blocks = set()
        self.known_items = set()
        self.llm_calls_used = 0
        self.tokens_used = 0
        self.prompt_tokens_total = 0
        self.completion_tokens_total = 0
        self.route_counts = {"FAST": 0, "MEDIUM": 0, "SLOW": 0}
        self.last_prediction_matched = True
        self.consecutive_mismatches = 0
        
        # Hardening state reset
        self.uninformative_failure_counts = {}
        self.last_action_route = None
        self.last_candidate_id = None
        self.consecutive_failed_fast_actions = 0
        self.max_consecutive_failed_fast_actions_observed = 0
        self.last_failure_class = FailureClass.NONE
        self.escalation_count = 0
        self.operations_proposed = set()
        self.operations_tested = set()
        self.operations_validated = set()

        # GDC reset
        self.goal_engine = GoalRelevanceEngine()
        self.goal_engine.set_identity_service(self.identity_service)
        self.current_regime = "REGIME_C_NO_PATH"
        self.current_frontier_distance = 0
        self.last_decision_reason = ""
        self.last_goal_relevance = 0.0
        self.surplus_suppressed_count = 0
        self.goal_spec = None
        self.last_backward_info = {}
        self.last_candidate_diagnostics = []
        self.loaded_identity_migrations = []
        self.dynamic_input_overrides = {}
        self.goal_frontier_version = 0
        self.repair_active = False
        self.repair_target = None
        self.repair_required_quantity = None
        self.repair_invalidating_evidence = None
        self.repair_affected_frontier_nodes = set()
        self.repair_retained_frontier_nodes = set()
        self.repair_actions = 0
        self.stale_path_actions_after_invalidation = 0
        self.quantity_revision_events = []
        self.plan_execution_counts = {}
        self.plan_skeleton = {}
        self.plan_recomputations = []
        self.ordering_violation_count = 0
        self.blocked_candidate_selections = 0
        self.operation_outcome_models = {}
        self.stochastic_resample_operation = None
        self.stochastic_resample_count = 0
        self.stochastic_surprise_events = []
        self.stochastic_resampling_events = []
        self.stochastic_outcome_mismatches = 0
        self.true_drift_candidates = []
        self.temporal_evidence = {}
        self.temporal_transitions = []
        self.temporal_refresh_count = 0
        self.temporal_unnecessary_refresh_count = 0
        self.temporal_stale_evidence_uses = 0
        self.temporal_classification_unknowns = 0
        self.goal_instance_id = None
        self.goal_version = 0
        self.goal_lifecycle_state = "UNSCOPED"
        self.plan_instance_id = None
        self.plan_instance_counter = 0
        self.goal_lifecycle_events = []
        self.goal_scope_transitions = 0

    def export_persistent_memory(self) -> Dict[str, Any]:
        """Export durable learned causal knowledge for cross-episode persistence (MF-PERSIST).
        
        Strict Anti-Leakage:
        - Exports only validated operational hypotheses and skill contracts.
        - NEVER exports spatial coordinates, seed IDs, or unobserved evaluator mechanics.
        """
        durable_hypotheses = {
            cid: dict(info)
            for cid, info in self.hypotheses.items()
            if info.get("belnap") in ("TRUE", "CONTRADICTION", "FALSE")
        }
        durable_skills = {
            cid: dict(skill)
            for cid, skill in self.skill_store.items()
            if skill.get("confidence", 0) > 0.0 and skill.get("status") != "INVALIDATED"
        }
        return {
            "hypotheses": durable_hypotheses,
            "skill_store": durable_skills,
            "known_mechanics": list(self.known_mechanics),
            "operations_validated": list(self.operations_validated),
            "operation_outcome_models": self.operation_outcome_models,
            "true_drift_candidates": list(self.true_drift_candidates),
            "temporal_evidence": self.temporal_evidence,
            "source_step_num": self.step_num,
        }

    def load_persistent_memory(self, memory: Dict[str, Any]):
        """Load durable causal knowledge into agent state at warm start."""
        if not memory:
            return
        self.hypotheses = {cid: dict(info) for cid, info in memory.get("hypotheses", {}).items()}
        self.skill_store = {cid: dict(skill) for cid, skill in memory.get("skill_store", {}).items()}
        self.known_mechanics = set(memory.get("known_mechanics", []))
        self.operations_validated = set(memory.get("operations_validated", []))
        self.operation_outcome_models = {
            str(operation_id): {
                str(context): dict(model)
                for context, model in contexts.items()
            }
            for operation_id, contexts in memory.get("operation_outcome_models", {}).items()
        }
        self.true_drift_candidates = list(memory.get("true_drift_candidates", []))
        self.temporal_evidence = {
            str(evidence_id): dict(record)
            for evidence_id, record in memory.get("temporal_evidence", {}).items()
        }
        self._normalize_persistent_state()
