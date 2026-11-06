"""Affordance model phase 0: synthetic apps, precondition induction and one real-browser round trip."""
from types import SimpleNamespace
from urllib.request import Request, urlopen

import numpy as np
import pytest

from src.acre.affordance.explorer import Observation, WriteExperiment
from src.acre.affordance.induction import _Entity, _preconditions
from src.acre.affordance.synthetic_apps import AppServer, SyntheticApp, generate_app, ground_truth


def test_generator_is_deterministic_and_ground_truth_is_consistent():
    assert generate_app(7).to_json() == generate_app(7).to_json()
    for seed in range(30):
        spec = generate_app(seed)
        caps = {c["id"]: c for c in ground_truth(spec)}
        for cap in caps.values():
            if cap["side_effect"] == "SIDE_EFFECT":
                assert cap["verification_capability"] in caps
                via = cap["reversibility"].get("via")
                assert via is None or via in caps
        assert all(not e.slug.isdigit() for e in spec.entities)


def _app_with(predicate):
    for seed in range(200):
        spec = generate_app(seed)
        entity = next((e for e in spec.entities if predicate(e)), None)
        if entity:
            return SyntheticApp(spec), entity
    raise AssertionError("no generated app matches")


def test_create_validates_and_redirects_to_the_new_record():
    app, e = _app_with(lambda e: e.can_create)
    status, body, _ = app.handle("POST", f"/{e.slug}/new", {})
    required = [f for f in e.fields if f.required]
    assert status == 400 and body.count('role="alert"') == len(required)
    form = {f.key: (f.options[0] if f.kind == "enum" else "7" if f.kind == "number" else "2026-01-02" if f.kind == "date"
                    else "a@b.test" if f.kind == "email" else "Test") for f in e.fields}
    status, _, location = app.handle("POST", f"/{e.slug}/new", form)
    assert status == 303 and app.state()[e.slug][-1]["id"] == int(location.rsplit("/", 1)[1])
    app.reset()
    assert len(app.state()[e.slug]) == len(app.spec.records[e.slug])


def test_transition_only_shows_and_applies_when_its_precondition_holds():
    app, e = _app_with(lambda e: bool(e.transitions))
    tr = e.transitions[0]
    rows = app.state()[e.slug]
    yes = next(r for r in rows if r["status"] == tr.source)
    no = next(r for r in rows if r["status"] != tr.source)
    assert f"/{tr.verb}" in app.handle("GET", f"/{e.slug}/{yes['id']}", {})[1]
    assert f"/{tr.verb}\"" not in app.handle("GET", f"/{e.slug}/{no['id']}", {})[1]
    app.handle("POST", f"/{e.slug}/{no['id']}/{tr.verb}", {})
    assert next(r for r in app.state()[e.slug] if r["id"] == no["id"])["status"] == no["status"]


def _page(kv, forms):
    return Observation(url="/t/1", template="/t/{id}", status=200, title="", text="",
                       forms=[{"action": f, "method": "POST", "submit": "", "fields": []} for f in forms],
                       links=[], kv=kv, rows=[], alerts=[])


def test_precondition_confound_is_resolved_by_an_experiment_read_back():
    ent = _Entity("/t", "/t/{id}", "Tickets")
    close = "/t/{id}/close"
    # in the crawled data, priority and status both predict the close button
    pages = [_page({"Name": "a", "Priority": "LOW", "Status": "OPEN"}, [close]),
             _page({"Name": "b", "Priority": "HIGH", "Status": "CLOSED"}, []),
             _page({"Name": "c", "Priority": "LOW", "Status": "OPEN"}, [close])]
    by_tpl = {"/t/{id}": pages}
    assert _preconditions(ent, close, "/t/{id}", by_tpl, [])[0]["path"] == "tickets.priority"
    # after closing ticket a, priority is still LOW but the button is gone
    after = WriteExperiment(form_template=close, page_template="/t/{id}", submit="Close", risk="MEDIUM", run="valid-1",
                            args={}, fields=[], record="1", result_template="/t/{id}", result_status=200, alerts=[],
                            detail_before=pages[0].kv, detail_after={"Name": "a", "Priority": "LOW", "Status": "CLOSED"},
                            detail_after_status=200, list_before=[], list_after=[], detail_after_forms=[])
    assert _preconditions(ent, close, "/t/{id}", by_tpl, [after]) == [{"path": "tickets.status", "equals": "OPEN"}]


def test_pixel_action_keys_keep_their_fragment():
    from src.acre.affordance.explorer import record_id, template
    assert template("/clients/12#deactivate") == "/clients/{id}#deactivate"
    assert record_id("/clients/12/delete#confirm") == "12"
    assert record_id("/clients/new#save") is None


def test_assemble_pairs_labels_with_fields_and_values():
    from src.acre.affordance.perception import Box, Segment, assemble
    segs = [Segment("Edit client", 200, 40, 300, 50, "title"),
            Segment("Name", 200, 120, 70, 22, "label"), Segment("Noor", 300, 122, 60, 20, "input_value"),
            Segment("Due date", 200, 220, 110, 22, "label"), Segment("dd-mm-jjjj", 330, 222, 120, 20, "input_value"),
            Segment("Save", 210, 320, 60, 22, "button"),
            Segment("City", 200, 420, 60, 22, "label"), Segment("Utrecht", 600, 420, 90, 22, "value")]
    boxes = [Box(290, 105, 380, 60, "input"), Box(320, 205, 380, 60, "input"), Box(200, 305, 90, 60, "button")]
    screen = assemble(segs, boxes)
    kinds = {c.label: (c.kind, c.value) for c in screen.controls}
    assert kinds == {"Name": ("input", "Noor"), "Due date": ("date", "")}
    assert screen.date_order == "dd-mm-jjjj"
    assert [b["text"] for b in screen.buttons] == ["Save"]
    assert screen.kv == {"City": "Utrecht"}


def test_text_beside_a_field_is_its_label_even_when_it_looks_like_navigation():
    from src.acre.affordance.perception import Box, Segment, assemble
    segs = [Segment("Suppliers", 20, 170, 150, 24, "nav_link"), Segment("Name", 406, 169, 50, 24, "nav_link")]
    screen = assemble(segs, [Box(479, 155, 326, 50, "input")])
    assert [c.label for c in screen.controls] == ["Name"]
    assert [l["text"] for l in screen.links] == ["Suppliers"]


def test_a_list_of_one_counts_only_when_the_path_says_it_is_a_list():
    from src.acre.affordance.explorer import ExplorationTrace
    from src.acre.affordance.induction import induce

    def page(url, tpl, rows=(), kv=None):
        return Observation(url=url, template=tpl, status=200, title=url, text="", forms=[], links=[], kv=kv or {},
                           rows=list(rows), alerts=[])
    row = lambda href: {"href": href, "key": "one", "values": {}}
    trace = ExplorationTrace("http://x", pages=[
        page("/suppliers", "/suppliers", [row("/suppliers/1")]), page("/suppliers/1", "/suppliers/{id}", kv={"Name": "A"}),
        page("/news", "/news", [row("/people/1")]), page("/people/1", "/people/{id}", kv={"Name": "B"})])
    routes = [c["metadata"]["affordance"]["route"][1] for c in induce(trace)]
    assert "/suppliers" in routes and "/suppliers/{id}" in routes
    assert "/people/{id}" not in routes


def test_a_box_that_cuts_through_a_word_is_not_a_control():
    from src.acre.affordance.ocr import Word
    from src.acre.affordance.perception import Box, drop_boxes_cutting_words
    title = Word("Product", 40, 120, 160, 40, 0)
    letters = Box(70, 118, 70, 36)        # bold "rod" closing a rectangle
    field = Box(300, 200, 400, 60)         # an input holding a whole word
    value = Word("Noor", 312, 215, 70, 28, 1)
    assert drop_boxes_cutting_words([letters, field], [title, value]) == [field]


def _explorer_on(screen, page=None):
    from src.acre.affordance.pixel_explorer import PixelExplorer

    explorer = PixelExplorer.__new__(PixelExplorer)
    explorer.screen, explorer.scale, explorer.page = screen, 2.0, page
    return explorer


def _field(label, x, y, w=400, h=40):
    return SimpleNamespace(label=label, box=SimpleNamespace(x=x, y=y, w=w, h=h))


def _text(text, x, y, w=200, role="text"):
    return SimpleNamespace(text=text, x=x, y=y, w=w, h=20, role=role)


def test_a_new_text_right_under_a_field_is_a_refusal_of_that_field():
    screen = SimpleNamespace(controls=[_field("URL", 100, 100), _field("Phone", 100, 300)], segments=[
        _text("Please enter a valid URL", 100, 150),   # new, right under URL
        _text("Help for the phone field", 100, 350),   # was already there
        _text("Hclp for the phone field", 100, 355),   # the same, misread by OCR
        _text("Saved", 800, 150),                      # new, but not under a field
        _text("Probe 1 url", 110, 110, role="input_value")])
    refused = _explorer_on(screen)._field_refusals({"Help for the phone field", "URL", "Phone"})
    assert refused == {"URL": "Please enter a valid URL"}


def test_a_page_that_moved_while_filling_is_scrolled_back_or_looked_at_again():
    still = np.zeros((400, 400, 3), np.uint8)
    moved = still.copy()
    moved[300:380, 20:380] = 255  # outside the field: everything below it was pushed down

    class Page:
        def __init__(self, shots):
            self.shots = shots
            self.wheeled = 0
            self.mouse = SimpleNamespace(wheel=self._wheel)

        def _wheel(self, *_):
            self.wheeled += 1

        def wait_for_timeout(self, _):
            pass

    screen = SimpleNamespace(controls=[_field("Name", 20, 20, 360, 40)])

    def explorer(shots):
        e = _explorer_on(screen, Page(shots))
        e.looked = 0
        e._pixels = lambda: e.page.shots.pop(0)
        e._perceive = lambda shot: setattr(e, "looked", e.looked + 1)
        return e

    typed = still.copy()
    typed[30:50, 30:300] = 255  # what was typed, inside the field, moves nothing
    e = explorer([typed])
    assert e._keep_in_place(still, screen)[0] is False and e.page.wheeled == 0 and e.looked == 0

    e = explorer([moved, still])  # it was only scrolled: scrolling back is enough
    assert e._keep_in_place(still, screen)[0] is False and e.page.wheeled == 1 and e.looked == 0

    e = explorer([moved, moved, moved])  # scrolling back does not help: the layout really changed
    assert e._keep_in_place(still, screen)[0] is True and e.looked == 1


def test_random_themes_change_style_not_content():
    from src.acre.affordance.synthetic_apps import THEMES
    plain, styled = generate_app(4), generate_app(4, random_theme=True)
    assert styled.records == plain.records and [e.key for e in styled.entities] == [e.key for e in plain.entities]
    assert styled.css not in THEMES.values() and styled.css == generate_app(4, random_theme=True).css


def test_one_app_end_to_end_in_a_real_browser():
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright
    from src.acre.affordance.evaluate import replay, score
    from src.acre.affordance.explorer import Explorer
    from src.acre.affordance.induction import induce

    spec = generate_app(1)
    truth = ground_truth(spec)
    with AppServer(spec) as server, sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        reset = lambda: urlopen(Request(server.base_url + "/__reset", data=b"", method="POST")).read()
        induced = induce(Explorer(page, server.base_url, reset=reset).run())
        scored = score(spec, induced, truth)
        replays = replay(page, server.base_url, induced, truth)
        browser.close()
    assert scored["matched"] == len(truth) and not scored["spurious"]
    assert all(r["reported"] and r["actual"] for r in replays)
    assert all(c["metadata"]["affordance"]["status"] == "PROPOSED" for c in induced)
