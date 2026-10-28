import sys
from pathlib import Path
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from research.track1_followup.playground import VisualElement
from research.track1_followup.schema_extractor import NeuroSymbolicSchemaExtractor
from playwright.sync_api import sync_playwright

url = "https://www.ijsselwonen.nl/"
with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    page = b.new_page(viewport={"width": 1280, "height": 900})
    page.goto(url, wait_until="commit", timeout=15000)
    page.wait_for_timeout(1000)

    # Scroll down to load cards
    page.evaluate("window.scrollTo(0, 1500)")
    page.wait_for_timeout(800)
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(400)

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
                width: Math.round(r.width),
                height: Math.round(r.height),
            });
        }
        return results;
    }""")
    b.close()

vel = [VisualElement(**e) for e in elements]
ext = NeuroSymbolicSchemaExtractor()
res = ext.extract_document(vel)

print(f"EXTRACTIE RESULTATEN VOOR {url}:")
print("-" * 75)
for k, v in res.items():
    print(f"  {k:<16} -> {v['value']:<35} [{v['policy_action']}] (Type: {v['primitive_type']})")
