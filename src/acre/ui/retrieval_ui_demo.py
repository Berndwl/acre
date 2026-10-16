"""Interactive Web Studio and Evaluation Lab for Retrieval-First Generative UI with ACRE."""

RETRIEVAL_UI_DEMO = r'''<!doctype html>
<html lang="nl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ACRE · Retrieval-First Generative UI</title>
<style>
:root{
  color-scheme:light dark;
  --bg:#f8fafc;--panel:#ffffff;--soft:#f1f5f9;--line:#e2e8f0;--ink:#0f172a;--muted:#64748b;
  --primary:#2563eb;--primary-light:#dbeafe;--success:#16a34a;--warn:#d97706;--danger:#dc2626;
  --radius:14px;--shadow:0 10px 30px rgba(15,23,42,0.06);
}
@media(prefers-color-scheme:dark){
  :root{
    --bg:#090d16;--panel:#131b2e;--soft:#1c2740;--line:#2a3854;--ink:#f1f5f9;--muted:#94a3b8;
    --primary:#3b82f6;--primary-light:#1e3a8a;--success:#22c55e;--warn:#f59e0b;--danger:#ef4444;
    --shadow:0 10px 30px rgba(0,0,0,0.4);
  }
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.5 system-ui,-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif}
.container{max-width:1600px;margin:0 auto;padding:28px 20px 60px}
header{display:flex;align-items:center;justify-content:space-between;gap:16px;margin-bottom:24px;border-bottom:1px solid var(--line);padding-bottom:18px}
.brand{display:flex;align-items:center;gap:12px}
.brand h1{font-size:22px;margin:0;font-weight:700;letter-spacing:-0.02em}
.badge{display:inline-flex;align-items:center;padding:3px 10px;border-radius:999px;font-size:12px;font-weight:600;background:var(--soft);color:var(--muted)}
.badge.primary{background:var(--primary-light);color:var(--primary)}
.badge.success{background:#dcfce7;color:var(--success)}
.badge.warn{background:#fef3c7;color:var(--warn)}
.composer{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);padding:18px;box-shadow:var(--shadow);margin-bottom:24px}
.input-row{display:flex;gap:10px}
.input-row input{flex:1;min-height:48px;border:1px solid var(--line);border-radius:10px;background:var(--bg);color:var(--ink);padding:0 16px;font:inherit;font-size:15px}
.input-row input:focus{outline:2px solid var(--primary);border-color:transparent}
button{border:0;border-radius:10px;background:var(--primary);color:#fff;font:inherit;font-weight:650;padding:0 22px;cursor:pointer;transition:opacity 0.2s}
button:hover{opacity:0.9}
button:disabled{opacity:0.5;cursor:wait}
.samples{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
.sample{background:var(--soft);color:var(--ink);border:1px solid var(--line);padding:6px 12px;border-radius:8px;font-size:12px;cursor:pointer;font-weight:500}
.sample:hover{border-color:var(--primary);color:var(--primary)}
.lanes-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:18px}
@media(max-width:1200px){.lanes-grid{grid-template-columns:1fr}}
.lane{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);padding:18px;display:flex;flex-direction:column;box-shadow:var(--shadow)}
.lane-head{display:flex;align-items:flex-start;justify-content:space-between;margin-bottom:14px}
.lane-head h2{font-size:16px;margin:0 0 4px}
.lane-head p{margin:0;font-size:12px;color:var(--muted)}
.card-stack{display:flex;flex-direction:column;gap:12px;flex:1}
.card{background:var(--soft);border:1px solid var(--line);border-radius:12px;padding:14px}
.card.ghost{border-style:dashed;border-color:var(--warn);opacity:0.85}
.card-head{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}
.card-type{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;color:var(--muted)}
.card-title{font-size:16px;font-weight:650;margin-bottom:6px}
.card-body{font-size:13px;color:var(--ink);white-space:pre-wrap;word-break:break-word}
.card-data-table{width:100%;font-size:12px;margin-top:8px;border-collapse:collapse}
.card-data-table td{padding:3px 0;border-bottom:1px solid rgba(120,120,120,0.1)}
.card-data-table td:first-child{color:var(--muted);width:38%}
.card-actions{display:flex;gap:6px;margin-top:10px;padding-top:8px;border-top:1px solid var(--line)}
.btn-sm{font-size:11px;padding:4px 8px;border-radius:6px;background:var(--soft);color:var(--ink);border:1px solid var(--line)}
.btn-sm:hover{background:var(--primary-light);color:var(--primary)}
.metrics-row{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:14px;padding-top:12px;border-top:1px solid var(--line)}
.metric-box{background:var(--soft);padding:8px 10px;border-radius:8px;text-align:center}
.metric-box span{display:block;font-size:10px;text-transform:uppercase;color:var(--muted);letter-spacing:0.04em}
.metric-box strong{font-size:14px;font-weight:700}
.trace-box{margin-top:12px;border-top:1px solid var(--line);padding-top:8px}
.trace-box summary{cursor:pointer;font-size:12px;color:var(--muted)}
.trace-box pre{font:11px/1.4 ui-monospace,monospace;color:var(--muted);white-space:pre-wrap;max-height:160px;overflow:auto}
</style>
</head>
<body>
<main class="container">
<header>
  <div class="brand">
    <h1>ACRE · Retrieval-First Generative UI</h1>
    <span class="badge primary">Empirical Studio</span>
  </div>
  <div>
    <span class="badge success" id="status-pill">System Ready (GPU CUDA)</span>
  </div>
</header>

<section class="composer">
  <form id="form" class="input-row">
    <input id="input" autocomplete="off" value="split €240 between 3 people and set a timer for 25 minutes" aria-label="Input">
    <button id="submit-btn" type="submit">Evalueer alle routes</button>
  </form>
  <div class="samples">
    <button class="sample" type="button">split €240 between 3 people and set a timer for 25 minutes</button>
    <button class="sample" type="button">flight to Barcelona next weekend, paid €320 for ticket and split hotel €600 between 3 of us</button>
    <button class="sample" type="button">buy milk, eggs, bread and coffee and remind me tomorrow to call mom</button>
    <button class="sample" type="button">18% of 3450</button>
    <button class="sample" type="button">dinner or movies tonight?</button>
    <button class="sample" type="button">gym 3x a week plus 10 min stretch timer</button>
  </div>
</section>

<section class="lanes-grid">
  <!-- Lane 1: Retrieval-First -->
  <article class="lane" id="lane-retrieval">
    <div class="lane-head">
      <div>
        <h2>Retrieval-First (Primary)</h2>
        <p>Dense dual-encoder + Multi-intent Decomposer</p>
      </div>
      <span class="badge primary" data-badge>RETRIEVAL</span>
    </div>
    <div class="card-stack" data-cards>
      <div class="card"><div class="card-title">Wacht op invoer…</div><div class="card-body">Kies een voorbeeld of voer eigen tekst in.</div></div>
    </div>
    <div class="metrics-row" data-metrics></div>
    <details class="trace-box"><summary>ACRE Trace & Events</summary><pre data-trace></pre></details>
  </article>

  <!-- Lane 2: Cascaded Fallback -->
  <article class="lane" id="lane-cascaded">
    <div class="lane-head">
      <div>
        <h2>Cascaded Fallback</h2>
        <p>Retrieval-first met Decision Model fallback bij twijfel</p>
      </div>
      <span class="badge success" data-badge>HYBRID</span>
    </div>
    <div class="card-stack" data-cards>
      <div class="card"><div class="card-title">Wacht op invoer…</div><div class="card-body">Valt alleen terug op decision model bij lage confidence.</div></div>
    </div>
    <div class="metrics-row" data-metrics></div>
    <details class="trace-box"><summary>ACRE Trace & Events</summary><pre data-trace></pre></details>
  </article>

  <!-- Lane 3: Decision Model Benchmark -->
  <article class="lane" id="lane-decision">
    <div class="lane-head">
      <div>
        <h2>ACRE Decision-Only</h2>
        <p>EmbeddingGemma 2 Bounded Choice Provider</p>
      </div>
      <span class="badge warn" data-badge>DECISION</span>
    </div>
    <div class="card-stack" data-cards>
      <div class="card"><div class="card-title">Wacht op invoer…</div><div class="card-body">Kiest uitsluitend uit 19 gesloten discrete kandidaten.</div></div>
    </div>
    <div class="metrics-row" data-metrics></div>
    <details class="trace-box"><summary>ACRE Trace & Events</summary><pre data-trace></pre></details>
  </article>
</section>
</main>

<script>
const form = document.getElementById('form');
const input = document.getElementById('input');
const btn = document.getElementById('submit-btn');

document.querySelectorAll('.sample').forEach(el => {
  el.addEventListener('click', () => {
    input.value = el.textContent;
    form.requestSubmit();
  });
});

function renderLane(laneId, data) {
  const lane = document.getElementById(laneId);
  if (!lane || !data) return;

  const stack = lane.querySelector('[data-cards]');
  stack.innerHTML = '';

  const cards = (data.layout && data.layout.cards) || (data.card ? [{
    component_id: data.selected_intent || 'card',
    title: (data.selected_intent||'card').toUpperCase(),
    data: data.card,
    confidence: data.confidence,
    is_ghost: false,
    source_text: data.query
  }] : []);

  if (cards.length === 0) {
    stack.innerHTML = '<div class="card"><div class="card-title">Geen resultaat</div><div class="card-body">Geen geschikte kaart gevonden.</div></div>';
  } else {
    cards.forEach(c => {
      const cardEl = document.createElement('div');
      cardEl.className = 'card' + (c.is_ghost ? ' ghost' : '');
      const typeLabel = c.is_ghost ? `Voorstel: ${c.component_id}` : c.component_id;
      
      let dataRows = '';
      if (c.data) {
        Object.entries(c.data).forEach(([k, v]) => {
          if (k !== 'source_text' && k !== 'type') {
            dataRows += `<tr><td>${k}</td><td><strong>${typeof v === 'object' ? JSON.stringify(v) : v}</strong></td></tr>`;
          }
        });
      }

      cardEl.innerHTML = `
        <div class="card-head">
          <span class="card-type">${typeLabel}</span>
          <span class="badge">${(c.confidence * 100).toFixed(1)}% conf</span>
        </div>
        <div class="card-title">${c.title || c.component_id}</div>
        <div class="card-body">${c.source_text || ''}</div>
        ${dataRows ? `<table class="card-data-table">${dataRows}</table>` : ''}
        <div class="card-actions">
          <button class="btn-sm" onclick="sendFeedback('${encodeURIComponent(c.source_text || input.value)}', '${c.component_id}')">Bevestig feedback</button>
        </div>
      `;
      stack.appendChild(cardEl);
    });
  }

  // Metrics
  const metrics = lane.querySelector('[data-metrics]');
  metrics.innerHTML = `
    <div class="metric-box"><span>Status</span><strong>${data.final_status || 'OK'}</strong></div>
    <div class="metric-box"><span>Latentie</span><strong>${Math.round(data.latency_ms || 0)} ms</strong></div>
    <div class="metric-box"><span>Layout</span><strong>${data.layout ? data.layout.type : 'CARD'}</strong></div>
  `;

  // Trace
  lane.querySelector('[data-trace]').textContent = JSON.stringify(data.trace || data, null, 2);
}

async function sendFeedback(query, intent) {
  try {
    const res = await fetch('/demos/retrieval-ui/feedback', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({query: decodeURIComponent(query), confirmed_intent: intent})
    });
    alert(`Feedback opgeslagen voor intent '${intent}'!`);
  } catch(e) {
    alert('Fout bij opslaan feedback: ' + e.message);
  }
}

form.addEventListener('submit', async e => {
  e.preventDefault();
  const text = input.value.trim();
  if (text.length < 2) return;

  btn.disabled = true;
  btn.textContent = 'Bezig met evalueren…';

  try {
    const res = await fetch('/demos/retrieval-ui/compare', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({query: text})
    });
    const body = await res.json();
    if (!res.ok) throw new Error(body.error || 'Server request failed');

    renderLane('lane-retrieval', body.lanes.retrieval_only);
    renderLane('lane-cascaded', body.lanes.retrieval_cascaded);
    renderLane('lane-decision', body.lanes.acre_decision_only);
  } catch (err) {
    alert('Fout: ' + err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = 'Evalueer alle routes';
  }
});
</script>
</body>
</html>'''
