"""Explorer that sees only pixels and acts only with mouse and keyboard.

What it may use: screenshots (OCR + the role classifier), the URL in the address bar, typing a
URL it has seen before, clicks at coordinates and key presses. What it may not use: the DOM.
One thing is recorded for the evaluator only: the request a submit actually sent, so induced
capabilities can be matched to ground-truth routes. Induction never reads it.

An action is identified by the screen it is on plus the slug of its button text
(``/clients/{id}#deactivate``), because a form's target is not visible.
"""

from __future__ import annotations

import re
import tempfile
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import copy
from difflib import SequenceMatcher

import cv2
import numpy as np

from .explorer import HIGH_RISK_WORDS, Explorer, Observation, record_id, template
from .induction import slug
from .ocr import WindowsOcr
from .perception import RoleModel, Screen, perceive, reassemble

NUMBER = re.compile(r"-?\d+([.,]\d+)?")
EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}|\d{2}[-/.]\d{2}[-/.]\d{4}")

# roles a clickable text may have been mistaken for
PROBE_ROLES = ("text", "cell", "label", "value", "alert")
PROBES_PER_SCREEN = 40
PROBES_PER_COLUMN = 2  # table cells: a column of links is learned from its first rows
# when an app refuses a typed value and names the field: the next form of value to try
NEXT_SHAPE = {"text": "compact", "compact": "omit", "omit": "url", "url": "email", "email": "number", "number": "date"}
MAX_REPAIRS = 6
MOVED_PIXELS = 40  # in CSS pixels; a short word is more than this
SITE_CHROME = 0.6  # a field in the same place on this share of screen types belongs to the site, not to a form


class PixelExplorer(Explorer):
    def __init__(self, page, base_url: str, *, reset, model: RoleModel, ocr: WindowsOcr, scale: float = 2.0,
                 screenshot_dir: Optional[Path] = None, avoid: Optional[str] = None,
                 start_paths: Optional[List[str]] = None, **kwargs):
        super().__init__(page, base_url, reset=reset, screenshot_dir=screenshot_dir, **kwargs)
        self.avoid = re.compile(avoid, re.I) if avoid else None  # link texts that are never followed
        self.start_paths = start_paths or ["/"]  # more than "/" is a hint from whoever runs the exploration
        self.model = model
        self.ocr = ocr
        self.scale = scale
        self.work = Path(tempfile.mkdtemp(prefix="pixel-explorer-"))
        self.screen: Optional[Screen] = None
        self.label_values: Dict[str, List[str]] = defaultdict(list)
        self.targets: Dict[tuple, str] = {}
        self.date_order = "dd-mm-yyyy"
        # one remembered screen per URL, for persistence (navigation is on every screen); revisiting a
        # screen must not make its own labels look persistent
        self.memory: Dict[str, List] = {}
        self.fields_seen: Dict[str, List[tuple]] = {}  # per URL: the input fields, by label and place
        self.probed: Dict[tuple, Optional[str]] = {}  # what clicking a text did, by text and place
        self.link_columns: Dict[str, set] = defaultdict(set)  # per screen type: table columns found to be links
        self.last_click_changed = True
        self.last_refused: set = set()  # labels of the fields the last submit left a message under
        self.start_cookies: Optional[List[Dict[str, Any]]] = None
        self._posted: Optional[str] = None
        self.probe_empty = True
        page.on("request", self._on_request)

    def after_crawl(self) -> None:
        for obs in self.trace.pages:
            for form in obs.forms:
                # chrome is only recognisable now that the whole app has been seen
                form["fields"] = [f for f in form["fields"]
                                  if not self._is_chrome(f["label"], f["xy"], template(obs.url))]
                # a form seen before any detail screen was typed without the values shown elsewhere
                for f in form["fields"]:
                    if f["type"] == "text":
                        f["type"] = self._typed(f["label"], f["value"])

    def _on_request(self, request) -> None:
        if request.method == "POST":
            self._posted = urlparse(request.url).path

    # perception

    def _perceive(self, shot: bool) -> Screen:
        # a fresh name per shot: the OCR worker may still hold an earlier file open
        self._shots = getattr(self, "_shots", 0) + 1
        if shot and self.screenshot_dir is not None:
            path = self.screenshot_dir / f"page-{self._shots:05d}.png"
        else:
            path = self.work / f"current-{self._shots}.png"
        self.page.screenshot(path=str(path))
        here = urlparse(self.page.url).path
        others = [sig for url, sig in self.memory.items() if url != here][-60:]
        self.screen = perceive(str(path), self.ocr, self.model, others)
        self.memory[here] = self.screen.signature
        self.fields_seen[here] = [(c.label, c.label_x, c.label_y) for c in self.screen.controls]
        self.screen.path = str(path)
        self._apply_link_columns(template(here))
        if self.screen.date_order:
            self.date_order = self.screen.date_order.lower().replace("jjjj", "yyyy").replace("tt", "dd")
        return self.screen

    def _field_type(self, control) -> str:
        if control.kind in ("select", "date"):
            return control.kind
        return self._typed(control.label, control.value)

    def _typed(self, label: str, value: str) -> str:
        seen = [v for v in self.label_values.get(label, []) + [value] if v]
        if seen and all(EMAIL.fullmatch(v.replace(" ", "")) for v in seen):
            return "email"
        if seen and all(NUMBER.fullmatch(v) for v in seen):
            return "number"
        if seen and all(DATE.fullmatch(v) for v in seen):
            return "date"
        return "text"

    def _is_chrome(self, label: str, xy: tuple, tpl: str, tol: int = 12) -> bool:
        """A search box on every screen is part of the site. Counted per screen type, so that the
        same field on the edit screen of every record does not look like chrome. Only fields count: a detail
        screen showing "Name" as plain text in the same place says nothing about the "Name" field on a form."""
        seen: Dict[str, bool] = {}
        for url, fields in self.fields_seen.items():
            other = template(url)
            if other == tpl:
                continue
            here = any(l == label and abs(x - xy[0]) <= tol and abs(y - xy[1]) <= tol for l, x, y in fields)
            seen[other] = seen.get(other, False) or here
        return len(seen) >= 3 and sum(seen.values()) / len(seen) >= SITE_CHROME

    def _named_controls(self, screen: Screen) -> List[tuple]:
        """The screen's own fields, each with a name unique on the screen."""
        tpl = template(urlparse(self.page.url).path)
        named, counts = [], defaultdict(int)
        for c in sorted(screen.controls, key=lambda c: c.box.y):
            if self._is_chrome(c.label, (c.label_x, c.label_y), tpl):
                continue
            counts[slug(c.label)] += 1
            n = counts[slug(c.label)]
            named.append((slug(c.label) if n == 1 else f"{slug(c.label)}_{n}", c))
        return named

    def _current(self, status: int, *, shot: bool = False) -> Observation:
        screen = self._perceive(shot)
        screen = self.screen
        path = urlparse(self.page.url).path
        tpl = template(path)
        # whether something is an error shows in what an action caused (see _submit), not in how a text looks
        status = 404 if screen.title.strip() in ("404", "Not found") else 200
        fields = [{"name": name, "label": c.label, "type": self._field_type(c), "required": False, "value": c.value,
                   "options": [], "xy": (c.label_x, c.label_y)} for name, c in self._named_controls(screen)]
        forms: List[Dict[str, Any]] = []
        # which button a form's values belong to is not decided here: experiment() tries them
        for b in sorted(screen.buttons, key=lambda b: b["y"]):
            if not b.get("boxed") and len(b["text"].split()) > 3:
                continue  # a sentence without a frame around it is not a button
            forms.append({"action": f"{path}#{slug(b['text'])}", "method": "POST", "submit": b["text"],
                          "fields": copy.deepcopy(fields), "context": b["context"]})
        links = [{"text": l["text"], "href": self.targets.get(self._link_key(tpl, l)), "in_nav": l["in_nav"]}
                 for l in screen.links]
        rows = [{"href": self.targets.get(("row", path, r["key"])), "key": r["key"], "values": r["values"]}
                for r in screen.rows]
        all_text = " ".join(s.text for s in sorted(screen.segments, key=lambda s: (s.y, s.x)) if s.role != "input_value")
        return Observation(url=path, template=tpl, status=status, title=screen.title, text=all_text, forms=forms,
                           links=links, kv=dict(screen.kv), rows=rows, alerts=screen.alerts,
                           screenshot=getattr(screen, "path", None) if shot else None)

    @staticmethod
    def _link_key(tpl: str, link: Dict[str, Any]) -> tuple:
        return ("nav", link["text"]) if link["in_nav"] else ("link", tpl, link["text"])

    def observe(self, path: str, *, shot: bool = False) -> Observation:
        self.page.goto(self.base_url + path)
        self.trace.page_loads += 1
        self._settle()  # a table can arrive after the page itself
        return self._current(200, shot=shot)

    # acting

    def _click(self, x: float, y: float, wait_ms: int = 1500) -> Optional[str]:
        """Click at screenshot coordinates; return the path the browser is on afterwards, None if off-site."""
        before = self.page.url
        self.page.mouse.click(x / self.scale, y / self.scale)
        try:
            self.page.wait_for_url(lambda u: u != before, timeout=wait_ms)
        except Exception:
            pass
        self.page.wait_for_load_state()
        self.trace.page_loads += 1
        if not self.page.url.startswith(self.base_url):
            return None
        return urlparse(self.page.url).path

    # trying out: what a text does settles what it is, whatever it looks like

    def _apply_link_columns(self, tpl: str) -> None:
        columns = self.link_columns.get(tpl)
        if not columns:
            return
        changed = False
        for s in self.screen.segments:
            if s.role in PROBE_ROLES and any(abs(s.x - x) <= 12 for x in columns) and self._in_table_row(s):
                s.role = "cell_link"
                changed = True
        if changed:
            self.screen = reassemble(self.screen)

    def _in_table_row(self, s) -> bool:
        return sum(1 for o in self.screen.segments
                   if o is not s and abs(o.cy - s.cy) < 0.6 * s.h and o.role in ("cell", "cell_link", "alert", "value")) >= 2

    def _probe(self, path: str, tpl: str) -> None:
        """Click short texts that were not read as links, and see whether the address changes."""
        screen = self.screen
        inside_box = lambda s: any(b.role != "none" and b.contains(s.cx, s.cy, 2) for b in screen.boxes)
        budget, per_column = PROBES_PER_SCREEN, defaultdict(int)
        found = False
        for s in sorted(screen.segments, key=lambda s: (s.y, s.x)):
            text = s.text.strip()
            if s.role not in PROBE_ROLES or inside_box(s) or len(text.split()) > 5 or not any(c.isalnum() for c in text):
                continue
            if self.avoid and self.avoid.search(text):
                continue
            # per screen type: "Back" in one place leads elsewhere on every type of screen
            key = (tpl, text, s.x // 12, s.y // 12)
            if key in self.probed:
                target = self.probed[key]
            else:
                in_table = self._in_table_row(s)
                if budget <= 0 or (in_table and per_column[s.x // 12] >= PROBES_PER_COLUMN):
                    continue
                budget -= 1
                per_column[s.x // 12] += in_table
                self._fresh(path)
                self._posted = None
                target = self._click(s.cx, s.cy, wait_ms=500)
                if self._posted:  # that was an action, not a link
                    self.reset()
                self.probed[key] = None if target == path else target
            if not target or target == path or target.startswith("/__"):
                continue
            found = True
            if self._in_table_row(s):
                s.role = "cell_link"
                self.link_columns[tpl].add(s.x)
            else:
                s.role = "link"
            self.targets[("link", tpl, s.text)] = target
        self._fresh(path)
        if found:
            self.screen = reassemble(screen)
            self._apply_link_columns(tpl)

    def _remember(self, obs: Observation) -> None:
        for label, value in obs.kv.items():
            self.label_values[label].append(value)
        for r in obs.rows:
            for label, value in r["values"].items():
                self.label_values[label].append(value)

    def crawl(self) -> None:
        seen = set()
        per_template: Dict[str, int] = {}
        queue = list(self.start_paths)
        while queue and len(self.trace.pages) < self.max_pages:
            path = queue.pop(0)
            tpl = template(path)
            if path in seen or per_template.get(tpl, 0) >= self.max_instances:
                continue
            seen.add(path)
            per_template[tpl] = per_template.get(tpl, 0) + 1
            obs = self.observe(path, shot=True)
            if obs.status >= 400:
                continue
            self._remember(obs)
            self._probe(path, tpl)
            screen = self.screen
            # resolve where links go by clicking them; nav links once, row links up to max_instances + 1
            for link in screen.links:
                key = self._link_key(tpl, link)
                if not link["in_table"] and key in self.targets:
                    continue
                if link["in_table"] or (self.avoid and self.avoid.search(link["text"])):
                    continue
                self._fresh(path)
                self.targets[key] = self._click(link["x"], link["y"])
            for row in screen.rows[: self.max_instances + 1]:
                self._fresh(path)
                target = self._click(row["x"], row["y"])
                # a row that leads nowhere is not a row of records
                self.targets[("row", path, row["key"])] = target if target != path else None
            obs.links = [{"text": l["text"], "href": self.targets.get(self._link_key(tpl, l)), "in_nav": l["in_nav"]}
                         for l in screen.links]
            obs.rows = [{"href": self.targets.get(("row", path, r["key"])), "key": r["key"], "values": r["values"]}
                        for r in screen.rows]
            self.trace.pages.append(obs)
            for link in obs.links + obs.rows:
                href = link.get("href")
                if href and href not in seen and not href.startswith("/__"):
                    queue.append(href)

    def _fresh(self, path: str) -> None:
        """The screen as it was perceived. A click can fold a panel open without changing the address,
        and everything below it moves; an app can also keep a filter in the session or in saved preferences.
        So coordinates only hold on a freshly loaded screen, in the sandbox and session as they started."""
        self.reset()
        if self.start_cookies is None:
            self.start_cookies = self.page.context.cookies()
        self.page.context.clear_cookies()
        self.page.context.add_cookies(self.start_cookies)
        self.page.goto(self.base_url + path)
        self.trace.page_loads += 1

    def _goto_if_needed(self, path: str) -> None:
        # exactly this address: a filter in the query keeps the path but moves everything on the screen
        if self.page.url != self.base_url + path:
            self.page.goto(self.base_url + path)
            self.trace.page_loads += 1

    def row_targets(self, list_path: str, limit: int = 8) -> List[str]:
        self.observe(list_path)
        out = []
        for row in self.screen.rows[:limit]:
            self._goto_if_needed(list_path)
            target = self._click(row["x"], row["y"])
            if target != list_path:
                out.append(target)
        return out

    def _fill_values(self, fields: List[Dict[str, Any]], run: int) -> Dict[str, str]:
        values = super()._fill_values(fields, run)
        for n, f in enumerate(fields):
            if f["type"] == "select":
                values[f["name"]] = "__next__"
            elif f["type"] == "compact":
                values[f["name"]] = f"probe{run}{re.sub('[^a-z0-9]', '', f['name'])}"[:24]
            elif f["type"] == "url":
                values[f["name"]] = f"https://example.test/p{run}{n}"
            elif f["type"] == "omit":  # an optional field the app refuses text in: leave it empty
                del values[f["name"]]
        return values

    def experiment(self, obs: Observation, form: Dict[str, Any]) -> None:
        if self._worth_trying(obs, form):
            super().experiment(obs, form)

    def _worth_trying(self, obs: Observation, form: Dict[str, Any]) -> bool:
        """Press the button once with the form filled in. If nothing on the screen moves, it was not a
        button. If the app refuses a value and names the field, try that field in another form."""
        if not [p for p in form["action"].partition("#")[0].split("/") if p]:
            return False
        risky = HIGH_RISK_WORDS.search(f"{form['submit']} {obs.title} {form.get('context', '')}")
        for _ in range(MAX_REPAIRS):
            if risky:
                self.trace.approvals_requested += 1
            self.reset()
            try:
                result = self._submit(obs.url, form["action"], self._fill_values(form["fields"], 1))
            except Exception:
                return False
            if result.status < 400:
                return self.last_click_changed
            # a form that checks while typing refuses before the press, so a press that moved nothing can be a refusal
            blamed = [f for f in form["fields"] if f["label"] and (f["label"] in self.last_refused or any(
                f["label"].lower() in a.lower() for a in result.alerts))]
            movable = [f for f in blamed if f["type"] in NEXT_SHAPE]
            if not movable:
                return self.last_click_changed  # its own runs will show the refusal; that is evidence too
            for f in movable:
                f["type"] = NEXT_SHAPE[f["type"]]
        return True

    def _type_date(self, iso: str) -> None:
        y, m, d = iso.split("-")
        parts = {"dd": d, "mm": m, "yyyy": y}
        order = [p for p in re.split(r"[-/.]", self.date_order) if p in parts] or ["dd", "mm", "yyyy"]
        self.page.keyboard.type("".join(parts[p] for p in order))

    def before_submit_click(self, button: Dict[str, Any]) -> None:
        """Hook: the form is filled and the button is about to be pressed."""

    def _submit(self, page_path: str, form_action: str, values: Dict[str, str]) -> Observation:
        self.observe(page_path)
        frag = form_action.partition("#")[2]
        screen = self.screen
        before_texts = {s.text for s in screen.segments}
        before_labels = {c.label for c in screen.controls}
        before_path = urlparse(self.page.url).path
        controls = dict(self._named_controls(screen))
        # a choice can rebuild the form: what was typed before it is lost and the fields below it move
        chosen = False
        for name in values:
            c = controls.get(name)
            if c is not None and c.kind == "select":
                self.page.mouse.click(c.box.cx / self.scale, c.box.cy / self.scale)
                self.page.keyboard.press("ArrowDown")
                self.page.keyboard.press("Enter")
                self._settle()
                chosen = True
        if chosen:
            self._perceive(False)
            screen = self.screen
            controls = dict(self._named_controls(screen))
        reference = self._pixels()
        for name, value in values.items():
            c = controls.get(name)
            if c is None or c.kind == "select":
                continue
            x, y = c.box.cx / self.scale, c.box.cy / self.scale
            if c.kind == "date" or (value and DATE.fullmatch(value) and "-" in value[:5]):
                self.page.mouse.click(c.box.x / self.scale + 6, y)
                if value:
                    self._type_date(value)
            else:
                self.page.mouse.click(x, y)
                self.page.keyboard.press("Control+A")
                if value:
                    self.page.keyboard.type(value)
                else:
                    self.page.keyboard.press("Delete")
                # leaving by keyboard closes what typing opened; otherwise the next click only closes it,
                # and the next text goes to the page itself, where a space scrolls
                self.page.keyboard.press("Tab")
                # and back: focus on what comes next, often the button itself, restyles it and hides it from the eye
                self.page.keyboard.press("Shift+Tab")
            # coordinates only hold while the screen stays as it was perceived
            moved, reference = self._keep_in_place(reference, screen)
            if moved:
                screen = self.screen
                controls = dict(self._named_controls(screen))
        if any(v == "__next__" for v in values.values()):
            # the option chosen is what the screen now shows
            self._perceive(False)
            screen = self.screen
            for name, c in self._named_controls(screen):
                if values.get(name) == "__next__":
                    values[name] = c.value
        button = next((b for b in screen.buttons if slug(b["text"]) == frag), None)
        if button is None:
            raise RuntimeError(f"button {frag!r} not found on {page_path}")
        self.before_submit_click(button)
        self._posted = None
        # hovering recolours a button, so the "before" picture is taken with the pointer already on it
        self.page.mouse.move(button["x"] / self.scale, button["y"] / self.scale)
        self.page.wait_for_timeout(150)
        pixels_before = self._pixels()
        self._click(button["x"], button["y"])
        self.last_click_changed = self._moved(pixels_before, screen)
        self.last_route = template(self._posted) if self._posted else None
        result = self._current(200)
        # a refusal is a message the action caused while its form is still there, or nothing else changed.
        # A refusal only adds text; "Status changed" next to a status that went from open to closed also replaces some.
        result.alerts = [a for a in result.alerts if a not in before_texts]
        form_stays = bool(before_labels) and len(before_labels & {c.label for c in self.screen.controls}) * 2 >= len(before_labels)
        refused = self._field_refusals(before_texts) if form_stays and result.url == before_path else {}
        self.last_refused = set(refused)
        result.alerts += [m for m in refused.values() if m not in result.alerts]
        nothing_replaced = result.url == before_path and not before_texts - {s.text for s in self.screen.segments}
        if result.alerts and result.status < 400 and (form_stays or nothing_replaced):
            result.status = 400
        return result

    def _settle(self) -> None:
        self.page.wait_for_timeout(100)  # the request a choice sets off has to have started
        try:
            self.page.wait_for_load_state("networkidle", timeout=2000)
        except Exception:
            pass  # a page that keeps talking is not waited for any longer

    def _differs(self, before: np.ndarray, after: np.ndarray, screen: Screen) -> bool:
        """Did anything change beyond the fields? Leaving a field redraws its border and caret, even when
        nothing happened. What a real action changes can be as small as one status word."""
        diff = cv2.absdiff(before, after).max(axis=2) > 24
        for c in screen.controls:
            b = c.box
            diff[max(b.y - 4, 0):b.y + b.h + 4, max(b.x - 4, 0):b.x + b.w + 4] = False
        return int(diff.sum()) > MOVED_PIXELS * self.scale ** 2

    def _moved(self, before: np.ndarray, screen: Screen) -> bool:
        return self._differs(before, self._pixels(), screen)

    def _keep_in_place(self, reference: np.ndarray, screen: Screen) -> tuple:
        """After typing in a field the page may have scrolled, or a message may have pushed everything down.
        Scroll back; if the screen still differs, look again. Returns whether it was looked at again, and the new
        picture to compare with."""
        pixels = self._pixels()
        if not self._differs(reference, pixels, screen):
            return False, pixels
        self.page.mouse.wheel(0, -100000)
        self.page.wait_for_timeout(100)
        pixels = self._pixels()
        if not self._differs(reference, pixels, screen):
            return False, pixels
        self._perceive(False)
        return True, self._pixels()

    def _field_refusals(self, before_texts: set) -> Dict[str, str]:
        """A new text right under a field is a message about that field, whatever its colour or wording. By field
        label. Text that was already there, misread slightly by OCR, is not new."""
        labels = {c.label for c in self.screen.controls}
        new = [s for s in self.screen.segments
               if s.role != "input_value" and s.text not in labels and s.text not in before_texts
               and not any(SequenceMatcher(None, s.text, t).ratio() > 0.7 for t in before_texts)]
        refused: Dict[str, str] = {}
        for c in self.screen.controls:
            b = c.box
            for s in new:
                if 0 <= s.y - (b.y + b.h) < b.h and s.x < b.x + b.w and s.x + s.w > b.x:
                    refused.setdefault(c.label, s.text)
        return refused

    def _pixels(self) -> np.ndarray:
        return cv2.imdecode(np.frombuffer(self.page.screenshot(), np.uint8), cv2.IMREAD_COLOR)
