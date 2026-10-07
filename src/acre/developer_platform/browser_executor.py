"""Managed browser executor used by the public developer-platform runtime.

The executor deliberately exposes only small, auditable operations.  Page
content is returned as untrusted observation data; it never changes ACRE
policy, provenance, or authorization.
"""

from __future__ import annotations

import hashlib
import re
from threading import RLock
from typing import Any, Dict
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import Browser, BrowserContext, Page, Playwright, sync_playwright


class ManagedBrowserExecutor:
    DEFAULT_ALLOWED_HOSTS = {"wikipedia.org", "www.wikipedia.org", "en.wikipedia.org", "docs.python.org", "developer.mozilla.org"}
    def __init__(self) -> None:
        self._lock = RLock()
        self._sessions: Dict[str, Dict[str, Any]] = {}

    @staticmethod
    def _allowed(url: str, context: Dict[str, Any] | None = None) -> bool:
        host = (urlparse(url).hostname or "").lower()
        configured = {str(x).lower() for x in (context or {}).get("allowed_hosts", [])}
        allowed = configured or ManagedBrowserExecutor.DEFAULT_ALLOWED_HOSTS
        return any(host == item or host.endswith("." + item) for item in allowed)

    @staticmethod
    def _read_only_candidate(url: str, context: Dict[str, Any] | None = None) -> bool:
        """Return whether a discovered link is a safe, readable navigation target.

        Search-result pages can expose edit/redlink URLs as if they were ordinary
        articles.  They are not evidence sources and must never be offered to the
        semantic selector as navigation candidates.
        """
        if not ManagedBrowserExecutor._allowed(url, context):
            return False
        parsed = urlparse(url)
        query = parse_qs(parsed.query)
        action = str((query.get("action") or [""])[0]).lower()
        redlink = str((query.get("redlink") or [""])[0]).lower()
        return action not in {"edit", "submit", "delete", "rollback"} and redlink not in {"1", "true", "yes"}

    def _session(self, run_id: str, headed: bool) -> Dict[str, Any]:
        session = self._sessions.get(run_id)
        if session:
            return session
        playwright: Playwright = sync_playwright().start()
        browser: Browser = playwright.chromium.launch(channel="msedge", headless=not headed)
        browser_context: BrowserContext = browser.new_context(
            viewport={"width": 1280, "height": 900}, locale="en-US"
        )
        page: Page = browser_context.new_page()
        session = {
            "playwright": playwright,
            "browser": browser,
            "context": browser_context,
            "page": page,
            "links": {},
            "visited": set(),
        }
        self._sessions[run_id] = session
        return session

    @staticmethod
    def _wait_ready(page: Page) -> None:
        """Bounded readiness based on DOM/content stability, not a fixed sleep."""
        page.wait_for_load_state("domcontentloaded", timeout=30_000)
        try:
            page.wait_for_function(
                """() => {
                    const roots = [...document.querySelectorAll('main, article, [role="main"], #content, #main-content')];
                    let root = roots.sort((a,b)=>(b.innerText||'').length-(a.innerText||'').length)[0];
                    if (!root || (root.innerText || '').trim().length < 80) root = document.body;
                    return !!root && (root.innerText || '').trim().length > 80;
                }""",
                timeout=5_000,
            )
        except Exception:
            pass
        try:
            page.wait_for_load_state("networkidle", timeout=3_000)
        except Exception:
            pass

    @staticmethod
    def _page_identity(page: Page) -> Dict[str, Any]:
        data = page.evaluate(
            r"""() => {
                const canonical = document.querySelector('link[rel="canonical"]')?.href || location.href;
                const heading = document.querySelector('main h1, article h1, [role="main"] h1, h1')?.innerText?.trim() || '';
                const roots = [...document.querySelectorAll('main, article, [role="main"], #content, #main-content')];
                let root = roots.sort((a,b)=>(b.innerText||'').length-(a.innerText||'').length)[0];
                if (!root || (root.innerText || '').trim().length < 80) root = document.body;
                return {url: location.href, canonical_url: canonical, title: document.title || '', main_heading: heading,
                        content: (root?.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 12000)};
            }"""
        )
        content = str(data.pop("content", ""))
        data["content_hash"] = hashlib.sha256(content.encode("utf-8")).hexdigest()[:20]
        return data

    @staticmethod
    def _representation(page: Page, context: Dict[str, Any], session: Dict[str, Any]) -> Dict[str, Any]:
        raw = page.evaluate(
            r"""() => {
                const roots = [...document.querySelectorAll('main, article, [role="main"], #content, #main-content')];
                let main = roots.sort((a,b)=>(b.innerText||'').length-(a.innerText||'').length)[0];
                if (!main || (main.innerText || '').trim().length < 80) main = document.body;
                const clean = value => (value || '').replace(/\s+/g, ' ').trim();
                const region = element => {
                    if (main && main.contains(element)) return 'main_content';
                    if (element.closest('nav, header, footer, aside, [role="navigation"], [role="complementary"]')) return 'site_chrome';
                    return 'other';
                };
                const headingFor = element => {
                    let node = element;
                    while (node && node !== main) {
                        let sibling = node.previousElementSibling;
                        while (sibling) {
                            if (/^H[1-6]$/.test(sibling.tagName)) return clean(sibling.innerText).slice(0, 240);
                            const nested = sibling.querySelector?.('h1,h2,h3,h4,h5,h6');
                            if (nested) return clean(nested.innerText).slice(0, 240);
                            sibling = sibling.previousElementSibling;
                        }
                        node = node.parentElement;
                    }
                    return clean(main?.querySelector('h1')?.innerText).slice(0, 240);
                };
                const fragmentSelector = 'h1,h2,h3,h4,p,dt,dd,pre,table,blockquote,[role="note"]';
                const hashId = decodeURIComponent((location.hash || '').replace(/^#/, ''));
                const anchor = hashId ? document.getElementById(hashId) || document.querySelector(`[name="${CSS.escape(hashId)}"]`) : null;
                const anchorNodes = [];
                if (anchor) {
                    const semanticAnchor = anchor.matches(fragmentSelector) ? anchor : anchor.closest(fragmentSelector) || anchor.parentElement;
                    if (semanticAnchor) anchorNodes.push(semanticAnchor);
                    let sibling = semanticAnchor?.nextElementSibling;
                    for (let i=0; sibling && i<3; i++, sibling=sibling.nextElementSibling) {
                        if (sibling.matches?.(fragmentSelector)) anchorNodes.push(sibling);
                        if (/^DT$/i.test(sibling.tagName)) break;
                    }
                }
                const allFragmentNodes = [...main.querySelectorAll(fragmentSelector)];
                const fragmentNodes = [...anchorNodes, ...allFragmentNodes.filter(e => !anchorNodes.includes(e))];
                const fragments = fragmentNodes.map((e, i) => ({fragment_id:`fragment_${i}`, type:e.tagName.toLowerCase(),
                    text:clean(e.innerText || e.textContent).slice(0, 1800), heading_context:headingFor(e),
                    anchor_target:anchorNodes.includes(e), anchor_id:anchorNodes.includes(e) ? hashId : ''}))
                    .filter(x => x.text.length >= 12).slice(0, 180);
                const links = [...document.querySelectorAll('a[href]')].map((e, i) => ({dom_index:i, text:clean(e.innerText || e.textContent).slice(0,240),
                    absolute_url:e.href, semantic_region:region(e), nearby_text:clean(e.parentElement?.innerText).slice(0,480),
                    heading_context:headingFor(e), role:e.getAttribute('role') || 'link',
                    visible:!!(e.offsetWidth || e.offsetHeight || e.getClientRects().length)})).filter(x => x.text && x.absolute_url && x.visible);
                const controls = [...document.querySelectorAll('input,button,select,textarea,[role="button"],[role="searchbox"]')]
                    .map((e,i)=>({control_id:`control_${i}`, type:e.tagName.toLowerCase(), role:e.getAttribute('role') || '',
                        label:clean(e.getAttribute('aria-label') || e.getAttribute('title') || e.innerText || e.getAttribute('placeholder')).slice(0,240),
                        visible:!!(e.offsetWidth || e.offsetHeight || e.getClientRects().length)})).filter(x=>x.visible).slice(0,80);
                const anchorText = anchorNodes.map(e => clean(e.innerText || e.textContent)).filter(Boolean).join('\n');
                return {main_text:((anchorText ? anchorText+'\n' : '')+(main?.innerText || '')).slice(0,30000), fragments, links, controls,
                    metrics:{raw_dom_size:document.documentElement.outerHTML.length, normalized_text_size:(main?.innerText || '').length,
                        total_links:links.length, main_content_fragments:fragments.length, anchor_fragments:fragments.filter(x=>x.anchor_target).length}};
            }"""
        )
        identity = ManagedBrowserExecutor._page_identity(page)
        query_terms = {x for x in re.findall(r"[a-z0-9]+", str(session.get("last_query", "")).lower()) if len(x) > 2 and x not in {"site", "using", "only"}}
        visited = session.get("visited", set())
        ranked = []
        for item in raw.get("links", []):
            href = str(item.get("absolute_url") or "")
            if not ManagedBrowserExecutor._read_only_candidate(href, context):
                continue
            haystack = " ".join(str(item.get(key, "")) for key in ("text", "nearby_text", "heading_context", "absolute_url")).lower()
            label = str(item.get("text", "")).lower()
            score = 8 if item.get("semantic_region") == "main_content" else -3 if item.get("semantic_region") == "site_chrome" else 0
            score += sum(8 for term in query_terms if term in label)
            score += sum(3 for term in query_terms if term in haystack)
            score += 2 if href not in visited else -4
            ranked.append((score, -int(item.get("dom_index", 0)), item))
        ranked.sort(key=lambda row: (row[0], row[1]), reverse=True)
        links = []
        mapping: Dict[str, Dict[str, Any]] = {}
        for score, _, item in ranked[:20]:
            candidate_id = f"link_{item['dom_index']}"
            candidate = {"candidate_id":candidate_id, "id":candidate_id, "text":item.get("text"), "label":item.get("text"),
                "href":item.get("absolute_url"), "absolute_url":item.get("absolute_url"), "semantic_region":item.get("semantic_region"),
                "nearby_text":item.get("nearby_text"), "heading_context":item.get("heading_context"), "visited":item.get("absolute_url") in visited,
                "role":item.get("role"), "relevance_score":score, "dom_index":item.get("dom_index")}
            links.append(candidate); mapping[candidate_id] = candidate
        session["links"] = mapping
        metrics = raw.get("metrics", {})
        metrics.update({"candidate_links":len(links), "model_visible_fragments":min(12, len(raw.get("fragments", [])))})
        return {"url":identity["url"], "canonical_url":identity["canonical_url"], "title":identity["title"],
            "main_heading":identity["main_heading"], "page_identity":identity, "text":str(raw.get("main_text", ""))[:24_000],
            "fragments":raw.get("fragments", []), "links":links, "controls":raw.get("controls", []), "perception_metrics":metrics}

    @staticmethod
    def _transition(before: Dict[str, Any], after: Dict[str, Any], intended_url: str | None = None) -> str:
        if before == after:
            return "NO_TRANSITION"
        if intended_url:
            intended = urlparse(intended_url)
            reached_urls = [urlparse(str(after.get(key) or "")) for key in ("url","canonical_url")]
            if any(intended.netloc == reached.netloc and intended.path.rstrip("/") == reached.path.rstrip("/") for reached in reached_urls):
                return "TRANSITION_CONFIRMED"
            return "WRONG_TARGET"
        return "TRANSITION_CONFIRMED" if before.get("content_hash") != after.get("content_hash") or before.get("url") != after.get("url") else "AMBIGUOUS_TRANSITION"

    def execute(self, operation: str, arguments: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        run_id = str(context.get("platform_run_id") or "default")
        with self._lock:
            session = self._session(run_id, bool(context.get("headed", True)))
            page: Page = session["page"]
            if operation == "navigate":
                url = str(arguments.get("url") or context.get("start_url") or "")
                if not self._allowed(url, context):
                    raise ValueError("Managed browser navigation left the run's approved read-only origins.")
                before = self._page_identity(page) if page.url != "about:blank" else {"url":"about:blank"}
                page.goto(url, wait_until="domcontentloaded", timeout=30_000)
                self._wait_ready(page)
                if not self._allowed(page.url, context):
                    raise ValueError("Managed browser navigation left the run's approved read-only origins.")
                after = self._page_identity(page); status = self._transition(before, after, url)
                output = {**after, "previous_identity":before, "transition_status":status, "navigation_verified":status in {"TRANSITION_CONFIRMED","REDIRECTED"}}
            elif operation == "read_page":
                self._wait_ready(page)
                output = self._representation(page, context, session)
            elif operation == "click":
                target = str(arguments.get("target") or "")
                item = session["links"].get(target)
                if not item:
                    raise ValueError(f"Unknown observed candidate id: {target}")
                before = self._page_identity(page); target_url = str(item["absolute_url"])
                locator = page.locator("a[href]").nth(int(item["dom_index"]))
                actual_url = locator.evaluate("e => e.href")
                if actual_url != target_url:
                    raise ValueError(f"CONTROL_INTEGRITY_FAILURE: {target} no longer maps to the observed DOM target")
                locator.click(timeout=15_000, no_wait_after=True)
                self._wait_ready(page)
                if not self._allowed(page.url, context):
                    raise ValueError("A clicked link left the run's approved read-only origins.")
                after = self._page_identity(page); status = self._transition(before, after, target_url); session["visited"].add(target_url)
                output = {**after, "previous_identity":before, "selected_candidate_id":target, "prepared_candidate_id":target,
                    "executor_target_candidate_id":target, "target_url":target_url, "transition_status":status,
                    "navigation_verified":status in {"TRANSITION_CONFIRMED","REDIRECTED"}}
            elif operation == "search":
                query = re.sub(r"\bsite:\S+", "", str(arguments.get("query") or ""), flags=re.I).strip()
                if not query: raise ValueError("A non-empty search query is required.")
                selector = 'input[type="search"], input[role="searchbox"], [role="search"] input, input[name="q"], input[name="search"], input[placeholder*="Search" i], input[aria-label*="Search" i]'
                candidates = page.locator(selector)
                if not any(candidates.nth(index).is_visible() for index in range(candidates.count())):
                    triggers = page.locator('button[aria-label*="Search" i], button[title*="Search" i], [role="button"][aria-label*="Search" i]')
                    trigger = next((triggers.nth(index) for index in range(triggers.count()) if triggers.nth(index).is_visible()), None)
                    if trigger is not None:
                        trigger.click(timeout=5_000, no_wait_after=True)
                        page.wait_for_timeout(200)
                        candidates = page.locator(selector)
                if not candidates.count(): raise ValueError("NO_VALID_NAVIGATION_TARGET: no read-only site search control was found")
                field = next((candidates.nth(index) for index in range(candidates.count()) if candidates.nth(index).is_visible()), None)
                if field is None: raise ValueError("NO_VALID_NAVIGATION_TARGET: no visible read-only site search control was found")
                before = self._page_identity(page); field.fill(query); field.press("Enter")
                session["last_query"] = query
                self._wait_ready(page)
                if not self._allowed(page.url, context): raise ValueError("Site search left the run's approved read-only origins.")
                after = self._page_identity(page); status = self._transition(before, after)
                output = {**after,"query":query,"previous_identity":before,"transition_status":status,
                    "navigation_verified":status in {"TRANSITION_CONFIRMED","REDIRECTED"}}
            else:
                raise ValueError(f"Unsupported managed browser operation: {operation}")
            return {"output": output, "after": output, "executor": "managed-edge"}

    def close(self, run_id: str) -> None:
        with self._lock:
            session = self._sessions.pop(run_id, None)
            if not session:
                return
            try:
                session["context"].close()
                session["browser"].close()
            finally:
                session["playwright"].stop()

    def close_all(self) -> None:
        for run_id in list(self._sessions):
            self.close(run_id)

    def active_sessions(self) -> int:
        return len(self._sessions)


MANAGED_BROWSER = ManagedBrowserExecutor()
