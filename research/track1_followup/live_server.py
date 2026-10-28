"""
ACRE Live URL Scraper Server: Robust Playwright Bounding Box Acquisition + ACRE Type-Guarded Decision Engine.
Runs FastAPI on port 8765.
"""

import base64
import math
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional
import numpy as np

# Ensure repo root is on sys.path
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel

from src.acre.adapters.visual import (
    VisualElement,
    BoundingBox,
    UniversalPrimitiveType,
    TargetFieldContract,
    VisualSchemaExtractor,
    REAL_ESTATE_SCHEMA,
)

app = FastAPI(title="ACRE Live URL Scraper API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ScrapeRequest(BaseModel):
    url: str
    use_geometry: bool = True
    use_embeddings: bool = True
    exec_thresh: float = 0.60
    margin_thresh: float = 0.08


@app.get("/")
@app.get("/playground.html")
async def get_playground():
    html_path = Path(__file__).parent / "playground.html"
    if html_path.exists():
        return FileResponse(html_path)
    return HTMLResponse("<h1>ACRE Playground file not found</h1>", status_code=404)


@app.post("/api/scrape")
def scrape_url(req: ScrapeRequest):
    """Fetches any URL with Playwright Chromium, extracts bounding boxes, and runs ACRE with strict type guards."""
    from playwright.sync_api import sync_playwright

    url = req.url.strip()
    if not url.startswith("http://") and not url.startswith("https://") and not url.startswith("file://"):
        url = "https://" + url

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                viewport={"width": 1280, "height": 900},
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            )
            page = context.new_page()

            # 1. Navigate to URL (commit doesn't wait indefinitely for trackers)
            page.goto(url, wait_until="commit", timeout=18000)
            page.wait_for_timeout(1500)

            # 2. Fast Cookie banner dismissal
            page.evaluate("""() => {
                const buttons = Array.from(document.querySelectorAll('button, a, div[role="button"], input[type="submit"]'));
                const acceptBtn = buttons.find(b => {
                    const t = (b.innerText || b.value || '').toLowerCase().trim();
                    return t === 'accepteren' || t === 'akkoord' || t.includes('alles accepteren') || t === 'accept' || t === 'toestaan' || t === 'begrepen';
                });
                if (acceptBtn) {
                    try { acceptBtn.click(); } catch(e) {}
                }
            }""")
            page.wait_for_timeout(500)

            # 3. Scroll down to trigger lazy loading of real estate cards, then scroll back to top
            page.evaluate("""() => {
                window.scrollTo(0, Math.min(document.body.scrollHeight / 2, 1200));
            }""")
            page.wait_for_timeout(800)
            page.evaluate("""() => {
                window.scrollTo(0, 0);
            }""")
            page.wait_for_timeout(500)

            page_title = page.title()

            # 4. Measure exact document dimensions
            doc_dims = page.evaluate("""() => {
                const w = Math.max(document.body.scrollWidth, document.documentElement.scrollWidth, 1280);
                const h = Math.min(Math.max(document.body.scrollHeight, document.documentElement.scrollHeight, 900), 3000);
                return { width: w, height: h };
            }""")

            # 5. Take Full-Page Screenshot matching document height (no black cutoff!)
            screenshot_bytes = page.screenshot(type="jpeg", quality=70, full_page=True)
            screenshot_b64 = base64.b64encode(screenshot_bytes).decode("ascii")

            # 6. Extract visible rendered elements and bounding boxes
            raw_elements = page.evaluate("""() => {
                const results = [];
                const walker = document.createTreeWalker(
                    document.body,
                    NodeFilter.SHOW_ELEMENT,
                    null
                );

                const scrollX = window.scrollX || window.pageXOffset || 0;
                const scrollY = window.scrollY || window.pageYOffset || 0;

                let node;
                let idCounter = 0;
                while (node = walker.nextNode()) {
                    const tag = node.tagName.toLowerCase();
                    if (['script', 'style', 'noscript', 'svg', 'path', 'iframe'].includes(tag)) continue;

                    // Direct text content
                    let text = '';
                    for (let child of node.childNodes) {
                        if (child.nodeType === Node.TEXT_NODE) {
                            text += ' ' + child.textContent;
                        }
                    }
                    text = text.replace(/\\s+/g, ' ').trim();

                    if (!text || text.length === 0 || text.length > 250) continue;

                    const rect = node.getBoundingClientRect();
                    if (rect.width <= 2 || rect.height <= 2) continue;

                    // Compute document-absolute coordinates
                    const absX = Math.round(rect.left + scrollX);
                    const absY = Math.round(rect.top + scrollY);

                    // Skip elements far below 2600px
                    if (absY > 2800) continue;

                    results.push({
                        id: 'el_' + (idCounter++),
                        text: text,
                        tag: tag,
                        x: absX,
                        y: absY,
                        width: Math.round(rect.width),
                        height: Math.round(rect.height),
                        is_label: text.endsWith(':') || (text.length <= 25 && /^[A-Z][a-z]+/.test(text))
                    });
                }
                return results.slice(0, 160);
            }""")

            browser.close()

    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Playwright navigatiefout: {str(e)}")

    if not raw_elements:
        raise HTTPException(status_code=400, detail="Geen zichtbare tekstelementen aangetroffen op de pagina.")

    visual_elements = [VisualElement.from_dict(el) for el in raw_elements]

    # -------------------------------------------------------------------------
    # ACRE ADAPTERS: VISUAL SCHEMA EXTRACTION
    # (Asymmetric Q&A Embeddings + Universal Primitive Types + 2D Geometry)
    # -------------------------------------------------------------------------
    extractor = VisualSchemaExtractor(
        use_spatial=req.use_geometry,
        use_embeddings=req.use_embeddings,
        default_execute_threshold=req.exec_thresh,
        default_ambiguity_margin=req.margin_thresh,
    )
    report = extractor.extract(visual_elements, schema=REAL_ESTATE_SCHEMA, document_uri=url)
    extracted_fields = {k: v.to_dict() for k, v in report.fields.items()}

    return {
        "url": url,
        "title": page_title,
        "viewport": doc_dims,
        "screenshot_b64": screenshot_b64,
        "element_count": len(visual_elements),
        "elements": [
            {"id": el.id, "text": el.text, "tag": el.tag, "x": el.x, "y": el.y, "w": el.width, "h": el.height, "is_label": el.is_label}
            for el in visual_elements
        ],
        "extracted_fields": extracted_fields,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8765, log_level="info")
