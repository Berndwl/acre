"""Multi-vendor procurement and invoice benchmark dataset for candidate reranking.

Defines 120 structured documents across 4 distinct domains/templates:
- Vendor A (Fasteners / Industrial Hardware)
- Vendor B (Tech & Office Supplies)
- Vendor C (Freight Logistics & Packaging)
- Vendor D (Medical & Lab Consumables - Out-of-Distribution / Inverted)

Each document contains multiple competing price entities (unit price, box price,
discount, shipping charge, MSRP/catalog price) with exact ground truth offsets,
verbatim text, and normalized unit basis.
"""
from __future__ import annotations

import hashlib
import json
import random
from dataclasses import asdict, dataclass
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
    text: str
    gold: GoldTarget
    competing_spans: List[Dict]
    layout_type: str


# Templates per vendor domain
VENDORS = {
    "vendor_hardware": {
        "domain": "industrial_fasteners",
        "tenant_id": "tenant_hardware_corp",
        "items": [
            ("ACRE Bouten M8x40 RVS A2", "0.28", "24.95", "100 stuks", "4.50", "6.95", "32.00"),
            ("Zeskantmoer M8 Verzinkt", "0.08", "7.50", "100 stuks", "1.20", "5.95", "9.80"),
            ("Sluitring Din 125 Staal", "0.04", "3.60", "100 stuks", "0.50", "4.95", "5.20"),
            ("Houtschroef Torx 4x50mm", "0.12", "19.90", "200 stuks", "3.00", "5.95", "25.00"),
            ("Draadeind M10 Klasse 8.8", "1.45", "14.50", "10 stuks", "2.00", "7.95", "18.50"),
            ("Blindklinknagel 4.8x12mm", "0.15", "13.50", "100 stuks", "1.80", "5.95", "16.80"),
            ("Veerring M12 Verzinkt", "0.09", "8.10", "100 stuks", "1.10", "4.95", "10.50"),
            ("Borgmoer Din 985 M6", "0.07", "6.30", "100 stuks", "0.90", "4.95", "8.20"),
            ("Metaalschroef Din 7985 M4", "0.06", "5.40", "100 stuks", "0.75", "4.95", "7.00"),
            ("Rondsel Heavy Duty M16", "2.10", "21.00", "10 stuks", "3.50", "8.95", "28.00"),
        ],
        "render": lambda name, p_unit, p_box, box_spec, p_disc, p_ship, p_msrp: (
            f"Catalogus: FastenerPro Industrial\n"
            f"Artikel: {name}\n"
            f"Adviesprijs fabrikant: EUR {p_msrp} cataloguswaarde.\n"
            f"Staffelprijs doos: EUR {p_box} per doos ({box_spec}).\n"
            f"Staffelkorting: EUR {p_disc} bij bestelling vanaf 5 eenheden.\n"
            f"Standaard verzendkosten: EUR {p_ship} per zending.\n"
            f"Stukprijs: EUR {p_unit} per stuk excl. btw.\n"
            f"Status: Ruim op voorraad in magazijn Rotterdam."
        )
    },
    "vendor_office": {
        "domain": "office_and_tech",
        "tenant_id": "tenant_enterprise_it",
        "items": [
            ("ACRE Cat6 Patchkabel 2m RJ45", "2.40", "21.50", "10 stuks", "2.50", "4.95", "29.90"),
            ("Toner HP LaserJet 85A Zwart", "44.50", "84.00", "2 stuks", "10.00", "0.00", "99.00"),
            ("Printpapier A4 80g Wit", "4.80", "22.50", "doos (5 riemen)", "3.50", "5.95", "27.50"),
            ("USB-C Oplaadkabel Gevlochten 1.8m", "3.95", "35.00", "10 stuks", "5.00", "3.95", "45.00"),
            ("Markeerstift Geel Navulbaar", "0.95", "8.50", "10 stuks", "1.00", "3.95", "11.90"),
            ("Permanent Marker Zwart Fijn", "1.15", "10.50", "10 stuks", "1.50", "3.95", "14.00"),
            ("Nietjes 24/6 Koperverzinkt", "0.85", "7.50", "10 pakjes", "0.80", "3.95", "9.50"),
            ("Correctietape 5mm x 12m", "1.65", "14.90", "10 stuks", "2.00", "3.95", "18.90"),
            ("Post-it Zelfklevend Geel 76x76", "1.25", "19.90", "16 blokken", "2.20", "3.95", "24.90"),
            ("Ordner A4 75mm Zwart Karton", "2.85", "25.00", "10 stuks", "3.00", "5.95", "32.00"),
        ],
        "render": lambda name, p_unit, p_box, box_spec, p_disc, p_ship, p_msrp: (
            f"IT & Office Direct - Product specificatie\n"
            f"Omschrijving: {name}\n"
            f"Basistarief adviesprijs: EUR {p_msrp} totaal.\n"
            f"Doosverpakking prijs: EUR {p_box} per doos ({box_spec}).\n"
            f"Kortingsbedrag: EUR {p_disc} volumevoordeel.\n"
            f"Pakketbezorging: EUR {p_ship} bezorgkosten.\n"
            f"Effectieve stukprijs: EUR {p_unit} per stuk netto.\n"
            f"Garantie: 24 maanden standaard fabrieksgarantie."
        )
    },
    "vendor_freight": {
        "domain": "freight_logistics",
        "tenant_id": "tenant_logistics_hub",
        "items": [
            ("Europallet EPAL-1 Hout Gebruikt", "11.50", "165.00", "stapel (15 stuks)", "15.00", "29.00", "180.00"),
            ("Vouwdoos Enkelgolf 400x300x200", "0.72", "16.50", "bundel (25 stuks)", "2.00", "8.50", "21.00"),
            ("Stretchfolie Transparant 50cm 20my", "8.90", "49.00", "doos (6 rollen)", "5.50", "7.95", "58.00"),
            ("Luchtkussenfolie 50cm x 100m", "14.25", "26.00", "rol (2 stuks)", "3.00", "8.50", "32.00"),
            ("PP Verpakkingstape 50mm Bruin", "1.35", "44.00", "doos (36 rollen)", "4.00", "6.95", "52.00"),
            ("Hoekprofiel Karton 1200mm", "0.55", "24.00", "bundel (50 stuks)", "3.00", "12.50", "29.00"),
            ("Gripzakjes 100x150mm Transparant", "0.03", "27.00", "doos (1000 stuks)", "3.00", "4.95", "35.00"),
            ("Documententasjes A6 'Packing List'", "0.05", "45.00", "doos (1000 stuks)", "5.00", "4.95", "55.00"),
            ("Spanband met Ratel 5m 1000daN", "4.95", "42.00", "doos (10 stuks)", "4.50", "7.50", "49.90"),
            ("Dms Sealapparaat Handbediend 30cm", "38.00", "72.00", "set (2 stuks)", "8.00", "9.50", "85.00"),
        ],
        "render": lambda name, p_unit, p_box, box_spec, p_disc, p_ship, p_msrp: (
            f"LogiPack Distributie Factuurdetails\n"
            f"Vrachtartikel: {name}\n"
            f"Lijstprijs catalogus: EUR {p_msrp} lijsttarief.\n"
            f"Verpakkingsstaffel: EUR {p_box} per verpakking ({box_spec}).\n"
            f"Staffelkorting: EUR {p_disc} bij afname volle pallet.\n"
            f"Vrachttoeslag: EUR {p_ship} transportkosten.\n"
            f"Stuksprijs gecalculeerd: EUR {p_unit} per stuk basis.\n"
            f"Levertijd: 24-48 uur na orderbevestiging."
        )
    },
    "vendor_lab_conflicting": {
        "domain": "medical_lab_supplies",
        "tenant_id": "tenant_medlab_health",
        # Inverted / Conflicting convention: primary quotation is per pack; piece price is sub-cent
        "items": [
            ("Petrischaal 90mm Steriel Drievoudig", "0.18", "85.00", "karton (500 st)", "8.00", "12.00", "98.00"),
            ("Pipetpunt 200ul Universeel Geel", "0.02", "18.50", "rek (1000 st)", "2.00", "6.50", "22.00"),
            ("Microcentrifugebuis 1.5ml PP", "0.03", "14.00", "zak (500 st)", "1.50", "6.50", "17.00"),
            ("Handschoenen Nitril Poedervrij Blauw M", "0.09", "8.90", "dispenser (100 st)", "1.00", "5.95", "11.50"),
            ("Reageerbuis Glas 16x160mm Neutraal", "0.35", "32.00", "doos (100 st)", "3.50", "7.50", "39.00"),
            ("Inoculatieoog 10ul Steriel Blauw", "0.05", "45.00", "doos (1000 st)", "5.00", "6.50", "54.00"),
            ("Wegeronde Bakjes Aluminium 57mm", "0.11", "10.50", "doos (100 st)", "1.00", "5.95", "13.00"),
            ("Glaasjes Dekglas 24x50mm Nr 1", "0.04", "38.00", "pak (1000 st)", "4.00", "6.50", "46.00"),
            ("Filtreerpapier Rond 125mm Wit", "0.08", "7.80", "doos (100 st)", "0.80", "5.95", "9.50"),
            ("Kweekbuis Stop Cellulose 16mm", "0.07", "65.00", "zak (1000 st)", "6.00", "6.50", "78.00"),
        ],
        "render": lambda name, p_unit, p_box, box_spec, p_disc, p_ship, p_msrp: (
            f"BioLab Medical Specimen Portal\n"
            f"Reagens/Verbruiksartikel: {name}\n"
            f"Catalogusreferentie: EUR {p_msrp} standaardtarief.\n"
            f"Kartonverpakking: EUR {p_box} per verpakking ({box_spec}).\n"
            f"Consortia-reductie: EUR {p_disc} instellingskorting.\n"
            f"Koeltransport toeslag: EUR {p_ship} express transport.\n"
            f"Stukprijs indicatief: EUR {p_unit} per stuk excl. btw.\n"
            f"Certificering: CE-IVD conformiteit."
        )
    }
}


def generate_benchmark_dataset(seed: int = 42) -> List[DocumentSample]:
    """Generate 120 deterministic documents across the 4 vendor domains."""
    rng = random.Random(seed)
    samples: List[DocumentSample] = []
    
    doc_counter = 0
    # Generate 30 docs per vendor (total 120 docs)
    for v_id, v_data in VENDORS.items():
        items = v_data["items"]
        renderer = v_data["render"]
        for rep in range(3):  # 3 variations per item = 30 docs
            for item in items:
                name, p_unit, p_box, box_spec, p_disc, p_ship, p_msrp = item
                if rep > 0:
                    # Minor perturb amounts deterministically
                    factor = 1.0 + (rep * 0.05)
                    p_unit_val = f"{float(p_unit) * factor:.2f}"
                    p_box_val = f"{float(p_box) * factor:.2f}"
                    p_disc_val = f"{float(p_disc) * factor:.2f}"
                    p_ship_val = f"{float(p_ship):.2f}"
                    p_msrp_val = f"{float(p_msrp) * factor:.2f}"
                else:
                    p_unit_val, p_box_val, p_disc_val, p_ship_val, p_msrp_val = (
                        p_unit, p_box, p_disc, p_ship, p_msrp
                    )
                
                text = renderer(name, p_unit_val, p_box_val, box_spec, p_disc_val, p_ship_val, p_msrp_val)
                doc_counter += 1
                doc_id = f"doc_{v_id}_{doc_counter:03d}"
                
                # Locate gold unit price span
                # Target needle in text: EUR {p_unit_val} per stuk
                needle = f"EUR {p_unit_val} per stuk"
                start = text.find(needle)
                if start == -1:
                    # Fallback to just the money expression
                    needle = f"EUR {p_unit_val}"
                    start = text.rfind(needle)
                end = start + len(needle)
                assert start != -1, f"Gold needle '{needle}' not found in text:\n{text}"
                
                gold = GoldTarget(
                    field_id="price",
                    quote=needle,
                    start=start,
                    end=end,
                    amount=p_unit_val,
                    currency="EUR",
                    basis="per stuk"
                )
                
                # Register competing distractor spans
                distractors = [
                    {"label": "msrp", "amount": p_msrp_val, "basis": "totaal/catalogus"},
                    {"label": "box_price", "amount": p_box_val, "basis": box_spec},
                    {"label": "discount", "amount": p_disc_val, "basis": "korting"},
                    {"label": "shipping", "amount": p_ship_val, "basis": "verzendkosten"},
                ]
                
                samples.append(DocumentSample(
                    doc_id=doc_id,
                    vendor_id=v_id,
                    tenant_id=v_data["tenant_id"],
                    domain=v_data["domain"],
                    text=text,
                    gold=gold,
                    competing_spans=distractors,
                    layout_type="standard_pricing_v1"
                ))
    
    return samples


@dataclass
class Episode:
    episode_id: str
    vendor_id: str
    tenant_id: str
    support_budget: int
    support_docs: List[DocumentSample]
    query_docs: List[DocumentSample]
    corrupted_support: bool = False
    cross_domain_support: bool = False


def create_episodes(
    samples: List[DocumentSample],
    seed: int = 1337
) -> Dict[str, List[Episode]]:
    """Build leak-free train and test episodes across support budgets {0, 1, 3, 5}."""
    rng = random.Random(seed)
    by_vendor: Dict[str, List[DocumentSample]] = {}
    for s in samples:
        by_vendor.setdefault(s.vendor_id, []).append(s)
        
    train_episodes: List[Episode] = []
    test_episodes: List[Episode] = []
    cross_domain_episodes: List[Episode] = []
    faulty_support_episodes: List[Episode] = []
    
    # Train vendors: hardware and office (first 15 docs each)
    # Test vendors: hardware and office (last 15 docs each), plus freight (all 30 docs)
    # Conflicting vendor: medical lab (for cross-domain negative transfer)
    
    for v_id in ["vendor_hardware", "vendor_office"]:
        docs = list(by_vendor[v_id])
        rng.shuffle(docs)
        train_pool = docs[:14]
        test_pool = docs[14:]
        
        # Build test episodes with support budgets 0, 1, 3, 5
        for budget in [0, 1, 3, 5]:
            for ep_idx in range(5):
                ep_id = f"test_{v_id}_k{budget}_ep{ep_idx}"
                # Support taken from train_pool (or test support partition), query from test_pool
                support = train_pool[:budget] if budget > 0 else []
                # Queries are 5 distinct documents from test_pool
                queries = test_pool[ep_idx*3 : (ep_idx+1)*3]
                if not queries:
                    queries = test_pool[:3]
                test_episodes.append(Episode(
                    episode_id=ep_id,
                    vendor_id=v_id,
                    tenant_id=VENDORS[v_id]["tenant_id"],
                    support_budget=budget,
                    support_docs=support,
                    query_docs=queries
                ))
                
        # Build 10 train episodes for any adapter tuning
        for ep_idx in range(5):
            support = train_pool[:3]
            queries = train_pool[3:6]
            train_episodes.append(Episode(
                episode_id=f"train_{v_id}_ep{ep_idx}",
                vendor_id=v_id,
                tenant_id=VENDORS[v_id]["tenant_id"],
                support_budget=3,
                support_docs=support,
                query_docs=queries
            ))

    # Freight test episodes (Unseen Vendor in Test)
    freight_docs = list(by_vendor["vendor_freight"])
    rng.shuffle(freight_docs)
    f_support_pool = freight_docs[:10]
    f_query_pool = freight_docs[10:]
    for budget in [0, 1, 3, 5]:
        for ep_idx in range(5):
            ep_id = f"test_freight_k{budget}_ep{ep_idx}"
            support = f_support_pool[:budget] if budget > 0 else []
            queries = f_query_pool[ep_idx*3 : (ep_idx+1)*3]
            test_episodes.append(Episode(
                episode_id=ep_id,
                vendor_id="vendor_freight",
                tenant_id=VENDORS["vendor_freight"]["tenant_id"],
                support_budget=budget,
                support_docs=support,
                query_docs=queries
            ))

    # Cross-domain negative transfer episodes:
    # Query is medical lab, but support is mistakenly injected from hardware
    med_docs = list(by_vendor["vendor_lab_conflicting"])
    hw_docs = list(by_vendor["vendor_hardware"])
    for ep_idx in range(5):
        cross_domain_episodes.append(Episode(
            episode_id=f"cross_med_from_hw_ep{ep_idx}",
            vendor_id="vendor_lab_conflicting",
            tenant_id="tenant_medlab_health",
            support_budget=5,
            support_docs=hw_docs[:5],  # Conflicting support
            query_docs=med_docs[ep_idx*3 : (ep_idx+1)*3],
            cross_domain_support=True
        ))

    # Faulty human correction episodes:
    # 1 out of 3 support corrections is deliberately corrupted (e.g. human selected shipping fee)
    for v_id in ["vendor_hardware", "vendor_office"]:
        docs = list(by_vendor[v_id])
        for ep_idx in range(5):
            faulty_support_episodes.append(Episode(
                episode_id=f"faulty_{v_id}_ep{ep_idx}",
                vendor_id=v_id,
                tenant_id=VENDORS[v_id]["tenant_id"],
                support_budget=3,
                support_docs=docs[:3],
                query_docs=docs[14+ep_idx*2 : 14+(ep_idx+1)*2],
                corrupted_support=True
            ))

    return {
        "train": train_episodes,
        "test": test_episodes,
        "cross_domain": cross_domain_episodes,
        "faulty": faulty_support_episodes
    }
