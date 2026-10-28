"""Isolated Playwright Browser Fixture for H6 v2.

Validates that incremental patch application in a real browser engine preserves:
1. Active DOM element focus (e.g. document.activeElement)
2. Unsubmitted dirty text inside an <input> or <textarea>
3. Open/collapsed state of an HTML5 <details> element

Contrasts targeted patch DOM preservation against naive full tree re-render (which destroys state).
"""
import pytest
from playwright.sync_api import sync_playwright


SAMPLE_PAGE_HTML = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>ACRE Renderer DOM State Fixture</title>
</head>
<body>
<div id="ui-spec-root">
  <div id="block-form-1" class="ui-block">
    <h3>Feedback Formulier</h3>
    <input id="input-naam" type="text" placeholder="Naam">
    <textarea id="input-opmerking" placeholder="Opmerking"></textarea>
  </div>
  <div id="block-chart-1" class="ui-block">
    <h3 id="chart-title">Verhuur Q1</h3>
    <details id="panel-chart-details">
      <summary>Grafiek Toelichting</summary>
      <p id="chart-explanation">Gedetailleerde data over 2011.</p>
    </details>
  </div>
</div>

<script>
// Incremental targeted update simulation
function applyIncrementalPatch(targetId, newTitle) {
  if (targetId === 'block-chart-1') {
    document.getElementById('chart-title').innerText = newTitle;
  }
}

// Naive full re-render simulation (re-emitting entire HTML container)
function applyNaiveFullReRender(newTitle) {
  const root = document.getElementById('ui-spec-root');
  root.innerHTML = `
    <div id="block-form-fresh" class="ui-block">
      <h3>Feedback Formulier</h3>
      <input id="input-naam" type="text" placeholder="Naam">
      <textarea id="input-opmerking" placeholder="Opmerking"></textarea>
    </div>
    <div id="block-chart-fresh" class="ui-block">
      <h3 id="chart-title">${newTitle}</h3>
      <details id="panel-chart-details">
        <summary>Grafiek Toelichting</summary>
        <p id="chart-explanation">Gedetailleerde data over 2011.</p>
      </details>
    </div>
  `;
}
</script>
</body>
</html>
"""


def test_playwright_browser_fixture_patch_vs_regeneration():
    """Real browser test: targeted patch preserves active DOM focus, dirty text, and open details.
    Naive full tree re-render collapses open details and wipes active DOM focus."""
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_content(SAMPLE_PAGE_HTML)

        # 1. User opens the details accordion on the chart
        page.click("#panel-chart-details summary")

        # 2. User interacts with the form: types unsubmitted text and focuses the textarea
        page.fill("#input-opmerking", "Concepttekst die niet verloren mag gaan")
        page.focus("#input-opmerking")

        # Verify initial browser DOM state
        assert page.evaluate("document.getElementById('panel-chart-details').open") is True
        assert page.evaluate("document.activeElement.id") == "input-opmerking"
        assert page.input_value("#input-opmerking") == "Concepttekst die niet verloren mag gaan"

        # 3. Apply INCREMENTAL PATCH to the chart title
        page.evaluate("applyIncrementalPatch('block-chart-1', 'Verhuur Q1 (Herzien)')")

        # VERIFY STATE PRESERVATION:
        # Focus is still on input-opmerking
        assert page.evaluate("document.activeElement.id") == "input-opmerking"
        # Typed text is completely intact
        assert page.input_value("#input-opmerking") == "Concepttekst die niet verloren mag gaan"
        # Details accordion is STILL open
        assert page.evaluate("document.getElementById('panel-chart-details').open") is True
        # Chart title was indeed updated
        assert page.inner_text("#chart-title") == "Verhuur Q1 (Herzien)"

        # 4. Now apply NAIVE FULL RE-RENDER
        page.evaluate("applyNaiveFullReRender('Verhuur Q1 (Volledige Hergeneratie)')")

        # VERIFY STATE DESTRUCTION BY NAIVE RE-RENDER:
        # Details accordion has collapsed (re-mounted in default closed state)
        assert page.evaluate("document.getElementById('panel-chart-details').open") is False
        # Active DOM focus was lost (reset to body)
        assert page.evaluate("document.activeElement.id") != "input-opmerking"
        # Typed unsubmitted form text was completely wiped!
        assert page.input_value("#input-opmerking") == ""

        browser.close()
