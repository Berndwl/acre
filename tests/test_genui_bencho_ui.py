"""Browser contracts for the source-backed Bencho component collection."""
from __future__ import annotations

import socket
import threading
import time
from pathlib import Path

import pytest
import requests
import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from playwright.sync_api import sync_playwright

from acre.reference_app.api import router
from acre.reference_app.component_registry import UNIVERSAL_COMPONENT_REGISTRY
from acre.reference_app.web.app_html import GENUI_REFERENCE_APP_HTML


@pytest.fixture(scope="module")
def component_server():
    app = FastAPI()
    app.include_router(router)
    app.get("/genui", response_class=HTMLResponse)(lambda: GENUI_REFERENCE_APP_HTML)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not server.started and time.monotonic() < deadline:
        time.sleep(.05)
    assert server.started
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)


@pytest.fixture()
def page(component_server):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        # Fonts/images are incidental to the behavior assertions, and unavailable
        # networks must not delay local browser tests.
        page.route("https://fonts.googleapis.com/**", lambda route: route.abort())
        page.route("https://fonts.gstatic.com/**", lambda route: route.abort())
        page.add_init_script("localStorage.setItem('acre_theme', 'light')")
        page.goto(component_server + "/genui", wait_until="domcontentloaded")
        page.wait_for_selector(".library-card")
        yield page
        browser.close()


def open_component(page, cid):
    page.locator("#tab-btn-library").click()
    page.locator("#lib-search").fill(cid)
    card = page.locator(f'.library-card[data-component-id="{cid}"]')
    card.locator(".library-card-footer button").click()
    page.wait_for_selector(f'#scene-canvas [data-component-id="{cid}"]')
    return page.locator("#scene-canvas")


def test_all_registry_previews_have_a_renderer(page):
    schemas = UNIVERSAL_COMPONENT_REGISTRY.list_all()
    assert set(page.evaluate("window.AcreComponents.componentIds")) == {s.id for s in schemas}
    assert page.locator(".library-card").count() == len(schemas)
    for schema in schemas:
        page.locator("#lib-search").fill(schema.id)
        preview = page.locator(f'.library-card[data-component-id="{schema.id}"] .library-preview')
        preview.scroll_into_view_if_needed()
        page.wait_for_function("id => document.querySelector(`[data-component-id='${id}'] .library-preview`)?.dataset.mounted === 'true'", arg=schema.id)
        page.wait_for_function("id => document.querySelector(`[data-component-id='${id}'] .library-preview`)?.childElementCount > 0", arg=schema.id)
        assert not preview.locator(".acre-integration-error").count(), schema.id
        assert "Component unavailable" not in preview.inner_text(), schema.id


def test_checklist_changes_persist_without_showcase_reset(page):
    canvas = open_component(page, "interactive_checklist")
    boxes = canvas.get_by_role("checkbox")
    before = boxes.first.get_attribute("aria-checked")
    boxes.first.click()
    page.wait_for_function("currentScene.nodes.library_interactive_checklist.properties.items[0].completed === true")
    assert boxes.first.get_attribute("aria-checked") != before
    # Complete the whole list. Bencho's demo resets after 3 s; real ACRE data may not.
    for box in boxes.all():
        if box.get_attribute("aria-checked") == "false":
            box.click()
    page.wait_for_timeout(3300)
    assert page.evaluate("currentScene.nodes.library_interactive_checklist.properties.items.every(t => t.completed)")
    assert boxes.count() == 3


def test_input_keeps_focus_and_latest_text_across_server_responses(page):
    canvas = open_component(page, "text_input")
    field = canvas.get_by_label("Project Title")
    field.press_sequentially("Bencho components", delay=65)
    page.wait_for_function("currentScene.nodes.library_text_input.properties.value === 'Bencho components'")
    assert field.input_value() == "Bencho components"
    assert field.evaluate("el => el === document.activeElement")


def test_dropdown_uses_acre_options_and_persists_selection(page):
    canvas = open_component(page, "dropdown_select")
    assert "Newest" not in canvas.inner_text()
    canvas.get_by_role("listbox").click()
    canvas.get_by_role("option").filter(has_text="Staging").click()
    page.wait_for_function("currentScene.nodes.library_dropdown_select.properties.selected_value === 'staging-us'")
    assert "Staging" in canvas.inner_text()


def test_range_respects_registry_bounds_and_step(page):
    canvas = open_component(page, "range_slider")
    lower = canvas.get_by_role("slider").first
    assert lower.get_attribute("aria-valuenow") == "500"
    lower.focus()
    lower.press("ArrowRight")
    page.wait_for_function("currentScene.nodes.library_range_slider.properties.current_min === 550")
    assert lower.get_attribute("aria-valuenow") == "550"


def test_two_instances_update_independently(page):
    props = UNIVERSAL_COMPONENT_REGISTRY.get("interactive_checklist").default_props
    page.evaluate("""p => {
      currentScene = {graph_id:'instances', edges:[], nodes: Object.fromEntries(['left','right'].map(id => [id,{id,node_type:'COMPONENT',component_id:'interactive_checklist',label:id,properties:structuredClone(p)}]))};
      switchTab('workspace'); renderSceneFromGraph(currentScene);
    }""", props)
    page.locator("#rendered-left").get_by_role("checkbox").first.click()
    page.wait_for_function("currentScene.nodes.left.properties.items[0].completed === true")
    assert page.evaluate("currentScene.nodes.right.properties.items[0].completed") is False
    assert page.locator("#rendered-right").get_by_role("checkbox").first.get_attribute("aria-checked") == "false"


def test_reorder_drag_persists_real_item_order(page):
    canvas = open_component(page, "reorderable_list")
    rows = canvas.locator('.arr-row')
    first = rows.nth(0).bounding_box()
    last = rows.nth(3).bounding_box()
    page.mouse.move(first['x'] + first['width'] / 2, first['y'] + first['height'] / 2)
    page.mouse.down()
    page.mouse.move(last['x'] + last['width'] / 2, last['y'] + last['height'] / 2, steps=15)
    page.mouse.up()
    page.wait_for_function("currentScene.nodes.library_reorderable_list.properties.items[3].id === 'it_1'")
    assert page.evaluate("currentScene.nodes.library_reorderable_list.properties.items.map(i => i.id)") == ['it_2', 'it_3', 'it_4', 'it_1']


def test_source_splitter_and_pomodoro_controls_persist(page):
    canvas = open_component(page, "split_pane")
    splitter = canvas.get_by_role('separator')
    splitter.focus()
    splitter.press('ArrowRight')
    page.wait_for_function("currentScene.nodes.library_split_pane.properties.split_ratio > .5")
    canvas = open_component(page, "pomodoro_timer")
    canvas.get_by_role('button', name='Break', exact=True).click()
    page.wait_for_function("currentScene.nodes.library_pomodoro_timer.properties.current_phase === 'break'")
    assert page.evaluate("currentScene.nodes.library_pomodoro_timer.properties.remaining_seconds") == 300


def test_themes_and_mobile_have_no_page_overflow(page):
    assert page.evaluate("getComputedStyle(document.body).color") == "rgb(23, 23, 23)"
    page.locator("header > div:last-child button").click()
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    assert page.evaluate("getComputedStyle(document.querySelector('.library-stage')).backgroundColor") == "rgb(38, 38, 38)"
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.locator("#lib-search").fill("range_slider")
    page.wait_for_selector(".rgn")
    assert page.locator(".rgn").bounding_box()["width"] <= 342


def test_expense_animation_does_not_rescale_or_clip_the_breakdown(page):
    page.locator('#lib-search').fill('expense_breakdown')
    page.wait_for_selector('.bil')
    page.evaluate('document.fonts.ready')
    measurements = page.locator('.bil').evaluate('''async card => {
      const frame = card.closest('.bil-frame'), source = card.closest('.bencho-source');
      const samples = [], start = performance.now();
      card.click();
      await new Promise(resolve => {
        const sample = now => {
          samples.push({zoom: Number(getComputedStyle(source).zoom), height:card.getBoundingClientRect().height});
          if (now - start < 850) requestAnimationFrame(sample); else resolve();
        };
        requestAnimationFrame(sample);
      });
      const bounds = frame.getBoundingClientRect();
      return {samples, fits:card.getBoundingClientRect().width <= bounds.width + 1,
        lines:[...card.querySelectorAll('li')].map(li => {
          const b = li.getBoundingClientRect();
          return b.top >= bounds.top - 1 && b.bottom <= bounds.bottom + 1;
        }), sumFits:card.querySelector('.bil-sum').scrollWidth <= card.querySelector('.bil-sum').clientWidth};
    }''')
    assert measurements['fits'] and measurements['sumFits']
    assert len(measurements['lines']) == 4 and all(measurements['lines'])
    zooms = [s['zoom'] for s in measurements['samples']]
    assert max(zooms) - min(zooms) < .001
    heights = [s['height'] for s in measurements['samples']]
    assert heights[-1] > heights[0] + 50
    assert all(b >= a - 1 for a, b in zip(heights, heights[1:]))
    # Reversing mid-transition must return to a closed, usable card.
    page.locator('.bil').click()
    page.wait_for_timeout(100)
    page.locator('.bil').click()
    page.wait_for_timeout(750)
    assert page.locator('.bil').get_attribute('aria-expanded') == 'true'
    assert float(page.locator('.bencho-source').evaluate('el => getComputedStyle(el).zoom')) == pytest.approx(zooms[0])


def test_chart_and_action_colours_work_in_both_themes(page):
    for theme in ('light', 'dark'):
        if theme == 'dark':
            page.locator('header > div:last-child button').click()
        expected_brand = '#9d7bf5'
        assert page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--reference-purple').trim()") == expected_brand
        assert page.locator('.library-kicker i').evaluate('el => getComputedStyle(el).backgroundColor') == 'rgb(91, 141, 239)'
        page.locator('#lib-search').fill('donut_chart')
        page.wait_for_selector('.library-preview svg circle:nth-child(2)')
        colours = page.locator('.library-preview svg circle').evaluate_all('els => els.slice(1).map(el => getComputedStyle(el).stroke)')
        assert set(colours) == {'rgb(157, 123, 245)', 'rgb(91, 141, 239)', 'rgb(154, 184, 219)', 'rgb(242, 196, 109)'}
        for colour in colours:
            channels = [float(v.strip()) for v in colour.removeprefix('rgb(').removesuffix(')').split(',')]
            assert max(channels) - min(channels) > 30
        canvas = open_component(page, 'stopwatch')
        bg, fg = canvas.locator('button.primary').evaluate('el => [getComputedStyle(el).backgroundColor,getComputedStyle(el).color]')
        def luminance(colour):
            values = [float(v.strip()) / 255 for v in colour.removeprefix('rgb(').removesuffix(')').split(',')]
            return sum(c * (v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4) for c, v in zip((.2126, .7152, .0722), values))
        lo, hi = sorted((luminance(bg), luminance(fg)))
        assert (hi + .05) / (lo + .05) >= 4.5
        page.locator('#tab-btn-library').click()
        page.locator('#lib-search').fill('treemap_chart')
        page.wait_for_selector('.acre-treemap > div')
        pairs = page.locator('.acre-treemap > div').evaluate_all('els => els.map(el => [getComputedStyle(el).backgroundColor,getComputedStyle(el).color])')
        for bg, fg in pairs:
            lo, hi = sorted((luminance(bg), luminance(fg)))
            assert (hi + .05) / (lo + .05) >= 4.5


def test_source_extras_and_long_dropdown_labels_fit(page):
    page.locator('#lib-search').fill('pomodoro_timer')
    page.wait_for_selector('.tmr')
    page.evaluate('document.fonts.ready')
    assert page.locator('.library-preview').evaluate('el => el.scrollHeight <= el.clientHeight + 1')
    assert page.get_by_role('button', name='Long break', exact=True).is_visible()
    page.locator('#lib-search').fill('dropdown_select')
    page.wait_for_selector('.fdd-label')
    assert page.locator('.fdd-label').first.evaluate('el => el.scrollWidth <= el.clientWidth')
    page.locator('#lib-search').fill('accordion_card')
    page.wait_for_selector('.fqa')
    initial_zoom = page.locator('.bencho-source').evaluate('el => getComputedStyle(el).zoom')
    page.locator('.fqa button').nth(1).click()
    page.wait_for_timeout(650)
    assert page.locator('.bencho-source').evaluate('el => getComputedStyle(el).zoom') == initial_zoom


def test_diagram_palette_refreshes_when_switching_theme(page):
    page.locator('#lib-search').fill('flowchart_diagram')
    svg = page.locator('.library-preview.acre-diagram svg[id^="svg_"]')
    svg.wait_for()
    first_id = svg.get_attribute('id')
    light_fill = svg.locator('.node rect').first.evaluate('el => getComputedStyle(el).fill')
    page.locator('header > div:last-child button').click()
    page.wait_for_function('old => { const svg = document.querySelector(".library-preview.acre-diagram svg[id^=svg_]"); return svg && svg.id !== old; }', arg=first_id)
    dark_fill = svg.locator('.node rect').first.evaluate('el => getComputedStyle(el).fill')
    assert dark_fill != light_fill


def test_assets_are_local_and_paths_are_allowlisted(component_server):
    for asset in ("components.css", "components.js"):
        response = requests.get(f"{component_server}/api/genui/assets/{asset}", timeout=10)
        assert response.status_code == 200
        assert len(response.content) > 1000
    assert requests.get(f"{component_server}/api/genui/assets/package.json", timeout=10).status_code == 404
