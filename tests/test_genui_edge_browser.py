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
    assert '"version": "acre.ui/1"' in page.locator(".inspector pre").inner_text()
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
