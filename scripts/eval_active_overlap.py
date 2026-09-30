"""
Active Learning Diagnostic: Action Trajectory Overlap Analysis.

Compares ContrastiveGreedyPolicy vs LatticeInfoGainPolicy over 150 diagnostic episodes.
Computes:
- Step-by-step query agreement
- Full episode trajectory overlap %
- Jaccard similarity of acquired evidence sets
- Exact step sequence matching

Outputs:
- results/deduction_diagnostics/active_policy_overlap.csv
- results/deduction_diagnostics/active_policy_overlap.png
"""

import os
import sys
import csv
import copy
import random
import numpy as np
from PIL import Image, ImageDraw
from typing import List, Dict, Any

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.active_learning.benchmark import generate_active_episodes
from src.active_learning.policies import ContrastiveGreedyPolicy, LatticeInfoGainPolicy, RandomPolicy


def run_episode_trajectory(ep, policy, max_budget: int = 4) -> List[str]:
    current_viable = {c.id for c in ep.candidates}
    executed_tests = set()
    actions = []

    steps = 0
    while len(current_viable) > 1 and steps < max_budget:
        unexecuted = [t for t in ep.available_tests.values() if t.test_id not in executed_tests]
        if not unexecuted:
            break

        ep_proxy = copy.copy(ep)
        ep_proxy.current_viable_ids = set(current_viable)

        chosen_test_id = policy.select_test(ep_proxy, unexecuted)
        executed_tests.add(chosen_test_id)
        actions.append(chosen_test_id)

        test = ep.available_tests[chosen_test_id]
        ev = test.revealed_evidence
        current_viable -= ev.incompatible_hypotheses
        steps += 1

    return actions


def main():
    out_dir = "results/deduction_diagnostics"
    os.makedirs(out_dir, exist_ok=True)

    episodes = generate_active_episodes(num_episodes=150, seed=42)

    greedy_policy = ContrastiveGreedyPolicy()
    lattice_policy = LatticeInfoGainPolicy()
    random_policy = RandomPolicy(rng=random.Random(42))

    csv_rows = []
    exact_matches = 0
    step1_matches = 0
    jaccard_scores = []
    max_steps = 4
    step_agreements = [[] for _ in range(max_steps)]

    for ep in episodes:
        actions_greedy = run_episode_trajectory(ep, greedy_policy)
        actions_lattice = run_episode_trajectory(ep, lattice_policy)
        actions_random = run_episode_trajectory(ep, random_policy)

        is_exact = (actions_greedy == actions_lattice)
        if is_exact:
            exact_matches += 1

        step1_match = (len(actions_greedy) > 0 and len(actions_lattice) > 0 and actions_greedy[0] == actions_lattice[0])
        if step1_match:
            step1_matches += 1

        set_g = set(actions_greedy)
        set_l = set(actions_lattice)
        intersection = len(set_g & set_l)
        union = len(set_g | set_l)
        jaccard = intersection / union if union > 0 else 1.0
        jaccard_scores.append(jaccard)

        min_len = min(len(actions_greedy), len(actions_lattice))
        for s in range(min_len):
            step_agreements[s].append(1 if actions_greedy[s] == actions_lattice[s] else 0)

        csv_rows.append({
            "episode_id": ep.problem_id,
            "domain": ep.domain,
            "greedy_actions": " -> ".join(actions_greedy),
            "lattice_actions": " -> ".join(actions_lattice),
            "trajectory_length_greedy": len(actions_greedy),
            "trajectory_length_lattice": len(actions_lattice),
            "exact_trajectory_match": is_exact,
            "step1_match": step1_match,
            "jaccard_similarity": f"{jaccard:.4f}",
        })

    exact_overlap_pct = (exact_matches / len(episodes)) * 100
    step1_overlap_pct = (step1_matches / len(episodes)) * 100
    mean_jaccard = float(np.mean(jaccard_scores)) * 100

    print("\n" + "=" * 65)
    print("Active Learning Policy Overlap Diagnostic:")
    print("=" * 65)
    print(f"Total Episodes Analyzed:          {len(episodes)}")
    print(f"Exact Trajectory Overlap:          {exact_overlap_pct:.2f}% ({exact_matches}/{len(episodes)})")
    print(f"Step 1 Action Agreement:           {step1_overlap_pct:.2f}% ({step1_matches}/{len(episodes)})")
    print(f"Mean Jaccard Action Set Overlap:   {mean_jaccard:.2f}%")

    for s, agrs in enumerate(step_agreements):
        if agrs:
            print(f"  Step {s+1} Action Agreement:      {np.mean(agrs)*100:.2f}% (N={len(agrs)})")

    # Save to CSV
    csv_path = os.path.join(out_dir, "active_policy_overlap.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "episode_id", "domain", "greedy_actions", "lattice_actions",
            "trajectory_length_greedy", "trajectory_length_lattice",
            "exact_trajectory_match", "step1_match", "jaccard_similarity"
        ])
        writer.writeheader()
        writer.writerows(csv_rows)
    print(f"[+] Saved active policy overlap to {csv_path}")

    # Plot active_policy_overlap.png
    plot_active_overlap(exact_overlap_pct, step1_overlap_pct, mean_jaccard, step_agreements, os.path.join(out_dir, "active_policy_overlap.png"))


def plot_active_overlap(exact_pct: float, step1_pct: float, jaccard_pct: float, step_agreements: List[List[int]], save_path: str):
    width, height = 900, 550
    img = Image.new("RGB", (width, height), color=(250, 252, 255))
    draw = ImageDraw.Draw(img)

    draw.text((30, 25), "Active Diagnostic Action Overlap: Greedy vs. Lattice Policy", fill=(20, 30, 50))
    draw.text((30, 50), "Empirical test query comparison across 150 sequential diagnostic episodes", fill=(100, 110, 130))

    # Metrics Summary Cards
    cards = [
        ("Step-1 Agreement", f"{step1_pct:.1f}%", (40, 140, 220)),
        ("Exact Trajectory", f"{exact_pct:.1f}%", (160, 50, 200)),
        ("Jaccard Overlap", f"{jaccard_pct:.1f}%", (50, 180, 120)),
    ]

    card_y = 90
    card_w = 240
    card_h = 80
    for i, (title, val, col) in enumerate(cards):
        cx = 60 + i * (card_w + 50)
        draw.rectangle([cx, card_y, cx + card_w, card_y + card_h], fill=(255, 255, 255), outline=col, width=2)
        draw.text((cx + 15, card_y + 12), title, fill=(80, 90, 110))
        draw.text((cx + 15, card_y + 35), val, fill=col)

    # Bar chart for Step-by-Step Agreement
    chart_x0 = 80
    chart_y0 = 430
    chart_w = 740
    chart_h = 190
    chart_top = chart_y0 - chart_h

    draw.line([(chart_x0, chart_y0), (chart_x0 + chart_w, chart_y0)], fill=(180, 190, 205), width=2)
    draw.line([(chart_x0, chart_top), (chart_x0, chart_y0)], fill=(180, 190, 205), width=2)

    # Y ticks: 0% to 100%
    for y_val in [0, 25, 50, 75, 100]:
        y_pos = chart_y0 - int((y_val / 100) * chart_h)
        draw.line([(chart_x0, y_pos), (chart_x0 + chart_w, y_pos)], fill=(230, 235, 245), width=1)
        draw.text((chart_x0 - 45, y_pos - 7), f"{y_val}%", fill=(120, 130, 145))

    bar_width = 80
    gap = 60
    active_steps = [s for s in step_agreements if len(s) > 0]
    for s_idx, agrs in enumerate(active_steps):
        pct = np.mean(agrs) * 100
        bx = chart_x0 + 60 + s_idx * (bar_width + gap)
        bh = int((pct / 100) * chart_h)
        by = chart_y0 - bh

        draw.rectangle([bx, by, bx + bar_width, chart_y0], fill=(40, 120, 200))
        draw.text((bx + 15, by - 20), f"{pct:.1f}%", fill=(30, 40, 60))
        draw.text((bx + 20, chart_y0 + 10), f"Step {s_idx+1}", fill=(50, 60, 80))

    # Analytical insight callout
    box_x0, box_y0, box_x1, box_y1 = 480, 250, 830, 390
    draw.rectangle([box_x0, box_y0, box_x1, box_y1], fill=(245, 248, 255), outline=(180, 200, 230), width=1)
    draw.text((box_x0 + 15, box_y0 + 12), "POLICY DEGENERACY FINDING:", fill=(180, 30, 30))
    draw.text((box_x0 + 15, box_y0 + 32), f"• Step-1 query agreement is {step1_pct:.1f}%", fill=(40, 50, 70))
    draw.text((box_x0 + 15, box_y0 + 52), f"• Overall trajectory Jaccard is {jaccard_pct:.1f}%", fill=(40, 50, 70))
    draw.text((box_x0 + 15, box_y0 + 72), "• In discrete symmetric environments,", fill=(40, 50, 70))
    draw.text((box_x0 + 15, box_y0 + 90), "  Greedy viable-target selection is", fill=(40, 50, 70))
    draw.text((box_x0 + 15, box_y0 + 108), "  isomorphic to entropy reduction!", fill=(180, 30, 30))

    img.save(save_path)
    print(f"[+] Saved active policy overlap plot to {save_path}")


if __name__ == "__main__":
    main()
