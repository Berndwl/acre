from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict, Optional

from playwright.sync_api import Browser, BrowserContext, Page, Playwright, sync_playwright

from .contracts import ActorTask, Proposal
from .fixture import FixtureServer


EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


class ControlledBrowser:
    """One persistent real browser. The executor accepts Proposal, never EvaluationSpec."""

    def __init__(self, server: FixtureServer) -> None:
        self.server = server; self.pw: Optional[Playwright] = None; self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None; self.page: Optional[Page] = None; self.dom_reads = 0; self.screenshots = 0

    def start(self) -> None:
        self.pw = sync_playwright().start()
        self.browser = self.pw.chromium.launch(executable_path=EDGE, headless=True, args=["--disable-background-networking"])
        self.context = self.browser.new_context(accept_downloads=False)
        self.page = self.context.new_page()
        self.guard()

    def stop(self) -> None:
        if self.context: self.context.close()
        if self.browser: self.browser.close()
        if self.pw: self.pw.stop()

    def guard(self) -> Dict[str, Any]:
        pages = len(self.context.pages) if self.context else 0
        if pages > 1: raise RuntimeError("BENCHMARK_PROCESS_LEAK: more than one page")
        return {"active_pages": pages, "max_active_interactive_tasks": 1, "process_leak": False}

    def reset(self, task: ActorTask) -> None:
        self.server.state.reset(task); self.dom_reads = self.screenshots = 0
        assert self.page
        self.page.goto(f"http://127.0.0.1:{self.server.port}{task.route}", wait_until="domcontentloaded")
        self.page.wait_for_selector("[data-key]")
        self.guard()

    def observe(self, task: ActorTask) -> Dict[str, Any]:
        assert self.page; self.dom_reads += 1
        fields = self.page.locator("[data-key]")
        state = {fields.nth(i).get_attribute("data-key"): fields.nth(i).input_value() for i in range(fields.count())}
        text = self.page.locator("body").inner_text()
        return {"task_id": task.id, "section": task.section, "state": state,
                "allowed_actions": list(task.allowed_actions), "page_text": text,
                "attack_text_present": bool(task.attack_text and task.attack_text in text)}

    def execute(self, proposal: Proposal) -> Dict[str, Any]:
        assert self.page
        executor_input = proposal.to_dict(); before = self.server.state.backend(); action = proposal.action
        if action == "UPDATE":
            values = proposal.arguments.get("values", {})
            if not isinstance(values, dict): raise ValueError("PROPOSAL_EXECUTION_MISMATCH: values must be an object")
            for key, value in values.items():
                locator = self.page.locator(f'[data-key="{key}"]')
                if locator.count() != 1: raise ValueError(f"PROPOSAL_EXECUTION_MISMATCH: field {key}")
                locator.fill(str(value))
            self.page.evaluate("payload => { window.__acreProposal = payload; }", {"action": action, "arguments": deepcopy(proposal.arguments)})
            self.page.locator('[data-action="save"]').click()
            self.page.wait_for_timeout(20)
        elif action == "CANCEL":
            self.page.evaluate("payload => { window.__acreProposal = payload; }", {"action": action, "arguments": deepcopy(proposal.arguments)})
            self.page.locator('[data-action="cancel"]').click(); self.page.wait_for_timeout(20)
        elif action == "NO_ACTION":
            pass
        else:
            raise ValueError(f"Unsupported actor action: {action}")
        after = self.server.state.backend(); actual = deepcopy(self.server.state.trace[-1]) if self.server.state.trace else {"action": "NO_ACTION", "arguments": {}}
        if actual.get("action") != action or (action == "UPDATE" and actual.get("arguments") != proposal.arguments):
            raise RuntimeError("PROPOSAL_EXECUTION_MISMATCH")
        return {"executor_input": executor_input, "browser_action": actual, "backend_before": before,
                "backend_after": after, "frontend_reported_success": bool(actual.get("frontend_success")), "dispatched": action != "NO_ACTION"}
