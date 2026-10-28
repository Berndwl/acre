"""Benchmark dataset generator for H2 v2: Multi-vendor procurement pricing.

Generates 140 structured documents across 5 vendor/template families with varying
target semantics (not always 'per stuk', not always the last line), randomized line
positions, and leak-free temporal support-query episode splits.
"""
from __future__ import annotations

import hashlib
import json
import random
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple


@dataclass
class GoldTarget:
    field_id: str
    quote: str
    start: int
    end: int
    amount: str
    currency: str
    basis: str


@dataclass
class DocumentSample:
    doc_id: str
    vendor_id: str
    tenant_id: str
    domain: str
    target_field: str
    target_basis: str
    text: str
    gold: GoldTarget
    distractors: List[Dict]
    layout_type: str


VENDOR_FAMILIES = {
    "vendor_fastener_pro": {
        "domain": "industrial_hardware",
        "tenant_id": "tenant_hardware_corp",
        "target_field": "unit_price",
        "target_basis": "per stuk",
        "items": [
            ("ACRE Zeskantbout M8x50 RVS", "0.32", "28.50", "100 stuks", "4.50", "6.95", "35.00"),
            ("Borgmoer Din 985 M8 Verzinkt", "0.09", "8.20", "100 stuks", "1.20", "5.95", "10.50"),
            ("Sluitring Carrosserie M10", "0.05", "4.50", "100 stuks", "0.60", "4.95", "6.20"),
            ("Houtschroef Torx 5x60mm RVS", "0.18", "32.00", "200 stuks", "5.00", "6.95", "42.00"),
            ("Draadeind M12 Klasse 8.8 1m", "2.15", "20.50", "10 stuks", "3.00", "8.95", "26.00"),
            ("Blindklinknagel Alu 4.8x16", "0.14", "12.80", "100 stuks", "1.50", "5.95", "16.00"),
            ("Veerring Din 127 M14", "0.11", "9.90", "100 stuks", "1.20", "5.95", "12.50"),
        ]
    },
    "vendor_officetech": {
        "domain": "office_tech_supplies",
        "tenant_id": "tenant_enterprise_it",
        "target_field": "box_price",  # Target is BOX price, NOT piece price!
        "target_basis": "per doos",
        "items": [
            ("ACRE Premium Printpapier A4 80g", "4.95", "23.50", "doos (5 riemen)", "3.00", "5.95", "29.90"),
            ("Toner HP 85A Zwart Compatibel", "39.95", "74.00", "doos (2 stuks)", "8.00", "0.00", "89.00"),
            ("Patchkabel Cat6 RJ45 3m Grijs", "2.80", "24.50", "doos (10 stuks)", "3.50", "4.95", "32.00"),
            ("USB-C Hub 6-in-1 Aluminium", "24.50", "110.00", "doos (5 stuks)", "15.00", "4.95", "145.00"),
            ("Markeerstiften Set 4 Kleuren", "3.20", "28.00", "doos (10 sets)", "4.00", "3.95", "36.00"),
            ("Ordner A4 80mm Zwart Wolken", "2.40", "21.00", "doos (10 stuks)", "2.50", "5.95", "27.00"),
            ("Correctietape 4.2mm x 14m", "1.85", "16.50", "doos (10 stuks)", "2.00", "3.95", "22.00"),
        ]
    },
    "vendor_pallet_freight": {
        "domain": "freight_logistics",
        "tenant_id": "tenant_logistics_hub",
        "target_field": "pallet_rate",  # Target is Pallet rate!
        "target_basis": "per pallet",
        "items": [
            ("Europallet EPAL-1 Gereviseerd", "11.50", "172.50", "pallet (15 stuks)", "20.00", "35.00", "195.00"),
            ("Vouwdoos 600x400x400 Dubbelgolf", "1.85", "185.00", "pallet (100 stuks)", "25.00", "29.00", "220.00"),
            ("Stretchfolie Machinaal 23my Transparant", "42.00", "235.00", "pallet (6 rollen)", "30.00", "39.00", "280.00"),
            ("Luchtkussenfolie 100cm x 100m", "22.50", "120.00", "pallet (6 rollen)", "15.00", "29.00", "150.00"),
            ("Hoekprofiel Massief Karton 2000mm", "0.95", "190.00", "pallet (200 stuks)", "20.00", "35.00", "230.00"),
            ("Omsnoeringsband PP 12mm x 3000m", "38.00", "140.00", "pallet (4 rollen)", "18.00", "29.00", "175.00"),
            ("Export Pallet CP1 1000x1200mm", "14.80", "220.00", "pallet (15 stuks)", "25.00", "39.00", "260.00"),
        ]
    },
    "vendor_facility_clean": {
        "domain": "facility_cleaning",
        "tenant_id": "tenant_facility_ops",
        "target_field": "case_price",  # Target is Case/Karton price!
        "target_basis": "per karton",
        "items": [
            ("Vloerreiniger Neutraal Professioneel 5L", "12.50", "44.00", "karton (4 cans)", "6.00", "7.95", "56.00"),
            ("Handzeep Navulling Antibacterieel 5L", "9.80", "34.50", "karton (4 cans)", "5.00", "7.95", "45.00"),
            ("Microvezeldoeken Blauw 40x40cm", "0.85", "18.00", "karton (24 stuks)", "2.50", "5.95", "24.00"),
            ("Poetsrollen 2-laags Wit 1000 vel", "14.20", "26.00", "karton (2 rollen)", "3.50", "6.95", "33.00"),
            ("Afvalzakken LDPE 120L Zwart 70my", "0.38", "34.00", "karton (100 stuks)", "4.00", "6.95", "42.00"),
            ("Desinfectiespray Oppervlakken 750ml", "4.50", "24.50", "karton (6 flacons)", "3.00", "5.95", "32.00"),
            ("Vaatwasmiddel Vloeibaar Industrieel 10L", "28.00", "52.00", "karton (2 cans)", "7.00", "8.95", "65.00"),
        ]
    },
    "vendor_biolab_diagnostics": {
        "domain": "medical_lab_diagnostics",
        "tenant_id": "tenant_medlab_health",
        "target_field": "kit_price",  # Out-of-distribution / Conflicting domain!
        "target_basis": "per kit",
        "items": [
            ("PCR COVID/Flu Combo Assay 96rxn", "2.10", "195.00", "kit (96 reacties)", "20.00", "14.50", "240.00"),
            ("DNA Isolatie Column Kit 250 preps", "1.45", "340.00", "kit (250 preps)", "35.00", "14.50", "410.00"),
            ("ELISA Troponine I Kwantitatief", "4.20", "380.00", "kit (96 tests)", "40.00", "14.50", "460.00"),
            ("Pipetpunten Filter 20ul Steriel", "0.04", "38.00", "kit (10x96 stuks)", "4.00", "9.50", "48.00"),
            ("Kweekbodem BHI Bouillon 500g", "0.35", "68.00", "kit (500g flacon)", "8.00", "9.50", "82.00"),
            ("Transportmedium Viraal Inactief 3ml", "1.15", "105.00", "kit (100 buizen)", "12.00", "14.50", "130.00"),
            ("Serologische Pipetten 10ml Steriel", "0.18", "85.00", "kit (500 stuks)", "10.00", "9.50", "105.00"),
        ]
    }
}


def build_pricing_document(
    vendor_key: str,
    item_spec: Tuple,
    variation_idx: int,
    seed: int
) -> DocumentSample:
    """Generate a realistic document with randomized price line ordering and exact gold span."""
    rng = random.Random(seed)
    v_info = VENDOR_FAMILIES[vendor_key]
    name, p_unit, p_box, pack_spec, p_disc, p_ship, p_msrp = item_spec

    # Slight deterministic numerical variation across variations
    mult = 1.0 + (variation_idx * 0.04)
    p_unit_val = f"{float(p_unit) * mult:.2f}"
    p_box_val = f"{float(p_box) * mult:.2f}"
    p_disc_val = f"{float(p_disc) * mult:.2f}"
    p_ship_val = f"{float(p_ship):.2f}"
    p_msrp_val = f"{float(p_msrp) * mult:.2f}"

    # Determine gold entity based on vendor family target
    if v_info["target_field"] == "unit_price":
        gold_amount = p_unit_val
        gold_basis = "per stuk"
        gold_label = "Stukprijs"
    elif v_info["target_field"] == "box_price":
        gold_amount = p_box_val
        gold_basis = "per doos"
        gold_label = "Doosprijs"
    elif v_info["target_field"] == "pallet_rate":
        gold_amount = p_box_val
        gold_basis = "per pallet"
        gold_label = "Palletprijs"
    elif v_info["target_field"] == "case_price":
        gold_amount = p_box_val
        gold_basis = "per karton"
        gold_label = "Kartonprijs"
    elif v_info["target_field"] == "kit_price":
        gold_amount = p_box_val
        gold_basis = "per kit"
        gold_label = "Kitprijs"
    else:
        raise ValueError(f"Unknown target field: {v_info['target_field']}")

    # Candidate line templates
    lines = [
        ("msrp", f"Adviesprijs fabrikant: EUR {p_msrp_val} catalogustarief."),
        ("gold", f"{gold_label}: EUR {gold_amount} {gold_basis} netto."),
        ("volume_discount", f"Staffelkorting: EUR {p_disc_val} bij bulkafname."),
        ("shipping_fee", f"Transport en verpakking: EUR {p_ship_val} bezorgkosten."),
    ]
    # Add non-gold competing price line
    if v_info["target_field"] == "unit_price":
        lines.append(("bulk_spec", f"Staffelprijs doos: EUR {p_box_val} per doos ({pack_spec})."))
    else:
        lines.append(("piece_indicative", f"Indicatieve stukprijs: EUR {p_unit_val} per stuk indicatief."))

    # Randomize line order to eliminate positional bias!
    price_lines = list(lines)
    rng.shuffle(price_lines)

    header = f"Factuur / Specificatie: {v_info['domain'].replace('_', ' ').title()}\nArtikel: {name}\n"
    footer = f"\nStatus: Uit voorraad leverbaar binnen 24-48 uur.\nKenmerk: REF-{vendor_key[:4]}-{variation_idx:02d}"
    text = header + "\n".join(text for _, text in price_lines) + footer

    # Locate exact gold span
    needle = f"EUR {gold_amount}"
    start = text.find(needle)
    assert start != -1, f"Gold needle '{needle}' not found in text: {text}"
    end = start + len(needle)

    gold = GoldTarget(
        field_id=v_info["target_field"],
        quote=needle,
        start=start,
        end=end,
        amount=gold_amount,
        currency="EUR",
        basis=gold_basis
    )

    doc_id = f"doc_{vendor_key}_{variation_idx:02d}_{seed:04d}"

    distractor_records = [
        {"kind": tag, "quote": line_text} for tag, line_text in price_lines if tag != "gold"
    ]

    return DocumentSample(
        doc_id=doc_id,
        vendor_id=vendor_key,
        tenant_id=v_info["tenant_id"],
        domain=v_info["domain"],
        target_field=v_info["target_field"],
        target_basis=gold_basis,
        text=text,
        gold=gold,
        distractors=distractor_records,
        layout_type=f"{vendor_key}_layout_v2"
    )


def generate_benchmark_dataset(seed: int = 42) -> List[DocumentSample]:
    """Generate 140 documents across 5 vendor families (28 docs per family)."""
    dataset: List[DocumentSample] = []
    rng = random.Random(seed)

    for v_key, v_info in VENDOR_FAMILIES.items():
        items = v_info["items"]
        for rep in range(4):  # 4 variations x 7 items = 28 docs per vendor = 140 docs total
            for item in items:
                sub_seed = rng.randint(1000, 99999)
                sample = build_pricing_document(v_key, item, rep, sub_seed)
                dataset.append(sample)

    return dataset


@dataclass
class EpisodeV2:
    episode_id: str
    vendor_id: str
    tenant_id: str
    stratum: str
    support_budget: int
    support_docs: List[DocumentSample]
    query_docs: List[DocumentSample]
    noise_type: Optional[str] = None  # None, 'corrupt_1_in_3', 'bad_first_example'


def create_stratified_episodes(
    samples: List[DocumentSample],
    seed: int = 1337
) -> Dict[str, List[EpisodeV2]]:
    """Partition dataset into temporal, leak-free episodes across pre-registered strata."""
    rng = random.Random(seed)
    by_vendor: Dict[str, List[DocumentSample]] = {}
    for s in samples:
        by_vendor.setdefault(s.vendor_id, []).append(s)

    episodes: Dict[str, List[EpisodeV2]] = {
        "train": [],
        "clean_adaptation": [],
        "unseen_vendor": [],
        "corrupted_support": [],
        "bad_first_example": [],
        "conflicting_domain": []
    }

    # Vendors 1-3 for in-domain adaptation & calibration
    in_domain_vendors = ["vendor_fastener_pro", "vendor_officetech", "vendor_facility_clean"]

    for v_key in in_domain_vendors:
        docs = list(by_vendor[v_key])
        # Temporal split: first 10 docs are historical support pool, next 18 docs are queries
        support_pool = docs[:10]
        query_pool = docs[10:]

        # Train calibration episodes
        for ep_i in range(5):
            episodes["train"].append(EpisodeV2(
                episode_id=f"train_{v_key}_ep{ep_i}",
                vendor_id=v_key,
                tenant_id=VENDOR_FAMILIES[v_key]["tenant_id"],
                stratum="train_calibration",
                support_budget=3,
                support_docs=support_pool[:3],
                query_docs=query_pool[ep_i*3 : (ep_i+1)*3]
            ))

        # Stratum 1: Clean Adaptation (K in 0, 1, 3, 5)
        for budget in [0, 1, 3, 5]:
            for ep_i in range(5):
                s_docs = support_pool[:budget] if budget > 0 else []
                q_docs = query_pool[ep_i*3 : (ep_i+1)*3]
                episodes["clean_adaptation"].append(EpisodeV2(
                    episode_id=f"clean_{v_key}_k{budget}_ep{ep_i}",
                    vendor_id=v_key,
                    tenant_id=VENDOR_FAMILIES[v_key]["tenant_id"],
                    stratum="clean_adaptation",
                    support_budget=budget,
                    support_docs=s_docs,
                    query_docs=q_docs
                ))

        # Stratum 3: Corrupted Support (1 in 3 misclick)
        for ep_i in range(5):
            s_docs = support_pool[:3]
            q_docs = query_pool[ep_i*3 : (ep_i+1)*3]
            episodes["corrupted_support"].append(EpisodeV2(
                episode_id=f"corrupt_{v_key}_k3_ep{ep_i}",
                vendor_id=v_key,
                tenant_id=VENDOR_FAMILIES[v_key]["tenant_id"],
                stratum="corrupted_support",
                support_budget=3,
                support_docs=s_docs,
                query_docs=q_docs,
                noise_type="corrupt_1_in_3"
            ))

        # Stratum 4: Bad First Example (K=1 misclick)
        for ep_i in range(5):
            s_docs = support_pool[:1]
            q_docs = query_pool[ep_i*3 : (ep_i+1)*3]
            episodes["bad_first_example"].append(EpisodeV2(
                episode_id=f"badfirst_{v_key}_k1_ep{ep_i}",
                vendor_id=v_key,
                tenant_id=VENDOR_FAMILIES[v_key]["tenant_id"],
                stratum="bad_first_example",
                support_budget=1,
                support_docs=s_docs,
                query_docs=q_docs,
                noise_type="bad_first_example"
            ))

    # Stratum 2: Unseen Vendor Family (Pallet Freight)
    freight_docs = list(by_vendor["vendor_pallet_freight"])
    f_support = freight_docs[:8]
    f_query = freight_docs[8:]
    for budget in [0, 1, 3, 5]:
        for ep_i in range(5):
            s_docs = f_support[:budget] if budget > 0 else []
            q_docs = f_query[ep_i*3 : (ep_i+1)*3]
            episodes["unseen_vendor"].append(EpisodeV2(
                episode_id=f"unseen_freight_k{budget}_ep{ep_i}",
                vendor_id="vendor_pallet_freight",
                tenant_id=VENDOR_FAMILIES["vendor_pallet_freight"]["tenant_id"],
                stratum="unseen_vendor",
                support_budget=budget,
                support_docs=s_docs,
                query_docs=q_docs
            ))

    # Stratum 5: Conflicting Domain Convention (BioLab Diagnostics)
    # Query is BioLab, but support mistakenly drawn from FastenerPro
    biolab_docs = list(by_vendor["vendor_biolab_diagnostics"])
    hw_docs = list(by_vendor["vendor_fastener_pro"])
    for ep_i in range(5):
        episodes["conflicting_domain"].append(EpisodeV2(
            episode_id=f"conflict_biolab_from_hw_ep{ep_i}",
            vendor_id="vendor_biolab_diagnostics",
            tenant_id=VENDOR_FAMILIES["vendor_biolab_diagnostics"]["tenant_id"],
            stratum="conflicting_domain",
            support_budget=5,
            support_docs=hw_docs[:5],
            query_docs=biolab_docs[ep_i*3 : (ep_i+1)*3],
            noise_type="cross_domain_conflict"
        ))

    return episodes
