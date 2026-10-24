"""Real Chromium checks for chat composition, local actions and mobile layout."""
import socket
import threading
import time
from pathlib import Path

import pytest
import requests
import uvicorn
from playwright.sync_api import expect, sync_playwright


@pytest.fixture(scope="module")
def edge_browser():
    from acre.developer_platform.app import create_app
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(), host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            if requests.get(base + "/health", timeout=.3).ok:
                break
        except requests.RequestException:
            pass
        time.sleep(.1)
    else:
        pytest.fail("Edge test server did not start")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
        yield page, base
        browser.close()
    server.should_exit = True
    thread.join(timeout=5)


def submit(page, prompt):
    page.get_by_role("textbox", name="Beschrijf je interface").fill(prompt)
    page.get_by_role("button", name="Genereer interface").click()
    page.get_by_role("button", name="Stop generatie").wait_for(state="hidden")


def test_extraction_review_choices_corrections_persistence_and_exports(edge_browser, tmp_path, monkeypatch):
    from src.acre.reference_app.edge import review_api
    from acre.reference_app.edge.review_store import ReviewStore
    from acre.reference_app.edge.review_pipeline import ReviewPipeline
    from acre.semantic_retrieval.context import SharedEmbeddingManager
    from test_genui_review_integration import FixtureEmbeddings
    pipeline = ReviewPipeline(SharedEmbeddingManager(FixtureEmbeddings()))
    monkeypatch.setattr(review_api, 'store', lambda: ReviewStore(tmp_path / 'browser-review.sqlite3', pipeline))
    page, base = edge_browser
    page.set_viewport_size({'width': 1440, 'height': 1000})
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(base + '/genui/v2?mode=review', wait_until='networkidle')
    expect(page.get_by_role('heading', name='Van bron naar zekere gegevens.')).to_be_visible()
    page.get_by_role('button', name='Twee prijzen', exact=True).click()
    page.get_by_label('Brontekst', exact=True).fill('🎤\n' + page.get_by_label('Brontekst', exact=True).input_value())
    page.get_by_role('button', name='Analyseer bron', exact=True).click()
    expect(page.locator('[data-component="ClarifyChoice"]')).to_be_visible()
    expect(page.get_by_label('Gekoppelde pipeline')).to_contain_text('EmbeddingGemma 2')
    page.get_by_role('button', name='Bekijk graph & ACRE').click()
    page.get_by_role('tab', name='Semantisch zoeken').click()
    page.get_by_label('Zoek in de embeddinggraph').fill('stukprijs')
    page.get_by_role('button', name='Zoek', exact=True).click()
    expect(page.locator('.review-search-result')).to_have_count(6)
    page.locator('.review-search-result').first.click()
    expect(page.get_by_label('Inspecteer een node')).to_be_visible()
    page.screenshot(path='tmp/genui-review-graph-desktop.png', full_page=True)
    page.get_by_role('tab', name='ACRE-run', exact=True).click()
    expect(page.get_by_text('WAITING_FOR_USER', exact=True)).to_be_visible()
    run_url = page.get_by_role('link', name='Open native ACRE-run').get_attribute('href')
    assert page.request.get(base + run_url).json()['status'] == 'WAITING_FOR_USER'
    page.get_by_role('button', name='Close', exact=True).click()
    expect(page.get_by_role('button', name='Controle afronden', exact=True)).to_be_disabled()
    page.locator('.review-choice').first.get_by_role('button', name='Bron', exact=True).click()
    expect(page.locator('.review-source-text mark')).to_have_text('Prijs per stuk: € 19,95')
    page.get_by_role('button', name='Bevestig enkelvoudige voorstellen').click()
    expect(page.locator('[data-field="brand"]').get_by_text('Bevestigd', exact=True)).to_be_visible()
    page.get_by_role('radio', name='EUR 19.95 · per stuk', exact=True).check()
    page.get_by_role('button', name='Gebruik deze waarde').click()
    expect(page.locator('[data-component="ClarifyChoice"]')).to_have_count(0)
    page.get_by_role('button', name='Bewerk merk', exact=True).click()
    page.get_by_role('textbox', name='Nieuwe waarde').fill('Human Reviewed Audio')
    page.get_by_role('button', name='Correctie opslaan').click()
    expect(page.locator('[data-field="brand"]').get_by_text('Human Reviewed Audio', exact=True)).to_be_visible()
    page.get_by_role('button', name='Controle afronden', exact=True).click()
    expect(page.get_by_text('Controle afgerond', exact=True)).to_be_visible()
    Path('tmp').mkdir(exist_ok=True)
    page.locator('.review-workbench').evaluate('(node) => node.scrollTop = 0')
    page.screenshot(path='tmp/genui-review-desktop.png', full_page=True)
    for label, training in [('Download resultaat', False), ('Trainingsrecord', True)]:
        with page.expect_download() as download_info:
            page.get_by_role('link', name=label, exact=True).click()
        download = download_info.value
        import json
        exported = json.loads(Path(download.path()).read_text(encoding='utf-8'))
        if training:
            assert exported['targets'][1]['value'] == 'Human Reviewed Audio'
            assert exported['source']['text'].startswith('🎤')
        else:
            assert exported['status'] == 'finalized'
            assert exported['fields'][3]['normalized']['amount'] == '19.95'
    page.reload(wait_until='networkidle')
    expect(page.get_by_text('Controle afgerond', exact=True)).to_be_visible()
    expect(page.locator('[data-field="brand"]').get_by_text('Human Reviewed Audio', exact=True)).to_be_visible()
    page.get_by_role('button', name='Historie & techniek').click()
    expect(page.get_by_role('heading', name='Acties · revisie 4')).to_be_visible()
    page.get_by_role('button', name='Close', exact=True).click()
    page.set_viewport_size({'width': 390, 'height': 844})
    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
    page.locator('[data-field="price"]').scroll_into_view_if_needed()
    page.screenshot(path='tmp/genui-review-mobile.png', full_page=True)
    page.get_by_role('button', name='Nieuwe bron', exact=True).click()
    page.get_by_role('button', name='Ontbrekende velden', exact=True).click()
    page.get_by_role('button', name='Analyseer bron', exact=True).click()
    expect(page.locator('[data-component="ClarifyChoice"]')).to_contain_text('artikelnummer')
    page.locator('[data-component="ClarifyChoice"]').get_by_role('button', name='Veld overslaan').click()
    expect(page.locator('[data-component="ClarifyChoice"]')).to_contain_text('beschikbaarheid')
    page.get_by_role('button', name='Nieuwe bron', exact=True).click()
    page.get_by_role('button', name='Visitekaartje', exact=True).click()
    page.get_by_role('button', name='Analyseer bron', exact=True).click()
    expect(page.get_by_label('Gekoppelde pipeline')).to_contain_text('Contactgegevens')
    assert page.locator('.review-field').count() == 4
    page.get_by_role('button', name='Bevestig enkelvoudige voorstellen').click()
    page.get_by_role('button', name='Controle afronden', exact=True).click()
    expect(page.get_by_label('Gekoppelde pipeline')).to_contain_text('Review afgerond')
    page.get_by_role('button', name='Bekijk graph & ACRE').click()
    page.get_by_role('tab', name='ACRE-run', exact=True).click()
    expect(page.get_by_text('VERIFIED_SUCCESS', exact=True)).to_be_visible()
    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
    page.screenshot(path='tmp/genui-review-graph-mobile.png', full_page=True)
    page.get_by_role('button', name='Close', exact=True).click()
    page.get_by_role('button', name='Nieuwe bron', exact=True).click()
    page.get_by_role('button', name='Twee prijzen', exact=True).click()
    page.get_by_role('button', name='Analyseer bron', exact=True).click()
    page.get_by_role('button', name='Bekijk graph & ACRE').click()
    page.get_by_role('tab', name='ACRE-run', exact=True).click()
    run_url = page.get_by_role('link', name='Open native ACRE-run').get_attribute('href')
    response = page.request.post(base + run_url + '/cancel')
    assert response.ok, response.text()
    assert response.json()['status'] == 'CANCELLED'
    page.reload(wait_until='networkidle')
    expect(page.get_by_text('Controle geannuleerd', exact=True)).to_be_visible()
    expect(page.get_by_role('button', name='Bewerk merk', exact=True)).to_have_count(0)
    assert not errors, errors
    page.set_viewport_size({'width': 1440, 'height': 1000})


def test_chat_composition_and_interactions(edge_browser):
    page, base = edge_browser
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(base + "/genui/v2", wait_until="networkidle")
    assert page.get_by_role("heading", name="Een vraag. Een interface.").is_visible()
    Path("tmp").mkdir(exist_ok=True)
    page.screenshot(path="tmp/genui-edge-desktop.png", full_page=True)
    page.get_by_role("button", name="Alleen lexicaal", exact=True).click()
    submit(page, "Maak takenlijst: Ontwerp, Bouw, Test")
    tasks = page.locator('[data-component="Tasks"]').last
    assert tasks.get_by_role("checkbox").count() == 3
    tasks.get_by_role("checkbox", name="Bouw", exact=True).check()
    assert tasks.get_by_text("1 van 3 afgerond").is_visible()
    submit(page, "Voeg een tabel toe")
    last = page.locator(".assistant-message").last
    assert last.get_by_role("checkbox", name="Bouw", exact=True).is_checked()
    assert last.locator('[data-component="DataTable"]').is_visible()
    last.get_by_role("textbox", name="Zoek in tabel").fill("Noor")
    assert last.get_by_text("1 van 4 resultaten").is_visible()
    submit(page, "Voeg grafiek toe: Jan=12, Feb=18, Mar=24")
    assert page.locator(".assistant-message").last.get_by_role("img").get_attribute("aria-label") == "Jan: 12, Feb: 18, Mar: 24"
    page.get_by_role("button", name="Inspector", exact=True).click()
    assert page.get_by_text("LLM-calls", exact=True).is_visible()
    page.get_by_role("tab", name="UI-structuur").click()
    assert '"version": "acre.ui/2"' in page.locator(".inspector pre").inner_text()
    page.get_by_role("switch", name="Wireframe", exact=True).check()
    assert page.locator(".assistant-message").last.get_by_label("Wireframe BarChart", exact=True).is_visible()
    page.screenshot(path="tmp/genui-edge-chat.png", full_page=True)
    page.get_by_role("switch", name="Wireframe", exact=True).uncheck()
    page.get_by_role("button", name="Sluit inspector").click()
    page.locator(".assistant-message").last.locator('[data-component="BarChart"]').scroll_into_view_if_needed()
    page.screenshot(path="tmp/genui-edge-components.png", full_page=True)
    submit(page, "Verwijder de tabel")
    assert page.locator(".assistant-message").last.locator('[data-component="DataTable"]').count() == 0
    assert page.locator(".assistant-message").last.get_by_role("checkbox", name="Bouw", exact=True).is_checked()
    assert not errors, errors


def test_form_settings_and_mobile(edge_browser):
    page, base = edge_browser
    page.get_by_role("button", name="Nieuw gesprek").click()
    submit(page, "Maak contactformulier met naam en email")
    form = page.locator(".generated-form").last
    form.get_by_role("textbox", name="Naam").fill("Noor")
    form.get_by_role("textbox", name="E-mailadres").fill("noor@example.com")
    form.get_by_role("button", name="Bewaren in deze sessie").click()
    assert form.get_by_role("status").get_by_text("Noor", exact=True).is_visible()
    submit(page, "Voeg instellingen toe")
    switch = page.locator(".assistant-message").last.get_by_role("switch", name="Pushmeldingen", exact=True)
    switch.check()
    assert switch.is_checked()
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert page.get_by_role("button", name="Open menu").is_visible()
    page.get_by_role("button", name="Open menu").click()
    page.get_by_role("button", name="Nieuw gesprek").click()
    assert page.get_by_role("heading", name="Een vraag. Een interface.").is_visible()
    expect(page.locator(".sidebar")).to_have_css("left", "-260px")
    page.screenshot(path="tmp/genui-edge-mobile.png", full_page=True)


def test_real_data_filters_and_multiple_instances(edge_browser):
    page, base = edge_browser
    page.set_viewport_size({"width":1440,"height":1000})
    page.goto(base + "/genui/v2", wait_until="networkidle")
    page.get_by_role("button", name="Alleen lexicaal", exact=True).click()
    page.get_by_role("button", name="Echte fietsverhuur", exact=False).click()
    page.get_by_role("button", name="Stop generatie").wait_for(state="hidden")
    last = page.locator(".assistant-message").last
    expect(last.locator(".metric>strong")).to_have_text("1243103")
    assert last.locator('[data-component="BarChart"] .chart-row').count() == 12
    submit(page,"Voeg takenlijst toe")
    last = page.locator(".assistant-message").last
    last.get_by_role("checkbox").nth(1).check()
    controls = last.locator(".data-controls").first
    controls.get_by_label("Van",exact=True).fill("2012-01-01")
    controls.get_by_label("Tot",exact=True).fill("2012-12-31")
    controls.get_by_role("button",name="Filter gekoppelde data").click()
    expect(last.locator(".metric>strong")).to_have_text("2049576")
    expect(last.locator(".data-provenance").last).to_contain_text("366 dagen")
    assert last.get_by_role("checkbox").nth(1).is_checked()
    page.screenshot(path="tmp/genui-edge-real-data.png", full_page=True)
    page.get_by_role("button",name="Nieuw gesprek").click()
    page.get_by_role("button",name="Twee reeksen vergelijken",exact=False).click()
    page.get_by_role("button", name="Stop generatie").wait_for(state="hidden")
    last = page.locator(".assistant-message").last
    assert last.locator('[data-component="BarChart"]').count() == 2
    assert last.locator('[data-instance="barchart-2"] .chart-row').count() == 24
    submit(page,"Wijzig alleen de tweede grafiek naar per jaar")
    last = page.locator(".assistant-message").last
    assert last.locator('[data-instance="barchart"] .chart-row').count() == 24
    assert last.locator('[data-instance="barchart-2"] .chart-row').count() == 2
    page.set_viewport_size({"width":390,"height":844})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
