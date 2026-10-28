"""
ACRE Research Track 1 Follow-up: Full Real Estate Portal Scraper (10 Listings).
"""

import argparse
import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple
import numpy as np

# Ensure repository root is on sys.path
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from research.track1_followup.playground import (
    VisualElement,
    Spatial2DScorer,
    GemmaEmbeddingEngine,
    RelationalEmbeddingGraph,
    ACREDecisionArbiter,
)


@dataclass
class FundaListing:
    listing_id: str
    address: str
    city: str
    property_type: str
    description: str
    card_bbox: Tuple[float, float, float, float]
    elements: List[VisualElement]
    ground_truth: Dict[str, str]
    graph_edges: List[Tuple[str, str, str]] = field(default_factory=list)


def build_full_portal_catalog() -> List[FundaListing]:
    """Builds a full 10-property catalog representing realistic Dutch real estate layouts."""
    catalog = []

    # 1. Amsterdam - Keizersgracht (Price reduction + VvE + Plot vs Living area)
    catalog.append(FundaListing(
        listing_id="funda_01",
        address="Keizersgracht 412, 1016 EK Amsterdam",
        city="Amsterdam",
        property_type="Grachtenpand",
        description="Statig herenhuis aan de hoofdgracht. In prijs verlaagd.",
        card_bbox=(20, 20, 500, 310),
        elements=[
            VisualElement("b1", "Nieuw", "span", 30, 25, 65, 22),
            VisualElement("lbl_addr_1", "Adres:", "label", 30, 60, 60, 24, is_label=True),
            VisualElement("v_addr_1", "Keizersgracht 412, 1016 EK Amsterdam", "h2", 95, 60, 270, 24),
            VisualElement("lbl_price_1", "Vraagprijs:", "label", 30, 100, 90, 26, is_label=True),
            VisualElement("v_oldprice_1", "€ 1.350.000 k.k.", "del", 30, 135, 120, 20),
            VisualElement("v_price_1", "€ 1.250.000 k.k.", "strong", 125, 100, 130, 26),
            VisualElement("v_vve_1", "€ 215 /mnd VvE", "span", 265, 102, 110, 22),
            VisualElement("lbl_woon_1", "Woonoppervlakte:", "label", 30, 175, 125, 24, is_label=True),
            VisualElement("v_woon_1", "168 m²", "span", 160, 175, 65, 24),
            VisualElement("lbl_perceel_1", "Perceel:", "label", 235, 175, 55, 24, is_label=True),
            VisualElement("v_perceel_1", "85 m²", "span", 295, 175, 60, 24),
            VisualElement("lbl_nrg_1", "Energielabel:", "label", 30, 215, 95, 24, is_label=True),
            VisualElement("v_nrg_1", "B", "span", 130, 215, 35, 24),
            VisualElement("lbl_kamers_1", "Kamers:", "label", 175, 215, 60, 24, is_label=True),
            VisualElement("v_kamers_1", "5 kamers (3 slaapkamers)", "span", 240, 215, 155, 24),
            VisualElement("lbl_bouw_1", "Bouwjaar:", "label", 30, 255, 70, 24, is_label=True),
            VisualElement("v_bouw_1", "1685", "span", 105, 255, 50, 24),
        ],
        ground_truth={
            "adres": "v_addr_1", "vraagprijs": "v_price_1", "woonoppervlakte": "v_woon_1",
            "energielabel": "v_nrg_1", "kamers": "v_kamers_1", "bouwjaar": "v_bouw_1"
        }
    ))

    # 2. Den Haag - Laan van Meerdervoort (Appartement, servicekosten)
    catalog.append(FundaListing(
        listing_id="funda_02",
        address="Laan van Meerdervoort 88, 2517 AN Den Haag",
        city="Den Haag",
        property_type="Appartement",
        description="Gerenoveerd appartement nabij het Vredespaleis.",
        card_bbox=(20, 20, 500, 280),
        elements=[
            VisualElement("b2", "In prijs verlaagd", "span", 30, 25, 110, 22),
            VisualElement("lbl_addr_2", "Adres:", "label", 30, 60, 60, 24, is_label=True),
            VisualElement("v_addr_2", "Laan van Meerdervoort 88, 2517 AN Den Haag", "h2", 95, 60, 290, 24),
            VisualElement("lbl_price_2", "Vraagprijs:", "label", 30, 100, 90, 26, is_label=True),
            VisualElement("v_price_2", "€ 475.000 k.k.", "strong", 125, 100, 120, 26),
            VisualElement("v_vve_2", "Servicekosten € 95 p/m", "span", 255, 102, 145, 22),
            VisualElement("lbl_woon_2", "Woonoppervlakte:", "label", 30, 155, 125, 24, is_label=True),
            VisualElement("v_woon_2", "92 m²", "span", 160, 155, 60, 24),
            VisualElement("lbl_kamers_2", "Kamers:", "label", 230, 155, 60, 24, is_label=True),
            VisualElement("v_kamers_2", "3 (2 slaapkamers)", "span", 295, 155, 120, 24),
            VisualElement("lbl_nrg_2", "Energielabel:", "label", 30, 200, 95, 24, is_label=True),
            VisualElement("v_nrg_2", "A+", "span", 130, 200, 40, 24),
            VisualElement("lbl_bouw_2", "Bouwjaar:", "label", 185, 200, 70, 24, is_label=True),
            VisualElement("v_bouw_2", "1906", "span", 260, 200, 50, 24),
        ],
        ground_truth={
            "adres": "v_addr_2", "vraagprijs": "v_price_2", "woonoppervlakte": "v_woon_2",
            "energielabel": "v_nrg_2", "kamers": "v_kamers_2", "bouwjaar": "v_bouw_2"
        }
    ))

    # 3. Utrecht - Oudegracht (Werfkelder, bieden vanaf)
    catalog.append(FundaListing(
        listing_id="funda_03",
        address="Oudegracht 142 B, 3511 AL Utrecht",
        city="Utrecht",
        property_type="Werfkelder",
        description="Karakteristieke werfkelder direct aan het water.",
        card_bbox=(20, 20, 500, 280),
        elements=[
            VisualElement("b3", "Onder bod", "span", 30, 25, 75, 22),
            VisualElement("lbl_addr_3", "Adres:", "label", 30, 60, 60, 24, is_label=True),
            VisualElement("v_addr_3", "Oudegracht 142 B, 3511 AL Utrecht", "h2", 95, 60, 290, 24),
            VisualElement("lbl_price_3", "Vraagprijs:", "label", 30, 100, 90, 26, is_label=True),
            VisualElement("v_bieden_3", "Bieden vanaf € 595.000", "span", 30, 135, 155, 20),
            VisualElement("v_price_3", "€ 625.000 k.k.", "strong", 125, 100, 125, 26),
            VisualElement("lbl_woon_3", "Woonoppervlakte:", "label", 30, 175, 125, 24, is_label=True),
            VisualElement("v_woon_3", "114 m²", "span", 160, 175, 65, 24),
            VisualElement("lbl_nrg_3", "Energielabel:", "label", 235, 175, 95, 24, is_label=True),
            VisualElement("v_nrg_3", "C", "span", 335, 175, 35, 24),
            VisualElement("lbl_kamers_3", "Kamers:", "label", 30, 215, 60, 24, is_label=True),
            VisualElement("v_kamers_3", "4 kamers", "span", 95, 215, 75, 24),
            VisualElement("lbl_bouw_3", "Bouwjaar:", "label", 185, 215, 70, 24, is_label=True),
            VisualElement("v_bouw_3", "1890", "span", 260, 215, 50, 24),
        ],
        ground_truth={
            "adres": "v_addr_3", "vraagprijs": "v_price_3", "woonoppervlakte": "v_woon_3",
            "energielabel": "v_nrg_3", "kamers": "v_kamers_3", "bouwjaar": "v_bouw_3"
        }
    ))

    # 4. Rotterdam - Wilhelminapier (Luxe Penthouse, hoge VvE)
    catalog.append(FundaListing(
        listing_id="funda_04",
        address="Wilhelminakade 302, 3072 AR Rotterdam",
        city="Rotterdam",
        property_type="Penthouse",
        description="Luxe torenappartement met fenomenaal uitzicht op de Maas.",
        card_bbox=(20, 20, 500, 280),
        elements=[
            VisualElement("b4", "Nieuw", "span", 30, 25, 65, 22),
            VisualElement("lbl_addr_4", "Adres:", "label", 30, 60, 60, 24, is_label=True),
            VisualElement("v_addr_4", "Wilhelminakade 302, 3072 AR Rotterdam", "h2", 95, 60, 310, 24),
            VisualElement("lbl_price_4", "Vraagprijs:", "label", 30, 100, 90, 26, is_label=True),
            VisualElement("v_price_4", "€ 890.000 k.k.", "strong", 125, 100, 125, 26),
            VisualElement("v_vve_4", "VvE bijdrage € 310 /mnd", "span", 260, 102, 160, 22),
            VisualElement("lbl_woon_4", "Woonoppervlakte:", "label", 30, 155, 125, 24, is_label=True),
            VisualElement("v_woon_4", "145 m²", "span", 160, 155, 65, 24),
            VisualElement("lbl_kamers_4", "Kamers:", "label", 235, 155, 60, 24, is_label=True),
            VisualElement("v_kamers_4", "4 (3 slaapkamers)", "span", 300, 155, 120, 24),
            VisualElement("lbl_nrg_4", "Energielabel:", "label", 30, 200, 95, 24, is_label=True),
            VisualElement("v_nrg_4", "A++", "span", 130, 200, 45, 24),
            VisualElement("lbl_bouw_4", "Bouwjaar:", "label", 190, 200, 70, 24, is_label=True),
            VisualElement("v_bouw_4", "2018", "span", 265, 200, 50, 24),
        ],
        ground_truth={
            "adres": "v_addr_4", "vraagprijs": "v_price_4", "woonoppervlakte": "v_woon_4",
            "energielabel": "v_nrg_4", "kamers": "v_kamers_4", "bouwjaar": "v_bouw_4"
        }
    ))

    # 5. Eindhoven - Strijp-S (Industriële Loft)
    catalog.append(FundaListing(
        listing_id="funda_05",
        address="Torenallee 45, 5617 BC Eindhoven",
        city="Eindhoven",
        property_type="Loft",
        description="Industriële loftwoning met hoge plafonds in het voormalige Philips-complex.",
        card_bbox=(20, 20, 500, 280),
        elements=[
            VisualElement("b5", "Open Huis", "span", 30, 25, 80, 22),
            VisualElement("lbl_addr_5", "Adres:", "label", 30, 60, 60, 24, is_label=True),
            VisualElement("v_addr_5", "Torenallee 45, 5617 BC Eindhoven", "h2", 95, 60, 280, 24),
            VisualElement("lbl_price_5", "Vraagprijs:", "label", 30, 100, 90, 26, is_label=True),
            VisualElement("v_price_5", "€ 385.000 k.k.", "strong", 125, 100, 120, 26),
            VisualElement("v_vve_5", "Servicekosten € 115 p/m", "span", 255, 102, 150, 22),
            VisualElement("lbl_woon_5", "Woonoppervlakte:", "label", 30, 155, 125, 24, is_label=True),
            VisualElement("v_woon_5", "78 m²", "span", 160, 155, 55, 24),
            VisualElement("lbl_kamers_5", "Kamers:", "label", 225, 155, 60, 24, is_label=True),
            VisualElement("v_kamers_5", "2 kamers", "span", 290, 155, 75, 24),
            VisualElement("lbl_nrg_5", "Energielabel:", "label", 30, 200, 95, 24, is_label=True),
            VisualElement("v_nrg_5", "A", "span", 130, 200, 35, 24),
            VisualElement("lbl_bouw_5", "Bouwjaar:", "label", 180, 200, 70, 24, is_label=True),
            VisualElement("v_bouw_5", "2016", "span", 255, 200, 50, 24),
        ],
        ground_truth={
            "adres": "v_addr_5", "vraagprijs": "v_price_5", "woonoppervlakte": "v_woon_5",
            "energielabel": "v_nrg_5", "kamers": "v_kamers_5", "bouwjaar": "v_bouw_5"
        }
    ))

    # 6. Haarlem - Zijlweg (Karakteristiek herenhuis, perceel vs woonoppervlakte)
    catalog.append(FundaListing(
        listing_id="funda_06",
        address="Zijlweg 54, 2013 DJ Haarlem",
        city="Haarlem",
        property_type="Herenhuis",
        description="Royaal familiehuis met zonnige diepe achtertuin.",
        card_bbox=(20, 20, 500, 280),
        elements=[
            VisualElement("b6", "Nieuw", "span", 30, 25, 65, 22),
            VisualElement("lbl_addr_6", "Adres:", "label", 30, 60, 60, 24, is_label=True),
            VisualElement("v_addr_6", "Zijlweg 54, 2013 DJ Haarlem", "h2", 95, 60, 260, 24),
            VisualElement("lbl_price_6", "Vraagprijs:", "label", 30, 100, 90, 26, is_label=True),
            VisualElement("v_price_6", "€ 750.000 k.k.", "strong", 125, 100, 125, 26),
            VisualElement("lbl_woon_6", "Woonoppervlakte:", "label", 30, 155, 125, 24, is_label=True),
            VisualElement("v_woon_6", "155 m²", "span", 160, 155, 65, 24),
            VisualElement("lbl_perceel_6", "Perceel:", "label", 235, 155, 55, 24, is_label=True),
            VisualElement("v_perceel_6", "210 m²", "span", 295, 155, 65, 24),
            VisualElement("lbl_kamers_6", "Kamers:", "label", 30, 200, 60, 24, is_label=True),
            VisualElement("v_kamers_6", "6 kamers (4 slaapkamers)", "span", 95, 200, 165, 24),
            VisualElement("lbl_nrg_6", "Energielabel:", "label", 270, 200, 95, 24, is_label=True),
            VisualElement("v_nrg_6", "C", "span", 370, 200, 35, 24),
            VisualElement("lbl_bouw_6", "Bouwjaar:", "label", 30, 240, 70, 24, is_label=True),
            VisualElement("v_bouw_6", "1912", "span", 105, 240, 50, 24),
        ],
        ground_truth={
            "adres": "v_addr_6", "vraagprijs": "v_price_6", "woonoppervlakte": "v_woon_6",
            "energielabel": "v_nrg_6", "kamers": "v_kamers_6", "bouwjaar": "v_bouw_6"
        }
    ))

    # 7. Groningen - Grote Markt (Bovenwoning, studentenstad)
    catalog.append(FundaListing(
        listing_id="funda_07",
        address="Grote Markt 15 A, 9712 HW Groningen",
        city="Groningen",
        property_type="Bovenwoning",
        description="Sfeervol appartement met uitzicht op de Martinitoren.",
        card_bbox=(20, 20, 500, 280),
        elements=[
            VisualElement("b7", "In prijs verlaagd", "span", 30, 25, 110, 22),
            VisualElement("lbl_addr_7", "Adres:", "label", 30, 60, 60, 24, is_label=True),
            VisualElement("v_addr_7", "Grote Markt 15 A, 9712 HW Groningen", "h2", 95, 60, 290, 24),
            VisualElement("lbl_price_7", "Vraagprijs:", "label", 30, 100, 90, 26, is_label=True),
            VisualElement("v_oldprice_7", "€ 315.000 k.k.", "del", 30, 135, 110, 20),
            VisualElement("v_price_7", "€ 295.000 k.k.", "strong", 125, 100, 120, 26),
            VisualElement("lbl_woon_7", "Woonoppervlakte:", "label", 30, 175, 125, 24, is_label=True),
            VisualElement("v_woon_7", "64 m²", "span", 160, 175, 55, 24),
            VisualElement("lbl_kamers_7", "Kamers:", "label", 225, 175, 60, 24, is_label=True),
            VisualElement("v_kamers_7", "2 kamers", "span", 290, 175, 75, 24),
            VisualElement("lbl_nrg_7", "Energielabel:", "label", 30, 215, 95, 24, is_label=True),
            VisualElement("v_nrg_7", "D", "span", 130, 215, 35, 24),
            VisualElement("lbl_bouw_7", "Bouwjaar:", "label", 180, 215, 70, 24, is_label=True),
            VisualElement("v_bouw_7", "1938", "span", 255, 215, 50, 24),
        ],
        ground_truth={
            "adres": "v_addr_7", "vraagprijs": "v_price_7", "woonoppervlakte": "v_woon_7",
            "energielabel": "v_nrg_7", "kamers": "v_kamers_7", "bouwjaar": "v_bouw_7"
        }
    ))

    # 8. Arnhem - Velperweg (Jaren '30 Villa)
    catalog.append(FundaListing(
        listing_id="funda_08",
        address="Velperweg 108, 6824 HL Arnhem",
        city="Arnhem",
        property_type="Villa",
        description="Vrijstaande jaren '30 villa op ruim perceel nabij park Angerenstein.",
        card_bbox=(20, 20, 500, 280),
        elements=[
            VisualElement("b8", "Nieuw", "span", 30, 25, 65, 22),
            VisualElement("lbl_addr_8", "Adres:", "label", 30, 60, 60, 24, is_label=True),
            VisualElement("v_addr_8", "Velperweg 108, 6824 HL Arnhem", "h2", 95, 60, 270, 24),
            VisualElement("lbl_price_8", "Vraagprijs:", "label", 30, 100, 90, 26, is_label=True),
            VisualElement("v_price_8", "€ 925.000 k.k.", "strong", 125, 100, 125, 26),
            VisualElement("lbl_woon_8", "Woonoppervlakte:", "label", 30, 155, 125, 24, is_label=True),
            VisualElement("v_woon_8", "210 m²", "span", 160, 155, 65, 24),
            VisualElement("lbl_perceel_8", "Perceel:", "label", 235, 155, 55, 24, is_label=True),
            VisualElement("v_perceel_8", "620 m²", "span", 295, 155, 65, 24),
            VisualElement("lbl_kamers_8", "Kamers:", "label", 30, 200, 60, 24, is_label=True),
            VisualElement("v_kamers_8", "7 kamers (5 slaapkamers)", "span", 95, 200, 170, 24),
            VisualElement("lbl_nrg_8", "Energielabel:", "label", 275, 200, 95, 24, is_label=True),
            VisualElement("v_nrg_8", "E", "span", 375, 200, 35, 24),
            VisualElement("lbl_bouw_8", "Bouwjaar:", "label", 30, 240, 70, 24, is_label=True),
            VisualElement("v_bouw_8", "1931", "span", 105, 240, 50, 24),
        ],
        ground_truth={
            "adres": "v_addr_8", "vraagprijs": "v_price_8", "woonoppervlakte": "v_woon_8",
            "energielabel": "v_nrg_8", "kamers": "v_kamers_8", "bouwjaar": "v_bouw_8"
        }
    ))

    # 9. Utrecht - Maliebaan (Kantoortransformatie)
    catalog.append(FundaListing(
        listing_id="funda_09",
        address="Maliebaan 67, 3581 CC Utrecht",
        city="Utrecht",
        property_type="Appartement",
        description="High-end afgewerkt stadsappartement aan de lommerrijke Maliebaan.",
        card_bbox=(20, 20, 500, 280),
        elements=[
            VisualElement("b9", "Nieuw", "span", 30, 25, 65, 22),
            VisualElement("lbl_addr_9", "Adres:", "label", 30, 60, 60, 24, is_label=True),
            VisualElement("v_addr_9", "Maliebaan 67, 3581 CC Utrecht", "h2", 95, 60, 260, 24),
            VisualElement("lbl_price_9", "Vraagprijs:", "label", 30, 100, 90, 26, is_label=True),
            VisualElement("v_price_9", "€ 540.000 k.k.", "strong", 125, 100, 125, 26),
            VisualElement("v_vve_9", "VvE bijdrage € 135 /mnd", "span", 260, 102, 160, 22),
            VisualElement("lbl_woon_9", "Woonoppervlakte:", "label", 30, 155, 125, 24, is_label=True),
            VisualElement("v_woon_9", "102 m²", "span", 160, 155, 65, 24),
            VisualElement("lbl_kamers_9", "Kamers:", "label", 235, 155, 60, 24, is_label=True),
            VisualElement("v_kamers_9", "3 kamers", "span", 300, 155, 80, 24),
            VisualElement("lbl_nrg_9", "Energielabel:", "label", 30, 200, 95, 24, is_label=True),
            VisualElement("v_nrg_9", "A", "span", 130, 200, 35, 24),
            VisualElement("lbl_bouw_9", "Bouwjaar:", "label", 180, 200, 70, 24, is_label=True),
            VisualElement("v_bouw_9", "2020", "span", 255, 200, 50, 24),
        ],
        ground_truth={
            "adres": "v_addr_9", "vraagprijs": "v_price_9", "woonoppervlakte": "v_woon_9",
            "energielabel": "v_nrg_9", "kamers": "v_kamers_9", "bouwjaar": "v_bouw_9"
        }
    ))

    # 10. Amsterdam - Damrak (Studio, Prijs op aanvraag - Testcase voor ESCALATE!)
    catalog.append(FundaListing(
        listing_id="funda_10",
        address="Damrak 22 C, 1012 LJ Amsterdam",
        city="Amsterdam",
        property_type="Studio",
        description="Compacte studio in hartje centrum. Prijs op aanvraag.",
        card_bbox=(20, 20, 500, 280),
        elements=[
            VisualElement("b10", "Verkocht onder voorbehoud", "span", 30, 25, 180, 22),
            VisualElement("lbl_addr_10", "Adres:", "label", 30, 60, 60, 24, is_label=True),
            VisualElement("v_addr_10", "Damrak 22 C, 1012 LJ Amsterdam", "h2", 95, 60, 270, 24),
            VisualElement("lbl_price_10", "Vraagprijs:", "label", 30, 100, 90, 26, is_label=True),
            VisualElement("v_price_10", "Prijs op aanvraag", "strong", 125, 100, 140, 26),
            VisualElement("v_richt_10", "Richtprijs € 320.000", "span", 275, 102, 140, 22),
            VisualElement("lbl_woon_10", "Woonoppervlakte:", "label", 30, 155, 125, 24, is_label=True),
            VisualElement("v_woon_10", "38 m²", "span", 160, 155, 50, 24),
            VisualElement("lbl_kamers_10", "Kamers:", "label", 220, 155, 60, 24, is_label=True),
            VisualElement("v_kamers_10", "1 kamer", "span", 285, 155, 70, 24),
            VisualElement("lbl_nrg_10", "Energielabel:", "label", 30, 200, 95, 24, is_label=True),
            VisualElement("v_nrg_10", "F", "span", 130, 200, 35, 24),
            VisualElement("lbl_bouw_10", "Bouwjaar:", "label", 180, 200, 70, 24, is_label=True),
            VisualElement("v_bouw_10", "1905", "span", 255, 200, 50, 24),
        ],
        ground_truth={
            "adres": "v_addr_10", "vraagprijs": "v_price_10", "woonoppervlakte": "v_woon_10",
            "energielabel": "v_nrg_10", "kamers": "v_kamers_10", "bouwjaar": "v_bouw_10"
        }
    ))

    return catalog


FIELD_ANCHOR_MAP = {
    "adres": "Adres:",
    "vraagprijs": "Vraagprijs:",
    "woonoppervlakte": "Woonoppervlakte:",
    "energielabel": "Energielabel:",
    "kamers": "Kamers:",
    "bouwjaar": "Bouwjaar:",
}


class FundaExtractionEngine:
    """End-to-end scraper engine combining 2D Geometry, Gemma Embeddings and ACRE Decision Model."""

    def __init__(
        self,
        use_geometry: bool = True,
        use_embeddings: bool = True,
        use_graph: bool = False,
        execute_threshold: float = 0.60,
        ambiguity_margin: float = 0.08,
    ):
        self.use_geometry = use_geometry
        self.use_embeddings = use_embeddings
        self.use_graph = use_graph

        self.spatial_scorer = Spatial2DScorer()
        self.embedding_engine = GemmaEmbeddingEngine(dimensions=256)
        self.graph_module = RelationalEmbeddingGraph(alpha=0.30)
        self.arbiter = ACREDecisionArbiter(
            execute_threshold=execute_threshold,
            ambiguity_margin=ambiguity_margin,
        )

    def extract_field(
        self,
        listing: FundaListing,
        field_name: str,
    ) -> Dict[str, Any]:
        """Extracts a single target field from a Funda listing."""
        anchor_text = FIELD_ANCHOR_MAP.get(field_name, "Vraagprijs:")
        anchor = next((el for el in listing.elements if el.is_label and anchor_text.lower() in el.text.lower()), None)

        if not anchor:
            return {
                "field": field_name,
                "error": f"Anchor label '{anchor_text}' not found",
                "policy_action": "ESCALATE",
            }

        candidates = [el for el in listing.elements if not el.is_label and el.id != anchor.id]

        all_texts = [anchor.text] + [c.text for c in candidates]
        vectors = self.embedding_engine.embed(all_texts)
        raw_vec_map = {anchor.id: np.array(vectors[0], dtype=np.float32)}
        for c, v in zip(candidates, vectors[1:]):
            raw_vec_map[c.id] = np.array(v, dtype=np.float32)

        if self.use_graph and listing.graph_edges:
            vec_map = self.graph_module.propagate(raw_vec_map, listing.graph_edges)
        else:
            vec_map = raw_vec_map

        anchor_vec = vec_map[anchor.id]
        scores = {}
        breakdowns = {}

        for idx, c in enumerate(candidates):
            if self.use_embeddings:
                c_vec = vec_map[c.id]
                emb_sim = self.embedding_engine.cosine_similarity(anchor_vec, c_vec)
            else:
                emb_sim = 0.50

            if self.use_geometry:
                spat_score, spat_details = self.spatial_scorer.score(anchor, c)
            else:
                spat_score = 1.0 / (idx + 1.0)
                spat_details = {"order_idx": idx}

            if self.use_geometry and self.use_embeddings:
                total_score = 0.40 * emb_sim + 0.60 * spat_score
            elif self.use_geometry:
                total_score = spat_score
            else:
                total_score = emb_sim

            scores[c.id] = total_score
            breakdowns[c.id] = {
                "text": c.text,
                "bbox": c.bbox,
                "emb_sim": round(emb_sim, 4),
                "spatial_score": round(spat_score, 4),
                "total_score": round(total_score, 4),
                "details": spat_details,
            }

        decision = self.arbiter.decide(scores, candidates, target_field=field_name)
        gt_id = listing.ground_truth.get(field_name)
        is_correct = (decision["selected_id"] == gt_id)

        return {
            "field": field_name,
            "anchor": {"id": anchor.id, "text": anchor.text, "bbox": anchor.bbox},
            "selected_id": decision["selected_id"],
            "extracted_value": decision["selected_text"],
            "policy_action": decision["policy_action"],
            "confidence": decision["confidence"],
            "decision_margin": decision["decision_margin"],
            "is_correct": is_correct,
            "ground_truth_id": gt_id,
            "explanation": decision["explanation"],
            "candidate_scores": breakdowns,
        }

    def scrape_full_listing(self, listing: FundaListing) -> Dict[str, Any]:
        """Scrapes all real estate fields for a listing card."""
        results = {}
        all_correct = True
        policies = []

        fields = ["adres", "vraagprijs", "woonoppervlakte", "energielabel", "kamers", "bouwjaar"]
        for f in fields:
            res = self.extract_field(listing, f)
            results[f] = {
                "value": res.get("extracted_value"),
                "policy": res.get("policy_action"),
                "confidence": res.get("confidence"),
                "margin": res.get("decision_margin"),
                "correct": res.get("is_correct"),
            }
            if not res.get("is_correct", False):
                all_correct = False
            policies.append(res.get("policy_action"))

        return {
            "listing_id": listing.listing_id,
            "address": listing.address,
            "all_fields_correct": all_correct,
            "actions_summary": {p: policies.count(p) for p in set(policies)},
            "fields": results,
        }


def main():
    parser = argparse.ArgumentParser(description="ACRE Full Real Estate Portal Scraper")
    parser.add_argument("--scrape-all-portal", action="store_true", help="Scrape all 10 listings in the portal")
    parser.add_argument("--city", type=str, default=None, help="Filter by city (e.g. Amsterdam, Utrecht)")
    parser.add_argument("--no-geometry", action="store_true", help="Disable 2D geometry")
    args = parser.parse_args()

    from research.track1_followup.funda_demo import FundaExtractionEngine
    engine = FundaExtractionEngine(use_geometry=not args.no_geometry)

    catalog = build_full_portal_catalog()
    if args.city:
        catalog = [l for l in catalog if l.city.lower() == args.city.lower()]

    print("=" * 85)
    print(f"  ACRE WONINGPORTAAL DEMO SCRAPER: {len(catalog)} WONINGEN IN CATALOGUS")
    print("=" * 85)
    print(f"Configuratie: [Geometrie: {'AAN' if not args.no_geometry else 'UIT'}] | "
          f"[Filter Stad: {args.city or 'Alle Steden'}]\n")

    total_correct = 0
    total_fields = 0
    for l in catalog:
        res = engine.scrape_full_listing(l)
        correct_count = sum(1 for f in res["fields"].values() if f["correct"])
        total_correct += correct_count
        total_fields += len(res["fields"])

        print(f"[WONING] {l.address} ({l.property_type})")
        print(f"   Vraagprijs:      {res['fields']['vraagprijs']['value']} [{res['fields']['vraagprijs']['policy']}]")
        print(f"   Woonoppervlakte: {res['fields']['woonoppervlakte']['value']}")
        print(f"   Energielabel:    {res['fields']['energielabel']['value']} | Bouwjaar: {res['fields']['bouwjaar']['value']}")
        print(f"   Score: {correct_count}/{len(res['fields'])} velden correct\n")

    acc = (total_correct / total_fields) * 100.0 if total_fields else 0
    print("-" * 85)
    print(f"TOTAALRESULTAAT: {total_correct}/{total_fields} velden correct ({acc:.1f}% nauwkeurigheid)")


if __name__ == "__main__":
    main()
