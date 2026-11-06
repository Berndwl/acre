"""Explore an application through its screens and record what each action does.

Perception in phase 0 is a DOM oracle: element roles, labels and values are read
from the page instead of from pixels. That isolates the two questions phase 0
answers (can exploration plus induction recover the schema, and can effects be
verified) from perception quality, which phase 1 measures. Screenshots are
still taken for every page so the vision path can be evaluated alongside.

Write actions are only explored against a sandbox that can be reset. Actions
classified as high risk are counted as approval requests; in the phase 0
benchmark the sandbox owner approves them all.
"""

from __future__ import annotations

import re
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import urlparse

HIGH_RISK_WORDS = re.compile(
    r"\b(delete|remove|verwijder\w*|wissen|definitief|permanent|cannot be undone|niet ongedaan)\b",
    re.I)

OBSERVE_JS = r"""
() => {
  const txt = el => (el ? el.innerText.trim() : '');
  const main = document.querySelector('main') || document.body;
  const labelFor = el => {
    if (el.id) { const l = document.querySelector(`label[for="${el.id}"]`); if (l) return txt(l); }
    const p = el.closest('label'); return p ? txt(p) : (el.getAttribute('aria-label') || el.name || '');
  };
  const forms = [...main.querySelectorAll('form')].map(f => ({
    action: new URL(f.getAttribute('action') || location.pathname, location.href).pathname,
    method: (f.getAttribute('method') || 'get').toUpperCase(),
    submit: txt(f.querySelector('button,[type=submit]')),
    context: txt(f.previousElementSibling),
    fields: [...f.querySelectorAll('input,select,textarea')].filter(x => x.type !== 'submit' && x.type !== 'hidden').map(x => ({
      name: x.name, label: labelFor(x), type: x.tagName === 'SELECT' ? 'select' : (x.type || 'text'),
      required: x.required, value: x.value, options: x.tagName === 'SELECT' ? [...x.options].map(o => o.value) : []
    }))
  }));
  const links = [...document.querySelectorAll('a[href]')].map(a => ({
    text: txt(a), href: new URL(a.getAttribute('href'), location.href).pathname, in_nav: !!a.closest('nav')
  }));
  const kv = {};
  main.querySelectorAll('dt').forEach(dt => { const dd = dt.nextElementSibling; if (dd && dd.tagName === 'DD') kv[txt(dt)] = txt(dd); });
  const table = main.querySelector('table');
  let rows = [];
  if (table) {
    const headers = [...table.querySelectorAll('th')].map(txt);
    rows = [...table.querySelectorAll('tr')].filter(r => r.querySelector('td')).map(r => {
      const cells = [...r.querySelectorAll('td')].map(txt);
      const a = r.querySelector('a[href]');
      return { href: a ? new URL(a.getAttribute('href'), location.href).pathname : null,
               values: Object.fromEntries(headers.map((h, i) => [h, cells[i] ?? ''])) };
    });
  }
  return { title: txt(main.querySelector('h1')), text: txt(main), forms, links, kv, rows,
           alerts: [...main.querySelectorAll('[role=alert]')].map(txt) };
}
"""


def template(path: str) -> str:
    """Replace record identifiers in a path with ``{id}``. A ``#fragment`` (pixel action key) is kept."""
    path, sep, frag = path.partition("#")
    base = "/" + "/".join("{id}" if p.isdigit() else p for p in path.split("/") if p) if path.strip("/") else "/"
    return base + sep + frag


def record_id(path: str) -> Optional[str]:
    return next((p for p in path.partition("#")[0].split("/") if p.isdigit()), None)


@dataclass
class Observation:
    url: str
    template: str
    status: int
    title: str
    text: str
    forms: List[Dict[str, Any]]
    links: List[Dict[str, Any]]
    kv: Dict[str, str]
    rows: List[Dict[str, Any]]
    alerts: List[str]
    screenshot: Optional[str] = None


@dataclass
class WriteExperiment:
    form_template: str
    page_template: str
    submit: str
    risk: str
    run: str  # valid-1 | valid-2 | invalid-empty
    args: Dict[str, str]
    fields: List[Dict[str, Any]]
    record: Optional[str]
    result_template: str
    result_status: int
    alerts: List[str]
    detail_before: Optional[Dict[str, str]]
    detail_after: Optional[Dict[str, str]]
    detail_after_status: Optional[int]
    list_before: Optional[List[Dict[str, Any]]]
    list_after: Optional[List[Dict[str, Any]]]
    created_record: Optional[str] = None
    detail_after_text: str = ""
    detail_after_forms: List[str] = field(default_factory=list)
    observed_route: Optional[str] = None  # evaluator only: the request the action actually sent


@dataclass
class ExplorationTrace:
    base_url: str
    pages: List[Observation] = field(default_factory=list)
    experiments: List[WriteExperiment] = field(default_factory=list)
    approvals_requested: int = 0
    page_loads: int = 0


class Explorer:
    def __init__(self, page, base_url: str, *, reset: Callable[[], None], screenshot_dir: Optional[Path] = None,
                 max_instances: int = 4, max_pages: int = 200):
        self.page = page
        self.page.set_default_timeout(5000)
        self.base_url = base_url.rstrip("/")
        self.reset = reset
        self.screenshot_dir = screenshot_dir
        self.max_instances = max_instances
        self.max_pages = max_pages
        self.trace = ExplorationTrace(base_url=self.base_url)
        self.last_route: Optional[str] = None
        self.probe_empty = False

    # perception

    def observe(self, path: str, *, shot: bool = False) -> Observation:
        response = self.page.goto(self.base_url + path)
        self.trace.page_loads += 1
        return self._current(response.status if response else 0, shot=shot)

    def _current(self, status: int, *, shot: bool = False) -> Observation:
        data = self.page.evaluate(OBSERVE_JS)
        path = urlparse(self.page.url).path
        obs = Observation(url=path, template=template(path), status=status, **data)
        if shot and self.screenshot_dir is not None:
            target = self.screenshot_dir / f"page-{len(self.trace.pages):04d}.png"
            self.page.screenshot(path=str(target), full_page=True)
            obs.screenshot = str(target)
        return obs

    # crawl: navigation and reading only

    def crawl(self) -> None:
        seen_urls = set()
        per_template: Dict[str, int] = {}
        queue = deque(["/"])
        while queue and len(self.trace.pages) < self.max_pages:
            path = queue.popleft()
            if path in seen_urls:
                continue
            tpl = template(path)
            if per_template.get(tpl, 0) >= self.max_instances:
                continue
            seen_urls.add(path)
            per_template[tpl] = per_template.get(tpl, 0) + 1
            obs = self.observe(path, shot=True)
            if obs.status >= 400:
                continue
            self.trace.pages.append(obs)
            for link in obs.links:
                href = link["href"]
                if href.startswith("/__") or href in seen_urls:
                    continue
                queue.append(href)

    # write experiments, sandbox only

    def _fill_values(self, fields: List[Dict[str, Any]], run: int) -> Dict[str, str]:
        values = {}
        for n, f in enumerate(fields):
            kind = f["type"]
            if kind == "email":
                values[f["name"]] = f"probe{run}{n}@example.test"
            elif kind == "number":
                values[f["name"]] = str(100 + 7 * run + n)
            elif kind == "date":
                values[f["name"]] = f"2026-0{run + 1}-1{n}"
            elif kind == "select" and f["options"]:
                opts = f["options"]
                current = opts.index(f["value"]) if f["value"] in opts else 0
                values[f["name"]] = opts[(current + 1 + run) % len(opts)]
            else:
                values[f["name"]] = f"Probe {run} {f['name']}"
        return values

    def _readback(self, list_path: str, detail_path: Optional[str]):
        rows = self.observe(list_path).rows
        self.last_detail_text = ""
        if detail_path is None:
            return rows, None, None, []
        obs = self.observe(detail_path)
        if obs.status >= 400:
            return rows, None, obs.status, []
        self.last_detail_text = obs.text
        return rows, obs.kv, obs.status, [template(f["action"]) for f in obs.forms]

    def _submit(self, page_path: str, form_action: str, values: Dict[str, str]) -> Observation:
        self.observe(page_path)
        form = self.page.locator(f'form[action="{form_action}"]').first
        for name, value in values.items():
            control = form.locator(f'[name="{name}"]')
            if control.evaluate("el => el.tagName") == "SELECT":
                control.select_option(value)
            else:
                control.fill(value)
        with self.page.expect_navigation():
            form.locator("button,[type=submit]").first.click()
        self.trace.page_loads += 1
        self.last_route = template(form_action)
        status = 400 if self.page.locator("[role=alert]").count() else 200
        return self._current(status)

    def experiment(self, obs: Observation, form: Dict[str, Any]) -> None:
        action = form["action"]
        rid = record_id(action)
        parts = [p for p in action.partition("#")[0].split("/") if p]
        if not parts:
            return  # an action on the start screen belongs to no entity; nothing to read back
        list_path = "/" + parts[0]
        detail_path = f"/{parts[0]}/{rid}" if rid else None
        # judge the action by its own words and the text right before it, not by other controls on the page
        risk_text = f"{form['submit']} {obs.title} {form.get('context', '')}"
        risk = "HIGH" if HIGH_RISK_WORDS.search(risk_text) else "MEDIUM"
        runs: List[Tuple[str, Dict[str, str]]] = [("valid-1", self._fill_values(form["fields"], 1)),
                                                  ("valid-2", self._fill_values(form["fields"], 2))]
        # without a visible required flag (pixels), probe every form with an empty submission
        if any(f["required"] or (self.probe_empty and f["type"] != "select") for f in form["fields"]):
            runs.append(("invalid-empty", {f["name"]: "" for f in form["fields"] if f["type"] not in ("select", "date")}))
        for run, values in runs:
            if risk == "HIGH":
                self.trace.approvals_requested += 1
            self.reset()
            list_before, detail_before, _, _ = self._readback(list_path, detail_path)
            try:
                result = self._submit(obs.url, action, values)
            except Exception:
                # the action could not be carried out (e.g. its button was read differently this time):
                # no evidence from this run, but the rest of the app is still explored
                continue
            created = record_id(result.url) if rid is None and "{id}" in result.template else None
            target_detail = detail_path or (f"/{parts[0]}/{created}" if created else None)
            list_after, detail_after, detail_status, after_forms = self._readback(list_path, target_detail)
            self.trace.experiments.append(WriteExperiment(
                form_template=template(action), page_template=obs.template, submit=form["submit"], risk=risk,
                run=run, args=values, fields=form["fields"], record=rid, result_template=result.template,
                result_status=result.status, alerts=result.alerts, detail_before=detail_before,
                detail_after=detail_after, detail_after_status=detail_status, list_before=list_before,
                list_after=list_after, created_record=created, detail_after_forms=after_forms,
                detail_after_text=self.last_detail_text,
                observed_route=self.last_route))
        self.reset()

    def row_targets(self, list_path: str, limit: int = 8) -> List[str]:
        """Detail paths behind the rows of a list screen."""
        return [r["href"] for r in self.observe(list_path).rows if r.get("href")][:limit]

    def after_crawl(self) -> None:
        """Hook: refine what was perceived once the whole app has been seen."""

    def run(self) -> ExplorationTrace:
        self.reset()
        self.crawl()
        self.after_crawl()
        done = set()
        for obs in list(self.trace.pages):
            for form in obs.forms:
                key = (form["method"], template(form["action"]))
                if form["method"] != "POST" or key in done:
                    continue
                done.add(key)
                self.experiment(obs, form)
        return self.trace
