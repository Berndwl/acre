"""Benchmark dataset generator and Playwright rendering engine for H5 (DOM-VG).

Generates 16 realistic web page templates across 16 distinct domains,
renders them under 4 controlled conditions (clean + 3 perturbations),
and extracts DOM trees, bounding boxes, screenshots, and ground truth.
"""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image
from playwright.sync_api import sync_playwright


@dataclass
class DOMNode:
    node_id: str
    tag: str
    text: str
    xpath: str
    tree_depth: int
    tree_index: int
    x: float
    y: float
    width: float
    height: float
    is_leaf: bool
    classes: List[str]


@dataclass
class FieldAnnotation:
    field_name: str
    label_anchor_node_id: str
    label_text: str
    value_node_id: str
    value_text: str


@dataclass
class PageData:
    page_id: str
    template_id: str
    domain: str
    condition: str
    split: str
    html_path: str
    screenshot_path: str
    viewport_width: int
    viewport_height: int
    nodes: List[DOMNode]
    annotations: List[FieldAnnotation]
    candidate_node_ids: List[str]


TEMPLATES_CONFIG: List[Dict[str, Any]] = [
    # Train Split (8 templates)
    {
        "id": "tech_store_alpha",
        "domain": "electronics",
        "split": "train",
        "title": "Quantum Pro Sound Wireless Headphones",
        "fields": [
            ("product_name", "Product:", "Quantum Pro Sound Wireless Headphones"),
            ("price", "Price:", "€ 249.99"),
            ("brand", "Brand:", "QuantumAudio"),
            ("sku", "SKU:", "QP-9000-BLK"),
            ("availability", "Stock:", "In Stock (42 units)"),
        ],
        "category": "Over-Ear ANC Headset with 40h battery life.",
    },
    {
        "id": "fashion_boutique_beta",
        "domain": "fashion",
        "split": "train",
        "title": "Linen Summer Blazer",
        "fields": [
            ("product_name", "Item:", "Linen Summer Blazer"),
            ("price", "Regular Price:", "€ 179.00"),
            ("sale_price", "Sale Price:", "€ 129.50"),
            ("brand", "Brand:", "Riviera Atelier"),
            ("color", "Color:", "Sand Beige"),
        ],
        "category": "Breathable Mediterranean linen jacket.",
    },
    {
        "id": "hardware_depot_gamma",
        "domain": "tools",
        "split": "train",
        "title": "Brushless Cordless Drill 18V",
        "fields": [
            ("product_name", "Tool:", "Brushless Cordless Drill 18V"),
            ("sku", "Part Number:", "DRL-18V-MAX"),
            ("unit_price", "Unit Price:", "€ 189.00"),
            ("stock_status", "Availability:", "Ready for Shipping"),
            ("manufacturer", "Manufacturer:", "VortexTools Inc."),
        ],
        "category": "Heavy-duty dual-speed industrial drill kit.",
    },
    {
        "id": "bookstore_delta",
        "domain": "publishing",
        "split": "train",
        "title": "Neuro-Symbolic Software Architecture",
        "fields": [
            ("title", "Book Title:", "Neuro-Symbolic Software Architecture"),
            ("author", "Author:", "Dr. Elena Vance"),
            ("isbn", "ISBN-13:", "978-0-123456-78-9"),
            ("price", "Price:", "€ 64.50"),
            ("publisher", "Publisher:", "Academic Press Oxford"),
        ],
        "category": "Comprehensive treatise on formal models and embeddings.",
    },
    {
        "id": "invoice_portal_epsilon",
        "domain": "billing",
        "split": "train",
        "title": "Invoice Statement INV-2026-4401",
        "fields": [
            ("invoice_id", "Invoice Number:", "INV-2026-4401"),
            ("date", "Billing Date:", "2026-10-15"),
            ("subtotal", "Subtotal:", "€ 1,250.00"),
            ("tax_amount", "VAT (21%):", "€ 262.50"),
            ("total_amount", "Total Due:", "€ 1,512.50"),
        ],
        "category": "Quarterly cloud engineering services invoice.",
    },
    {
        "id": "cloud_saas_zeta",
        "domain": "cloud_saas",
        "split": "train",
        "title": "Enterprise Cloud Workspace",
        "fields": [
            ("tier_name", "Subscription Tier:", "Enterprise Pro"),
            ("monthly_price", "Monthly Fee:", "€ 89.00"),
            ("annual_price", "Billed Annually:", "€ 960.00"),
            ("user_limit", "Seat Allowance:", "Up to 50 team members"),
        ],
        "category": "Managed cloud workspace with compliance controls.",
    },
    {
        "id": "auto_dealer_eta",
        "domain": "automotive",
        "split": "train",
        "title": "2024 Electra GT Sedan",
        "fields": [
            ("vehicle_name", "Vehicle:", "2024 Electra GT Sedan"),
            ("vin", "VIN:", "1HGCR2F83HA029381"),
            ("mileage", "Odometer:", "14,850 km"),
            ("asking_price", "Asking Price:", "€ 38,900.00"),
        ],
        "category": "Certified pre-owned dual-motor electric vehicle.",
    },
    {
        "id": "pharma_care_theta",
        "domain": "pharmacy",
        "split": "train",
        "title": "CardioGuard Plus 50mg Tablets",
        "fields": [
            ("item_name", "Medication:", "CardioGuard Plus 50mg Tablets"),
            ("ndc_code", "NDC Code:", "50428-112-90"),
            ("price", "Prescription Price:", "€ 32.40"),
            ("dosage", "Daily Dosage:", "1 tablet once daily"),
        ],
        "category": "Cardiovascular maintenance therapy.",
    },
    # Dev/Calibration Split (3 templates)
    {
        "id": "grocer_direct_iota",
        "domain": "groceries",
        "split": "dev",
        "title": "Organic Extra Virgin Olive Oil 750ml",
        "fields": [
            ("product_name", "Product:", "Organic Extra Virgin Olive Oil 750ml"),
            ("weight", "Volume:", "750 ml e"),
            ("price", "Price:", "€ 14.85"),
            ("origin", "Country of Origin:", "Kalamata, Greece"),
        ],
        "category": "Cold-pressed single-estate olive oil.",
    },
    {
        "id": "hotel_booking_kappa",
        "domain": "hospitality",
        "split": "dev",
        "title": "Grand Alpine Panorama Suite",
        "fields": [
            ("hotel_name", "Hotel:", "Grand Alpine Resort & Spa"),
            ("room_type", "Room Selection:", "Panorama Suite King"),
            ("nightly_rate", "Rate per Night:", "€ 340.00"),
            ("total_price", "Reservation Total:", "€ 1,020.00"),
        ],
        "category": "3-night mountain-view reservation.",
    },
    {
        "id": "real_estate_lambda",
        "domain": "real_estate",
        "split": "dev",
        "title": "Modern Waterfront Penthouse",
        "fields": [
            ("property_title", "Listing:", "Modern Waterfront Penthouse"),
            ("mls_id", "MLS Number:", "NL-AMS-99210"),
            ("listing_price", "Asking Price:", "€ 895,000.00"),
            ("square_feet", "Living Area:", "142 m²"),
        ],
        "category": "Canal-view apartment with private terrace.",
    },
    # Test Split (5 templates - strictly disjoint)
    {
        "id": "appliance_hub_mu",
        "domain": "appliances",
        "split": "test",
        "title": "EcoSilence Front-Load Washing Machine 9kg",
        "fields": [
            ("model_name", "Model:", "EcoSilence Front-Load Washing Machine 9kg"),
            ("model_number", "Model ID:", "WM9-ECO-2026"),
            ("energy_rating", "Energy Class:", "A+++ Efficient"),
            ("price", "Retail Price:", "€ 689.00"),
        ],
        "category": "High-efficiency quiet inverter motor appliance.",
    },
    {
        "id": "restaurant_menu_nu",
        "domain": "gastronomy",
        "split": "test",
        "title": "Pan-Seared North Sea Turbot",
        "fields": [
            ("dish_name", "Dish:", "Pan-Seared North Sea Turbot"),
            ("category", "Course:", "Main Course / Seafood"),
            ("price", "Menu Price:", "€ 42.50"),
            ("calories", "Nutrition:", "520 kcal"),
        ],
        "category": "Served with wild samphire and saffron beurre blanc.",
    },
    {
        "id": "telecom_plans_xi",
        "domain": "telecom",
        "split": "test",
        "title": "Unlimited 5G Max Plan",
        "fields": [
            ("plan_name", "Subscription:", "Unlimited 5G Max Plan"),
            ("monthly_cost", "Monthly Rate:", "€ 35.00"),
            ("data_allowance", "Data Cap:", "Unlimited 5G Data"),
        ],
        "category": "Sim-only mobile contract with EU roaming.",
    },
    {
        "id": "b2b_wholesale_omicron",
        "domain": "b2b_distribution",
        "split": "test",
        "title": "M8 Stainless Steel Hex Flange Bolts (Box of 500)",
        "fields": [
            ("item_description", "Item Description:", "M8 Stainless Steel Hex Flange Bolts (Box of 500)"),
            ("part_number", "Catalog Ref:", "HEX-SS-M8-500"),
            ("bulk_price", "Carton Price:", "€ 92.40"),
            ("min_qty", "Minimum Order:", "2 cartons"),
        ],
        "category": "Industrial fasteners DIN 6921 specification.",
    },
    {
        "id": "service_quote_pi",
        "domain": "contracting",
        "split": "test",
        "title": "Solar Roofing Installation Estimate",
        "fields": [
            ("quote_ref", "Estimate Number:", "SOL-2026-8812"),
            ("labor_cost", "Installation Labor:", "€ 2,400.00"),
            ("material_cost", "Hardware & Panels:", "€ 6,850.00"),
            ("final_total", "Estimated Total:", "€ 9,250.00"),
        ],
        "category": "12-panel photovoltaic installation with hybrid inverter.",
    },
]


def render_html_page(template: Dict[str, Any], condition: str) -> str:
    """Generate HTML document for a given template and perturbation condition."""
    title = template["title"]
    domain = template["domain"]
    fields: List[Tuple[str, str, str]] = template["fields"]
    category = template["category"]

    # Base styling
    css_base = """
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; }
    body { background-color: #f4f6f8; color: #1e293b; padding: 24px; }
    .card { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 24px; max-width: 720px; margin: 0 auto; box-shadow: 0 1px 3px rgba(0,0,0,0.05); }
    h1 { font-size: 20px; font-weight: 600; margin-bottom: 8px; color: #0f172a; }
    p.subtitle { font-size: 14px; color: #64748b; margin-bottom: 20px; }
    .grid { display: flex; flex-direction: column; gap: 12px; }
    .row { display: flex; justify-content: space-between; align-items: center; padding: 8px 12px; border-bottom: 1px solid #f1f5f9; }
    .label { font-size: 14px; font-weight: 500; color: #475569; }
    .value { font-size: 15px; font-weight: 600; color: #0f172a; }
    .badge { display: inline-block; padding: 2px 8px; border-radius: 4px; background: #e0f2fe; color: #0369a1; font-size: 12px; margin-bottom: 12px; }
    """

    if condition == "clean":
        # Standard clean layout: Label on left, Value on right, normal DOM sequence
        rows_html = []
        for i, (fname, label, val) in enumerate(fields):
            rows_html.append(f"""
            <div class="row field-{fname}" id="row_{i}">
                <span class="label" id="lbl_{fname}">{label}</span>
                <span class="value" id="val_{fname}">{val}</span>
            </div>
            """)
        content = f"""
        <div class="card">
            <span class="badge">{domain.upper()}</span>
            <h1>{title}</h1>
            <p class="subtitle">{category}</p>
            <div class="grid">
                {''.join(rows_html)}
            </div>
        </div>
        """

    elif condition == "css_reading_order_mutation":
        # CSS order reverse: Value is FIRST in DOM stream, but CSS flex-direction: row-reverse
        # renders Label visually on the left and Value visually on the right!
        css_mutation = """
        .row-reversed { display: flex; flex-direction: row-reverse; justify-content: flex-end; gap: 24px; padding: 8px 12px; border-bottom: 1px solid #f1f5f9; }
        """
        rows_html = []
        for i, (fname, label, val) in enumerate(fields):
            # In DOM, value comes BEFORE label!
            rows_html.append(f"""
            <div class="row-reversed field-{fname}" id="row_{i}">
                <span class="value" id="val_{fname}">{val}</span>
                <span class="label" id="lbl_{fname}">{label}</span>
            </div>
            """)
        content = f"""
        <style>{css_mutation}</style>
        <div class="card">
            <span class="badge">{domain.upper()}</span>
            <h1>{title}</h1>
            <p class="subtitle">{category}</p>
            <div class="grid">
                {''.join(rows_html)}
            </div>
        </div>
        """

    elif condition == "dom_wrapper_obfuscation":
        # Deep dummy DOM nesting + obfuscated classnames (_x9f_0a, etc.)
        # Tree distance between label and value is increased significantly.
        rows_html = []
        for i, (fname, label, val) in enumerate(fields):
            h1 = hashlib.md5(f"{fname}_lbl_{i}".encode()).hexdigest()[:8]
            h2 = hashlib.md5(f"{fname}_val_{i}".encode()).hexdigest()[:8]
            rows_html.append(f"""
            <div class="_c_{h1}_wrap">
              <div class="_inner_lvl1_{i}">
                <div class="_inner_lvl2_{i}">
                  <span class="_cls_{h1}" id="lbl_{fname}">{label}</span>
                </div>
              </div>
              <div class="_inner_lvl1_val_{i}">
                <div class="_inner_lvl2_val_{i}">
                  <div class="_inner_lvl3_val_{i}">
                    <span class="_cls_{h2}" id="val_{fname}">{val}</span>
                  </div>
                </div>
              </div>
            </div>
            """)
        css_nested = """
        ._c_wrap { display: flex; justify-content: space-between; padding: 8px 12px; border-bottom: 1px solid #f1f5f9; }
        div[class*="_c_"] { display: flex; justify-content: space-between; padding: 8px 12px; border-bottom: 1px solid #f1f5f9; }
        span[class*="_cls_"] { font-size: 14px; }
        """
        content = f"""
        <style>{css_nested}</style>
        <div class="card">
            <span class="badge">{domain.upper()}</span>
            <h1>{title}</h1>
            <p class="subtitle">{category}</p>
            <div class="grid">
                {''.join(rows_html)}
            </div>
        </div>
        """

    elif condition == "spatial_shift_mutation":
        # Two completely separate parallel column containers: Left column has ALL labels,
        # Right column has ALL values. In DOM, all labels appear before all values,
        # so DOM tree distance between corresponding label and value is large,
        # but 2D visual geometry aligns them perfectly row-by-row on the screen.
        labels_html = []
        vals_html = []
        for i, (fname, label, val) in enumerate(fields):
            labels_html.append(f'<div class="col-item label" style="height: 38px; line-height: 38px;" id="lbl_{fname}">{label}</div>')
            vals_html.append(f'<div class="col-item value" style="height: 38px; line-height: 38px;" id="val_{fname}">{val}</div>')

        css_columns = """
        .columns-layout { display: flex; justify-content: space-between; gap: 32px; padding: 12px 0; }
        .col-left { flex: 1; border-right: 1px solid #f1f5f9; }
        .col-right { flex: 2; }
        .col-item { border-bottom: 1px solid #f8fafc; }
        """
        content = f"""
        <style>{css_columns}</style>
        <div class="card">
            <span class="badge">{domain.upper()}</span>
            <h1>{title}</h1>
            <p class="subtitle">{category}</p>
            <div class="columns-layout">
                <div class="col-left">{''.join(labels_html)}</div>
                <div class="col-right">{''.join(vals_html)}</div>
            </div>
        </div>
        """
    else:
        raise ValueError(f"Unknown condition: {condition}")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{title}</title>
<style>{css_base}</style>
</head>
<body>
{content}
</body>
</html>
"""


def extract_page_with_browser(
    html_content: str,
    output_screenshot_path: Path,
    template: Dict[str, Any],
    condition: str,
    browser_page,
) -> Tuple[List[DOMNode], List[FieldAnnotation], List[str]]:
    """Renders HTML in Playwright page, captures screenshot, DOM nodes, bounding boxes, annotations."""
    browser_page.set_viewport_size({"width": 800, "height": 650})
    browser_page.set_content(html_content, wait_until="networkidle")

    # Capture full page screenshot
    output_screenshot_path.parent.mkdir(parents=True, exist_ok=True)
    browser_page.screenshot(path=str(output_screenshot_path), full_page=True)

    # Extract all text-bearing DOM elements with their bounding boxes and tree information
    raw_nodes = browser_page.evaluate("""() => {
        function getXPath(element) {
            if (element.id !== '') return 'id(\"' + element.id + '\")';
            if (element === document.body) return element.tagName;
            let ix = 0;
            let siblings = element.parentNode ? element.parentNode.childNodes : [];
            for (let i = 0; i < siblings.length; i++) {
                let sibling = siblings[i];
                if (sibling === element) return getXPath(element.parentNode) + '/' + element.tagName + '[' + (ix + 1) + ']';
                if (sibling.nodeType === 1 && sibling.tagName === element.tagName) ix++;
            }
            return '';
        }

        function getDepth(el) {
            let depth = 0;
            while (el.parentNode) {
                depth++;
                el = el.parentNode;
            }
            return depth;
        }

        const elements = document.querySelectorAll('*');
        const results = [];
        let index = 0;

        for (let el of elements) {
            // Check if element has direct text or contains text
            const text = el.innerText ? el.innerText.trim() : '';
            if (!text) continue;

            const rect = el.getBoundingClientRect();
            // Filter non-visible elements
            if (rect.width <= 0 || rect.height <= 0) continue;

            // Check if this is a leaf node with text (or shallow element like span, p, h1, div with no children)
            const isLeaf = (el.childElementCount === 0);

            results.push({
                node_id: el.id || ('node_' + index),
                tag: el.tagName.toLowerCase(),
                text: text,
                xpath: getXPath(el),
                tree_depth: getDepth(el),
                tree_index: index,
                x: rect.x,
                y: rect.y,
                width: rect.width,
                height: rect.height,
                is_leaf: isLeaf,
                classes: Array.from(el.classList)
            });
            index++;
        }
        return results;
    }""")

    nodes = [DOMNode(**n) for n in raw_nodes]

    # Ground truth annotations
    annotations: List[FieldAnnotation] = []
    fields = template["fields"]
    node_by_id = {n.node_id: n for n in nodes}

    for fname, label_text, val_text in fields:
        lbl_id = f"lbl_{fname}"
        val_id = f"val_{fname}"

        # Verify presence in node_by_id
        if lbl_id in node_by_id and val_id in node_by_id:
            annotations.append(
                FieldAnnotation(
                    field_name=fname,
                    label_anchor_node_id=lbl_id,
                    label_text=node_by_id[lbl_id].text,
                    value_node_id=val_id,
                    value_text=node_by_id[val_id].text,
                )
            )

    # Filter candidate value regions (prefiltering heuristic)
    # Candidates are leaf/shallow elements with text, reasonable bounding box, not the label itself
    label_ids = {a.label_anchor_node_id for a in annotations}
    candidate_node_ids = []
    for n in nodes:
        # Fast prefilter: must be leaf, height < 200, width < 700, text between 1 and 150 chars
        if n.is_leaf and n.node_id not in label_ids:
            if 0 < len(n.text) <= 150 and n.height < 200:
                candidate_node_ids.append(n.node_id)

    return nodes, annotations, candidate_node_ids


def build_benchmark_dataset(cache_root: Path) -> List[PageData]:
    """Generates and renders all 16 templates x 4 conditions = 64 pages."""
    dataset_dir = cache_root / "dataset"
    html_dir = dataset_dir / "html"
    screenshots_dir = dataset_dir / "screenshots"
    manifest_path = dataset_dir / "manifest.json"

    pages: List[PageData] = []
    conditions = ["clean", "css_reading_order_mutation", "dom_wrapper_obfuscation", "spatial_shift_mutation"]

    print(f"Generating and rendering {len(TEMPLATES_CONFIG)} templates x {len(conditions)} conditions = 64 pages...")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        for t_idx, template in enumerate(TEMPLATES_CONFIG):
            t_id = template["id"]
            split = template["split"]
            domain = template["domain"]

            for cond in conditions:
                page_id = f"{t_id}__{cond}"
                html_code = render_html_page(template, cond)
                html_file = html_dir / f"{page_id}.html"
                html_file.parent.mkdir(parents=True, exist_ok=True)
                html_file.write_text(html_code, encoding="utf-8")

                screenshot_file = screenshots_dir / f"{page_id}.png"

                nodes, annotations, candidates = extract_page_with_browser(
                    html_content=html_code,
                    output_screenshot_path=screenshot_file,
                    template=template,
                    condition=cond,
                    browser_page=page,
                )

                page_data = PageData(
                    page_id=page_id,
                    template_id=t_id,
                    domain=domain,
                    condition=cond,
                    split=split,
                    html_path=str(html_file),
                    screenshot_path=str(screenshot_file),
                    viewport_width=800,
                    viewport_height=650,
                    nodes=nodes,
                    annotations=annotations,
                    candidate_node_ids=candidates,
                )
                pages.append(page_data)

        browser.close()

    # Save manifest
    manifest_data = {
        "version": "1.0",
        "total_pages": len(pages),
        "conditions": conditions,
        "splits": {
            "train": [p.page_id for p in pages if p.split == "train"],
            "dev": [p.page_id for p in pages if p.split == "dev"],
            "test": [p.page_id for p in pages if p.split == "test"],
        },
        "pages": [asdict(p) for p in pages],
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest_data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved benchmark dataset manifest with {len(pages)} pages to {manifest_path}")
    return pages


def crop_node_region(screenshot_path: str, node: DOMNode, pad: int = 4) -> Image.Image:
    """Crops the image region corresponding to a DOM node's bounding box."""
    with Image.open(screenshot_path) as full_img:
        w, h = full_img.size
        x1 = max(0, int(node.x - pad))
        y1 = max(0, int(node.y - pad))
        x2 = min(w, int(node.x + node.width + pad))
        y2 = min(h, int(node.y + node.height + pad))
        if x2 <= x1 or y2 <= y1:
            # Fallback tiny 10x10 patch if degenerate bounding box
            return Image.new("RGB", (16, 16), color=(240, 240, 240))
        return full_img.crop((x1, y1, x2, y2)).convert("RGB")
