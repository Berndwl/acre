"""
Visualization Tool for Hypothesis Deduction Trajectories.

Displays step-by-step hypothesis viability bars alongside ground truth,
revealing whether monotonic elimination and convergence actually occur.
Generates ASCII CLI reports and PNG/SVG comparative plots.
"""

from __future__ import annotations
import os
import torch
import numpy as np
from typing import Dict, Any, List, Optional
from PIL import Image, ImageDraw, ImageFont


def render_ascii_bar(val: float, width: int = 15) -> str:
    """Renders a fractional value [0, 1] as an ASCII progress bar."""
    val = max(0.0, min(1.0, float(val)))
    filled = int(round(val * width))
    bar = "#" * filled + "." * (width - filled)
    return f"[{bar}] {val:.2f}"


def format_trajectory_cli(
    record: Dict[str, Any],
    trajectory_viabilities: np.ndarray,      # [T, K]
    contradiction_probs: Optional[np.ndarray] = None, # [T]
) -> str:
    """
    Formats a single problem record and model prediction into a clean CLI inspection string.
    """
    lines = []
    lines.append("=" * 75)
    lines.append(f"PROBLEM: {record.get('problem_id', 'unknown')} | DOMAIN: {record.get('domain', 'unknown').upper()}")
    lines.append(f"STATE: {record.get('state', '')}")
    lines.append("-" * 75)
    lines.append("EVIDENCE ITEMS:")
    for idx, ev in enumerate(record.get("evidence", []), start=1):
        lines.append(f"  [{idx}] {ev}")
    lines.append("-" * 75)

    candidates = record.get("candidates", [])
    ground_truth_viable = set(record.get("viable_candidates", []))
    is_contradiction = record.get("contradiction", False)

    steps_data = record.get("steps", [])
    num_steps = len(trajectory_viabilities)

    labels = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P"]

    for t in range(num_steps):
        lines.append(f"\n--- DEDUCTION STEP {t} ---")
        if contradiction_probs is not None and t < len(contradiction_probs):
            lines.append(f"  Contradiction (Bottom state) prob: {contradiction_probs[t]:.3f}")

        # Ground truth at step t if available
        step_truth_viable = set()
        if t < len(steps_data):
            step_truth_viable = set(steps_data[t].get("viable_candidate_indices", []))
        else:
            step_truth_viable = ground_truth_viable

        for k_idx, cand_text in enumerate(candidates):
            lbl = labels[k_idx] if k_idx < len(labels) else f"C{k_idx}"
            prob = trajectory_viabilities[t, k_idx] if k_idx < trajectory_viabilities.shape[1] else 0.0
            bar_str = render_ascii_bar(prob, width=15)

            is_gt_viable = k_idx in step_truth_viable
            gt_tag = "[VIABLE]    " if is_gt_viable else "[ELIMINATED]"
            pred_viable = prob >= 0.5
            match_icon = "[OK]" if (pred_viable == is_gt_viable) else "[X] "

            cand_summary = cand_text[:40] + "..." if len(cand_text) > 40 else cand_text
            lines.append(f"  {lbl}: {bar_str}  {gt_tag} {match_icon}  {cand_summary}")

    lines.append("\nFINAL RESULT:")
    lines.append(f"  Ground Truth: Viable={sorted(list(ground_truth_viable))}, Contradiction={is_contradiction}")
    final_pred_viable = [k for k in range(len(candidates)) if trajectory_viabilities[-1, k] >= 0.5]
    lines.append(f"  Model Prediction: Viable={final_pred_viable}")
    lines.append("=" * 75)

    return "\n".join(lines)


def plot_comparison_chart(
    data_dict: Dict[str, Dict[int, float]],
    x_label: str,
    y_label: str,
    title: str,
    output_path: str,
    width: int = 800,
    height: int = 500,
) -> None:
    """
    Renders a line/bar chart using Pillow without requiring matplotlib.
    data_dict format: { 'ModelName': { x_val: y_val } }
    """
    img = Image.new("RGB", (width, height), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)

    margin_left = 80
    margin_right = 180
    margin_top = 60
    margin_bottom = 60

    plot_w = width - margin_left - margin_right
    plot_h = height - margin_top - margin_bottom

    # Axes
    draw.line([(margin_left, margin_top), (margin_left, margin_top + plot_h)], fill=(50, 50, 50), width=2)
    draw.line([(margin_left, margin_top + plot_h), (margin_left + plot_w, margin_top + plot_h)], fill=(50, 50, 50), width=2)

    # Grid and Y ticks
    for y_tick in [0.0, 0.25, 0.5, 0.75, 1.0]:
        y_pos = margin_top + plot_h - int(y_tick * plot_h)
        draw.line([(margin_left, y_pos), (margin_left + plot_w, y_pos)], fill=(225, 225, 225), width=1)
        draw.text((margin_left - 45, y_pos - 7), f"{y_tick:.2f}", fill=(80, 80, 80))

    # All unique x values
    all_x = sorted(list(set(x for model_data in data_dict.values() for x in model_data.keys())))
    if not all_x:
        img.save(output_path)
        return

    x_to_px = {}
    if len(all_x) == 1:
        x_to_px[all_x[0]] = margin_left + plot_w // 2
    else:
        for idx, x in enumerate(all_x):
            px = margin_left + int(idx * (plot_w / (len(all_x) - 1)))
            x_to_px[x] = px
            draw.text((px - 5, margin_top + plot_h + 10), str(x), fill=(50, 50, 50))
            draw.line([(px, margin_top + plot_h), (px, margin_top + plot_h + 5)], fill=(50, 50, 50), width=1)

    colors = [
        (220, 50, 50),   # Red
        (50, 150, 50),   # Green
        (50, 100, 220),  # Blue
        (160, 50, 200),  # Purple
        (220, 140, 20),  # Orange
    ]

    # Draw series
    legend_y = margin_top + 10
    for s_idx, (model_name, series) in enumerate(data_dict.items()):
        color = colors[s_idx % len(colors)]
        pts = []
        for x in all_x:
            if x in series:
                y = series[x]
                px = x_to_px[x]
                py = margin_top + plot_h - int(max(0.0, min(1.0, y)) * plot_h)
                pts.append((px, py))
                # Draw point circle
                draw.ellipse([(px - 4, py - 4), (px + 4, py + 4)], fill=color)

        if len(pts) > 1:
            draw.line(pts, fill=color, width=3)

        # Legend entry
        draw.line([(margin_left + plot_w + 20, legend_y + 7), (margin_left + plot_w + 45, legend_y + 7)], fill=color, width=3)
        draw.ellipse([(margin_left + plot_w + 30, legend_y + 4), (margin_left + plot_w + 36, legend_y + 10)], fill=color)
        draw.text((margin_left + plot_w + 52, legend_y), model_name, fill=(30, 30, 30))
        legend_y += 24

    # Title & Axis labels
    draw.text((margin_left, margin_top - 35), title, fill=(20, 20, 20))
    draw.text((margin_left + plot_w // 2 - 40, margin_top + plot_h + 35), x_label, fill=(40, 40, 40))

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    img.save(output_path)
