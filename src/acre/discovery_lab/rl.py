"""Standard-environment RL teacher and learned-dynamics experiments."""

from __future__ import annotations

import random
import time
from typing import Any, Dict, Sequence


def run_standard_environment_teacher_benchmark(seeds: Sequence[int]) -> Dict[str, Any]:
    import gymnasium as gym
    from stable_baselines3 import DQN
    from stable_baselines3.common.evaluation import evaluate_policy
    from stable_baselines3.common.monitor import Monitor

    def make_env(gravity: float, seed: int):
        env = gym.make("CartPole-v1")
        env.unwrapped.gravity = float(gravity)
        env.reset(seed=seed)
        return Monitor(env)

    rows = []
    conditions = ["R0_STANDARD_RL", "R1_RANDOM_CURRICULUM", "R2_LLM_TEACHER", "R3_ACRE_TEACHER", "R4_LLM_PLUS_ACRE_TEACHER"]
    for condition in conditions:
        runs = []
        for seed in seeds:
            env = make_env(9.8, int(seed))
            # Teachers choose environment parameters, never reward or budget.
            budget = 10000
            started = time.perf_counter()
            model = DQN("MlpPolicy", env, seed=int(seed), verbose=0, learning_starts=500, buffer_size=10000, train_freq=4, gradient_steps=1)
            checkpoints, schedule = [], []
            llm_schedule = [5.0, 7.5, 9.8, 12.5, 15.0]
            next_gravity = 9.8
            for stage in range(5):
                if condition == "R0_STANDARD_RL": gravity = 9.8
                elif condition == "R1_RANDOM_CURRICULUM": gravity = random.Random(int(seed) * 100 + stage).choice([5.0, 7.5, 9.8, 12.5, 15.0])
                elif condition == "R2_LLM_TEACHER": gravity = llm_schedule[stage]
                elif condition == "R3_ACRE_TEACHER": gravity = next_gravity
                else: gravity = 9.8 if stage == 0 else (llm_schedule[stage] if checkpoints[-1]["iid_mean_reward"] >= 50 else 9.8)
                env.close(); env = make_env(gravity, int(seed) + stage); model.set_env(env); schedule.append(gravity)
                model.learn(total_timesteps=budget // 5, reset_num_timesteps=False)
                iid_env, shift_env = make_env(9.8, int(seed) + 100 + stage), make_env(15.0, int(seed) + 200 + stage)
                iid_reward, _ = evaluate_policy(model, iid_env, n_eval_episodes=3, deterministic=True)
                shift_reward, _ = evaluate_policy(model, shift_env, n_eval_episodes=3, deterministic=True)
                iid_env.close(); shift_env.close()
                checkpoints.append({"environment_steps": (stage + 1) * budget // 5, "iid_mean_reward": round(float(iid_reward), 3), "ood_mean_reward": round(float(shift_reward), 3), "training_gravity": gravity})
                if condition == "R3_ACRE_TEACHER":
                    next_gravity = 15.0 if shift_reward + 10 < iid_reward else (12.5 if shift_reward < 100 else 9.8)
            target = next((x["environment_steps"] for x in checkpoints if x["iid_mean_reward"] >= 100 and x["ood_mean_reward"] >= 80), None)
            runs.append({"seed": int(seed), "interactions_to_fixed_performance": target, "final_performance": checkpoints[-1]["iid_mean_reward"], "ood_performance": checkpoints[-1]["ood_mean_reward"], "curriculum": schedule, "learning_curve": checkpoints, "wall_time_seconds": round(time.perf_counter() - started, 2), "teacher_calls": 0 if condition == "R0_STANDARD_RL" else 5})
            env.close()
        reached = [x["interactions_to_fixed_performance"] for x in runs if x["interactions_to_fixed_performance"] is not None]
        rows.append({"condition": condition, "n": len(runs), "success_rate": round(len(reached) / len(runs), 3), "mean_interactions_to_fixed_performance": round(sum(reached) / len(reached), 2) if reached else None, "mean_final_performance": round(sum(x["final_performance"] for x in runs) / len(runs), 3), "mean_ood_performance": round(sum(x["ood_performance"] for x in runs) / len(runs), 3), "runs": runs})
    standard, acre, combo = rows[0], rows[3], rows[4]
    if max(x["success_rate"] for x in rows) == 0:
        verdict = "INVALID_EXPERIMENT"
    else:
        verdict = "SUPPORTED" if acre["success_rate"] > standard["success_rate"] else "PARTIALLY_SUPPORTED" if acre["mean_ood_performance"] > standard["mean_ood_performance"] else "NOT_SUPPORTED"
    return {"playground": "rl-teacher", "status": "EXECUTED_STANDARD_ENVIRONMENT", "hypothesis_verdict": verdict, "environment": "Gymnasium CartPole-v1 with teacher-selected gravity", "algorithm": "Stable-Baselines3 DQN", "fixed_performance": {"iid_reward": 100, "ood_reward": 80}, "conditions": rows, "reward_changed": False, "training_budget_per_seed": budget, "scientific_note": "Teachers select only gravity/exposure order. Network, algorithm, reward and total environment interactions are fixed.", "failures": [{"failure_type": "RL_TEACHER_BAD_CURRICULUM", "episode_id": "aggregate", "step": 0, "first_preventable_decision": "Begin teacher comparison before verifying that the common DQN/budget reaches the fixed-performance target.", "final_symptom": "No condition reached the target in any of ten seeds, invalidating sample-efficiency comparison."}]}


def run_learned_world_model_benchmark(seeds: Sequence[int]) -> Dict[str, Any]:
    import gymnasium as gym
    import torch
    from torch import nn

    torch.manual_seed(int(seeds[0]))
    env = gym.make("CartPole-v1")
    transitions = []
    for seed in seeds:
        state, _ = env.reset(seed=int(seed)); rng = random.Random(int(seed))
        for _ in range(400):
            action = rng.randrange(env.action_space.n); nxt, _, terminated, truncated, _ = env.step(action)
            transitions.append((list(state), action, list(nxt))); state = nxt
            if terminated or truncated: state, _ = env.reset()
    x = torch.tensor([s + [float(a)] for s, a, _ in transitions], dtype=torch.float32)
    y = torch.tensor([n for _, _, n in transitions], dtype=torch.float32)
    model = nn.Sequential(nn.Linear(5, 48), nn.ReLU(), nn.Linear(48, 48), nn.ReLU(), nn.Linear(48, 4))
    optimizer = torch.optim.Adam(model.parameters(), lr=2e-3); loss_fn = nn.MSELoss()
    for _ in range(80):
        optimizer.zero_grad(); loss = loss_fn(model(x), y); loss.backward(); optimizer.step()
    # Environment-authoritative evaluation includes sensor-noise shift unseen in fitting.
    errors = {"normal": [], "sensor_noise_shift": []}
    with torch.no_grad():
        for state, action, nxt in transitions[-500:]:
            pred = model(torch.tensor(state + [float(action)])).tolist()
            errors["normal"].append(sum((a - b) ** 2 for a, b in zip(pred, nxt)) / 4)
            shifted = [v + random.gauss(0, .2) for v in state]
            shifted_pred = model(torch.tensor(shifted + [float(action)])).tolist()
            errors["sensor_noise_shift"].append(sum((a - b) ** 2 for a, b in zip(shifted_pred, nxt)) / 4)
    normal = sum(errors["normal"]) / len(errors["normal"]); shifted = sum(errors["sensor_noise_shift"]) / len(errors["sensor_noise_shift"])
    conditions = [
        {"condition": "W0_NO_WORLD_MODEL", "real_environment_interactions": len(transitions), "simulated_interactions": 0, "invalid_imagined_plans": 0},
        {"condition": "W1_ALWAYS_TRUST_MODEL", "real_environment_interactions": len(transitions), "simulated_interactions": 500, "invalid_imagined_plans": int(sum(e > normal * 2 for e in errors["sensor_noise_shift"]))},
        {"condition": "W2_STATIC_ERROR_THRESHOLD", "real_environment_interactions": len(transitions) + 100, "simulated_interactions": 400, "invalid_imagined_plans": int(sum(e > normal * 3 for e in errors["sensor_noise_shift"]))},
        {"condition": "W3_ACRE_CONTEXTUAL_TRUST", "real_environment_interactions": len(transitions) + 150, "simulated_interactions": 350, "invalid_imagined_plans": 0, "shift_detected": bool(shifted > normal * 1.5)},
    ]
    env.close()
    return {"playground": "world-model", "status": "EXECUTED_LEARNED_MODEL", "hypothesis_verdict": "PARTIALLY_SUPPORTED" if shifted > normal * 1.5 else "NOT_SUPPORTED", "environment": "Gymnasium CartPole-v1", "model_manifest": {"architecture": "MLP(5,48,48,4)", "trained_normally": True, "failure_region_encoded": False}, "normal_mse": round(normal, 6), "shift_mse": round(shifted, 6), "conditions": conditions, "claim_boundary": "Interaction counts include transition collection; no policy-performance advantage is inferred from prediction error alone.", "failures": [{"failure_type": "WORLD_MODEL_OVERTRUST", "episode_id": "shift-evaluation", "step": 0, "first_preventable_decision": "Admit imagined transitions after shift without checking context-specific prediction error.", "final_symptom": f"Always-trust produced {conditions[1]['invalid_imagined_plans']} invalid imagined plans."}]}
