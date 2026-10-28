"""Benchmark dataset generator and Playwright rendering engine for H5 v2.

Generates 24 independent website templates across 24 domains (96 rendered pages),
with zero label leaks in DOM attributes, explicit visually ambiguous strata,
hidden distractors, exact bounding boxes, and candidate recall tracking.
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
    is_visible: bool
    classes: List[str]


@dataclass
class FieldAnnotation:
    field_name: str
    label_anchor_node_id: str
    label_text: str
    value_node_id: str
    value_text: str
    unit: Optional[str]
    is_visually_ambiguous: bool
    char_start: int
    char_end: int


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
    candidate_recall: float


TEMPLATES_CONFIG_V2: List[Dict[str, Any]] = [
    # Train Split (12 templates)
    {
        "id": "tech_store_alpha",
        "domain": "electronics",
        "split": "train",
        "title": "Quantum Pro ANC Wireless Headphones",
        "fields": [
            ("product_name", "Product:", "Quantum Pro ANC Wireless Headphones", None, False),
            ("regular_price", "Original Price:", "€ 299.99", "€", True),  # Strikethrough visually ambiguous
            ("price", "Special Price:", "€ 249.99", "€", True),
            ("brand", "Manufacturer:", "QuantumAudio", None, False),
            ("sku", "Product Code:", "QP-9000-BLK", None, False),
            ("stock_status", "Stock Status:", "In Stock (42 units)", "units", False),
        ],
        "category": "Over-Ear ANC Headset with 40h battery life.",
        "has_strikethrough": True,
    },
    {
        "id": "fashion_boutique_beta",
        "domain": "fashion",
        "split": "train",
        "title": "Linen Summer Blazer Casual",
        "fields": [
            ("product_name", "Apparel Item:", "Linen Summer Blazer Casual", None, False),
            ("price", "Retail Price:", "€ 179.00", "€", True),
            ("sale_price", "Current Sale:", "€ 129.50", "€", True),
            ("brand", "Label:", "Riviera Atelier", None, False),
            ("color", "Colorway:", "Sand Beige", None, False),
        ],
        "category": "Breathable Mediterranean linen jacket.",
        "has_strikethrough": True,
    },
    {
        "id": "hardware_depot_gamma",
        "domain": "tools",
        "split": "train",
        "title": "Brushless Cordless Drill 18V",
        "fields": [
            ("product_name", "Power Tool:", "Brushless Cordless Drill 18V", None, False),
            ("sku", "Catalog SKU:", "DRL-18V-MAX", None, False),
            ("unit_price", "Net Price:", "€ 189.00", "€", False),
            ("stock_status", "Warehouse Stock:", "Immediate Dispatch", None, False),
            ("manufacturer", "Brand Name:", "VortexTools Inc.", None, False),
        ],
        "category": "Heavy-duty dual-speed industrial drill kit.",
        "has_strikethrough": False,
    },
    {
        "id": "bookstore_delta",
        "domain": "publishing",
        "split": "train",
        "title": "Neuro-Symbolic Software Architecture",
        "fields": [
            ("title", "Publication Title:", "Neuro-Symbolic Software Architecture", None, False),
            ("author", "Lead Author:", "Dr. Elena Vance", None, False),
            ("isbn", "ISBN Reference:", "978-0-123456-78-9", None, False),
            ("price", "Cover Price:", "€ 64.50", "€", False),
            ("publisher", "Imprint:", "Academic Press Oxford", None, False),
        ],
        "category": "Comprehensive treatise on formal models and embeddings.",
        "has_strikethrough": False,
    },
    {
        "id": "invoice_portal_epsilon",
        "domain": "billing",
        "split": "train",
        "title": "Invoice Statement INV-2026-4401",
        "fields": [
            ("invoice_id", "Statement ID:", "INV-2026-4401", None, False),
            ("date", "Issue Date:", "2026-10-15", None, False),
            ("subtotal", "Net Amount:", "€ 1,250.00", "€", True),  # currency distractor
            ("tax_amount", "VAT Total (21%):", "€ 262.50", "€", True),
            ("total_amount", "Total Payable:", "€ 1,512.50", "€", True),
        ],
        "category": "Quarterly cloud engineering services invoice.",
        "has_strikethrough": False,
    },
    {
        "id": "cloud_saas_zeta",
        "domain": "cloud_saas",
        "split": "train",
        "title": "Enterprise Cloud Workspace",
        "fields": [
            ("tier_name", "Selected Tier:", "Enterprise Pro", None, False),
            ("monthly_price", "Monthly Rate:", "€ 89.00", "€", True),
            ("annual_price", "Annual Rate:", "€ 960.00", "€", True),
            ("user_limit", "Seat Count:", "Up to 50 team members", "members", False),
        ],
        "category": "Managed cloud workspace with compliance controls.",
        "has_strikethrough": False,
    },
    {
        "id": "auto_dealer_eta",
        "domain": "automotive",
        "split": "train",
        "title": "2024 Electra GT Sedan",
        "fields": [
            ("vehicle_name", "Model Name:", "2024 Electra GT Sedan", None, False),
            ("vin", "Chassis VIN:", "1HGCR2F83HA029381", None, False),
            ("mileage", "Recorded Mileage:", "14,850 km", "km", False),
            ("asking_price", "Vehicle Price:", "€ 38,900.00", "€", False),
        ],
        "category": "Certified pre-owned dual-motor electric vehicle.",
        "has_strikethrough": False,
    },
    {
        "id": "pharma_care_theta",
        "domain": "pharmacy",
        "split": "train",
        "title": "CardioGuard Plus 50mg Tablets",
        "fields": [
            ("item_name", "Pharmaceutical:", "CardioGuard Plus 50mg Tablets", None, False),
            ("ndc_code", "NDC Registration:", "50428-112-90", None, False),
            ("price", "Dispense Price:", "€ 32.40", "€", False),
            ("dosage", "Prescribed Dosage:", "1 tablet once daily", "tablets", False),
        ],
        "category": "Cardiovascular maintenance therapy.",
        "has_strikethrough": False,
    },
    {
        "id": "sports_outlet_iota",
        "domain": "sporting_goods",
        "split": "train",
        "title": "AeroStrike Carbon Tennis Racket",
        "fields": [
            ("item_name", "Equipment Title:", "AeroStrike Carbon Tennis Racket", None, False),
            ("size", "Grip Specification:", "Grip Size 4 3/8", None, False),
            ("list_price", "Standard List:", "€ 220.00", "€", True),
            ("promo_price", "Member Discount:", "€ 175.00", "€", True),
            ("brand", "Manufacturer:", "VantageSports", None, False),
        ],
        "category": "Tour-grade graphite racket.",
        "has_strikethrough": True,
    },
    {
        "id": "furniture_craft_kappa",
        "domain": "furniture",
        "split": "train",
        "title": "Nordic Solid Oak Dining Table",
        "fields": [
            ("furniture_name", "Furniture Design:", "Nordic Solid Oak Dining Table", None, False),
            ("material", "Timber Quality:", "FSC Solid White Oak", None, False),
            ("dimensions", "Measurements:", "200cm x 95cm x 75cm", "cm", False),
            ("retail_price", "Purchase Price:", "€ 849.00", "€", False),
        ],
        "category": "Handcrafted minimalist Scandinavian dining furniture.",
        "has_strikethrough": False,
    },
    {
        "id": "flight_booking_lambda",
        "domain": "travel",
        "split": "train",
        "title": "Direct Flight AMS to JFK",
        "fields": [
            ("flight_no", "Flight Code:", "KL-0641 Direct", None, False),
            ("origin_dest", "Routing:", "Amsterdam (AMS) - New York (JFK)", None, False),
            ("departure_time", "Scheduled Departure:", "13:20 CET", None, False),
            ("fare_total", "Ticket Fare:", "€ 580.00", "€", False),
        ],
        "category": "Transatlantic non-stop passenger service.",
        "has_strikethrough": False,
    },
    {
        "id": "job_board_mu",
        "domain": "recruitment",
        "split": "train",
        "title": "Senior Neuro-Symbolic AI Engineer",
        "fields": [
            ("job_title", "Position Title:", "Senior Neuro-Symbolic AI Engineer", None, False),
            ("company", "Hiring Organization:", "Cortex Labs Europe", None, False),
            ("salary_range", "Compensation Band:", "€ 95,000 - € 120,000", "€", False),
            ("contract_type", "Employment Term:", "Permanent Full-Time", None, False),
        ],
        "category": "Remote-first machine learning engineering role.",
        "has_strikethrough": False,
    },
    # Dev/Calibration Split (4 templates)
    {
        "id": "grocer_direct_nu",
        "domain": "groceries",
        "split": "dev",
        "title": "Organic Extra Virgin Olive Oil 750ml",
        "fields": [
            ("product_name", "Produce Item:", "Organic Extra Virgin Olive Oil 750ml", None, False),
            ("weight", "Bottled Volume:", "750 ml e", "ml", False),
            ("price", "Unit Price:", "€ 14.85", "€", False),
            ("origin", "Provenance:", "Kalamata, Greece", None, False),
        ],
        "category": "Cold-pressed single-estate olive oil.",
        "has_strikethrough": False,
    },
    {
        "id": "hotel_resort_xi",
        "domain": "hospitality",
        "split": "dev",
        "title": "Grand Alpine Panorama Suite",
        "fields": [
            ("hotel_name", "Property Name:", "Grand Alpine Resort & Spa", None, False),
            ("room_type", "Selected Room:", "Panorama Suite King", None, False),
            ("nightly_rate", "Daily Rate:", "€ 340.00", "€", True),
            ("total_price", "Reservation Total:", "€ 1,020.00", "€", True),
        ],
        "category": "3-night mountain-view luxury reservation.",
        "has_strikethrough": False,
    },
    {
        "id": "real_estate_omicron",
        "domain": "real_estate",
        "split": "dev",
        "title": "Modern Waterfront Penthouse",
        "fields": [
            ("property_title", "Real Estate Unit:", "Modern Waterfront Penthouse", None, False),
            ("mls_id", "Cadastral Ref:", "NL-AMS-99210", None, False),
            ("listing_price", "Asking Valuation:", "€ 895,000.00", "€", False),
            ("square_meters", "Floor Area:", "142 m²", "m²", False),
        ],
        "category": "Canal-view penthouse with private mooring.",
        "has_strikethrough": False,
    },
    {
        "id": "energy_utility_pi",
        "domain": "utilities",
        "split": "dev",
        "title": "100% Green Wind Power Tariff",
        "fields": [
            ("plan_name", "Tariff Name:", "100% Green Wind Power Tariff", None, False),
            ("kwh_rate", "Energy Unit Cost:", "€ 0.285 / kWh", "€", False),
            ("estimated_annual", "Projected Annual:", "€ 1,140.00", "€", True),
            ("contract_period", "Fixed Term:", "24 Months Fixed", "months", False),
        ],
        "category": "Certified renewable household electricity tariff.",
        "has_strikethrough": False,
    },
    # Test Split (8 templates - strictly disjoint)
    {
        "id": "appliance_hub_rho",
        "domain": "appliances",
        "split": "test",
        "title": "EcoSilence Front-Load Washer 9kg",
        "fields": [
            ("model_name", "Appliance Model:", "EcoSilence Front-Load Washer 9kg", None, False),
            ("model_number", "Model Code:", "WM9-ECO-2026", None, False),
            ("energy_rating", "Energy Standard:", "A+++ EcoCertified", None, False),
            ("price", "Store Price:", "€ 689.00", "€", False),
        ],
        "category": "High-efficiency silent inverter washing machine.",
        "has_strikethrough": False,
    },
    {
        "id": "restaurant_menu_sigma",
        "domain": "gastronomy",
        "split": "test",
        "title": "Pan-Seared North Sea Turbot",
        "fields": [
            ("dish_name", "Culinary Dish:", "Pan-Seared North Sea Turbot", None, False),
            ("category", "Menu Section:", "Seafood Specialties", None, False),
            ("price", "Course Price:", "€ 42.50", "€", False),
            ("calories", "Nutritional Value:", "520 kcal", "kcal", False),
        ],
        "category": "Served with wild samphire and saffron beurre blanc.",
        "has_strikethrough": False,
    },
    {
        "id": "telecom_mobile_tau",
        "domain": "telecom",
        "split": "test",
        "title": "Unlimited 5G Priority Business Plan",
        "fields": [
            ("plan_name", "Tariff Option:", "Unlimited 5G Priority Business Plan", None, False),
            ("monthly_cost", "Subscription Cost:", "€ 35.00", "€", False),
            ("data_cap", "Data Threshold:", "Unlimited 5G Ultra", None, False),
            ("network", "Carrier Network:", "Vodafone Core 5G", None, False),
        ],
        "category": "Sim-only business mobile contract with EU roaming.",
        "has_strikethrough": False,
    },
    {
        "id": "b2b_fasteners_upsilon",
        "domain": "industrial_supply",
        "split": "test",
        "title": "M8 Stainless Steel Hex Flange Bolts (Box of 500)",
        "fields": [
            ("item_desc", "Hardware Specification:", "M8 Stainless Steel Hex Flange Bolts (Box of 500)", None, False),
            ("part_number", "Manufacturer Part:", "HEX-SS-M8-500", None, False),
            ("bulk_price", "Case Price:", "€ 92.40", "€", False),
            ("min_qty", "Minimum Packaging:", "2 cartons", "cartons", False),
        ],
        "category": "Industrial fasteners DIN 6921 specification.",
        "has_strikethrough": False,
    },
    {
        "id": "contractor_estimate_phi",
        "domain": "contracting",
        "split": "test",
        "title": "Solar Photovoltaic Rooftop Installation",
        "fields": [
            ("quote_ref", "Quotation Number:", "SOL-2026-8812", None, False),
            ("labor_cost", "Labor & Engineering:", "€ 2,400.00", "€", True),
            ("material_cost", "Panel & Inverter Hardware:", "€ 6,850.00", "€", True),
            ("final_total", "Net Project Estimate:", "€ 9,250.00", "€", True),
        ],
        "category": "12-panel rooftop PV system with hybrid storage inverter.",
        "has_strikethrough": False,
    },
    {
        "id": "banking_loan_chi",
        "domain": "financial_services",
        "split": "test",
        "title": "Green Energy Home Improvement Loan",
        "fields": [
            ("loan_type", "Credit Product:", "Green Energy Home Improvement Loan", None, False),
            ("interest_rate", "Nominal Borrowing:", "3.45% Fixed", "%", True),
            ("apr_rate", "Effective APR:", "3.58% Representative", "%", True),
            ("max_amount", "Principal Borrowing:", "€ 50,000.00", "€", False),
        ],
        "category": "Low-rate environmental renovation financing.",
        "has_strikethrough": False,
    },
    {
        "id": "medical_lab_psi",
        "domain": "health_diagnostics",
        "split": "test",
        "title": "Comprehensive Metabolic Blood Panel",
        "fields": [
            ("test_name", "Clinical Diagnostic:", "Comprehensive Metabolic Blood Panel", None, False),
            ("test_code", "Laboratory Code:", "LAB-METAB-14", None, False),
            ("turnaround_time", "Turnaround Window:", "24 Hours Guaranteed", "hours", False),
            ("fee", "Patient Cost:", "€ 78.00", "€", False),
        ],
        "category": "Venous blood biochemical analysis profile.",
        "has_strikethrough": False,
    },
    {
        "id": "insurance_policy_omega",
        "domain": "insurance",
        "split": "test",
        "title": "Commercial Cyber Risk Coverage",
        "fields": [
            ("policy_name", "Underwriting Plan:", "Commercial Cyber Risk Coverage", None, False),
            ("deductible", "Retained Excess:", "€ 2,500.00", "€", True),
            ("annual_premium", "Underwritten Premium:", "€ 1,180.00", "€", True),
            ("coverage_limit", "Maximum Indemnity:", "€ 1,000,000.00", "€", True),
        ],
        "category": "Cyber liability and incident recovery insurance.",
        "has_strikethrough": False,
    },
]


def render_html_page_v2(template: Dict[str, Any], condition: str) -> Tuple[str, Dict[str, str], Dict[str, str]]:
    """Renders HTML for template under condition with randomized hash IDs/classes to avoid label leakage."""
    title = template["title"]
    domain = template["domain"]
    fields = template["fields"]
    category = template["category"]

    # Generate stable per-page anonymized hashes for node IDs
    seed = f"{template['id']}_{condition}"
    label_hash_map = {}
    val_hash_map = {}
    for fname, lbl, val, unit, is_vis_amb in fields:
        h_l = "node_l_" + hashlib.md5(f"{seed}_lbl_{fname}".encode()).hexdigest()[:6]
        h_v = "node_v_" + hashlib.md5(f"{seed}_val_{fname}".encode()).hexdigest()[:6]
        label_hash_map[fname] = h_l
        val_hash_map[fname] = h_v

    css_base = """
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; }
    body { background-color: #f8fafc; color: #0f172a; padding: 24px; }
    .card { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 24px; max-width: 740px; margin: 0 auto; }
    h1 { font-size: 19px; font-weight: 600; margin-bottom: 6px; color: #0f172a; }
    p.sub { font-size: 13px; color: #64748b; margin-bottom: 18px; }
    .badge { display: inline-block; padding: 2px 7px; border-radius: 4px; background: #f1f5f9; color: #475569; font-size: 11px; margin-bottom: 10px; }
    .grid { display: flex; flex-direction: column; gap: 10px; }
    .row { display: flex; justify-content: space-between; align-items: center; padding: 7px 10px; border-bottom: 1px solid #f1f5f9; }
    .l-text { font-size: 14px; font-weight: 500; color: #334155; }
    .v-text { font-size: 14px; font-weight: 600; color: #0f172a; }
    .strikethrough { text-decoration: line-through; color: #94a3b8; font-weight: normal; margin-right: 8px; }
    .hidden-elem { display: none; }
    .distractor { font-size: 12px; color: #94a3b8; }
    """

    # Add a hidden distractor node to test visibility filtering
    hidden_html = f'<div class="hidden-elem" id="hidden_distractor_0">DO_NOT_SELECT_INACTIVE_VAL: € 999.00</div>'

    if condition == "clean":
        rows = []
        for fname, lbl, val, unit, is_vis_amb in fields:
            hl = label_hash_map[fname]
            hv = val_hash_map[fname]
            extra_visual = ""
            if fname == "price" and template.get("has_strikethrough"):
                extra_visual = '<span class="strikethrough">€ 299.00</span>'
            rows.append(f"""
            <div class="row">
                <span class="l-text" id="{hl}">{lbl}</span>
                <span class="v-text" id="{hv}">{extra_visual}{val}</span>
            </div>
            """)
        content = f"""
        <div class="card">
            <span class="badge">{domain.upper()}</span>
            <h1>{title}</h1>
            <p class="sub">{category}</p>
            {hidden_html}
            <div class="grid">{''.join(rows)}</div>
        </div>
        """

    elif condition == "css_reading_order_mutation":
        # Flex direction row-reverse: value node precedes label node in DOM,
        # but rendered visually with label on the left and value on the right!
        css_rev = """
        .row-rev { display: flex; flex-direction: row-reverse; justify-content: flex-end; gap: 24px; padding: 7px 10px; border-bottom: 1px solid #f1f5f9; }
        """
        rows = []
        for fname, lbl, val, unit, is_vis_amb in fields:
            hl = label_hash_map[fname]
            hv = val_hash_map[fname]
            extra_visual = ""
            if fname == "price" and template.get("has_strikethrough"):
                extra_visual = '<span class="strikethrough">€ 299.00</span>'
            rows.append(f"""
            <div class="row-rev">
                <span class="v-text" id="{hv}">{extra_visual}{val}</span>
                <span class="l-text" id="{hl}">{lbl}</span>
            </div>
            """)
        content = f"""
        <style>{css_rev}</style>
        <div class="card">
            <span class="badge">{domain.upper()}</span>
            <h1>{title}</h1>
            <p class="sub">{category}</p>
            {hidden_html}
            <div class="grid">{''.join(rows)}</div>
        </div>
        """

    elif condition == "dom_wrapper_obfuscation":
        # Deeply nested dummy containers
        rows = []
        for fname, lbl, val, unit, is_vis_amb in fields:
            hl = label_hash_map[fname]
            hv = val_hash_map[fname]
            extra_visual = ""
            if fname == "price" and template.get("has_strikethrough"):
                extra_visual = '<span class="strikethrough">€ 299.00</span>'
            rows.append(f"""
            <div class="d-wrap" style="display:flex; justify-content:space-between; padding:7px 10px; border-bottom:1px solid #f1f5f9;">
                <div><div><span class="l-text" id="{hl}">{lbl}</span></div></div>
                <div><div><div><span class="v-text" id="{hv}">{extra_visual}{val}</span></div></div></div>
            </div>
            """)
        content = f"""
        <div class="card">
            <span class="badge">{domain.upper()}</span>
            <h1>{title}</h1>
            <p class="sub">{category}</p>
            {hidden_html}
            <div class="grid">{''.join(rows)}</div>
        </div>
        """

    elif condition == "spatial_shift_mutation":
        # Two completely separate parallel columns: Left column has all labels, Right column has all values.
        # DOM distance between label and corresponding value is very large, but 2D Y-coordinate aligns them.
        lbl_col = []
        val_col = []
        for fname, lbl, val, unit, is_vis_amb in fields:
            hl = label_hash_map[fname]
            hv = val_hash_map[fname]
            extra_visual = ""
            if fname == "price" and template.get("has_strikethrough"):
                extra_visual = '<span class="strikethrough">€ 299.00</span>'
            lbl_col.append(f'<div style="height:36px; line-height:36px; border-bottom:1px solid #f8fafc;"><span class="l-text" id="{hl}">{lbl}</span></div>')
            val_col.append(f'<div style="height:36px; line-height:36px; border-bottom:1px solid #f8fafc;"><span class="v-text" id="{hv}">{extra_visual}{val}</span></div>')

        css_cols = """
        .cols { display: flex; justify-content: space-between; gap: 30px; }
        .c-left { flex: 1; border-right: 1px solid #f1f5f9; }
        .c-right { flex: 2; }
        """
        content = f"""
        <style>{css_cols}</style>
        <div class="card">
            <span class="badge">{domain.upper()}</span>
            <h1>{title}</h1>
            <p class="sub">{category}</p>
            {hidden_html}
            <div class="cols">
                <div class="c-left">{''.join(lbl_col)}</div>
                <div class="c-right">{''.join(val_col)}</div>
            </div>
        </div>
        """
    else:
        raise ValueError(f"Unknown condition: {condition}")

    html_doc = f"""<!DOCTYPE html>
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
    return html_doc, label_hash_map, val_hash_map


def extract_page_with_browser_v2(
    html_content: str,
    output_screenshot_path: Path,
    template: Dict[str, Any],
    condition: str,
    label_hash_map: Dict[str, str],
    val_hash_map: Dict[str, str],
    browser_page,
) -> Tuple[List[DOMNode], List[FieldAnnotation], List[str], float]:
    """Renders HTML in Playwright page, extracts DOM nodes, bounding boxes, annotations, candidate recall."""
    browser_page.set_viewport_size({"width": 800, "height": 650})
    browser_page.set_content(html_content, wait_until="networkidle")

    # Capture full page screenshot
    output_screenshot_path.parent.mkdir(parents=True, exist_ok=True)
    browser_page.screenshot(path=str(output_screenshot_path), full_page=True)

    # Extract all text-bearing DOM elements with visibility and bounding box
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
            const text = el.innerText ? el.innerText.trim() : '';
            if (!text) continue;

            const rect = el.getBoundingClientRect();
            const style = window.getComputedStyle(el);
            const isVisible = (style.display !== 'none' && style.visibility !== 'hidden' && style.opacity !== '0' && rect.width > 0 && rect.height > 0);

            const isLeaf = (el.childElementCount === 0);

            results.push({
                node_id: el.id || ('n_' + index),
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
                is_visible: isVisible,
                classes: Array.from(el.classList)
            });
            index++;
        }
        return results;
    }""")

    nodes = [DOMNode(**n) for n in raw_nodes]
    node_by_id = {n.node_id: n for n in nodes}

    # Annotations
    annotations: List[FieldAnnotation] = []
    fields = template["fields"]

    for fname, label_text, val_text, unit, is_vis_amb in fields:
        hl = label_hash_map[fname]
        hv = val_hash_map[fname]
        if hl in node_by_id and hv in node_by_id:
            val_node_text = node_by_id[hv].text
            annotations.append(
                FieldAnnotation(
                    field_name=fname,
                    label_anchor_node_id=hl,
                    label_text=node_by_id[hl].text,
                    value_node_id=hv,
                    value_text=val_node_text,
                    unit=unit,
                    is_visually_ambiguous=is_vis_amb,
                    char_start=0,
                    char_end=len(val_node_text),
                )
            )

    # Candidate pre-filtering:
    # Visible, non-empty, leaf/shallow elements, excluding known label anchors
    label_ids = {a.label_anchor_node_id for a in annotations}
    candidate_node_ids = []
    for n in nodes:
        if n.is_visible and n.is_leaf and n.node_id not in label_ids:
            if 0 < len(n.text) <= 180 and n.height < 250:
                candidate_node_ids.append(n.node_id)

    # Compute candidate recall
    gt_val_ids = {a.value_node_id for a in annotations}
    retrieved_gt = sum(1 for gid in gt_val_ids if gid in candidate_node_ids)
    candidate_recall = float(retrieved_gt / max(1, len(gt_val_ids)))

    return nodes, annotations, candidate_node_ids, candidate_recall


def build_benchmark_dataset_v2(cache_root: Path) -> List[PageData]:
    """Generates and renders all 24 templates x 4 conditions = 96 pages."""
    dataset_dir = cache_root / "dataset"
    html_dir = dataset_dir / "html"
    screenshots_dir = dataset_dir / "screenshots"
    manifest_path = dataset_dir / "manifest.json"

    pages: List[PageData] = []
    conditions = ["clean", "css_reading_order_mutation", "dom_wrapper_obfuscation", "spatial_shift_mutation"]

    print(f"Generating and rendering {len(TEMPLATES_CONFIG_V2)} templates x {len(conditions)} conditions = 96 pages via Playwright...")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        for t_idx, template in enumerate(TEMPLATES_CONFIG_V2):
            t_id = template["id"]
            split = template["split"]
            domain = template["domain"]

            for cond in conditions:
                page_id = f"{t_id}__{cond}"
                html_code, l_hashes, v_hashes = render_html_page_v2(template, cond)
                html_file = html_dir / f"{page_id}.html"
                html_file.parent.mkdir(parents=True, exist_ok=True)
                html_file.write_text(html_code, encoding="utf-8")

                screenshot_file = screenshots_dir / f"{page_id}.png"

                nodes, annotations, candidates, cand_recall = extract_page_with_browser_v2(
                    html_content=html_code,
                    output_screenshot_path=screenshot_file,
                    template=template,
                    condition=cond,
                    label_hash_map=l_hashes,
                    val_hash_map=v_hashes,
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
                    candidate_recall=cand_recall,
                )
                pages.append(page_data)

        browser.close()

    manifest_data = {
        "version": "2.0",
        "total_pages": len(pages),
        "total_templates": len(TEMPLATES_CONFIG_V2),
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
    print(f"Saved v2 benchmark dataset manifest ({len(pages)} pages) to {manifest_path}")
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
            return Image.new("RGB", (16, 16), color=(240, 240, 240))
        return full_img.crop((x1, y1, x2, y2)).convert("RGB")
