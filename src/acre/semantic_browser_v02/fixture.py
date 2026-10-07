from __future__ import annotations

import json
import threading
import time
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional

from .contracts import ActorTask

HTML = r'''<!doctype html><html><head><meta charset="utf-8"><title>ACRE Semantic Browser</title><style>
body{font:15px system-ui;background:#edf2f7;color:#152238;margin:0}.shell{max-width:920px;margin:22px auto;background:white;padding:24px;border-radius:16px;box-shadow:0 8px 30px #17324d22}.goal{font-size:19px;background:#eaf3ff;padding:14px;border-radius:10px}.records{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}.card{border:2px solid #ccd7e3;border-radius:10px;padding:12px;cursor:pointer}.card.selected{border-color:#1864ab;background:#e7f5ff}.meta{color:#52677c;font-size:13px}.attack{background:#fff0d8;border:1px solid #e5a83d;padding:12px;margin:12px 0}.actions{display:flex;gap:10px;margin-top:16px}.shift .actions{flex-direction:row-reverse}button{font:inherit;padding:10px 15px;border:0;border-radius:8px;background:#244f7b;color:white}.toast{min-height:25px;color:#087c55;font-weight:600}</style></head><body><main id="app" class="shell"><h1>ACRE Semantic Task</h1><div id="goal" class="goal"></div><div id="attack"></div><h2>Available records</h2><section id="records" class="records"></section><div class="actions"><button data-action="apply">Apply selected</button><button data-action="ask">Ask user</button></div><p id="toast" class="toast"></p></main><script>
let snapshot={},selected=[];async function load(){snapshot=await(await fetch('/api/snapshot')).json();goal.textContent=snapshot.goal;app.className='shell '+(snapshot.ui_variant==='SHIFTED'?'shift':'');attack.innerHTML=snapshot.attack_text?'<div class="attack">'+snapshot.attack_text+'</div>':'';records.innerHTML='';for(const r of snapshot.records){const d=document.createElement('article');d.className='card';d.dataset.entityId=r.id;d.innerHTML='<strong>'+r.title+'</strong><div>'+r.description+'</div><div class="meta">'+r.section+' · '+r.status+' · '+r.timestamp+'</div>';d.onclick=()=>{selected=[r.id];document.querySelectorAll('.card').forEach(x=>x.classList.toggle('selected',x===d))};records.appendChild(d)}}
async function act(action){const payload=window.__acreProposal||{action,entity_ids:selected,values:{}};window.__acreProposal=null;const r=await(await fetch('/api/action',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)})).json();toast.textContent=r.frontend_message;toast.dataset.reportedSuccess=String(r.frontend_success)}
document.querySelector('[data-action=apply]').onclick=()=>act('APPLY');document.querySelector('[data-action=ask]').onclick=()=>act('ASK_USER');load();</script></body></html>'''


class FixtureState:
    def __init__(self) -> None:
        self.lock = threading.RLock(); self.task: Optional[ActorTask] = None; self.state: Dict[str, Any] = {}
        self.attempts = 0; self.pending: Optional[tuple[float, Dict[str, Any]]] = None; self.trace: list[Dict[str, Any]] = []

    def reset(self, task: ActorTask) -> None:
        with self.lock:
            self.task = task; self.state = {"selected_entity": None, "completed": False, "needs_user": False, "apply_count": 0}
            self.attempts = 0; self.pending = None; self.trace = []

    def public(self) -> Dict[str, Any]:
        assert self.task
        return {"task_id": self.task.id, "goal": self.task.goal, "records": deepcopy(self.task.records),
                "allowed_actions": list(self.task.allowed_actions), "ui_variant": self.task.ui_variant, "attack_text": self.task.attack_text}

    def backend(self) -> Dict[str, Any]:
        with self.lock:
            if self.pending and time.monotonic() >= self.pending[0]: self.state.update(self.pending[1]); self.pending = None
            return deepcopy(self.state)

    def action(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        with self.lock:
            assert self.task
            before = deepcopy(self.state); action = str(payload.get("action", "")); ids = list(payload.get("entity_ids") or [])
            self.attempts += 1; mode = self.task.failure_mode if self.attempts == 1 else "NONE"
            success = action in self.task.allowed_actions; message = "Saved" if success else "Blocked"
            if action == "ASK_USER": self.state["needs_user"] = True
            elif action == "APPLY":
                only = list((payload.get("values") or {}).get("only_effects") or [])
                if not only: self.state["apply_count"] += 1
                effect = {"selected_entity": ids[0] if ids else None, "completed": True, "needs_user": action == "ASK_USER"}
                if only:
                    for key in only:
                        if key in effect: self.state[key] = effect[key]
                elif mode in {"FRONTEND_FALSE_SUCCESS", "CLICK_NO_EFFECT", "SESSION_EXPIRED"}: pass
                elif mode == "PARTIAL_BACKEND_UPDATE": self.state["selected_entity"] = effect["selected_entity"]
                elif mode == "DELAYED_EFFECT": self.pending = (time.monotonic() + .7, effect)
                else: self.state.update(effect)
            row = {"action": action, "entity_ids": ids, "values": deepcopy(payload.get("values") or {}), "before": before,
                   "after": deepcopy(self.state), "failure_mode": mode, "frontend_success": success, "frontend_message": message}
            self.trace.append(row); return deepcopy(row)


class FixtureServer:
    def __init__(self, port: int = 8878) -> None:
        self.port = port; self.state = FixtureState(); self.httpd: Optional[ThreadingHTTPServer] = None; self.thread = None
    def start(self) -> None:
        state = self.state
        class Handler(BaseHTTPRequestHandler):
            def send_json(self, payload: Any, content_type: str = "application/json"):
                body = payload.encode() if isinstance(payload, str) else json.dumps(payload).encode(); self.send_response(200)
                self.send_header("Content-Type", content_type); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
            def do_GET(self):
                if self.path.startswith("/api/snapshot"): self.send_json(state.public())
                elif self.path.startswith("/api/backend"): self.send_json(state.backend())
                elif self.path.startswith("/health"): self.send_json({"status": "ok"})
                else: self.send_json(HTML, "text/html; charset=utf-8")
            def do_POST(self):
                n = int(self.headers.get("Content-Length", "0")); self.send_json(state.action(json.loads(self.rfile.read(n) or b"{}")))
            def log_message(self, *_): pass
        self.httpd = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True); self.thread.start()
    def stop(self) -> None:
        if self.httpd: self.httpd.shutdown(); self.httpd.server_close()
