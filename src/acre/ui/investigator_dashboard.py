"""
ACRE-RW: Real-World Software Investigator Web Dashboard.
Visualizes the active investigation loop, multi-dimensional epistemic assessment,
predictions vs actuals, unknown-unknown alerts, and coding agent handoffs.
"""

ACRE_INVESTIGATOR_HTML_UI = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>ACRE-RW v0.1 — Software Investigator Dashboard</title>
  <style>
    :root {
      --bg: #0c0f17;
      --card-bg: #141a29;
      --border: #232d42;
      --text-main: #e2e8f0;
      --text-muted: #94a3b8;
      --accent: #38bdf8;
      --accent-glow: rgba(56, 189, 248, 0.2);
      --success: #10b981;
      --warning: #f59e0b;
      --danger: #ef4444;
      --purple: #a855f7;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, monospace; }
    body { background: var(--bg); color: var(--text-main); min-height: 100vh; padding: 24px; }
    header { display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid var(--border); padding-bottom: 16px; margin-bottom: 24px; }
    .badge { display: inline-block; padding: 4px 10px; border-radius: 9999px; font-size: 12px; font-weight: bold; }
    .badge-rw { background: rgba(56, 189, 248, 0.15); color: var(--accent); border: 1px solid var(--accent); }
    .badge-danger { background: rgba(239, 68, 68, 0.15); color: var(--danger); border: 1px solid var(--danger); }
    .grid { display: grid; grid-template-columns: 2fr 1fr; gap: 20px; }
    .card { background: var(--card-bg); border: 1px solid var(--border); border-radius: 8px; padding: 20px; margin-bottom: 20px; }
    .card-title { font-size: 16px; font-weight: 600; color: var(--accent); margin-bottom: 14px; display: flex; justify-content: space-between; align-items: center; }
    .timeline-item { border-left: 2px solid var(--accent); padding-left: 14px; margin-bottom: 16px; position: relative; }
    .timeline-item::before { content: ""; position: absolute; left: -6px; top: 0; width: 10px; height: 10px; border-radius: 50%; background: var(--accent); }
    .step-badge { font-size: 11px; color: var(--accent); font-weight: bold; text-transform: uppercase; margin-bottom: 4px; }
    .step-desc { font-size: 13px; color: var(--text-main); }
    .prediction-box { background: rgba(16, 185, 129, 0.08); border-left: 3px solid var(--success); padding: 10px; border-radius: 4px; font-size: 12px; margin-top: 8px; }
    .mismatch-banner { background: rgba(239, 68, 68, 0.12); border: 1px solid var(--danger); border-radius: 6px; padding: 14px; margin-bottom: 16px; display: none; }
    .btn { background: var(--accent); color: #000; border: none; padding: 8px 16px; border-radius: 6px; font-weight: 600; cursor: pointer; }
    .btn:hover { opacity: 0.9; }
    table { width: 100%; border-collapse: collapse; font-size: 12px; }
    th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); }
    th { color: var(--text-muted); }
    pre { background: #07090e; padding: 12px; border-radius: 6px; font-size: 12px; overflow-x: auto; color: #a5f3fc; }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>ACRE-RW v0.1 Software Investigator</h1>
      <p style="color: var(--text-muted); font-size: 13px;">Predictive Epistemic Diagnosis & Downstream Coding Agent Handoff</p>
    </div>
    <div>
      <a href="/acre/benchmarks" style="color:var(--accent); text-decoration:none; font-size:12px; margin-right:12px; font-weight:bold;">← Benchmark Lab</a>
      <span class="badge badge-rw">Real-World Ready</span>
      <span class="badge" style="background:#222; margin-left:8px;" id="session-badge">Session: Idle</span>
    </div>
  </header>

  <div id="unknown-unknown-alert" class="mismatch-banner">
    <div style="font-weight:bold; color:var(--danger); font-size:14px;">⚠️ HYPOTHESIS SPACE INADEQUATE</div>
    <div style="font-size:12px; color:var(--text-main); margin-top:4px;" id="uu-reason">All candidate explanations contradicted or stalled. Broadening search...</div>
  </div>

  <div class="grid">
    <div>
      <div class="card">
        <div class="card-title">
          <span>Active Investigation Timeline</span>
          <button class="btn" onclick="startSampleInvestigation()">Run Investigation</button>
        </div>
        <div id="timeline-container">
          <div class="timeline-item">
            <div class="step-badge">01 ISSUE SUBMITTED</div>
            <div class="step-desc">Pricing endpoint returns wrong currency and discount when cross-tenant requests occur.</div>
          </div>
          <div class="timeline-item">
            <div class="step-badge">02 TELEMETRY OBSERVED</div>
            <div class="step-desc">Integration test <code>test_checkout_cross_tenant</code> FAILED (expected 120, actual 80).</div>
          </div>
          <div class="timeline-item">
            <div class="step-badge">03 HYPOTHESES PROPOSED</div>
            <div class="step-desc">H1 (LLM/Static): Cache key does not include tenant_id.<br>H2 (Git): Regression in pricing rounding.</div>
          </div>
          <div class="timeline-item">
            <div class="step-badge">04 PREDICTIVE WORLD MODEL</div>
            <div class="step-desc">
              <div class="prediction-box">
                <strong>Conditional Expectation:</strong><br>
                IF H1: Disabling cache in sandbox removes failure (Status = PASS).<br>
                IF H2: Disabling cache has NO effect (Status = FAIL).
              </div>
            </div>
          </div>
          <div class="timeline-item">
            <div class="step-badge">05 MULTI-STEP VOI SELECTION</div>
            <div class="step-desc">Selected diagnostic experiment: <code>DISABLE_CACHE</code> on PricingCache (IG: 0.92, Risk: 0.0, Cost: 1.2).</div>
          </div>
          <div class="timeline-item">
            <div class="step-badge">06 SANDBOX EXECUTION & OUTCOME</div>
            <div class="step-desc">Observation: Test PASS with cache disabled. Prediction CONFIRMED for H1! H2 contradicted.</div>
          </div>
          <div class="timeline-item">
            <div class="step-badge">07 ROOT CAUSE LOCALIZED</div>
            <div class="step-desc">Target: <code>src/pricing/cache.py::PricingCache.Get</code> (Status: CAUSALLY_SUPPORTED).</div>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-title">Downstream Coding Agent Package (Handoff)</div>
        <pre id="package-preview">{
  "session_id": "SWE-001-pricing",
  "candidate_root_cause": "Cache key does not include tenant_id parameter.",
  "relevant_files": ["src/pricing/cache.py"],
  "relevant_symbols": ["PricingCache.Get"],
  "supporting_evidence": ["obs_test_fail_initial", "obs_cache_disabled_pass"],
  "counter_evidence": [],
  "tests_to_preserve": ["test_checkout_cross_tenant", "test_base_pricing"],
  "remaining_uncertainty": "LOW"
}</pre>
      </div>
    </div>

    <div>
      <div class="card">
        <div class="card-title">Active Hypotheses Pool</div>
        <table>
          <thead>
            <tr><th>Hypothesis</th><th>Priority</th><th>Status</th></tr>
          </thead>
          <tbody id="hyp-table">
            <tr>
              <td>H1: Missing tenant_id in cache key</td>
              <td><span style="color:var(--danger)">HIGH</span></td>
              <td><span style="color:var(--success)">CAUSALLY_SUPPORTED</span></td>
            </tr>
            <tr>
              <td>H2: Rounding precision regression</td>
              <td><span style="color:var(--warning)">MEDIUM</span></td>
              <td><span style="color:var(--danger)">CONTRADICTED</span></td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="card">
        <div class="card-title">Epistemic Metrics</div>
        <div style="font-size:13px; line-height:1.8;">
          <div>Micro-World Size (N): <strong style="color:var(--accent)">14 / 25 items</strong></div>
          <div>Multi-Step VOI Depth: <strong>Lookahead = 2</strong></div>
          <div>LLM Calls Required: <strong style="color:var(--success)">2 (Direct required 7)</strong></div>
          <div>Prediction Accuracy: <strong style="color:var(--success)">100%</strong></div>
          <div>Safety Guard: <strong style="color:var(--success)">Zero Destructive Actions</strong></div>
        </div>
      </div>
    </div>
  </div>

  <script>
    function startSampleInvestigation() {
      document.getElementById('session-badge').innerText = 'Session: Running';
      document.getElementById('session-badge').style.background = '#0284c7';
      setTimeout(() => {
        document.getElementById('session-badge').innerText = 'Session: Localized';
        document.getElementById('session-badge').style.background = '#10b981';
      }, 800);
    }
  </script>
</body>
</html>
"""
