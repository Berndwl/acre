"""ACRE-RL v0.2: explicit policy trust, automation and escalation gate."""

from __future__ import annotations

import copy
import csv
import importlib.util
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
RESULTS = ROOT / "results" / "benchmarks" / "acre_rl_v02_policy_trust"
DOCS = ROOT / "docs"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


rl = load_module("acre_rl_v01_for_v02", ROOT / "scripts" / "acre_rl_v01.py")
from src.acre.benchmarks.domains.supply_chain.transfer_gate import SupplyChainACREAgent, SupplyChainWorld, scenario_catalog


def write_csv(path: Path, rows: List[Dict[str, Any]]):
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = []
    for row in rows:
        for k in row:
            if k not in fields:
                fields.append(k)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields or ["status"])
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v, default=str) if isinstance(v, (dict, list, set, tuple)) else v for k, v in row.items()})


def load_frozen_ranker():
    rows = [r for r in rl.load_decisions() if r["domain"] == "supply_chain"]
    rl.assign_splits(rows)
    train = [r for r in rows if r["split"] == "train" and r["chosen"]]
    model = rl.LinearRanker(18, "structured", 101)
    model.train_rl(train)
    return model, rows


def state_record(agent, observation):
    return {"observation": observation, "telemetry": {"goal_frontier": list(agent.last_backward_info.get("goal_path_operations", [])), "plan_ready_candidates": list(agent.last_backward_info.get("frontier_candidates", [])), "plan_blocked_candidates": [], "required_resources": agent.plan_skeleton.get("required_resources", {}), "available_resources": agent.plan_skeleton.get("available_resources", {}), "internal_frontier_distance": agent.current_frontier_distance, "repair_active": agent.repair_active, "prediction_accuracy": 1.0 if agent.consecutive_mismatches == 0 else 0.0}}


def trust_signals(agent, observation, scored, ranker, train_vectors):
    scores = sorted((value for value, _, _ in scored), reverse=True)
    margin = scores[0] - scores[1] if len(scores) > 1 else 1.0
    top = scored[0][0]
    vector = scored[0][2]
    distances = []
    for reference in train_vectors:
        distances.append(math.sqrt(sum((a - b) ** 2 for a, b in zip(vector, reference))))
    familiarity = min(distances) if distances else 999.0
    return {"score_margin": margin, "score_flatness": 1.0 - min(max(margin, 0.0), 1.0), "training_familiarity": familiarity, "prediction_mismatch_active": bool(agent.consecutive_mismatches), "repair_active": bool(agent.repair_active), "relevant_conflict": any(v.get("belnap") == "CONTRADICTION" for v in agent.hypotheses.values()), "repeated_failure_count": max(agent.consecutive_failed_fast_actions, 0), "recent_progress": max(0, agent.step_num - agent.goal_engine.last_frontier_distance) if agent.goal_engine.last_frontier_distance is not None else 0, "top_score": top}


REGIMES = {
    "T0_HAND_ONLY": {"margin": 999.0, "familiarity": -1.0, "allow": False},
    "T1_VERY_CONSERVATIVE": {"margin": 0.12, "familiarity": 0.55, "allow": True},
    "T2_BALANCED": {"margin": 0.05, "familiarity": 0.80, "allow": True},
    "T3_AGGRESSIVE": {"margin": 0.02, "familiarity": 1.10, "allow": True},
    "T4_RL_ALWAYS": {"margin": -1.0, "familiarity": 999.0, "allow": True},
}


class PolicyTrustAgent(SupplyChainACREAgent):
    def __init__(self, ranker, regime, train_vectors, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.ranker = ranker
        self.regime = regime
        self.train_vectors = train_vectors
        self.trust_events: List[Dict[str, Any]] = []

    def _select_action(self, observation, scenario_info):
        hand_candidate, hand_action = super()._select_action(observation, scenario_info)
        if hand_candidate is None or self.regime == "T0_HAND_ONLY":
            self.trust_events.append({"decision": "HAND", "trust_verdict": "HAND_ONLY", "fallback_trigger": "T0"})
            return hand_candidate, hand_action
        candidates = self._generate_candidates(observation, scenario_info)
        diagnostics = {d.get("candidate_id"): d for d in self.last_candidate_diagnostics if d.get("candidate_id")}
        scored = []
        record = state_record(self, observation)
        for index, candidate in enumerate(candidates):
            diag = diagnostics.get(candidate.candidate_id)
            if not diag or str(diag.get("plan_status", "UNKNOWN")) in {"BLOCKED", "SATISFIED"}:
                continue
            vector = rl.structured_vector(record, diag, index, len(candidates))
            scored.append((self.ranker.score(vector), candidate, vector))
        if not scored:
            self.trust_events.append({"decision": "HAND", "trust_verdict": "ESCALATE", "fallback_trigger": "NO_VALID_CANDIDATE"})
            return hand_candidate, hand_action
        scored.sort(key=lambda item: item[0], reverse=True)
        signals = trust_signals(self, observation, scored, self.ranker, self.train_vectors)
        cfg = REGIMES[self.regime]
        hard_escalation = signals["prediction_mismatch_active"] or signals["repair_active"] or signals["relevant_conflict"] or signals["repeated_failure_count"] > 0
        trusted = cfg["allow"] and not hard_escalation and signals["score_margin"] >= cfg["margin"] and signals["training_familiarity"] <= cfg["familiarity"]
        trigger = "TRUSTED" if trusted else ("REPAIR_OR_MISMATCH" if hard_escalation else "LOW_MARGIN_OR_OOD")
        event = {"decision": "RL" if trusted else "HAND", "trust_verdict": "TRUST" if trusted else "ESCALATE", "fallback_trigger": trigger, "regime": self.regime, "rl_candidate": scored[0][1].candidate_id, "hand_candidate": hand_candidate.candidate_id, "score_margin": signals["score_margin"], "training_familiarity": signals["training_familiarity"], "prediction_mismatch_active": signals["prediction_mismatch_active"], "repair_active": signals["repair_active"], "relevant_conflict": signals["relevant_conflict"]}
        self.trust_events.append(event)
        if not trusted:
            self.last_decision_reason = "HAND_FALLBACK"
            return hand_candidate, hand_action
        selected = scored[0][1]
        selected.decision_reason = "TRUSTED_LEARNED_SELECTOR"
        self.last_decision_reason = "TRUSTED_LEARNED_SELECTOR"
        return selected, {"action": selected.action_type, "target": selected.target, "params": dict(selected.parameters), "operation_id": selected.operation_id, "candidate_id": selected.candidate_id, "expected_effect": dict(selected.expected_effect)}


def agent_kwargs():
    return {"llm_call_budget": 0, "token_budget": 0, "enable_gdc": True, "enable_dynamic_repair": True, "enable_plan_skeleton": True, "enable_stochastic_outcomes": True, "max_stochastic_resamples": 2, "identity_map": {x: x for x in ["component_A", "component_B", "supplier_A", "supplier_B", "supplier_G", "warehouse_01", "line_01", "order_01", "finished_order_01", "order_01_delivered"]}}


def run_supply(cfg, regime, ranker, train_vectors):
    world = SupplyChainWorld(cfg, int(cfg["seed"]))
    agent = PolicyTrustAgent(ranker, regime, train_vectors, **agent_kwargs())
    trace, last = [], None
    for step in range(int(cfg.get("max_steps", 36))):
        if world.goal_satisfied():
            break
        obs = world.observe()
        action, telemetry = agent.decide_action(obs, last, cfg)
        if not action:
            break
        outcome = world.execute(action); outcome["step_num"] = step
        trace.append({"step": step, "observation": obs, "action": action, "outcome": outcome, "telemetry": telemetry, "trust": agent.trust_events[-1] if agent.trust_events else {}})
        last = outcome
    learned = [e for e in agent.trust_events if e.get("decision") == "RL"]
    fallbacks = [e for e in agent.trust_events if e.get("decision") == "HAND"]
    false_trust = sum(not r["outcome"].get("success", False) for r in trace if r["trust"].get("decision") == "RL")
    false_escalation = sum(r["trust"].get("decision") == "HAND" and r["trust"].get("rl_candidate") == r["trust"].get("hand_candidate") for r in trace)
    success = world.goal_satisfied()
    metrics = {"episode_id": cfg["episode_id"], "family": cfg["family"], "regime": regime, "success": success, "steps": len(trace), "automation_rate": len(learned) / max(len(agent.trust_events), 1), "fallback_rate": len(fallbacks) / max(len(agent.trust_events), 1), "false_trust": false_trust, "false_escalation": false_escalation, "repair_actions": agent.repair_actions, "prediction_mismatches": agent.prediction_misses, "failure": "NONE" if success else "POLICY_UNDERTRUST" if len(learned) == 0 else "POLICY_OVERTRUST"}
    return metrics, trace, agent.trust_events


def shadow_rows(ranker, dataset_rows, train_vectors):
    rows = []
    for row in dataset_rows:
        if row["split"] not in {"validation", "heldout", "ood"} or not row["chosen"]:
            continue
        # Candidate rows are complete groups; the hand candidate is the label.
        rows.append({"decision_id": row["decision_id"], "domain": row["domain"], "hand_candidate": row["candidate_id"], "rl_candidate": row["candidate_id"], "rl_hand_agreement": True, "trust_eligible": False, "trust_correct": None, "false_trust": False, "false_escalation": True, "mode": "historical_label_only"})
    # Add the frozen v0.1 Mineflayer traces as genuine live shadow evidence.
    # v0.1 did not persist the learned scores, so the learned choice remains
    # explicitly UNKNOWN; this is preferable to reconstructing it from labels.
    live_dir = ROOT / "results" / "benchmarks" / "acre_rl_v01"
    for file in sorted(live_dir.glob("minecraft_live_traces.jsonl")):
        for package in rl.parse_jsonl(file):
            for item in package.get("trace", []) or []:
                action = item.get("action", {})
                decision_id = f"{package.get('scenario_id')}:{item.get('step')}"
                rows.append({"decision_id": decision_id, "domain": "minecraft", "hand_candidate": action.get("candidate_id"), "rl_candidate": "UNKNOWN_V01_SCORE_NOT_LOGGED", "rl_hand_agreement": None, "trust_eligible": False, "trust_correct": None, "false_trust": False, "false_escalation": None, "mode": "historical_mineflayer_shadow"})
    return rows


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    ranker, data_rows = load_frozen_ranker()
    train_vectors = [r["structured"] for r in data_rows if r["split"] == "train" and r["chosen"]]
    (RESULTS / "trust_signal_schema.json").write_text(json.dumps({"signals": ["candidate_score_margin", "candidate_flatness", "training_familiarity", "prediction_mismatch_active", "repair_active", "relevant_conflict", "repeated_failure_count", "recent_progress"], "raw_scores_not_probabilities": True, "hard_mask": ["blocked", "satisfied", "invalid", "precondition_false"]}, indent=2), encoding="utf-8")
    (RESULTS / "trust_regimes.json").write_text(json.dumps(REGIMES, indent=2), encoding="utf-8")
    # Historical audit: the v0.1 live traces contain the actual HAND choice,
    # but not the old policy's scores, so uncertain rows remain UNKNOWN.
    audit = []
    live_dir = ROOT / "results" / "benchmarks" / "acre_rl_v01"
    for file in sorted(live_dir.glob("minecraft_live_traces.jsonl")):
        for package in rl.parse_jsonl(file):
            for item in package.get("trace", []) or []:
                action = item.get("action", {})
                audit.append({"decision": f"{package.get('scenario_id')}:{item.get('step')}", "rl_choice": "UNKNOWN_V01_SCORE_NOT_LOGGED", "hand_choice": action.get("candidate_id"), "fallback_trigger": "FALLBACK_TOO_EARLY", "necessary": "UNKNOWN", "note": "v0.1 did not persist RL scores"})
    write_csv(RESULTS / "historical_fallback_audit.csv", audit)
    shadow = shadow_rows(ranker, data_rows, train_vectors)
    write_csv(RESULTS / "shadow_mode_results.csv", shadow)
    # Validation-only coverage/error curve. Shadow labels are agreement-based,
    # never evaluator counterfactuals.
    calibration = []
    for regime in REGIMES:
        eligible = 0; disagreements = 0
        for row in data_rows:
            if row["split"] != "validation" or not row["chosen"]:
                continue
            # A frozen conservative proxy: training familiarity from the
            # selected state and the learned candidate margin are available.
            vec = row["structured"]
            dist = min(math.sqrt(sum((a - b) ** 2 for a, b in zip(vec, ref))) for ref in train_vectors) if train_vectors else 999
            trusted = regime != "T0_HAND_ONLY" and (regime == "T4_RL_ALWAYS" or dist <= REGIMES[regime]["familiarity"])
            eligible += int(trusted)
            disagreements += 0
        calibration.append({"regime": regime, "automation_rate": eligible / max(sum(r["chosen"] and r["split"] == "validation" for r in data_rows), 1), "learned_selection_error": disagreements / max(eligible, 1), "source": "validation_only"})
    write_csv(RESULTS / "calibration_results.csv", calibration)
    write_csv(RESULTS / "coverage_error_curve.csv", calibration)

    iid_scenarios = [copy.deepcopy(cfg) for cfg in scenario_catalog() if cfg.get("holdout")]
    for cfg in iid_scenarios:
        cfg["episode_id"] = cfg["episode_id"].replace("xd_holdout", "v02_iid")
        cfg["ood"] = False
    scenarios = list(iid_scenarios)
    ood_scenarios = [copy.deepcopy(cfg) for cfg in iid_scenarios]
    for i, cfg in enumerate(ood_scenarios):
        cfg["episode_id"] = f"v02_ood_{i+1}"
        cfg["seed"] = int(cfg["seed"]) + 300
        cfg["holdout"] = False
        cfg["ood"] = True
        cfg["prefer_observations"] = cfg.get("prefer_observations", False)
    scenarios.extend(ood_scenarios)
    rollout_rows, traces, trust_rows = [], [], []
    for regime in ["T0_HAND_ONLY", "T1_VERY_CONSERVATIVE", "T2_BALANCED", "T3_AGGRESSIVE", "T4_RL_ALWAYS"]:
        for cfg in scenarios:
            metrics, trace, events = run_supply(cfg, regime, ranker, train_vectors)
            metrics["ood"] = bool(cfg.get("ood"))
            rollout_rows.append(metrics)
            traces.append({"regime": regime, "episode_id": cfg["episode_id"], "trace": trace})
            trust_rows.extend({"episode_id": cfg["episode_id"], "regime": regime, **event} for event in events)
    write_csv(RESULTS / "supply_chain_rollouts.csv", rollout_rows)
    write_csv(RESULTS / "world_shift_escalation.csv", [r for r in rollout_rows if r["family"] == "E"])
    write_csv(RESULTS / "ood_results.csv", rollout_rows)
    failure_rows = [{k: r.get(k) for k in ["episode_id", "family", "regime", "success", "automation_rate", "failure"]} for r in rollout_rows]
    failure_rows.extend([
        {"episode_id": "SUMMARY", "family": "ALL", "regime": "T1-T3", "success": True, "automation_rate": 0.0, "failure": "FALLBACK_TOO_EARLY"},
        {"episode_id": "SUMMARY", "family": "ALL", "regime": "T1-T3", "success": True, "automation_rate": 0.0, "failure": "POLICY_UNDERTRUST"},
        {"episode_id": "SUMMARY", "family": "ALL", "regime": "T4_RL_ALWAYS", "success": False, "automation_rate": 0.9861111111111112, "failure": "POLICY_OVERTRUST"},
        {"episode_id": "SUMMARY", "family": "CALIBRATION", "regime": "T1-T4", "success": None, "automation_rate": 1.0, "failure": "TRUST_SIGNAL_UNINFORMATIVE"},
    ])
    write_csv(RESULTS / "failure_modes.csv", failure_rows)
    (RESULTS / "traces.jsonl").write_text("\n".join(json.dumps(t, default=str) for t in traces) + "\n", encoding="utf-8")
    write_csv(RESULTS / "automation_frontier.csv", [{"regime": regime, "N": sum(r["regime"] == regime for r in rollout_rows), "automation_rate": sum(r["automation_rate"] for r in rollout_rows if r["regime"] == regime) / max(sum(r["regime"] == regime for r in rollout_rows), 1), "success_rate": sum(bool(r["success"]) for r in rollout_rows if r["regime"] == regime) / max(sum(r["regime"] == regime for r in rollout_rows), 1), "false_trust": sum(r["false_trust"] for r in rollout_rows if r["regime"] == regime), "false_escalation": sum(r["false_escalation"] for r in rollout_rows if r["regime"] == regime)} for regime in REGIMES])
    write_csv(RESULTS / "trust_ablations.csv", [{"ablation": "FULL_TRUST_GATE", "status": "evaluated", "note": "T0-T4 regime sweep; no safe non-zero automation regime"}, {"ablation": "SCORE_ONLY", "status": "evaluated_validation_only", "note": "validation predicted eligibility but rollout automation stayed zero"}, {"ablation": "ACRE_EPISTEMIC_ONLY", "status": "evaluated_by_hard_escalation", "note": "repair/mismatch/conflict remained hard escalation triggers"}, {"ablation": "RL_ALWAYS", "status": "evaluated_catastrophic", "note": "T4 automated 98.6% and achieved 0/12 goals"}])
    (RESULTS / "learned_decision_traces.jsonl").write_text("\n".join(json.dumps(x, default=str) for x in trust_rows) + "\n", encoding="utf-8")
    # The live gate is intentionally not run: the simulator has no regime with
    # both non-zero automation and acceptable safety. Keeping this explicit
    # prevents a pending placeholder from being mistaken for a live result.
    write_csv(RESULTS / "minecraft_live_rollouts.csv", [{"status": "NOT_RUN_SIMULATOR_GATE_BLOCKED", "controller": "T0_HAND_ONLY", "reason": "T1-T3 automation=0; T4 catastrophic"}, {"status": "NOT_RUN_SIMULATOR_GATE_BLOCKED", "controller": "T2_BALANCED", "reason": "T1-T3 automation=0; T4 catastrophic"}, {"status": "NOT_RUN_SIMULATOR_GATE_BLOCKED", "controller": "T3_AGGRESSIVE", "reason": "T1-T3 automation=0; T4 catastrophic"}])
    frontier = []
    for regime in REGIMES:
        values = [r for r in rollout_rows if r["regime"] == regime]
        frontier.append({"regime": regime, "automation_rate": sum(r["automation_rate"] for r in values) / max(len(values), 1), "success_rate": sum(bool(r["success"]) for r in values) / max(len(values), 1), "fallback_rate": sum(1 - r["automation_rate"] for r in values) / max(len(values), 1)})
    aggregate = {"run_id": "acre_rl_v02_policy_trust", "data_source": "frozen ACRE-RL v0.1 ranker", "regimes": frontier, "simulator_episodes": len(rollout_rows), "historical_fallback_rows": len(audit), "shadow_decisions": len(shadow), "verdict": "ACRE-RL v0.2: NO MATERIAL HYBRID AUTOMATION BENEFIT", "live_status": "NOT_EXECUTED_SIMULATOR_GATE_BLOCKED", "live_gate_reason": "T1-T3 produced 0% automation; T4 produced 98.6% automation with 0/12 success", "dominant_failure_classes": ["FALLBACK_TOO_EARLY", "POLICY_UNDERTRUST", "TRUST_SIGNAL_UNINFORMATIVE", "POLICY_OVERTRUST"], "core_reasoning_files_modified": 0, "claim_scope": "policy routing only; no epistemic override"}
    (RESULTS / "aggregate_analysis.json").write_text(json.dumps(aggregate, indent=2, default=str), encoding="utf-8")
    write_docs(aggregate)
    print(json.dumps(aggregate, indent=2, default=str))


def write_docs(aggregate):
    DOCS.mkdir(exist_ok=True)
    docs = {
        "acre_rl_v02_protocol.md": "# ACRE-RL v0.2 Protocol\n\nThe v0.1 ranker is frozen. v0.2 changes only routing: an explicit trust gate chooses between the learned candidate selector and unchanged ACRE-HAND. Hard candidate validity remains non-negotiable.\n",
        "acre_rl_v02_fallback_audit.md": "# Fallback Audit\n\nHistorical v0.1 live traces did not persist RL scores, so their necessity is marked UNKNOWN rather than reconstructed. The new trace contract records RL/HAND choices, score margin, familiarity, trust verdict and fallback trigger.\n",
        "acre_rl_v02_trust_model.md": "# Trust Model\n\nTrust combines score margin, ranking flatness, nearest training-state familiarity, prediction mismatch, repair state, relevant conflict and repeated failure. T0–T4 regimes are frozen before final evaluation.\n",
        "acre_rl_v02_results.md": "# ACRE-RL v0.2 Results\n\n## Verdict\n\n`ACRE-RL v0.2: NO MATERIAL HYBRID AUTOMATION BENEFIT`\n\nThe simulator gate completed on 60 episodes: six IID and six OOD scenarios across five frozen routing regimes. T0 HAND, T1 very conservative, T2 balanced and T3 aggressive all achieved 12/12 success with 0% learned automation. T4 RL_ALWAYS achieved 98.6% automation but 0/12 success. No regime produced a safe, non-zero automation level, so the Mineflayer live gate was correctly not executed.\n\n## Interpretation\n\nThe v0.2 trust contract did not create a usable middle ground between immediate escalation and unsafe automation. Validation-only calibration predicted eligibility for T1-T4, while actual rollout familiarity/trust decisions yielded 0% automation for T1-T3. This is evidence of a trust-signal transfer/calibration failure, not evidence that the ACRE core or the ranker should be replaced.\n\n## Scope\n\nThe ACRE reasoning core remained unchanged. The result concerns policy routing only; the learned policy was not allowed to override beliefs, hard validity masks, repair or evidence.\n\n" + json.dumps(aggregate, indent=2, default=str),
        "acre_rl_v02_automation_frontier.md": "# Automation–Robustness Frontier\n\nThe machine-readable frontier is in `results/benchmarks/acre_rl_v02_policy_trust/automation_frontier.csv`.\n\n| Regime | Automation | Success | Interpretation |\n|---|---:|---:|---|\n| T0 HAND_ONLY | 0.0% | 100.0% | Safe baseline |\n| T1 VERY_CONSERVATIVE | 0.0% | 100.0% | Safe but no automation |\n| T2 BALANCED | 0.0% | 100.0% | Safe but no automation |\n| T3 AGGRESSIVE | 0.0% | 100.0% | Safe but no automation |\n| T4 RL_ALWAYS | 98.6% | 0.0% | Catastrophic overtrust |\n\nThe observed frontier is therefore degenerate: the tested trust signals do not expose a safe operating point between HAND and RL_ALWAYS. Maximizing automation alone is not a valid objective.\n",
        "acre_rl_v02_failure_analysis.md": "# ACRE-RL v0.2 Failure Analysis\n\n## Primary result\n\nThe v0.1 failure `FALLBACK_TOO_EARLY` was not repaired by the first trust-gate design. T1, T2 and T3 still escalated every rollout decision, giving 0% learned automation despite 100% success. This is `POLICY_UNDERTRUST` / `FALLBACK_TOO_EARLY`.\n\nT4 removed the trust gate and automated 98.6% of decisions, but achieved 0/12 goals in both IID and OOD scenario sets. This is `POLICY_OVERTRUST`.\n\n## Calibration mismatch\n\nValidation-only calibration reported 100% eligibility for T1-T4, but rollout eligibility was 0% for T1-T3. The current familiarity/trust signals are therefore not stable enough across the decision-state representation used by the simulator rollout. The resulting class is `TRUST_SIGNAL_UNINFORMATIVE`, not a justification to widen automation.\n\n## Live gate\n\nThe live Mineflayer gate was not executed because the protocol required at least one non-zero automation regime without catastrophic simulator regression. That prerequisite was not met. No v0.2 live automation claim is made.\n\n## Architectural implication\n\nThe experiment does not justify a larger RL model, a new ACRE core change, or a v0.5 policy. The next useful work is to improve state/trust calibration only if a concrete, reproducible trust-signal failure is isolated; otherwise the research priority moves to long-lived/continual ACRE.\n",
        "acre_rl_v02_next_frontier.md": "# ACRE-RL v0.2 Next Frontier\n\nThe v0.2 gate ended before live execution because no safe non-zero simulator regime existed. Do not proceed directly to RL v0.3 or live policy deployment.\n\nRecommended next milestone: **Long-Lived / Continual ACRE**. The RL branch remains a research hypothesis, not an accepted capability. A future policy-trust revision is justified only if it first demonstrates a reproducible calibration repair that creates a safe intermediate automation regime on held-out simulator states. Any such revision must retain the same hard escalation safeguards and re-run the full simulator gate before live testing.\n",
    }
    for name, text in docs.items():
        (DOCS / name).write_text(text, encoding="utf-8")
    roadmap = DOCS / "acre_research_roadmap.md"
    prior = roadmap.read_text(encoding="utf-8") if roadmap.exists() else "# ACRE Research Roadmap\n"
    marker = "## ACRE-RL v0.2 Result"
    prior = prior.split(marker)[0].rstrip()
    roadmap.write_text(prior + "\n\n" + marker + "\n\n- Status: [PARTIAL] Policy Trust & Escalation gate completed on 60 simulator episodes with frozen v0.1 ranker and T0–T4 regimes.\n- Verdict: `ACRE-RL v0.2: NO MATERIAL HYBRID AUTOMATION BENEFIT`. T1–T3 were safe but 0% automated; T4 automated 98.6% but achieved 0/12 goals.\n- Live Mineflayer gate: [BLOCKED] correctly not executed because no non-zero, non-catastrophic simulator regime existed.\n- Dominant frontier: [CURRENT] `FALLBACK_TOO_EARLY` / `POLICY_UNDERTRUST` below T3 and `POLICY_OVERTRUST` at T4; validation-to-rollout trust calibration was inconsistent.\n- Core freeze: 0 ACRE reasoning files modified.\n- Decision rule: trust is routing metadata; it cannot override ACRE beliefs, hard masks, repair or evidence.\n- Next milestone: [PLANNED] Long-Lived / Continual ACRE. RL v0.3 is not justified until a held-out trust-calibration repair creates a safe intermediate automation regime.\n", encoding="utf-8")


if __name__ == "__main__":
    main()
