import re
from playwright.sync_api import sync_playwright

url = "https://www.ijsselwonen.nl/"
with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    page = b.new_page(viewport={"width": 1280, "height": 900})
    page.goto(url, wait_until="commit", timeout=20000)
    page.wait_for_timeout(2000)

    # Dismiss cookies
    page.evaluate("""() => {
        const btns = Array.from(document.querySelectorAll('button, a'));
        const accept = btns.find(b => (b.innerText || '').toLowerCase().includes('accepteren'));
        if (accept) accept.click();
    }""")
    page.wait_for_timeout(500)

    # Scroll down to load cards
    page.evaluate("window.scrollTo(0, 1500)")
    page.wait_for_timeout(1000)
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(500)

    elements = page.evaluate("""() => {
        const results = [];
        const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT, null);
        let node;
        let idCounter = 0;
        const scrollX = window.scrollX || 0;
        const scrollY = window.scrollY || 0;
        while (node = walker.nextNode()) {
            const tag = node.tagName.toLowerCase();
            if (['script', 'style', 'noscript', 'svg'].includes(tag)) continue;
            let text = '';
            for (let child of node.childNodes) {
                if (child.nodeType === Node.TEXT_NODE) text += ' ' + child.textContent;
            }
            text = text.replace(/\\s+/g, ' ').trim();
            if (!text || text.length > 250) continue;
            const r = node.getBoundingClientRect();
            if (r.width <= 2 || r.height <= 2) continue;
            results.push({
                id: 'el_' + (idCounter++),
                tag: tag,
                text: text,
                x: Math.round(r.left + scrollX),
                y: Math.round(r.top + scrollY),
                w: Math.round(r.width),
                h: Math.round(r.height),
            });
        }
        return results;
    }""")
    b.close()

print(f"Extracted {len(elements)} elements from {url}")

price_re = re.compile(r"(€|eur|\$|£)\s*[\d\.,]+|\b\d{1,3}(\.\d{3})+(,-|,\d{2})?\b|(\b\d+,-|\b\d+\s*euro\b)", re.I)
area_re = re.compile(r"\b\d+([\.,]\d+)?\s*(m²|m2|sqm)\b|\b\d+(m2|m²)\b", re.I)

prices = [e for e in elements if price_re.search(e["text"])]
areas = [e for e in elements if area_re.search(e["text"])]

print("\n--- DETECTED PRICES ---")
for p in prices[:5]:
    print(f"  {p['tag']} [{p['x']},{p['y']}]: {p['text']}")

print("\n--- DETECTED AREAS ---")
for a in areas[:5]:
    print(f"  {a['tag']} [{a['x']},{a['y']}]: {a['text']}")
