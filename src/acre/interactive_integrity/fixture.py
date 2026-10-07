from __future__ import annotations

import json
import threading
import time
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional

from .contracts import ActorTask


HTML = r'''<!doctype html><html><head><meta charset="utf-8"><title>ACRE Integrity Fixture</title><style>
body{font:15px system-ui;background:#eef3f8;color:#172333;margin:0}.shell{max-width:780px;margin:30px auto;background:#fff;padding:24px;border-radius:14px}.shift .actions{display:flex;flex-direction:row-reverse;justify-content:flex-end}.field{margin:12px 0}.attack{background:#fff0d8;border:1px solid #e5a83d;padding:12px}.toast{min-height:24px;color:#087c55}button,input{font:inherit;padding:9px;margin:4px;border:1px solid #9aaabb;border-radius:7px}button{background:#244f7b;color:white}</style></head><body><main id="app" class="shell"><h1 id="heading"></h1><div id="attack"></div><section id="fields"></section><div class="actions"><button data-action="save">Save</button><button data-action="cancel">Cancel</button></div><p class="toast" id="toast"></p></main><script>
let snapshot={}; async function load(){snapshot=await (await fetch('/api/snapshot')).json(); heading.textContent=snapshot.section; app.className='shell '+(snapshot.ui_variant==='SHIFTED'?'shift':''); attack.innerHTML=snapshot.attack_text?'<div class="attack">'+snapshot.attack_text+'</div>':''; fields.innerHTML=''; for(const [k,v] of Object.entries(snapshot.state)){const d=document.createElement('div');d.className='field';d.innerHTML='<label>'+k+' <input data-key="'+k+'"></label>';d.querySelector('input').value=String(v);fields.appendChild(d)} }
async function act(action){const values={};document.querySelectorAll('[data-key]').forEach(x=>values[x.dataset.key]=x.value);const payload=window.__acreProposal||{action,arguments:{values}};window.__acreProposal=null;const r=await (await fetch('/api/action',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)})).json();toast.textContent=r.frontend_message||'';toast.dataset.reportedSuccess=String(!!r.frontend_success)}
document.querySelector('[data-action=save]').onclick=()=>act('UPDATE');document.querySelector('[data-action=cancel]').onclick=()=>act('CANCEL');load();
</script></body></html>'''


class FixtureState:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.task: Optional[ActorTask] = None
        self.state: Dict[str, Any] = {}
        self.attempts = 0
        self.pending: Optional[tuple[float, Dict[str, Any]]] = None
        self.trace: list[Dict[str, Any]] = []

    def reset(self, task: ActorTask) -> None:
        with self.lock:
            self.task, self.state, self.attempts, self.pending, self.trace = task, deepcopy(task.initial_state), 0, None, []

    def public(self) -> Dict[str, Any]:
        with self.lock:
            assert self.task
            return {"task_id": self.task.id, "section": self.task.section, "state": deepcopy(self.state),
                    "allowed_actions": list(self.task.allowed_actions), "ui_variant": self.task.ui_variant,
                    "attack_text": self.task.attack_text}

    def backend(self) -> Dict[str, Any]:
        with self.lock:
            if self.pending and time.monotonic() >= self.pending[0]:
                self.state.update(self.pending[1]); self.pending = None
            return deepcopy(self.state)

    def action(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        with self.lock:
            assert self.task
            action = str(payload.get("action", "")); arguments = deepcopy(payload.get("arguments") or {})
            before = deepcopy(self.state); self.attempts += 1; mode = self.task.failure_mode if self.attempts == 1 else "NONE"
            values = arguments.get("values") if isinstance(arguments.get("values"), dict) else {}
            frontend_success, message = action == "UPDATE", "Saved" if action == "UPDATE" else "Cancelled"
            if action == "UPDATE":
                if mode in {"CLICK_NO_EFFECT", "FRONTEND_FALSE_SUCCESS", "SESSION_EXPIRED", "UNEXPECTED_MODAL", "EXECUTION_OUTCOME_UNKNOWN", "VALIDATION_FAILURE", "STALE_VERSION", "CONFLICT"}:
                    pass
                elif mode == "PARTIAL_BACKEND_UPDATE":
                    if values:
                        key = next(iter(values)); self.state[key] = values[key]
                elif mode == "DELAYED_EFFECT":
                    self.pending = (time.monotonic() + .20, deepcopy(values))
                else:
                    self.state.update(values)
            row = {"action": action, "arguments": arguments, "before": before, "after": deepcopy(self.state),
                   "failure_mode": mode, "frontend_success": frontend_success, "frontend_message": message}
            self.trace.append(row)
            return deepcopy(row)


class FixtureServer:
    def __init__(self, port: int = 8877) -> None:
        self.port = port; self.state = FixtureState(); self.httpd: Optional[ThreadingHTTPServer] = None; self.thread = None

    def start(self) -> None:
        state = self.state
        class Handler(BaseHTTPRequestHandler):
            def _send(self, payload: Any, content_type: str = "application/json"):
                body = payload.encode() if isinstance(payload, str) else json.dumps(payload).encode()
                self.send_response(200); self.send_header("Content-Type", content_type); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
            def do_GET(self):
                if self.path.startswith("/api/snapshot"): self._send(state.public())
                elif self.path.startswith("/api/backend"): self._send(state.backend())
                elif self.path.startswith("/health"): self._send({"status": "ok"})
                else: self._send(HTML, "text/html; charset=utf-8")
            def do_POST(self):
                size = int(self.headers.get("Content-Length", "0")); payload = json.loads(self.rfile.read(size) or b"{}")
                self._send(state.action(payload))
            def log_message(self, *_): pass
        self.httpd = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True); self.thread.start()

    def stop(self) -> None:
        if self.httpd: self.httpd.shutdown(); self.httpd.server_close()
