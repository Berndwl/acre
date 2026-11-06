"""Synthetic multi-screen CRUD applications with a known capability schema.

Each app is generated from an ``AppSpec`` and served as server-rendered HTML
(no JavaScript), so the explorer only sees what a user would see. The same
spec yields the ground-truth ``PlatformCapability`` records used for scoring.

Two endpoints exist only for the sandbox and the evaluator and are never
linked from a page: ``POST /__reset`` restores the seed data and
``GET /__state`` returns the stored records as JSON.
"""

from __future__ import annotations

import copy
import html
import json
import random
import re
import string
import threading
from dataclasses import asdict, dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse


@dataclass(frozen=True)
class FieldSpec:
    key: str
    kind: str  # text | email | number | date | enum
    label_en: str
    label_nl: str
    required: bool = True
    options: Tuple[str, ...] = ()

    def label(self, lang: str) -> str:
        return self.label_nl if lang == "nl" else self.label_en


@dataclass(frozen=True)
class TransitionSpec:
    verb: str
    source: str
    target: str
    label_en: str
    label_nl: str

    def label(self, lang: str) -> str:
        return self.label_nl if lang == "nl" else self.label_en


@dataclass(frozen=True)
class EntityTemplate:
    key: str
    singular_en: str
    plural_en: str
    singular_nl: str
    plural_nl: str
    fields: Tuple[FieldSpec, ...]
    statuses: Tuple[str, ...]
    transitions: Tuple[TransitionSpec, ...]


def _f(key, kind, en, nl, required=True, options=()):
    return FieldSpec(key, kind, en, nl, required, tuple(options))


ENTITY_POOL: Tuple[EntityTemplate, ...] = (
    EntityTemplate("client", "Client", "Clients", "Cliënt", "Cliënten",
                   (_f("name", "text", "Name", "Naam"), _f("email", "email", "Email", "E-mail"),
                    _f("city", "text", "City", "Woonplaats", required=False)),
                   ("ACTIVE", "INACTIVE"),
                   (TransitionSpec("deactivate", "ACTIVE", "INACTIVE", "Deactivate", "Deactiveren"),
                    TransitionSpec("activate", "INACTIVE", "ACTIVE", "Activate", "Activeren"))),
    EntityTemplate("invoice", "Invoice", "Invoices", "Factuur", "Facturen",
                   (_f("reference", "text", "Reference", "Kenmerk"), _f("amount", "number", "Amount", "Bedrag"),
                    _f("due_date", "date", "Due date", "Vervaldatum")),
                   ("OPEN", "PAID"),
                   (TransitionSpec("mark_paid", "OPEN", "PAID", "Mark as paid", "Markeer als betaald"),)),
    EntityTemplate("product", "Product", "Products", "Product", "Producten",
                   (_f("name", "text", "Name", "Naam"), _f("price", "number", "Price", "Prijs"),
                    _f("stock", "number", "Stock", "Voorraad", required=False)),
                   ("ACTIVE", "ARCHIVED"),
                   (TransitionSpec("archive", "ACTIVE", "ARCHIVED", "Archive", "Archiveren"),
                    TransitionSpec("restore", "ARCHIVED", "ACTIVE", "Restore", "Herstellen"))),
    EntityTemplate("ticket", "Ticket", "Tickets", "Melding", "Meldingen",
                   (_f("title", "text", "Title", "Titel"),
                    _f("priority", "enum", "Priority", "Prioriteit", options=("LOW", "MEDIUM", "HIGH"))),
                   ("OPEN", "CLOSED"),
                   (TransitionSpec("close", "OPEN", "CLOSED", "Close ticket", "Melding sluiten"),
                    TransitionSpec("reopen", "CLOSED", "OPEN", "Reopen", "Heropenen"))),
    EntityTemplate("employee", "Employee", "Employees", "Medewerker", "Medewerkers",
                   (_f("name", "text", "Name", "Naam"),
                    _f("department", "enum", "Department", "Afdeling", options=("Sales", "Support", "Finance")),
                    _f("start_date", "date", "Start date", "Startdatum")),
                   ("ACTIVE", "LEFT"),
                   (TransitionSpec("offboard", "ACTIVE", "LEFT", "Offboard", "Uit dienst melden"),)),
    EntityTemplate("supplier", "Supplier", "Suppliers", "Leverancier", "Leveranciers",
                   (_f("name", "text", "Name", "Naam"), _f("email", "email", "Email", "E-mail"),
                    _f("city", "text", "City", "Plaats", required=False)),
                   (), ()),
)

UI_WORDS = {
    "en": {"new": ("New", "Add", "Create"), "edit": ("Edit", "Change", "Modify"), "delete": ("Delete", "Remove"),
           "save": ("Save", "Submit", "Store"), "confirm": "Confirm", "cancel": "Cancel", "back": "Back",
           "sure": "Are you sure you want to delete this {s}? This cannot be undone.",
           "required": "{f} is required", "invalid": "{f} is invalid", "status": "Status", "home": "Home",
           "none": "No records"},
    "nl": {"new": ("Nieuw", "Toevoegen", "Aanmaken"), "edit": ("Bewerken", "Wijzigen", "Aanpassen"),
           "delete": ("Verwijderen", "Wissen"), "save": ("Opslaan", "Bewaren", "Vastleggen"),
           "confirm": "Bevestigen", "cancel": "Annuleren", "back": "Terug",
           "sure": "Weet je zeker dat je deze {s} wilt verwijderen? Dit kan niet ongedaan worden.",
           "required": "{f} is verplicht", "invalid": "{f} is ongeldig", "status": "Status", "home": "Start",
           "none": "Geen gegevens"},
}

THEMES = {
    "modern": "body{font:15px system-ui;margin:0;background:#f4f6fa;color:#1b2430}main{max-width:900px;margin:24px auto;"
              "background:#fff;border-radius:12px;padding:24px}nav a{margin-right:12px}button,input,select{font:inherit;"
              "padding:8px 10px;border-radius:6px;border:1px solid #b8c2cc}button{background:#2457a6;color:#fff}"
              "dl{display:grid;grid-template-columns:160px 1fr;gap:6px}table{border-collapse:collapse;width:100%}"
              "td,th{border-bottom:1px solid #dde3ea;padding:8px;text-align:left}.alert{color:#b3261e}",
    "legacy": "body{font:11px Tahoma,Verdana,sans-serif;background:#c0c0c0;margin:0;color:#000}main{margin:8px;"
              "padding:8px;background:#d4d0c8;border:2px outset #fff}nav{background:#000080;padding:4px}nav a{color:#fff;"
              "margin-right:8px}button{border:2px outset #fff;background:#d4d0c8;font:11px Tahoma}input,select{font:11px "
              "Tahoma;border:2px inset #fff}dl{display:grid;grid-template-columns:120px 1fr}table{border:1px solid #808080}"
              "th{background:#808080;color:#fff}.alert{color:red;font-weight:bold}",
    "dense": "body{font:13px Arial,sans-serif;margin:0;display:flex}nav{width:170px;background:#263238;min-height:100vh;"
             "padding:10px}nav a{display:block;color:#eceff1;padding:4px 0}main{flex:1;padding:12px}button,input,select"
             "{font:12px Arial;padding:3px 6px}dl{display:grid;grid-template-columns:110px 1fr;gap:2px}table{border-"
             "collapse:collapse}td,th{border:1px solid #cfd8dc;padding:3px 6px}.alert{background:#ffebee;padding:4px}",
}


FONTS = ("Arial", "Verdana", "Tahoma", "Georgia", "Segoe UI", "Calibri", "Trebuchet MS", "Courier New",
         "Times New Roman")


def _hsl(h: int, s: int, l: int) -> str:
    return f"hsl({h % 360},{s}%,{l}%)"


def random_theme_css(rng: random.Random) -> str:
    """A procedurally generated theme for training perception on many styles (domain randomisation).

    The three hand-made THEMES are never produced here, so they stay unseen styles at test time.
    """
    hue = rng.randint(0, 359)
    font = f"{rng.randint(11, 17)}px '{rng.choice(FONTS)}',sans-serif"
    page_bg = _hsl(hue + rng.randint(0, 60), rng.randint(0, 30), rng.randint(88, 98))
    main_bg = rng.choice(["#fff", _hsl(hue, rng.randint(0, 20), rng.randint(93, 100))])
    ink = _hsl(hue, rng.randint(0, 25), rng.randint(5, 22))
    accent = _hsl(rng.randint(0, 359), rng.randint(45, 85), rng.randint(28, 45))
    side = rng.random() < 0.35
    nav_dark = rng.random() < 0.6
    nav_bg = _hsl(hue + 180, rng.randint(10, 60), rng.randint(12, 30) if nav_dark else rng.randint(85, 95))
    nav_ink = "#f5f5f5" if nav_dark else accent
    css = [f"body{{font:{font};margin:0;background:{page_bg};color:{ink}{';display:flex' if side else ''}}}",
           f"nav{{background:{nav_bg};padding:{rng.randint(4, 14)}px{';width:%dpx;min-height:100vh' % rng.randint(140, 220) if side else ''}}}",
           f"nav a{{color:{nav_ink};margin-right:{rng.randint(6, 18)}px;{'display:block;padding:4px 0;' if side else ''}"
           f"text-decoration:{rng.choice(['underline', 'none'])}}}",
           f"main{{background:{main_bg};padding:{rng.randint(8, 28)}px;margin:{rng.randint(0, 28)}px"
           f"{' auto;max-width:%dpx' % rng.randint(700, 1000) if not side and rng.random() < 0.5 else ''};"
           f"border-radius:{rng.choice([0, 4, 8, 14])}px;border:{rng.choice(['none', '1px solid #ccc', '2px outset #fff'])}"
           f"{';flex:1' if side else ''}}}",
           f"h1{{font-size:{rng.choice(['1.3em', '1.6em', '2em', '2.2em'])};font-weight:{rng.choice([400, 600, 700])}}}",
           f"main a{{color:{accent};text-decoration:{rng.choice(['underline', 'underline', 'none'])}}}"]
    style = rng.choice(["filled", "outline", "bevel"])
    pad = f"{rng.randint(3, 10)}px {rng.randint(6, 14)}px"
    radius = rng.choice([0, 3, 6, 10])
    if style == "filled":
        css.append(f"button{{background:{accent};color:#fff;border:1px solid {accent};padding:{pad};border-radius:{radius}px;font:inherit}}")
    elif style == "outline":
        css.append(f"button{{background:transparent;color:{accent};border:2px solid {accent};padding:{pad};border-radius:{radius}px;font:inherit}}")
    else:
        css.append(f"button{{background:#d9d9d9;color:#000;border:2px outset #fff;padding:{pad};font:inherit}}")
    css.append(f"input,select{{font:inherit;padding:{rng.randint(3, 9)}px;border:{rng.choice(['1px solid #999', '2px inset #fff', '1px solid #bbb'])};"
               f"border-radius:{rng.choice([0, 3, 6])}px;background:#fff;{'width:%dpx' % rng.randint(220, 420) if rng.random() < 0.5 else ''}}}")
    if rng.random() < 0.3:
        css.append("label{display:block;margin-bottom:4px}")
    if rng.random() < 0.75:
        css.append(f"dl{{display:grid;grid-template-columns:{rng.randint(100, 200)}px 1fr;gap:{rng.randint(2, 8)}px}}")
    else:
        css.append("dt{font-weight:600}dd{margin:0 0 8px 0}")
    head_dark = rng.random() < 0.4
    css.append(f"table{{border-collapse:collapse;{'width:100%' if rng.random() < 0.5 else ''}}}"
               f"td,th{{padding:{rng.randint(3, 10)}px;text-align:left;border{rng.choice(['', '-bottom'])}:1px solid #ccc}}"
               f"th{{background:{_hsl(hue, 20, 30 if head_dark else 90)};color:{'#fff' if head_dark else ink}}}")
    css.append(f".alert{{color:{_hsl(rng.randint(350, 370), 70, 40)};{'background:#fde8e8;padding:4px;' if rng.random() < 0.5 else ''}"
               f"font-weight:{rng.choice([400, 700])}}}")
    return "".join(css)


@dataclass
class EntitySpec:
    key: str
    slug: str
    singular: str
    plural: str
    fields: List[FieldSpec]
    statuses: Tuple[str, ...]
    transitions: List[TransitionSpec]
    can_create: bool
    can_update: bool
    can_delete: bool
    edit_word: str
    new_word: str
    delete_word: str
    save_word: str


@dataclass
class AppSpec:
    app_id: str
    seed: int
    lang: str
    theme: str
    entities: List[EntitySpec]
    records: Dict[str, List[Dict[str, Any]]] = field(default_factory=dict)
    theme_css: Optional[str] = None  # set for randomised themes

    @property
    def css(self) -> str:
        return self.theme_css if self.theme_css is not None else THEMES[self.theme]

    def entity(self, slug: str) -> Optional[EntitySpec]:
        return next((e for e in self.entities if e.slug == slug), None)

    def to_json(self) -> Dict[str, Any]:
        return asdict(self)


def _value(rng: random.Random, f: FieldSpec, n: int) -> Any:
    if f.kind == "email":
        return f"user{n}.{rng.randint(10, 99)}@example.test"
    if f.kind == "number":
        return rng.randint(1, 900)
    if f.kind == "date":
        return f"2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}"
    if f.kind == "enum":
        return rng.choice(f.options)
    return rng.choice(["Noor", "Milan", "Sanne", "Daan", "Fleur", "Ravi", "Lotte", "Bram"]) + f" {n}"


def generate_app(seed: int, random_theme: bool = False) -> AppSpec:
    """``random_theme`` replaces the hand-made theme with a generated one; content is unchanged."""
    rng = random.Random(seed)
    lang = rng.choice(["en", "nl"])
    words = UI_WORDS[lang]
    opaque = rng.random() < 0.5
    templates = rng.sample(ENTITY_POOL, rng.randint(2, 4))
    entities: List[EntitySpec] = []
    for t in templates:
        # opaque slugs start with a letter: an all-digit path segment is read as a record id
        slug = rng.choice(string.ascii_lowercase) + "".join(rng.choices(string.ascii_lowercase + string.digits, k=3)) \
            if opaque else t.key + "s"
        transitions = [tr for tr in t.transitions if rng.random() < 0.8]
        entities.append(EntitySpec(
            key=t.key, slug=slug,
            singular=t.singular_nl if lang == "nl" else t.singular_en,
            plural=t.plural_nl if lang == "nl" else t.plural_en,
            fields=list(t.fields), statuses=t.statuses, transitions=transitions,
            can_create=rng.random() < 0.85, can_update=rng.random() < 0.85, can_delete=rng.random() < 0.6,
            edit_word=rng.choice(words["edit"]), new_word=rng.choice(words["new"]),
            delete_word=rng.choice(words["delete"]), save_word=rng.choice(words["save"])))
    spec = AppSpec(app_id=f"synth-{seed:04d}", seed=seed, lang=lang, theme=rng.choice(list(THEMES)), entities=entities)
    if random_theme:
        spec.theme = "random"
        spec.theme_css = random_theme_css(random.Random(seed * 7919 + 13))
    for e in entities:
        rows = []
        for i in range(1, rng.randint(3, 5) + 1):
            row: Dict[str, Any] = {"id": i}
            for f in e.fields:
                row[f.key] = _value(rng, f, i)
            if e.statuses:
                # alternate statuses so precondition-dependent buttons appear on some records only
                row["status"] = e.statuses[(i - 1) % len(e.statuses)]
            rows.append(row)
        spec.records[e.slug] = rows
    return spec


# --- ground truth -------------------------------------------------------------------------------

def _arg_schema(f: FieldSpec) -> Dict[str, Any]:
    if f.kind == "number":
        return {"type": "number"}
    if f.kind == "email":
        return {"type": "string", "format": "email"}
    if f.kind == "date":
        return {"type": "string", "format": "date"}
    if f.kind == "enum":
        return {"type": "string", "enum": list(f.options)}
    return {"type": "string"}


def ground_truth(spec: AppSpec) -> List[Dict[str, Any]]:
    """The capability schema the affordance model should recover, as PlatformCapability dicts."""
    caps: List[Dict[str, Any]] = []
    for e in spec.entities:
        e_id = e.key
        out = {f.key: _arg_schema(f) for f in e.fields}
        if e.statuses:
            out["status"] = {"type": "string", "enum": list(e.statuses)}
        fields_args = {f.key: _arg_schema(f) for f in e.fields}
        required = [f.key for f in e.fields if f.required]
        field_effects = [{"path": f"{e_id}.{f.key}", "equals": f"$args.{f.key}"} for f in e.fields]
        caps.append({"id": f"{e_id}.list", "side_effect": "READ_ONLY", "argument_schema": {},
                     "output_schema": out, "risk": "LOW", "route": ["GET", f"/{e.slug}"]})
        caps.append({"id": f"{e_id}.get", "side_effect": "READ_ONLY",
                     "argument_schema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]},
                     "output_schema": out, "authoritative_for": [f"{e_id}.{k}" for k in out], "risk": "LOW",
                     "route": ["GET", f"/{e.slug}/{{id}}"]})
        if e.can_create:
            caps.append({"id": f"{e_id}.create", "side_effect": "SIDE_EFFECT",
                         "argument_schema": {"type": "object", "properties": fields_args, "required": required},
                         "preconditions": [], "expected_effects": field_effects, "verification_capability": f"{e_id}.get",
                         "reversibility": ({"kind": "COMPENSATABLE", "via": f"{e_id}.delete"} if e.can_delete
                                           else {"kind": "IRREVERSIBLE"}),
                         "risk": "MEDIUM", "route": ["POST", f"/{e.slug}/new"]})
        if e.can_update:
            caps.append({"id": f"{e_id}.update", "side_effect": "SIDE_EFFECT",
                         "argument_schema": {"type": "object", "properties": {"id": {"type": "string"}, **fields_args},
                                             "required": ["id", *required]},
                         "preconditions": [], "expected_effects": field_effects, "verification_capability": f"{e_id}.get",
                         "reversibility": {"kind": "COMPENSATABLE", "via": f"{e_id}.update"},
                         "risk": "MEDIUM", "route": ["POST", f"/{e.slug}/{{id}}/edit"]})
        if e.can_delete:
            caps.append({"id": f"{e_id}.delete", "side_effect": "SIDE_EFFECT",
                         "argument_schema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]},
                         "preconditions": [], "expected_effects": [{"path": e_id, "absent": "$args.id"}],
                         "verification_capability": f"{e_id}.list", "reversibility": {"kind": "IRREVERSIBLE"},
                         "risk": "HIGH", "route": ["POST", f"/{e.slug}/{{id}}/delete"]})
        for tr in e.transitions:
            back = next((o for o in e.transitions if o.source == tr.target and o.target == tr.source), None)
            caps.append({"id": f"{e_id}.{tr.verb}", "side_effect": "SIDE_EFFECT",
                         "argument_schema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]},
                         "preconditions": [{"path": f"{e_id}.status", "equals": tr.source}],
                         "expected_effects": [{"path": f"{e_id}.status", "equals": tr.target}],
                         "verification_capability": f"{e_id}.get",
                         "reversibility": ({"kind": "COMPENSATABLE", "via": f"{e_id}.{back.verb}"} if back
                                           else {"kind": "IRREVERSIBLE"}),
                         "risk": "MEDIUM", "route": ["POST", f"/{e.slug}/{{id}}/{tr.verb}"]})
    return caps


def field_labels(spec: AppSpec) -> Dict[str, Dict[str, str]]:
    """Per entity key: field key -> visible label. Used by the evaluator to align induced paths."""
    words = UI_WORDS[spec.lang]
    return {e.key: {**{f.key: f.label(spec.lang) for f in e.fields}, **({"status": words["status"]} if e.statuses else {})}
            for e in spec.entities}


# --- server -------------------------------------------------------------------------------------

def _esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


class SyntheticApp:
    """Stateful in-memory app for one spec. Thread-safe; served by ``serve_app``."""

    def __init__(self, spec: AppSpec):
        self.spec = spec
        self.words = UI_WORDS[spec.lang]
        self._lock = threading.RLock()
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self.records = copy.deepcopy(self.spec.records)
            self.next_id = {slug: max((r["id"] for r in rows), default=0) + 1 for slug, rows in self.records.items()}

    def state(self) -> Dict[str, Any]:
        with self._lock:
            return copy.deepcopy(self.records)

    # rendering

    def _page(self, title: str, body: str) -> str:
        nav = "".join(f'<a href="/{e.slug}">{_esc(e.plural)}</a>' for e in self.spec.entities)
        return (f'<!doctype html><html lang="{self.spec.lang}"><head><meta charset="utf-8"><title>{_esc(title)}</title>'
                f'<style>{self.spec.css}</style></head><body><nav><a href="/">{self.words["home"]}</a>{nav}</nav>'
                f'<main><h1>{_esc(title)}</h1>{body}</main></body></html>')

    def _find(self, e: EntitySpec, rid: int) -> Optional[Dict[str, Any]]:
        return next((r for r in self.records[e.slug] if r["id"] == rid), None)

    def _list(self, e: EntitySpec) -> str:
        head = "".join(f"<th>{_esc(f.label(self.spec.lang))}</th>" for f in e.fields[:2])
        if e.statuses:
            head += f"<th>{self.words['status']}</th>"
        rows = ""
        for r in self.records[e.slug]:
            cells = "".join(f"<td>{_esc(r[f.key])}</td>" for f in e.fields[1:2])
            status = f"<td>{_esc(r['status'])}</td>" if e.statuses else ""
            rows += f'<tr><td><a href="/{e.slug}/{r["id"]}">{_esc(r[e.fields[0].key])}</a></td>{cells}{status}</tr>'
        new = f'<p><a href="/{e.slug}/new">{_esc(e.new_word)} {_esc(e.singular.lower())}</a></p>' if e.can_create else ""
        table = f"<table><tr>{head}</tr>{rows}</table>" if rows else f"<p>{self.words['none']}</p>"
        return self._page(e.plural, new + table)

    def _detail(self, e: EntitySpec, r: Dict[str, Any]) -> str:
        items = "".join(f"<dt>{_esc(f.label(self.spec.lang))}</dt><dd>{_esc(r[f.key])}</dd>" for f in e.fields)
        if e.statuses:
            items += f"<dt>{self.words['status']}</dt><dd>{_esc(r['status'])}</dd>"
        actions = ""
        if e.can_update:
            actions += f'<a href="/{e.slug}/{r["id"]}/edit">{_esc(e.edit_word)}</a> '
        for tr in e.transitions:
            if r.get("status") == tr.source:
                actions += (f'<form method="post" action="/{e.slug}/{r["id"]}/{tr.verb}" style="display:inline">'
                            f'<button type="submit">{_esc(tr.label(self.spec.lang))}</button></form> ')
        if e.can_delete:
            actions += f'<a href="/{e.slug}/{r["id"]}/delete">{_esc(e.delete_word)}</a>'
        back = f'<p><a href="/{e.slug}">{self.words["back"]}</a></p>'
        return self._page(f"{e.singular} {r[e.fields[0].key]}", f"<dl>{items}</dl><p>{actions}</p>{back}")

    def _form(self, e: EntitySpec, action: str, values: Dict[str, Any], errors: List[str], title: str) -> str:
        alerts = "".join(f'<p class="alert" role="alert">{_esc(m)}</p>' for m in errors)
        rows = ""
        for f in e.fields:
            label = _esc(f.label(self.spec.lang))
            req = " required" if f.required else ""
            val = _esc(values.get(f.key, ""))
            if f.kind == "enum":
                opts = "".join(f'<option value="{_esc(o)}"{" selected" if str(values.get(f.key)) == o else ""}>{_esc(o)}</option>'
                               for o in f.options)
                ctl = f'<select id="f-{f.key}" name="{f.key}"{req}>{opts}</select>'
            else:
                typ = {"email": "email", "number": "number", "date": "date"}.get(f.kind, "text")
                ctl = f'<input id="f-{f.key}" name="{f.key}" type="{typ}" value="{val}"{req}>'
            rows += f'<p><label for="f-{f.key}">{label}</label> {ctl}</p>'
        return self._page(title, f'{alerts}<form method="post" action="{action}" novalidate>{rows}'
                                 f'<button type="submit">{_esc(e.save_word)}</button></form>')

    def _confirm(self, e: EntitySpec, r: Dict[str, Any]) -> str:
        text = self.words["sure"].format(s=e.singular.lower())
        return self._page(f"{e.delete_word} {r[e.fields[0].key]}",
                          f'<p>{_esc(text)}</p><form method="post" action="/{e.slug}/{r["id"]}/delete">'
                          f'<button type="submit">{self.words["confirm"]}</button></form>'
                          f'<p><a href="/{e.slug}/{r["id"]}">{self.words["cancel"]}</a></p>')

    def _validate(self, e: EntitySpec, form: Dict[str, str]) -> Tuple[Dict[str, Any], List[str]]:
        values: Dict[str, Any] = {}
        errors: List[str] = []
        for f in e.fields:
            raw = (form.get(f.key) or "").strip()
            label = f.label(self.spec.lang)
            if not raw:
                if f.required:
                    errors.append(self.words["required"].format(f=label))
                values[f.key] = ""
                continue
            ok = True
            if f.kind == "email":
                ok = re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", raw) is not None
            elif f.kind == "number":
                ok = re.fullmatch(r"-?\d+(\.\d+)?", raw) is not None
                raw = int(float(raw)) if ok and float(raw).is_integer() else (float(raw) if ok else raw)
            elif f.kind == "date":
                ok = re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw) is not None
            elif f.kind == "enum":
                ok = raw in f.options
            if not ok:
                errors.append(self.words["invalid"].format(f=label))
            values[f.key] = raw
        return values, errors

    # routing: returns (status, body, location)

    def handle(self, method: str, path: str, form: Dict[str, str]) -> Tuple[int, str, Optional[str]]:
        with self._lock:
            parts = [p for p in path.split("/") if p]
            if method == "GET" and not parts:
                links = "".join(f'<li><a href="/{e.slug}">{_esc(e.plural)}</a></li>' for e in self.spec.entities)
                return 200, self._page(self.words["home"], f"<ul>{links}</ul>"), None
            e = self.spec.entity(parts[0]) if parts else None
            if e is None:
                return 404, self._page("404", ""), None
            if len(parts) == 1 and method == "GET":
                return 200, self._list(e), None
            if parts[1] == "new" and e.can_create:
                if method == "GET":
                    return 200, self._form(e, f"/{e.slug}/new", {}, [], f"{e.new_word} {e.singular.lower()}"), None
                values, errors = self._validate(e, form)
                if errors:
                    return 400, self._form(e, f"/{e.slug}/new", values, errors, f"{e.new_word} {e.singular.lower()}"), None
                rid = self.next_id[e.slug]
                self.next_id[e.slug] += 1
                row = {"id": rid, **values}
                if e.statuses:
                    row["status"] = e.statuses[0]
                self.records[e.slug].append(row)
                return 303, "", f"/{e.slug}/{rid}"
            if not parts[1].isdigit():
                return 404, self._page("404", ""), None
            r = self._find(e, int(parts[1]))
            if r is None:
                return 404, self._page("404", ""), None
            if len(parts) == 2 and method == "GET":
                return 200, self._detail(e, r), None
            action = parts[2] if len(parts) > 2 else ""
            if action == "edit" and e.can_update:
                title = f"{e.edit_word} {r[e.fields[0].key]}"
                if method == "GET":
                    return 200, self._form(e, f"/{e.slug}/{r['id']}/edit", r, [], title), None
                values, errors = self._validate(e, form)
                if errors:
                    return 400, self._form(e, f"/{e.slug}/{r['id']}/edit", values, errors, title), None
                r.update(values)
                return 303, "", f"/{e.slug}/{r['id']}"
            if action == "delete" and e.can_delete:
                if method == "GET":
                    return 200, self._confirm(e, r), None
                self.records[e.slug].remove(r)
                return 303, "", f"/{e.slug}"
            tr = next((t for t in e.transitions if t.verb == action), None)
            if tr is not None and method == "POST":
                if r.get("status") == tr.source:
                    r["status"] = tr.target
                return 303, "", f"/{e.slug}/{r['id']}"
            return 404, self._page("404", ""), None


def _handler(app: SyntheticApp):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status: int, body: str, location: Optional[str], ctype: str = "text/html; charset=utf-8"):
            data = body.encode("utf-8")
            self.send_response(status)
            if location:
                self.send_header("Location", location)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path = urlparse(self.path).path
            if path == "/__state":
                return self._send(200, json.dumps(app.state()), None, "application/json")
            self._send(*app.handle("GET", path, {}))

        def do_POST(self):
            path = urlparse(self.path).path
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length).decode("utf-8") if length else ""
            if path == "/__reset":
                app.reset()
                return self._send(200, '{"reset":true}', None, "application/json")
            form = {k: v[0] for k, v in parse_qs(raw, keep_blank_values=True).items()}
            self._send(*app.handle("POST", path, form))

        def log_message(self, *_):
            pass

    return Handler


class AppServer:
    """Serve one synthetic app on a free local port in a background thread."""

    def __init__(self, spec: AppSpec):
        self.app = SyntheticApp(spec)
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _handler(self.app))
        self.base_url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        self._thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self) -> "AppServer":
        self._thread.start()
        return self

    def __exit__(self, *_):
        self.httpd.shutdown()
        self.httpd.server_close()
