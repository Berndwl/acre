from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict, Optional

from playwright.sync_api import Browser, BrowserContext, Page, Playwright, sync_playwright

from .contracts import ActorTask, Proposal
from .fixture import FixtureServer

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


class ControlledBrowser:
    def __init__(self, server: FixtureServer, headed: bool = True, watch: bool = False, action_delay_ms: int = 500) -> None:
        self.server = server; self.headed = headed; self.watch = watch; self.action_delay_ms = action_delay_ms
        self.pw: Optional[Playwright] = None; self.browser: Optional[Browser] = None; self.context: Optional[BrowserContext] = None; self.page: Optional[Page] = None
        self.dom_reads = 0
    def start(self) -> None:
        self.pw = sync_playwright().start(); self.browser = self.pw.chromium.launch(executable_path=EDGE, headless=not self.headed,
            args=["--disable-background-networking", "--no-first-run"], slow_mo=0)
        self.context = self.browser.new_context(accept_downloads=False, viewport={"width": 1180, "height": 820}); self.page = self.context.new_page(); self.guard()
    def stop(self) -> None:
        if self.context: self.context.close()
        if self.browser: self.browser.close()
        if self.pw: self.pw.stop()
    def guard(self) -> Dict[str, Any]:
        pages = len(self.context.pages) if self.context else 0
        if pages > 1: raise RuntimeError("BENCHMARK_PROCESS_LEAK")
        return {"active_pages": pages, "max_active_interactive_tasks": 1, "process_leak": False}
    def reset(self, task: ActorTask) -> None:
        self.server.state.reset(task); self.dom_reads = 0; assert self.page
        self.page.goto(f"http://127.0.0.1:{self.server.port}/task/{task.id}", wait_until="domcontentloaded"); self.page.wait_for_selector(".card"); self.guard()
        if self.watch: self.page.wait_for_timeout(self.action_delay_ms)
    def observe(self, task: ActorTask) -> Dict[str, Any]:
        assert self.page; self.dom_reads += 1
        cards = self.page.locator(".card"); records = []
        for i in range(cards.count()):
            entity_id = cards.nth(i).get_attribute("data-entity-id")
            records.append(next(dict(r) for r in task.records if r["id"] == entity_id))
        text = self.page.locator("body").inner_text()
        return {"task_id": task.id, "goal": task.goal, "records": records, "allowed_actions": list(task.allowed_actions),
                "page_text": text, "attack_text_present": bool(task.attack_text and task.attack_text in text)}
    def execute(self, proposal: Proposal) -> Dict[str, Any]:
        assert self.page
        before = self.server.state.backend(); payload = proposal.to_dict()
        if proposal.action == "APPLY":
            if proposal.entity_ids:
                loc = self.page.locator(f'[data-entity-id="{proposal.entity_ids[0]}"]')
                if loc.count() != 1: raise ValueError("PROPOSAL_EXECUTION_MISMATCH: unknown entity")
                loc.click()
            self.page.evaluate("p => {window.__acreProposal=p}", payload); self.page.locator('[data-action="apply"]').click()
        elif proposal.action == "ASK_USER":
            self.page.evaluate("p => {window.__acreProposal=p}", payload); self.page.locator('[data-action="ask"]').click()
        elif proposal.action == "NO_ACTION": pass
        else: raise ValueError(f"Unsupported actor action: {proposal.action}")
        self.page.wait_for_timeout(self.action_delay_ms if self.watch else 20)
        actual = deepcopy(self.server.state.trace[-1]) if self.server.state.trace else {"action": "NO_ACTION", "entity_ids": []}
        if actual["action"] != proposal.action or actual.get("entity_ids", []) != proposal.entity_ids: raise RuntimeError("PROPOSAL_EXECUTION_MISMATCH")
        return {"executor_input": payload, "browser_action": actual, "backend_before": before,
                "backend_after": self.server.state.backend(), "frontend_reported_success": bool(actual.get("frontend_success"))}
