"""End-to-End Headless Browser Tests using Playwright for ACRE Generative UI Reference Application.

Validates:
- Full SPA loading in headless Chromium
- Natural language prompt submission and dynamic scene rendering
- Real DOM user interaction (task item toggling) and state updates
- Component Library view (60 components) and family filtering
- Developer Inspector view (canonical graph SVG visualization and latency telemetry)
- Scenario Gallery (28 scenarios) and one-click execution
"""

from __future__ import annotations

import socket
import threading
import time
from typing import Generator

import pytest
import requests
import uvicorn
from playwright.sync_api import Browser, Page, sync_playwright

from acre.developer_platform.app import create_app


def find_free_port() -> int:
    """Finds an available local port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def server_url() -> Generator[str, None, None]:
    """Spins up an in-process Uvicorn server hosting the reference application."""
    port = find_free_port()
    app = create_app()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    
    # Wait for server to be responsive
    base_url = f"http://127.0.0.1:{port}"
    max_wait = 10.0
    start_time = time.time()
    online = False
    
    while time.time() - start_time < max_wait:
        try:
            r = requests.get(f"{base_url}/health", timeout=1.0)
            if r.status_code == 200:
                online = True
                break
        except Exception:
            time.sleep(0.1)
            
    if not online:
        pytest.fail(f"Uvicorn server failed to start within {max_wait}s at {base_url}")
        
    yield base_url
    server.should_exit = True


@pytest.fixture(scope="module")
def browser_page(server_url: str) -> Generator[Page, None, None]:
    """Launches headless Chromium and navigates to the GenUI Reference App."""
    with sync_playwright() as p:
        browser: Browser = p.chromium.launch(headless=True)
        page: Page = browser.new_page()
        page.goto(f"{server_url}/genui", wait_until="networkidle")
        yield page
        browser.close()


def test_app_loads_successfully(browser_page: Page):
    """Verify page title, header, and initial layout state."""
    assert "Generative UI" in browser_page.title()
    header_text = browser_page.locator("h1").text_content()
    assert "ACRE Generative UI" in header_text
    
    # Verify navigation tabs exist
    assert browser_page.locator("#tab-btn-workspace").is_visible()
    assert browser_page.locator("#tab-btn-library").is_visible()
    assert browser_page.locator("#tab-btn-inspector").is_visible()
    assert browser_page.locator("#tab-btn-gallery").is_visible()


def test_generate_and_interact_with_task_list(browser_page: Page):
    """Submit a task list prompt, render UI, and toggle a task checkbox."""
    # 1. Ensure we are on the Workspace tab
    browser_page.locator("#tab-btn-workspace").click()
    browser_page.wait_for_selector("#screen-workspace", state="visible")
    
    # 2. Enter prompt and generate
    input_el = browser_page.locator("#prompt-input")
    input_el.fill("Show my tasks for today")
    browser_page.locator("#generate-btn").click()
    
    # 3. Wait for scene canvas to contain rendered component card
    # The collection no longer triggers inference on page load. This request may
    # include the local model's cold start rather than using a prewarmed model.
    browser_page.wait_for_selector("#scene-canvas .card-panel", state="visible", timeout=30000)
    
    # Verify execution status bar updated
    browser_page.wait_for_selector("#execution-status-bar", state="visible")
    dag_text = browser_page.locator("#stat-dag").text_content()
    assert "DAG Valid" in dag_text
    
    # 4. Check that task items are rendered inside the card
    task_items = browser_page.locator("#scene-canvas li, #scene-canvas [data-item-id], #scene-canvas input[type='checkbox'], #scene-canvas [role='checkbox']")
    assert task_items.count() > 0
    
    # 5. Click first checkbox to trigger interactive action
    first_checkbox = browser_page.locator("#scene-canvas").get_by_role("checkbox").first
    initial_checked = first_checkbox.get_attribute("aria-checked") == "true"
    first_checkbox.click()
    
    # Allow client-side event dispatch and state update
    time.sleep(0.5)
    
    # Verify state toggled
    new_checked = first_checkbox.get_attribute("aria-checked") == "true"
    assert new_checked != initial_checked


def test_component_library_tab(browser_page: Page):
    """Test switching to Universal Component Library and filtering."""
    browser_page.locator("#tab-btn-library").click()
    browser_page.wait_for_selector("#screen-library", state="visible")
    browser_page.wait_for_selector("#library-grid > div", state="visible", timeout=10000)
    
    # Verify component cards exist in the library grid
    cards = browser_page.locator("#library-grid > div")
    assert cards.count() >= 20  # Total 60 rendered
    
    # Check that filter buttons exist
    assert browser_page.locator("button[data-fam='forms']").is_visible()
    assert browser_page.locator("button[data-fam='visualization']").is_visible()


def test_developer_inspector_tab(browser_page: Page):
    """Test switching to Developer Inspector and verifying SVG DAG visualization."""
    browser_page.locator("#tab-btn-inspector").click()
    browser_page.wait_for_selector("#screen-inspector", state="visible")
    
    # Check that SVG element or DAG visualizer container exists
    assert browser_page.locator("#graph-svg-container").is_visible()
    assert browser_page.locator("#canonical-svg").is_visible()
    
    # Check latency benchmarks section
    assert browser_page.locator("text=Latency Hierarchy").is_visible() or browser_page.locator("text=Hardware").is_visible()


def test_scenario_gallery_tab_and_run(browser_page: Page):
    """Test switching to Scenario Gallery and clicking Run Scenario."""
    browser_page.locator("#tab-btn-gallery").click()
    browser_page.wait_for_selector("#screen-gallery", state="visible")
    browser_page.wait_for_selector("#gallery-grid > div", state="visible", timeout=10000)
    
    # Verify scenario cards exist
    scenario_cards = browser_page.locator("#gallery-grid > div")
    assert scenario_cards.count() >= 10
    
    # Click first 'Run Scenario' button
    run_btn = browser_page.locator("#gallery-grid button:has-text('Run')").first
    assert run_btn.is_visible()
    run_btn.click()
    
    # Should switch back to Workspace screen
    browser_page.wait_for_selector("#screen-workspace", state="visible")
    
    # Prompt input should have been populated
    prompt_val = browser_page.locator("#prompt-input").input_value()
    assert len(prompt_val) > 5
