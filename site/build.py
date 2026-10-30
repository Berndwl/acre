"""Build the Haillo marketing site into site/public.

Usage: python site/build.py
The output is plain static HTML; deploy site/public to any static host.
"""

from __future__ import annotations

import hashlib
import html
import re
import shutil
from pathlib import Path

from content import BY_SLUG, CONTACT, ICONS, LAB_NOTE, PRODUCTS, RESULTS

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "public"
SITE_URL = "https://haillo.com"
# Cache-busting token for asset URLs, derived from the asset contents
ASSET_V = hashlib.sha1(b"".join(f.read_bytes() for f in sorted((ROOT / "assets").iterdir()))).hexdigest()[:8]

FLAGSHIP = [p for p in PRODUCTS if p["tier"] == "flagship"]
CORE = [p for p in PRODUCTS if p["tier"] == "core"]

LOGO = """<svg class="logo-mark" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.2" fill="none" stroke="currentColor" stroke-width="2.6"/><circle cx="18.3" cy="5.7" r="2.4" fill="#f2a93b"/></svg>"""
WORDMARK = '<span class="wordmark">Haillo</span>'
ARROW = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 8h10M9 4l4 4-4 4"/></svg>'
PLUS = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><path d="M8 3v10M3 8h10"/></svg>'

e = html.escape


def icon(slug: str) -> str:
    return (
        f'<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" '
        f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONS[slug]}</svg>'
    )


def highlight(code: str) -> str:
    """Tiny Python highlighter for the example snippets."""
    pattern = re.compile(r"(#[^\n]*)|('[^'\n]*'|\"[^\"\n]*\")|\b(from|import|for|in|if|def|return)\b|\b(\d[\d.]*)\b")
    out, pos = [], 0
    for m in pattern.finditer(code):
        out.append(e(code[pos:m.start()]))
        cls = "c" if m.group(1) else "s" if m.group(2) else "k" if m.group(3) else "n"
        out.append(f'<span class="{cls}">{e(m.group(0))}</span>')
        pos = m.end()
    out.append(e(code[pos:]))
    return "".join(out)


def header(active: str) -> str:
    def link(href: str, label: str, key: str, extra: str = "") -> str:
        cls = "link active" if key == active else "link"
        current = ' aria-current="page"' if key == active else ""
        return f'<a class="{cls} {extra}" href="{href}"{current}>{label}</a>'

    return f"""<header class="site-header"><nav class="nav" aria-label="Main">
  <a class="brand" href="/" aria-label="Haillo home">{LOGO}{WORDMARK}</a>
  {link("/products/", "Products", "products")}
  {link("/products/canvas/", "Canvas", "canvas", "hide-sm")}
  {link("/products/sight/", "Sight", "sight", "hide-sm")}
  <a class="cta" href="{CONTACT}">Talk to us</a>
</nav></header>"""


def footer() -> str:
    flag = "".join(f'<li><a href="/products/{p["slug"]}/">{p["name"]}</a></li>' for p in FLAGSHIP)
    core = "".join(f'<li><a href="/products/{p["slug"]}/">{p["name"]}</a></li>' for p in CORE)
    return f"""<footer class="site-footer"><div class="wrap">
  <div class="footer-grid">
    <div><a href="/" style="display:inline-flex;gap:8px;align-items:center;color:var(--text)">{LOGO}{WORDMARK}</a>
      <p style="margin:14px 0 0;max-width:34ch">AI building blocks that say when they're unsure. Built to run on your own hardware.</p></div>
    <div><h2>Products</h2><ul>{flag}</ul></div>
    <div><h2>Building blocks</h2><ul>{core}</ul></div>
    <div><h2>Company</h2><ul><li><a href="/products/">All products</a></li><li><a href="{CONTACT}">Contact</a></li><li><a href="{CONTACT}?subject=Pilot">Start a pilot</a></li></ul></div>
  </div>
  <div class="footer-bottom"><span>© 2026 Haillo</span><span>Built on ACRE, our reasoning engine</span></div>
</div></footer>"""


def page(title: str, description: str, body: str, active: str = "", path: str = "/") -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{SITE_URL}{path}">
<meta name="theme-color" content="#0b0b0c">
<link rel="canonical" href="{SITE_URL}{path}">
<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Schibsted+Grotesk:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/site.css?v={ASSET_V}">
<link rel="stylesheet" href="/assets/demos.css?v={ASSET_V}">
</head>
<body>
{header(active)}
<main>
{body}
</main>
{footer()}
<script src="/assets/demos.js?v={ASSET_V}" defer></script>
</body>
</html>
"""


def cta_band(title: str = "Try it on your own data.", lead: str = "A pilot takes two weeks. We run Haillo on your documents or pages and measure the results with you, so you know what it does before you commit.") -> str:
    return f"""<section class="cta-band"><div class="wrap inner">
  <h2 class="h2">{title}</h2>
  <div><p class="lead">{lead}</p>
  <div class="btn-row"><a class="btn btn-primary" href="{CONTACT}?subject=Pilot">Start a pilot</a><a class="btn btn-ghost" href="/products/">See all products</a></div></div>
</div></section>"""


# ---------- illustrations for flagship products (one palette: ink, line, accent) ----------
INK, LINE, ACC = "rgba(237,237,234,.6)", "rgba(237,237,234,.2)", "#f2a93b"
VISUALS = {
    "sight": f"""<svg viewBox="0 0 300 170" preserveAspectRatio="xMidYMid meet" aria-hidden="true"><g fill="none" stroke="{LINE}">
      <rect x="40" y="34" width="60" height="9" rx="2"/><rect x="40" y="50" width="130" height="20" rx="4"/>
      <rect x="40" y="88" width="44" height="9" rx="2"/><rect x="40" y="104" width="130" height="20" rx="4"/>
      <rect x="186" y="88" width="50" height="9" rx="2"/><rect x="186" y="104" width="74" height="20" rx="4"/></g>
      <g stroke="{ACC}" stroke-width="1.5" stroke-dasharray="3 3" fill="none"><path d="M50 43v7"/><path d="M50 97v7"/><path d="M196 97v7"/></g>
      <g fill="{ACC}"><circle cx="50" cy="43" r="2"/><circle cx="50" cy="97" r="2"/><circle cx="196" cy="97" r="2"/></g>
      <text x="48" y="118" fill="{INK}" font-size="10" font-family="JetBrains Mono, monospace">noor@example.org</text></svg>""",
    "firewall": f"""<svg viewBox="0 0 300 170" preserveAspectRatio="xMidYMid meet" aria-hidden="true"><g transform="translate(150 86)">
      <polygon points="0,-62 62,0 0,62 -62,0" fill="none" stroke="{LINE}"/>
      <line x1="-62" y1="0" x2="62" y2="0" stroke="{LINE}" stroke-dasharray="2 4"/><line x1="0" y1="-62" x2="0" y2="62" stroke="{LINE}" stroke-dasharray="2 4"/>
      <circle cx="4" cy="-44" r="6" fill="{ACC}"/>
      <g font-size="9" font-family="Schibsted Grotesk, sans-serif" fill="{INK}"><text x="0" y="-70" text-anchor="middle">Conflict</text><text x="0" y="78" text-anchor="middle">Unknown</text><text x="68" y="3">True</text><text x="-68" y="3" text-anchor="end">False</text></g></g></svg>""",
    "recall": f"""<svg viewBox="0 0 300 170" preserveAspectRatio="xMidYMid meet" aria-hidden="true"><g font-family="JetBrains Mono, monospace" font-size="10">
      <rect x="30" y="35" width="120" height="100" rx="6" fill="none" stroke="{LINE}"/>
      <text x="44" y="60" fill="{INK}" opacity=".7">invoice_date</text><text x="44" y="80" fill="{INK}" opacity=".5" text-decoration="line-through">09-10-2026</text><text x="44" y="100" fill="{ACC}">12-10-2026</text>
      <path d="M160 85h40" stroke="{ACC}" stroke-width="1.5"/><path d="M194 80l6 5-6 5" stroke="{ACC}" stroke-width="1.5" fill="none"/>
      <rect x="212" y="55" width="62" height="60" rx="6" fill="none" stroke="{ACC}"/><text x="243" y="82" fill="{INK}" text-anchor="middle" font-size="9">Northwind</text><text x="243" y="96" fill="{ACC}" text-anchor="middle" font-size="9">remembered</text></g></svg>""",
    "canvas": f"""<svg viewBox="0 0 300 170" preserveAspectRatio="xMidYMid meet" aria-hidden="true">
      <g transform="rotate(-3 80 85)"><rect x="30" y="28" width="96" height="114" rx="3" fill="#ece6d8"/><g stroke="#b8b0a0" stroke-dasharray="3 3"><line x1="40" y1="60" x2="116" y2="60"/><line x1="40" y1="80" x2="116" y2="80"/><line x1="40" y1="100" x2="116" y2="100"/><line x1="40" y1="120" x2="116" y2="120"/></g><rect x="40" y="38" width="52" height="8" fill="#2b2a26"/></g>
      <path d="M138 85h24" stroke="{ACC}" stroke-width="1.5"/><path d="M156 80l6 5-6 5" stroke="{ACC}" stroke-width="1.5" fill="none"/>
      <rect x="174" y="24" width="100" height="122" rx="8" fill="#f4f4f2"/>
      <rect x="184" y="40" width="38" height="12" rx="3" fill="#fff" stroke="#d8d8d4"/><rect x="226" y="40" width="38" height="12" rx="3" fill="#fff" stroke="#d8d8d4"/>
      <rect x="184" y="58" width="80" height="12" rx="3" fill="#fff" stroke="#d8d8d4"/><rect x="184" y="76" width="38" height="24" rx="3" fill="none" stroke="#c4c4bf" stroke-dasharray="3 2"/>
      <rect x="226" y="76" width="38" height="24" rx="3" fill="none" stroke="#c4c4bf" stroke-dasharray="3 2"/><rect x="184" y="116" width="80" height="14" rx="3" fill="#1c1c1e"/></svg>""",
}


def flagship_rows() -> str:
    return '<div class="plist">' + "".join(
        f"""<a class="prow" href="/products/{p['slug']}/">
  <div><h3>{e(p['name'])}</h3><div class="kind">{e(p['kicker'])}</div></div>
  <div><p>{e(p['summary'])}</p><span class="arrow-link">See it work {ARROW}</span></div>
  <div class="visual">{VISUALS[p['slug']]}</div>
</a>""" for p in FLAGSHIP) + "</div>"


def compact_rows(items: list[dict]) -> str:
    return '<div class="rows">' + "".join(
        f"""<a class="row" href="/products/{p['slug']}/">{icon(p['slug'])}<h3>{e(p['name'])}</h3><p>{e(p['tagline'])}</p><span class="go">{ARROW}</span></a>"""
        for p in items) + "</div>"


def results_table(rows: list[tuple[str, str, str, str]]) -> str:
    body = "".join(
        f'<tr><td class="strong">{e(prod)}</td><td>{e(what)}</td><td class="big"><span class="from">{e(a)}</span> <span class="dim">→</span> <span class="to">{e(b)}</span></td></tr>'
        for prod, what, a, b in rows)
    return f"""<table class="dtable"><thead><tr><th>Product</th><th>What we measured</th><th>Before → with Haillo</th></tr></thead><tbody>{body}</tbody></table>
<p class="footnote">{e(LAB_NOTE)}</p>"""


def stat_table(stats: list[tuple[str, str]]) -> str:
    body = "".join(f'<tr><td class="big"><span class="to">{e(v)}</span></td><td>{e(l)}</td></tr>' for v, l in stats)
    return f'<table class="dtable"><tbody>{body}</tbody></table><p class="footnote">{e(LAB_NOTE)}</p>'


# ---------- pages ----------
def home() -> str:
    principles = [
        ("It says when it's unsure", "Every Haillo product can answer “unsure”, “conflicting” or “never seen this”, and acts on that instead of guessing."),
        ("It runs on your own hardware", "Milliseconds on an ordinary CPU. No GPU cluster, no per-call cloud bill, no data leaving your building."),
        ("It learns without retraining", "Corrections apply to the next document, scoped to the right customer, without losing what it already knew."),
        ("You can trace every answer", "Each decision links back to the passages, fields and scores behind it, ready for an audit."),
    ]
    prin = "".join(f'<div class="principle"><h3>{e(t)}</h3><p>{e(d)}</p></div>' for t, d in principles)
    body = f"""
<section class="hero"><div class="wrap">
  <h1 class="display">AI that knows when it doesn't know.</h1>
  <p class="lead">Haillo reads the web without screenshots, flags sources that contradict each other, learns from every correction and turns your files into working apps. All of it runs on a CPU, on your own hardware.</p>
  <div class="btn-row"><a class="btn btn-primary" href="/products/">See the products</a><a class="btn btn-ghost" href="{CONTACT}">Talk to us</a></div>
</div></section>

<section class="hero-demo"><div class="wrap">
  <div data-demo="canvas" data-autoplay></div>
  <p class="caption">Haillo Canvas turning a photo, a spreadsheet or one sentence into a working app. <a href="/products/canvas/">Try it with your own choice</a>.</p>
</div></section>

<section class="section"><div class="wrap">
  <div class="section-head"><h2 class="h2">Four products, each with a live demo</h2>
    <p class="lead">Each one fixes something today's AI quietly gets wrong. Open a product to try it in your browser.</p></div>
  {flagship_rows()}
</div></section>

<section class="section"><div class="wrap">
  <div class="section-head"><h2 class="h2">The building blocks underneath</h2>
    <p class="lead">The parts that make the products reliable, also available on their own for teams building their own AI systems.</p></div>
  {compact_rows(CORE)}
</div></section>

<section class="section ruled"><div class="wrap split">
  <div><h2 class="h2">Most AI sounds sure. Haillo tells you when it isn't.</h2>
    <p class="lead" style="margin-top:22px">In a business process, the costly mistake is the one nobody notices. Haillo is built around one rule: show what you know, say what you don't, and never fill the gap with a guess.</p></div>
  <div>{prin}</div>
</div></section>

<section class="section"><div class="wrap">
  <div class="section-head"><h2 class="h2">What we've measured so far</h2></div>
  {results_table(RESULTS)}
</div></section>

{cta_band()}
"""
    return page("Haillo — AI that knows when it doesn't know", "Reliable AI products: self-healing web agents, a hallucination firewall, memory that learns from corrections, and apps generated from your files.", body, path="/")


def products_index() -> str:
    body = f"""
<section class="hero" style="padding-bottom:24px"><div class="wrap">
  <h1 class="display">Products</h1>
  <p class="lead">Start with a product that solves a business problem today, or use the building blocks inside your own AI stack. Every page has a demo you can try.</p>
</div></section>
<section class="section" style="padding-top:40px"><div class="wrap">
  <div class="section-head"><h2 class="h3">Products</h2></div>
  {flagship_rows()}
</div></section>
<section class="section"><div class="wrap">
  <div class="section-head"><h2 class="h3">Building blocks for your own AI systems</h2></div>
  {compact_rows(CORE)}
  <p class="lead" style="margin-top:40px">Not sure where to start? <a href="{CONTACT}">Tell us which process costs you the most time</a> and we'll point out which product fits.</p>
</div></section>
{cta_band()}
"""
    return page("Products — Haillo", "All Haillo products: Canvas, Sight, Firewall, Recall, and the building blocks Ask, Sentinel, Gauge and Route.", body, "products", "/products/")


def product_page(p: dict) -> str:
    slug, name = p["slug"], p["name"]
    pairs = "".join(f"<div class=\"pr\"><span>{e(a)}</span><span>{e(b)}</span></div>" for a, b in zip(p["problem"], p["solution"]))
    steps = "".join(f"<li><h3>{e(t)}</h3><p>{e(d)}</p></li>" for t, d in p["steps"])
    uses = "".join(f"<div><dt>{e(t)}</dt><dd>{e(d)}</dd></div>" for t, d in p["uses"])
    faq = "".join(f"<details><summary>{e(q)}{PLUS}</summary><p>{e(a)}</p></details>" for q, a in p["faq"])
    others = [o for o in PRODUCTS if o["slug"] != slug]
    others = [o for o in others if o["tier"] == p["tier"]][:2] + [o for o in others if o["tier"] != p["tier"]][:2]
    body = f"""
<section class="p-hero"><div class="wrap">
  <div class="crumbs"><a href="/products/">Products</a><span>/</span>{icon(slug)}<span>Haillo {e(name)}</span></div>
  <h1 class="display">{e(p['title'])}</h1>
  <p class="lead">{e(p['lead'])}</p>
  <div class="btn-row"><a class="btn btn-primary" href="#demo">Try the demo</a><a class="btn btn-ghost" href="{CONTACT}?subject=Haillo%20{e(name)}">Talk to us</a></div>
</div></section>

<section id="demo" style="scroll-margin-top:90px"><div class="wrap">
  <div data-demo="{slug}"></div>
</div></section>

<section class="section"><div class="wrap">
  <div class="section-head"><h2 class="h2">{e(p['tagline'])}</h2></div>
  <div class="pairs"><div class="ph"><span>Without it</span><span>With Haillo {e(name)}</span></div>{pairs}</div>
</div></section>

<section class="section"><div class="wrap">
  <div class="section-head"><h2 class="h2">How {e(name)} works</h2></div>
  <ol class="flow">{steps}</ol>
</div></section>

<section class="section"><div class="wrap">
  <div class="section-head"><h2 class="h2">Where teams use it</h2></div>
  <dl class="uses">{uses}</dl>
</div></section>

<section class="section"><div class="wrap">
  <div class="section-head"><h2 class="h2">In numbers</h2></div>
  {stat_table(p['stats'])}
</div></section>

<section class="section"><div class="wrap split">
  <div><h2 class="h2">Call it from Python or HTTP</h2>
    <p class="lead" style="margin-top:20px">It runs on your own server. Under the hood: {e(p['adapter'])}.</p></div>
  <div class="codeblock"><div class="cb-head"><span>example.py</span><span>API preview</span></div><pre><code>{highlight(p['code'])}</code></pre></div>
</div></section>

<section class="section"><div class="wrap">
  <div class="section-head"><h2 class="h2">Questions</h2></div>
  <div class="faq">{faq}</div>
</div></section>

<section class="section"><div class="wrap">
  <div class="section-head"><h2 class="h3">Works well with</h2></div>
  {compact_rows(others)}
</div></section>

{cta_band(f"Try Haillo {e(name)} on your own data.")}
"""
    return page(f"Haillo {name} — {p['tagline']}", p["summary"], body, slug, f"/products/{slug}/")


FAVICON = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><rect width="24" height="24" rx="6" fill="#0b0b0c"/><circle cx="12" cy="12" r="6.8" fill="none" stroke="#ededea" stroke-width="2.4"/><circle cx="17.4" cy="6.6" r="2.2" fill="#f2a93b"/></svg>"""


def write(rel: str, text: str) -> None:
    path = OUT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(ROOT / "assets", OUT / "assets")
    write("assets/favicon.svg", FAVICON)
    write("index.html", home())
    write("products/index.html", products_index())
    for p in PRODUCTS:
        write(f"products/{p['slug']}/index.html", product_page(p))
    write("404.html", page("Not found — Haillo", "Page not found.", f'<section class="hero"><div class="wrap"><h1 class="display">Not found.</h1><p class="lead">This page doesn\'t exist, and we won\'t guess what you meant.</p><div class="btn-row"><a class="btn btn-primary" href="/">Home</a><a class="btn btn-ghost" href="/products/">Products</a></div></div></section>'))
    urls = ["/", "/products/"] + [f"/products/{p['slug']}/" for p in PRODUCTS]
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f"<url><loc>{SITE_URL}{u}</loc></url>" for u in urls) + "</urlset>\n")
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")
    print(f"Built {len(urls)} pages into {OUT}")


if __name__ == "__main__":
    assert set(BY_SLUG) == set(ICONS)
    main()
