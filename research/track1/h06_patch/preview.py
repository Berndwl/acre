"""Isolated Minimal Interactive Preview Server for H6 Incremental UI Patches.

Runs strictly under research/track1/h06_patch on a dedicated independent port (default: 8766).
Does NOT touch shared frontends, package-lock, or existing app showcases.
"""
from __future__ import annotations

import argparse
import http.server
import json
import socketserver
import sys
from pathlib import Path
from typing import Any, Dict

# Paths
TRACK_DIR = Path(__file__).resolve().parent
SRC_DIR = Path(__file__).resolve().parents[3] / "src"
for p in [str(TRACK_DIR), str(SRC_DIR)]:
    if p not in sys.path:
        sys.path.insert(0, p)

from patch_protocol import UIPatch, UserInteractionState, apply_patch_to_spec, to_rfc6902
from patch_selectors import DeterministicCompositorSelector, DecisionRouteSelector, TrainablePatchSelector
from dataset import make_standard_block, make_spec
from acre.reference_app.edge.contracts import UISpec

# Current in-memory session state
current_spec_data = make_spec([
    make_standard_block("BarChart", "barchart", "Verhuur 2011"),
    make_standard_block("BarChart", "barchart-2", "Verhuur 2012"),
    make_standard_block("Tasks", "tasks", "Review & Validatie Taken"),
    make_standard_block("Settings", "settings", "Beveiligingsinstellingen"),
])
current_user_state = UserInteractionState()
current_user_state.set_task_done("tasks", 0, True)
current_user_state.set_task_done("tasks", 2, True)
current_user_state.set_setting_enabled("settings", 1, True)

compositor = DeterministicCompositorSelector()

HTML_PAGE = """<!DOCTYPE html>
<html lang="nl">
<head>
<meta charset="utf-8">
<title>H6: Incremental UI Patch & State Preservation Preview</title>
<style>
  body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; margin: 0; padding: 24px; background: #f8fafc; color: #1e293b; }
  h1 { font-size: 20px; margin-bottom: 8px; color: #0f172a; }
  p.subtitle { color: #64748b; font-size: 14px; margin-top: 0; margin-bottom: 24px; }
  .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
  .card { background: white; border-radius: 8px; border: 1px solid #e2e8f0; padding: 18px; box-shadow: 0 1px 3px rgba(0,0,0,0.05); }
  .card h2 { font-size: 16px; margin-top: 0; margin-bottom: 12px; color: #334155; border-bottom: 1px solid #f1f5f9; padding-bottom: 8px; }
  .block { border: 1px solid #cbd5e1; border-radius: 6px; padding: 12px; margin-bottom: 12px; background: #fdfdfd; }
  .block-title { font-weight: 600; font-size: 14px; margin-bottom: 6px; display: flex; justify-content: space-between; }
  .badge { font-size: 11px; padding: 2px 6px; border-radius: 4px; background: #e0f2fe; color: #0369a1; }
  .state-badge { font-size: 11px; padding: 2px 6px; border-radius: 4px; background: #dcfce7; color: #15803d; font-weight: 600; }
  input[type="text"] { width: 100%; box-sizing: border-box; padding: 10px; border: 1px solid #cbd5e1; border-radius: 6px; font-size: 14px; margin-bottom: 10px; }
  button { background: #0284c7; color: white; border: none; padding: 9px 16px; border-radius: 6px; font-size: 14px; font-weight: 500; cursor: pointer; }
  button:hover { background: #0369a1; }
  pre { background: #0f172a; color: #f8fafc; padding: 12px; border-radius: 6px; font-size: 12px; overflow-x: auto; max-height: 250px; }
  .status { margin-top: 10px; font-size: 13px; font-weight: 500; }
  .status.ok { color: #16a34a; }
  .status.warn { color: #d97706; }
</style>
</head>
<body>
<h1>ACRE Research Track 1: H6 Incremental UI Patches</h1>
<p class="subtitle">Standalone Preview Server &bull; Port: 8766 &bull; Geen mutaties aan productieruntime</p>

<div class="grid">
  <div>
    <div class="card">
      <h2>Voer Taak / UI-Mutatie Uit</h2>
      <input type="text" id="promptInput" placeholder="Bijv. 'Wijzig de tweede grafiek titel naar Omzet' of 'Verwijder de instellingen'..." value="Wijzig de tweede grafiek titel naar “Omzet 2012”">
      <button onclick="applyMutation()">Pas Patch Toe</button>
      <button onclick="resetState()" style="background:#64748b; margin-left: 8px;">Reset Demo</button>
      <div id="statusMsg" class="status"></div>
    </div>

    <div class="card" style="margin-top: 20px;">
      <h2>Gegenereerde UIPatch & Diff</h2>
      <pre id="patchOutput">// Voer een mutatie uit om de gegenereerde patch te inspecteren</pre>
    </div>
  </div>

  <div>
    <div class="card">
      <h2>Actieve UI-Spec & Bewaarde Gebruikersstatus</h2>
      <div id="blocksView"></div>
    </div>
  </div>
</div>

<script>
async function loadState() {
  const res = await fetch('/api/state');
  const data = await res.json();
  renderSpec(data);
}

function renderSpec(data) {
  const container = document.getElementById('blocksView');
  container.innerHTML = '';
  const spec = data.spec;
  const userState = data.user_state.state_by_block || {};

  spec.blocks.forEach(b => {
    const div = document.createElement('div');
    div.className = 'block';
    const bState = userState[b.id];
    let stateHtml = '';
    if (bState) {
      if (bState.tasks_done) {
        stateHtml = `<span class="state-badge">✓ Taken afgevinkt: [${bState.tasks_done.join(', ')}]</span>`;
      } else if (bState.settings_enabled) {
        stateHtml = `<span class="state-badge">⚙ Toggles actief: [${bState.settings_enabled.join(', ')}]</span>`;
      }
    }
    div.innerHTML = `
      <div class="block-title">
        <span>${b.title} (${b.id})</span>
        <span class="badge">${b.content.component}</span>
      </div>
      <div>Type: <code>${b.content.component}</code> | Bron: <code>${b.source}</code></div>
      <div style="margin-top: 6px;">${stateHtml || '<span style="color:#94a3b8; font-size:12px;">Geen clientstatus</span>'}</div>
    `;
    container.appendChild(div);
  });
}

async function applyMutation() {
  const prompt = document.getElementById('promptInput').value;
  const statusEl = document.getElementById('statusMsg');
  statusEl.className = 'status';
  statusEl.innerText = 'Verwerken...';

  const res = await fetch('/api/patch', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ prompt })
  });
  const data = await res.json();
  document.getElementById('patchOutput').innerText = JSON.stringify({
    patch: data.patch,
    rfc6902: data.rfc6902,
    preserved_ids: data.preserved_ids,
    latency_ms: data.latency_ms,
    error: data.error
  }, null, 2);

  if (data.error) {
    statusEl.className = 'status warn';
    statusEl.innerText = 'Fout: ' + data.error;
  } else if (data.patch.op === 'clarify') {
    statusEl.className = 'status warn';
    statusEl.innerText = 'Verduidelijking vereist: ' + data.patch.reason;
  } else if (data.patch.op === 'reject') {
    statusEl.className = 'status warn';
    statusEl.innerText = 'Geweigerd: ' + data.patch.reason;
  } else {
    statusEl.className = 'status ok';
    statusEl.innerText = `Succesvol toegepast (${data.latency_ms.toFixed(2)} ms). Bewaarde componenten: [${data.preserved_ids.join(', ')}]`;
  }
  loadState();
}

async function resetState() {
  await fetch('/api/reset', { method: 'POST' });
  document.getElementById('statusMsg').innerText = 'Staat gereset naar initiële demo.';
  document.getElementById('patchOutput').innerText = '// Gereset';
  loadState();
}

window.onload = loadState;
</script>
</body>
</html>
"""


class PreviewHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Quiet server
        pass

    def do_GET(self):
        global current_spec_data, current_user_state
        if self.path == "/" or self.path == "/index.html":
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(HTML_PAGE.encode("utf-8"))
        elif self.path == "/api/state":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "spec": current_spec_data,
                "user_state": current_user_state.model_dump()
            }).encode("utf-8"))
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        global current_spec_data, current_user_state, compositor
        content_len = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_len).decode("utf-8")

        if self.path == "/api/patch":
            payload = json.loads(body) if body else {}
            prompt = payload.get("prompt", "")

            patch, lat_ms = compositor.predict(prompt, current_spec_data)
            spec_obj = UISpec(**current_spec_data)
            rfc_ops = to_rfc6902(patch, spec_obj)

            new_spec, new_user_state, preserved_ids, err = apply_patch_to_spec(spec_obj, patch, current_user_state)
            if not err:
                current_spec_data = new_spec.model_dump()
                current_user_state = new_user_state

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "patch": patch.model_dump(),
                "rfc6902": rfc_ops,
                "preserved_ids": preserved_ids,
                "latency_ms": lat_ms,
                "error": err
            }).encode("utf-8"))

        elif self.path == "/api/reset":
            current_spec_data = make_spec([
                make_standard_block("BarChart", "barchart", "Verhuur 2011"),
                make_standard_block("BarChart", "barchart-2", "Verhuur 2012"),
                make_standard_block("Tasks", "tasks", "Review & Validatie Taken"),
                make_standard_block("Settings", "settings", "Beveiligingsinstellingen"),
            ])
            current_user_state = UserInteractionState()
            current_user_state.set_task_done("tasks", 0, True)
            current_user_state.set_task_done("tasks", 2, True)
            current_user_state.set_setting_enabled("settings", 1, True)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"status":"ok"}')
        else:
            self.send_response(404)
            self.end_headers()


def serve(port: int = 8766):
    with socketserver.TCPServer(("127.0.0.1", port), PreviewHandler) as httpd:
        print(f"Isolated H6 Preview Server running at http://127.0.0.1:{port}/")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nPreview server stopped.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Isolated H6 Preview Server")
    parser.add_argument("--port", type=int, default=8766, help="Port to serve on (default: 8766)")
    args = parser.parse_args()
    serve(args.port)
