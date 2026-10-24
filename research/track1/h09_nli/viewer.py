"""Local results viewer and case inspection tool for H9 Graph-NLI.

Provides:
1. CLI case inspector (inspect specific cases, errors, false alarms, and missed conflicts).
2. Standalone static HTML report generator (case_viewer.html) for rich visual review
   without touching any shared production UI code.
"""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from typing import Any, Dict, List


def generate_html_viewer(
    eval_results: Dict[str, Any],
    output_path: Path,
) -> None:
    """Generate a clean, standalone, responsive HTML case inspection dashboard."""
    data_json = json.dumps(eval_results, ensure_ascii=False)
    html_content = f"""<!DOCTYPE html>
<html lang="nl">
<head>
  <meta charset="UTF-8">
  <title>ACRE Track 1 H9: Graph-NLI Conflict & Temporal Inspector</title>
  <style>
    :root {{
      --bg: #0f172a;
      --card: #1e293b;
      --border: #334155;
      --text: #f8fafc;
      --text-muted: #94a3b8;
      --primary: #38bdf8;
      --danger: #f87171;
      --warning: #fbbf24;
      --success: #4ade80;
    }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      margin: 0;
      padding: 24px;
    }}
    h1, h2, h3 {{ color: var(--text); margin-top: 0; }}
    .header {{ margin-bottom: 24px; border-bottom: 1px solid var(--border); padding-bottom: 16px; }}
    .badge {{ display: inline-block; padding: 4px 8px; border-radius: 4px; font-size: 12px; font-weight: 600; text-transform: uppercase; }}
    .badge-CONTRADICTS {{ background: rgba(248, 113, 113, 0.2); color: var(--danger); border: 1px solid var(--danger); }}
    .badge-ENTAILS {{ background: rgba(74, 222, 128, 0.2); color: var(--success); border: 1px solid var(--success); }}
    .badge-TEMPORAL_UPDATE {{ background: rgba(56, 189, 248, 0.2); color: var(--primary); border: 1px solid var(--primary); }}
    .badge-COMPLEMENTARY_UNIT {{ background: rgba(251, 191, 36, 0.2); color: var(--warning); border: 1px solid var(--warning); }}
    .metrics-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 16px;
      margin-bottom: 24px;
    }}
    .metric-card {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 16px;
    }}
    .metric-val {{ font-size: 28px; font-weight: 700; color: var(--primary); }}
    .metric-lbl {{ font-size: 13px; color: var(--text-muted); margin-top: 4px; }}
    .controls {{
      display: flex;
      gap: 12px;
      margin-bottom: 20px;
      flex-wrap: wrap;
    }}
    select, input {{
      background: var(--card);
      border: 1px solid var(--border);
      color: var(--text);
      padding: 8px 12px;
      border-radius: 6px;
      font-size: 14px;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      background: var(--card);
      border-radius: 8px;
      overflow: hidden;
      border: 1px solid var(--border);
    }}
    th, td {{
      padding: 12px;
      text-align: left;
      border-bottom: 1px solid var(--border);
      font-size: 13px;
    }}
    th {{ background: #162032; font-weight: 600; color: var(--text-muted); }}
    tr:hover {{ background: rgba(255, 255, 255, 0.02); }}
    .quote-box {{
      background: #090d16;
      border-left: 3px solid var(--primary);
      padding: 6px 10px;
      margin: 4px 0;
      border-radius: 2px;
      font-family: monospace;
      font-size: 12px;
    }}
  </style>
</head>
<body>
  <div class="header">
    <h1>H9: Graph-NLI Conflict & Temporal Inspector</h1>
    <p style="color: var(--text-muted);">
      Zelfstandige evaluatie van attribuut-geconditioneerde vergelijking t.o.v. string- en embeddingbaselines.
    </p>
  </div>

  <h2>Overzicht Vergelijking (Test Split)</h2>
  <div class="metrics-grid" id="summary-cards"></div>

  <div class="controls">
    <select id="comparator-select" onchange="renderCases()"></select>
    <select id="category-filter" onchange="renderCases()">
      <option value="ALL">Alle Categorieën</option>
      <option value="negation">Negatie</option>
      <option value="currency">Valuta</option>
      <option value="vat">BTW</option>
      <option value="packaging_units">Verpakking & Eenheden</option>
      <option value="temporal_validity">Temporele Geldigheid</option>
      <option value="conflicting_identity">Conflicterende Identiteit</option>
      <option value="paraphrase">Parafrase / Synoniem</option>
    </select>
    <select id="error-filter" onchange="renderCases()">
      <option value="ALL">Alle Gevallen</option>
      <option value="ERRORS">Alleen Fouten</option>
      <option value="FALSE_ALARMS">Alleen Vals Alarm (False Positives op Conflict)</option>
      <option value="MISSED_CONFLICTS">Alleen Gemiste Conflicten (False Negatives)</option>
    </select>
  </div>

  <table id="cases-table">
    <thead>
      <tr>
        <th style="width: 100px;">Case ID</th>
        <th style="width: 110px;">Categorie</th>
        <th style="width: 130px;">Attribuut & Entiteit</th>
        <th>Bronfragmenten (Claim A vs Claim B)</th>
        <th style="width: 130px;">Ground Truth</th>
        <th style="width: 140px;">Voorspelling</th>
        <th style="width: 90px;">Latentie</th>
        <th>Rationale</th>
      </tr>
    </thead>
    <tbody id="cases-tbody"></tbody>
  </table>

  <script>
    const reportData = {data_json};

    function init() {{
      const compSelect = document.getElementById('comparator-select');
      compSelect.innerHTML = '';
      for (const compName of Object.keys(reportData.comparators)) {{
        const opt = document.createElement('option');
        opt.value = compName;
        opt.textContent = compName;
        compSelect.appendChild(opt);
      }}
      renderCards();
      renderCases();
    }}

    function renderCards() {{
      const compName = document.getElementById('comparator-select').value;
      const comp = reportData.comparators[compName];
      const m = comp.metrics;
      const container = document.getElementById('summary-cards');
      container.innerHTML = `
        <div class="metric-card">
          <div class="metric-val">${{(m.accuracy_4class * 100).toFixed(1)}}%</div>
          <div class="metric-lbl">4-Klasse Accuratesse</div>
        </div>
        <div class="metric-card">
          <div class="metric-val">${{(m.macro_f1_4class * 100).toFixed(1)}}%</div>
          <div class="metric-lbl">Macro F1-Score</div>
        </div>
        <div class="metric-card">
          <div class="metric-val" style="color: ${{m.false_alarm_rate > 0.1 ? 'var(--danger)' : 'var(--success)'}}">
            ${{(m.false_alarm_rate * 100).toFixed(1)}}%
          </div>
          <div class="metric-lbl">Vals Alarm Rate (FAR op Niet-Conflicten)</div>
        </div>
        <div class="metric-card">
          <div class="metric-val" style="color: ${{m.missed_conflict_rate > 0.1 ? 'var(--danger)' : 'var(--success)'}}">
            ${{(m.missed_conflict_rate * 100).toFixed(1)}}%
          </div>
          <div class="metric-lbl">Gemist Conflict Rate (MCR)</div>
        </div>
        <div class="metric-card">
          <div class="metric-val">${{m.latency_p50_ms.toFixed(2)}} ms</div>
          <div class="metric-lbl">Mediaan Latentie (P50)</div>
        </div>
        <div class="metric-card">
          <div class="metric-val">${{m.latency_p95_ms.toFixed(2)}} ms</div>
          <div class="metric-lbl">P95 Latentie</div>
        </div>
      `;
    }}

    function renderCases() {{
      renderCards();
      const compName = document.getElementById('comparator-select').value;
      const catFilter = document.getElementById('category-filter').value;
      const errFilter = document.getElementById('error-filter').value;
      const comp = reportData.comparators[compName];
      const tbody = document.getElementById('cases-tbody');
      tbody.innerHTML = '';

      for (let i = 0; i < comp.cases.length; i++) {{
        const c = comp.cases[i];
        const p = comp.predictions[i];

        if (catFilter !== 'ALL' && c.category !== catFilter) continue;
        const isError = (c.ground_truth !== p.predicted_label);
        const isFalseAlarm = (c.ground_truth !== 'CONTRADICTS' && p.is_conflict);
        const isMissed = (c.ground_truth === 'CONTRADICTS' && !p.is_conflict);

        if (errFilter === 'ERRORS' && !isError) continue;
        if (errFilter === 'FALSE_ALARMS' && !isFalseAlarm) continue;
        if (errFilter === 'MISSED_CONFLICTS' && !isMissed) continue;

        const row = document.createElement('tr');
        if (isError) row.style.backgroundColor = 'rgba(248, 113, 113, 0.05)';
        row.innerHTML = `
          <td><code>${{c.id}}</code></td>
          <td>${{c.category}}</td>
          <td>
            <strong>${{c.attribute}}</strong><br>
            <span style="font-size: 11px; color: var(--text-muted);">${{c.entity}}</span>
          </td>
          <td>
            <div class="quote-box"><strong>A [${{c.claim_a.timestamp || 'geen datum'}}]:</strong> ${{c.claim_a.quote}}</div>
            <div class="quote-box"><strong>B [${{c.claim_b.timestamp || 'geen datum'}}]:</strong> ${{c.claim_b.quote}}</div>
          </td>
          <td><span class="badge badge-${{c.ground_truth}}">${{c.ground_truth}}</span></td>
          <td>
            <span class="badge badge-${{p.predicted_label}}">${{p.predicted_label}}</span>
            <span style="font-size: 11px; color: var(--text-muted); display: block; margin-top: 2px;">
              conf: ${{p.confidence.toFixed(2)}}
            </span>
          </td>
          <td>${{p.latency_ms.toFixed(2)}} ms</td>
          <td style="font-size: 12px; color: var(--text-muted);">${{p.rationale}}</td>
        `;
        tbody.appendChild(row);
      }}
    }}

    document.addEventListener('DOMContentLoaded', init);
  </script>
</body>
</html>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html_content, encoding="utf-8")


def inspect_case_cli(case: ConflictTestCase, predictions: Dict[str, ComparatorPrediction]) -> None:
    print(f"\n{'='*70}")
    print(f"CASE INSPECTION: {case.id} (Category: {case.category}, Split: {case.split})")
    print(f"Entity: {case.entity} | Attribute: {case.attribute}")
    print(f"Ground Truth: {case.ground_truth.value}")
    print(f"Explanation:  {case.explanation}")
    print(f"- Claim A [{case.claim_a.timestamp}]: {case.claim_a.quote}")
    print(f"- Claim B [{case.claim_b.timestamp}]: {case.claim_b.quote}")
    print(f"{'-'*70}")
    print("COMPARATOR PREDICTIONS:")
    for comp_name, pred in predictions.items():
        status = "MATCH" if pred.predicted_label == case.ground_truth else "MISMATCH"
        print(f"  [{status:8s}] {comp_name:32s}: {pred.predicted_label.value:18s} (conf: {pred.confidence:.2f}, {pred.latency_ms:.2f}ms) -> {pred.rationale}")
    print(f"{'='*70}\n")
