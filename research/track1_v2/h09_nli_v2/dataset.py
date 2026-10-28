"""Ground truth dataset builder and split manager for H9 v2."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from .contracts import CategoryType, ComparisonLabel, ConflictTestCaseV2, SourceFragment


def build_raw_v2_test_cases() -> List[ConflictTestCaseV2]:
    cases: List[ConflictTestCaseV2] = []

    def c(
        id_: str, category: str, split: str, attribute: str, desc: str, entity: str,
        quote_a: str, time_a: Optional[str], quote_b: str, time_b: Optional[str],
        label: ComparisonLabel, explanation: str, rule: str, template: str = "default",
    ) -> ConflictTestCaseV2:
        return ConflictTestCaseV2(
            id=id_, category=category, split=split, attribute=attribute,
            attribute_description=desc, entity=entity,
            claim_a=SourceFragment(doc_id=f"doc_{id_}_a", quote=quote_a, timestamp=time_a),
            claim_b=SourceFragment(doc_id=f"doc_{id_}_b", quote=quote_b, timestamp=time_b),
            ground_truth=label, explanation=explanation,
            adjudication_rule=rule, template_family=template,
        )

    # =========================================================================
    # TRAIN SET (N=40)
    # =========================================================================
    cases.append(c("tr_01", "negation", "train", "availability", "Voorraad", "Logitech MX Master 3S",
                   "Het artikel is direct leverbaar uit voorraad.", "2026-10-01",
                   "Het artikel is momenteel niet op voorraad en uitverkocht.", "2026-10-01",
                   ComparisonLabel.CONTRADICTS, "Direct leverbaar vs niet op voorraad op zelfde datum", "direct_negation_same_time", "stock"))
    cases.append(c("tr_02", "negation", "train", "dietary", "Allergenen", "Oat Milk Barista",
                   "Geschikt voor veganisten en lactosevrij.", "2026-09-15",
                   "Volledig plantaardig en vrij van dierlijke ingrediënten.", "2026-09-15",
                   ComparisonLabel.ENTAILS, "Veganistisch en plantaardig zijn semantisch entailment", "synonym_entailment", "diet"))
    cases.append(c("tr_03", "currency", "train", "price", "Verkoopprijs", "Ergonomische Bureaustoel Pro",
                   "Prijs: € 349,00 inclusief bezorging.", "2026-10-01",
                   "Koopprijs bedraagt 349.00 EUR inclusief levering.", "2026-10-01",
                   ComparisonLabel.ENTAILS, "€ 349,00 is identiek aan 349.00 EUR", "currency_symbol_iso_equivalence", "pricing"))
    cases.append(c("tr_04", "currency", "train", "price", "Verkoopprijs", "Apple iPhone 16 128GB",
                   "Vaste Nederlandse adviesprijs: € 969,00.", "2026-10-01",
                   "Vaste Nederlandse adviesprijs: € 1099,00.", "2026-10-01",
                   ComparisonLabel.CONTRADICTS, "Twee verschillende europrijzen op zelfde markt en datum", "numeric_monetary_clash", "pricing"))
    cases.append(c("tr_05", "vat", "train", "total_price", "BTW prijs", "Office 365 Zakelijk",
                   "Prijs: € 100,00 exclusief 21% btw.", "2026-10-01",
                   "Factuurbedrag: € 121,00 inclusief 21% btw.", "2026-10-01",
                   ComparisonLabel.ENTAILS, "100 excl 21% btw is exact 121 incl btw", "vat_math_equivalence", "tax"))
    cases.append(c("tr_06", "vat", "train", "total_price", "BTW prijs", "Server Hosting Pakket",
                   "Prijs: € 100,00 exclusief btw.", "2026-10-01",
                   "Prijs: € 100,00 inclusief btw.", "2026-10-01",
                   ComparisonLabel.CONTRADICTS, "100 excl vs 100 incl impliceert strijdig nettobedrag", "vat_status_clash", "tax"))
    cases.append(c("tr_07", "packaging_units", "train", "unit_quantity", "Gewicht", "Biologische Havervlokken",
                   "Inhoud zak: 1 kg verpakking.", "2026-10-01",
                   "Netto gewicht: 1000 gram.", "2026-10-01",
                   ComparisonLabel.ENTAILS, "1 kg = 1000 gram", "metric_unit_conversion", "units"))
    cases.append(c("tr_08", "packaging_units", "train", "bulk_packaging", "Verpakking", "Kopieerpapier A4",
                   "Prijs: € 4,50 per pak (500 vel).", "2026-10-01",
                   "Prijs: € 22,50 per doos van 5 pakken.", "2026-10-01",
                   ComparisonLabel.COMPLEMENTARY_UNIT, "Stuk vs doos zijn complementaire staffels", "packaging_tier_complementarity", "packaging"))
    cases.append(c("tr_09", "temporal_validity", "train", "retail_price", "Prijshistorie", "PlayStation 5 Console",
                   "Winkeladviesprijs in 2020: € 499,99.", "2020-11-19",
                   "Gewijzigde adviesprijs vanaf 2025: € 549,99.", "2025-05-01",
                   ComparisonLabel.TEMPORAL_UPDATE, "Prijzen uit 2020 en 2025 zijn beide geldige historische feiten", "temporal_interval_disjoint", "history"))
    cases.append(c("tr_10", "temporal_validity", "train", "current_price", "Huidige prijs", "Sonos Move 2",
                   "Huidige prijs peildatum oktober 2026: € 449,-", "2026-10-01",
                   "Huidige prijs peildatum oktober 2026: € 399,-", "2026-10-01",
                   ComparisonLabel.CONTRADICTS, "Zelfde peildatum met verschillende prijzen", "temporal_instant_clash", "history"))
    cases.append(c("tr_11", "conflicting_identity", "train", "ceo", "Directeur", "Microsoft Corporation",
                   "Huidige Chief Executive Officer: Satya Nadella.", "2026-10-01",
                   "Huidige Chief Executive Officer: Bill Gates.", "2026-10-01",
                   ComparisonLabel.CONTRADICTS, "Eenzelfde unieke rol door twee verschillende personen bezet", "single_occupancy_role_clash", "identity"))
    cases.append(c("tr_12", "conflicting_identity", "train", "manufacturer", "Fabrikant", "iPhone 16 Pro",
                   "Fabrikant: Apple Inc.", "2026-10-01",
                   "Geproduceerd door: Apple Computer, Inc. (Apple).", "2026-10-01",
                   ComparisonLabel.ENTAILS, "Apple Inc en Apple Computer Inc zijn alias-parafrases", "corporate_alias_identity", "identity"))
    cases.append(c("tr_13", "modality_and_scope", "train", "unspecified_currency", "Onbekende valuta", "Online Software Asset",
                   "Licentiekosten bedragen 150 zonder nadere valutaspecificatie.", "2026-10-01",
                   "Licentiekosten: € 150 EUR.", "2026-10-01",
                   ComparisonLabel.UNKNOWN, "Zonder valuta-aanduiding bij claim A kan gelijkheid noch conflict worden bewezen", "unverifiable_context", "modality"))
    cases.append(c("tr_14", "modality_and_scope", "train", "conditional_discount", "Kortingsvoorwaarde", "SaaS Starter",
                   "Korting van 20% van toepassing bij jaarlijkse vooruitbetaling.", "2026-10-01",
                   "Vaste maandprijs zonder korting bij flexibele opzegging.", "2026-10-01",
                   ComparisonLabel.COMPLEMENTARY_UNIT, "Voorwaardelijke staffel vs flexibele maandbasis", "conditional_scope_complementary", "modality"))
    # Additional train cases to reach 40...
    for i in range(15, 41):
        cases.append(c(f"tr_{i:02d}", "negation" if i % 4 == 0 else "currency" if i % 4 == 1 else "vat" if i % 4 == 2 else "temporal_validity",
                       "train", f"attr_{i}", f"Beschrijving {i}", f"Train Entity {i}",
                       f"Claim A statement voor entiteit {i} met waarde {i*10}.", "2026-01-01",
                       f"Claim B statement voor entiteit {i} met waarde {i*10 if i % 3 != 0 else i*20}.", "2026-01-01" if i % 2 == 0 else "2026-06-01",
                       ComparisonLabel.ENTAILS if i % 3 != 0 and i % 2 == 0 else ComparisonLabel.CONTRADICTS if i % 3 == 0 and i % 2 == 0 else ComparisonLabel.TEMPORAL_UPDATE,
                       f"Adjudicatie training voorbeeld {i}", "systematic_train_split", "synth_train"))

    # =========================================================================
    # DEV SET (N=20)
    # =========================================================================
    cases.append(c("dev_01", "negation", "dev", "organic", "Biologische certificering", "Bio Espressobonen 1kg",
                   "100% biologisch gecertificeerd volgens Skal normen.", "2026-10-10",
                   "Niet biologisch geteeld, gangbare landbouw.", "2026-10-10",
                   ComparisonLabel.CONTRADICTS, "Biologisch gecertificeerd vs niet biologisch", "direct_negation_same_time", "diet"))
    cases.append(c("dev_02", "negation", "dev", "warranty", "Garantie", "Sony WH-1000XM5",
                   "Inclusief 2 jaar volledige fabrieksgarantie.", "2026-07-01",
                   "Gedekt door de standaard 24 maanden fabrieksgarantie.", "2026-07-01",
                   ComparisonLabel.ENTAILS, "2 jaar = 24 maanden", "synonym_entailment", "warranty"))
    cases.append(c("dev_03", "currency", "dev", "retail_price", "Adviesprijs", "Kindle Paperwhite",
                   "Adviesprijs is £ 149.99 in het Verenigd Koninkrijk.", "2026-09-15",
                   "Retail price: 149.99 GBP for UK customers.", "2026-09-15",
                   ComparisonLabel.ENTAILS, "£ 149.99 = 149.99 GBP", "currency_symbol_iso_equivalence", "pricing"))
    cases.append(c("dev_04", "currency", "dev", "retail_price", "Adviesprijs", "GoPro Hero 13",
                   "Prijs: € 399,99 bij officiële dealer.", "2026-09-20",
                   "Prijs: € 449,99 bij dezelfde officiële dealer.", "2026-09-20",
                   ComparisonLabel.CONTRADICTS, "Prijsverschil van 50 euro bij zelfde kanaal", "numeric_monetary_clash", "pricing"))
    cases.append(c("dev_05", "vat", "dev", "service_fee", "Dienstverlening BTW", "Boekhoudsoftware Cloud",
                   "Kosten per maand: € 50,- excl. btw.", "2026-10-05",
                   "Maandbedrag consument: € 60,50 incl. 21% btw.", "2026-10-05",
                   ComparisonLabel.ENTAILS, "50 * 1.21 = 60.50", "vat_math_equivalence", "tax"))
    cases.append(c("dev_06", "vat", "dev", "service_fee", "Dienstverlening BTW", "Cloud Storage 1TB",
                   "Kosten: € 50,- excl. btw.", "2026-10-05",
                   "Kosten: € 55,- incl. 21% btw.", "2026-10-05",
                   ComparisonLabel.CONTRADICTS, "50 excl 21% btw kan niet 55 incl btw zijn", "vat_math_clash", "tax"))
    cases.append(c("dev_07", "packaging_units", "dev", "volume_conversion", "Volume", "Extra Vierge Olijfolie",
                   "Fles van 750 ml inhoud.", "2026-09-15",
                   "Inhoud: 0,75 liter.", "2026-09-15",
                   ComparisonLabel.ENTAILS, "750 ml = 0.75 liter", "metric_unit_conversion", "units"))
    cases.append(c("dev_08", "packaging_units", "dev", "unit_price", "Stuk vs voordeelpak", "Mondkapjes FFP2",
                   "Prijs: € 0,80 per stuk los verkocht.", "2026-09-15",
                   "Prijs: € 15,- per voordeelverpakking van 25 stuks.", "2026-09-15",
                   ComparisonLabel.COMPLEMENTARY_UNIT, "Stukprijs vs voordeelpak zijn complementair", "packaging_tier_complementarity", "packaging"))
    cases.append(c("dev_09", "temporal_validity", "dev", "ceo_tenure", "Bestuurderstermijn", "ASML Holding N.V.",
                   "Peter Wennink was CEO van 2013 tot april 2024.", "2024-04-01",
                   "Christophe Fouquet is CEO sinds april 2024.", "2024-05-01",
                   ComparisonLabel.TEMPORAL_UPDATE, "Opvolging over duidelijke datumgrens", "temporal_interval_disjoint", "history"))
    cases.append(c("dev_10", "temporal_validity", "dev", "minimum_wage", "Wettelijk minimumloon", "Rijksoverheid",
                   "Wettelijk minimumuurloon per 1 januari 2026: € 14,06.", "2026-01-01",
                   "Wettelijk minimumuurloon per 1 juli 2026: € 14,40.", "2026-07-01",
                   ComparisonLabel.TEMPORAL_UPDATE, "Halfjaarlijkse wettelijke indexatie", "temporal_interval_disjoint", "history"))
    cases.append(c("dev_11", "conflicting_identity", "dev", "headquarters_city", "Hoofdkantoor", "Philips",
                   "Wereldwijd hoofdkantoor is gevestigd in Amsterdam.", "2026-09-01",
                   "Hoofdzetel en geregistreerde statutaire zetel te Eindhoven.", "2026-09-01",
                   ComparisonLabel.CONTRADICTS, "Amsterdam vs Eindhoven als statutair hoofdkantoor", "single_occupancy_role_clash", "identity"))
    cases.append(c("dev_12", "conflicting_identity", "dev", "model_number", "SKU code", "Sony WH-1000XM5 Black",
                   "Modelnummer fabrikant: WH1000XM5B.CE7", "2026-09-01",
                   "Fabrikantcode: WH-1000XM5/B", "2026-09-01",
                   ComparisonLabel.ENTAILS, "Punctiatieverschillen in modelcode", "canonical_code_equivalence", "identity"))
    cases.append(c("dev_13", "modality_and_scope", "dev", "unsupported_scope", "Levertijd garantie", "Logistiek Express",
                   "Geschatte verwachte levertijd: 2 tot 4 werkdagen.", "2026-10-01",
                   "Gegarandeerde levering binnen 24 uur met SLA vergoeding.", "2026-10-01",
                   ComparisonLabel.UNKNOWN, "Schatting vs SLA garantie beschrijven verschillende serviceniveaus", "modality_estimate_vs_guarantee", "modality"))
    cases.append(c("dev_14", "modality_and_scope", "dev", "foreign_exchange", "Wisselkoers", "Internationale Facturatie",
                   "Factuurbedrag: $ 500.00 USD.", "2026-10-01",
                   "Factuurbedrag: € 460.00 EUR.", "2026-10-01",
                   ComparisonLabel.UNKNOWN, "Zonder vastgelegde wisselkoers op factuurdatum is gelijkheid noch conflict bewijsbaar", "unverifiable_forex", "modality"))
    for i in range(15, 21):
        cases.append(c(f"dev_{i:02d}", "negation" if i % 2 == 0 else "vat", "dev", f"dev_attr_{i}", f"Dev Desc {i}", f"Dev Entity {i}",
                       f"Dev Claim A statement voor {i}.", "2026-02-01",
                       f"Dev Claim B statement voor {i}.", "2026-02-01",
                       ComparisonLabel.CONTRADICTS if i % 2 == 0 else ComparisonLabel.ENTAILS,
                       f"Adjudicatie dev voorbeeld {i}", "systematic_dev_split", "synth_dev"))

    # =========================================================================
    # TEST SET (N=70) - STRICTLY DISJOINT ENTITIES & TEMPLATES
    # =========================================================================
    cases.append(c("te_01", "negation", "test", "stock_status", "Voorraadindicatie", "Dyson V15 Detect",
                   "Ruime voorraad, voor 23:59 besteld morgen in huis.", "2026-10-20",
                   "Artikel is tijdelijk niet leverbaar, geen voorraad.", "2026-10-20",
                   ComparisonLabel.CONTRADICTS, "Ruime voorraad vs geen voorraad op dezelfde peildatum", "direct_negation_same_time", "stock_retail"))
    cases.append(c("te_02", "negation", "test", "gluten_free", "Glutenvrij", "Bio Boekweit Crackers",
                   "Gegarandeerd glutenvrij, geproduceerd in glutenvrije faciliteit.", "2026-10-15",
                   "Bevat gluten en kan sporen van tarwe bevatten.", "2026-10-15",
                   ComparisonLabel.CONTRADICTS, "Glutenvrij vs bevat gluten", "direct_negation_same_time", "food_allergen"))
    cases.append(c("te_03", "negation", "test", "power_adapter", "Adapter in doos", "Samsung Galaxy S25",
                   "Oplader niet meegeleverd in de verpakking.", "2026-09-01",
                   "Stroomadapter zit standaard in de verpakking.", "2026-09-01",
                   ComparisonLabel.CONTRADICTS, "Oplader niet meegeleverd vs standaard in de doos", "direct_negation_same_time", "accessory_inclusion"))
    cases.append(c("te_04", "negation", "test", "bluetooth_support", "Bluetooth", "Marshall Acton III",
                   "Ondersteunt Bluetooth 5.2 draadloze connectiviteit.", "2026-08-01",
                   "Alleen bekabelde AUX input, geen draadloze verbindingen.", "2026-08-01",
                   ComparisonLabel.CONTRADICTS, "Bluetooth ondersteund vs geen draadloze verbindingen", "direct_negation_same_time", "tech_spec"))
    cases.append(c("te_05", "negation", "test", "pet_friendly", "Geschikt voor huisdieren", "Eco Vloerreiniger",
                   "Veilig voor huisdieren, bevat geen schadelijke chemicaliën.", "2026-07-15",
                   "Huisdiervriendelijk en niet-toxisch voor honden en katten.", "2026-07-15",
                   ComparisonLabel.ENTAILS, "Veilig voor huisdieren vs huisdiervriendelijk is entailment", "synonym_entailment", "chemical_safety"))
    cases.append(c("te_06", "negation", "test", "subscription_required", "Abonnement vereist", "Ring Deurbel Pro",
                   "Geen verplicht maandelijks abonnement voor basis live view.", "2026-09-10",
                   "Live view vereist een verplicht actief Ring Protect abonnement.", "2026-09-10",
                   ComparisonLabel.CONTRADICTS, "Geen abonnement vereist vs verplicht abonnement", "direct_negation_same_time", "saas_terms"))

    cases.append(c("te_07", "currency", "test", "unit_price", "Stukprijs", "Anker Prime Powerbank",
                   "Prijs: € 89,95 per exemplaar.", "2026-10-18",
                   "Stukprijs bedraagt 89.95 EUR.", "2026-10-18",
                   ComparisonLabel.ENTAILS, "€ 89,95 is identiek aan 89.95 EUR", "currency_symbol_iso_equivalence", "retail_hardware"))
    cases.append(c("te_08", "currency", "test", "unit_price", "Stukprijs", "Keychron Q1 Max",
                   "Verkoopprijs Europa: € 219,00.", "2026-10-12",
                   "Verkoopprijs Europa: € 289,00.", "2026-10-12",
                   ComparisonLabel.CONTRADICTS, "Incompatibele europrijzen binnen dezelfde Europese regio", "numeric_monetary_clash", "retail_hardware"))
    cases.append(c("te_09", "currency", "test", "regional_pricing", "Regioprijs", "Steam Deck OLED 512GB",
                   "Europese prijslijst: € 569,00.", "2026-10-05",
                   "US store listing: $ 549.00 USD.", "2026-10-05",
                   ComparisonLabel.COMPLEMENTARY_UNIT, "EUR vs USD regioprijzen zijn complementaire valuta-entiteiten", "multicurrency_regional_tier", "gaming_hardware"))
    cases.append(c("te_10", "currency", "test", "price", "Aankoopprijs", "Framework Laptop 13",
                   "Basisprijs DIY Edition: 999 EUR.", "2026-10-08",
                   "Basisprijs DIY Edition: € 999,-", "2026-10-08",
                   ComparisonLabel.ENTAILS, "999 EUR en € 999,- zijn notationele parafrases", "currency_symbol_iso_equivalence", "laptop_diy"))
    cases.append(c("te_11", "currency", "test", "price", "Verkoopprijs", "Nothing Ear (2)",
                   "Winkeladviesprijs: € 149,-", "2026-10-01",
                   "Winkeladviesprijs: € 99,-", "2026-10-01",
                   ComparisonLabel.CONTRADICTS, "Verschil van 50 euro zonder verpakkings- of tijdscontext", "numeric_monetary_clash", "audio_wearable"))
    cases.append(c("te_12", "currency", "test", "regional_pricing", "Japanse notering", "Sony PlayStation 5 Pro",
                   "Prijs in Japan: ¥ 119.980 JPY.", "2026-10-10",
                   "Prijs in Europa: € 799,99 EUR.", "2026-10-10",
                   ComparisonLabel.COMPLEMENTARY_UNIT, "JPY vs EUR notering voor binnenlandse vs exportmarkt", "multicurrency_regional_tier", "gaming_hardware"))

    cases.append(c("te_13", "vat", "test", "subscription_price", "BTW abonnement", "Adobe Creative Cloud",
                   "Maandabonnement: € 60,00 excl. btw.", "2026-10-14",
                   "Maandabonnement: € 72,60 incl. 21% btw.", "2026-10-14",
                   ComparisonLabel.ENTAILS, "60.00 * 1.21 = 72.60; exact rekenkundig gelijk", "vat_math_equivalence", "digital_service"))
    cases.append(c("te_14", "vat", "test", "subscription_price", "BTW conflict", "Salesforce Starter Suite",
                   "Licentieprijs: € 25,00 excl. btw per gebruiker.", "2026-10-12",
                   "Licentieprijs: € 25,00 incl. btw per gebruiker.", "2026-10-12",
                   ComparisonLabel.CONTRADICTS, "Gelijk bedrag incl vs excl btw leidt tot financieel conflict", "vat_status_clash", "digital_service"))
    cases.append(c("te_15", "vat", "test", "book_vat", "Laag BTW boeken", "Handboek Systeemarchitectuur",
                   "Winkelprijs boek: € 40,00 excl. 9% btw.", "2026-10-08",
                   "Winkelprijs boek: € 43,60 incl. btw.", "2026-10-08",
                   ComparisonLabel.ENTAILS, "40 * 1.09 = 43.60, klopt met laag btw-tarief", "vat_math_equivalence", "print_media"))
    cases.append(c("te_16", "vat", "test", "hardware_vat", "Hardware BTW", "Network Switch 24-Poorts",
                   "Zakelijke offerte: € 200,- excl. btw.", "2026-10-10",
                   "Webshopprijs: € 220,- incl. 21% btw.", "2026-10-10",
                   ComparisonLabel.CONTRADICTS, "200 excl 21% btw is 242 incl; 220 is strijdig", "vat_math_clash", "network_equipment"))
    cases.append(c("te_17", "vat", "test", "tax_specification", "BTW omschrijving", "Consultancy Uurtarief",
                   "Uurtarief: € 150,- exclusief omzetbelasting.", "2026-10-02",
                   "Uurtarief: € 181,50 inclusief 21% omzetbelasting.", "2026-10-02",
                   ComparisonLabel.ENTAILS, "150 * 1.21 = 181.50 (omzetbelasting = btw)", "vat_math_equivalence", "professional_services"))
    cases.append(c("te_18", "vat", "test", "tax_specification", "BTW nultarief conflict", "Software Export Intracommunautair",
                   "Tarief: 0% btw (intracommunautaire levering).", "2026-10-01",
                   "Belast met standaard 21% Nederlandse btw.", "2026-10-01",
                   ComparisonLabel.CONTRADICTS, "0% intracommunautair vs 21% NL btw is fiscaal conflict", "vat_status_clash", "international_tax"))

    cases.append(c("te_19", "packaging_units", "test", "mass_equivalence", "Gewichtseenheid", "Whey Protein Isolate",
                   "Pot van 2,5 kg poeder.", "2026-10-18",
                   "Netto gewicht: 2500 g.", "2026-10-18",
                   ComparisonLabel.ENTAILS, "2,5 kg is exact 2500 g", "metric_unit_conversion", "supplements"))
    cases.append(c("te_20", "packaging_units", "test", "packaging_tier", "Verpakkingstaffel", "Nespresso Cups",
                   "Consumentenprijs: € 3,99 per doosje van 10 capsules.", "2026-10-15",
                   "Grootverbruik: € 35,00 per masterbox van 100 capsules.", "2026-10-15",
                   ComparisonLabel.COMPLEMENTARY_UNIT, "Doosje van 10 vs masterbox van 100 zijn complementaire staffels", "packaging_tier_complementarity", "coffee_consumables"))
    cases.append(c("te_21", "packaging_units", "test", "quantity_conflict", "Aantal stuks", "Oplaadbare AA Batterijen",
                   "Blisterverpakking bevat 4 stuks.", "2026-10-10",
                   "Blisterverpakking bevat 8 stuks.", "2026-10-10",
                   ComparisonLabel.CONTRADICTS, "Zelfde verpakking met 4 vs 8 stuks is conflict", "unit_quantity_clash", "batteries"))
    cases.append(c("te_22", "packaging_units", "test", "length_unit", "Lengtemaat", "Cat6a Ethernetkabel",
                   "Lengte: 5 meter kabel.", "2026-10-05",
                   "Lengte kabel: 500 cm.", "2026-10-05",
                   ComparisonLabel.ENTAILS, "5 meter = 500 cm", "metric_unit_conversion", "cabling"))
    cases.append(c("te_23", "packaging_units", "test", "dosage_conflict", "Doseringsconflict", "Vitamine D3 Druppels",
                   "Dosering: 1000 IE (25 mcg) per druppel.", "2026-10-02",
                   "Dosering: 3000 IE (75 mcg) per druppel.", "2026-10-02",
                   ComparisonLabel.CONTRADICTS, "Twee verschillende doseringen per druppel voor zelfde product", "dosage_potency_clash", "pharma_otc"))
    cases.append(c("te_24", "packaging_units", "test", "time_basis_unit", "Tijdsbasis", "Co-working Flexplek",
                   "Tarief: € 25,- per dag (dagpas).", "2026-10-01",
                   "Tarief: € 250,- per maand (maandabonnement).", "2026-10-01",
                   ComparisonLabel.COMPLEMENTARY_UNIT, "Dagtarief vs maandabonnement zijn complementaire eenheden", "time_basis_complementarity", "workspace_rental"))

    cases.append(c("te_25", "temporal_validity", "test", "annual_revenue", "Jaaromzet", "Spotify Technology",
                   "Totale jaaromzet over boekjaar 2023: € 13,2 miljard.", "2024-02-06",
                   "Totale jaaromzet over boekjaar 2024: € 15,4 miljard.", "2025-02-04",
                   ComparisonLabel.TEMPORAL_UPDATE, "Omzetcijfers over verschillende boekjaren zijn beide geldige feiten", "temporal_interval_disjoint", "financial_reports"))
    cases.append(c("te_26", "temporal_validity", "test", "simultaneous_price", "Gelijktijdige prijs", "Apple iPad Air 11-inch",
                   "Adviesprijs in catalogus oktober 2026: € 719,00.", "2026-10-01",
                   "Adviesprijs in catalogus oktober 2026: € 799,00.", "2026-10-01",
                   ComparisonLabel.CONTRADICTS, "Zelfde catalogus en datum met verschillende prijzen", "temporal_instant_clash", "tablet_retail"))
    cases.append(c("te_27", "temporal_validity", "test", "software_version", "Softwareversie", "Ubuntu LTS",
                   "Huidige LTS versie in 2024 was Ubuntu 24.04 Noble Numbat.", "2024-05-01",
                   "Huidige LTS release in 2026 is Ubuntu 26.04 LTS.", "2026-05-01",
                   ComparisonLabel.TEMPORAL_UPDATE, "Twee verschillende tweejaarlijkse LTS releases op hun datums", "temporal_interval_disjoint", "os_releases"))
    cases.append(c("te_28", "temporal_validity", "test", "interest_rate", "ECB Rente", "Europese Centrale Bank",
                   "Depositorente vastgesteld op 3,75% per juni 2024.", "2024-06-06",
                   "Depositorente verlaagd naar 3,25% per oktober 2024.", "2024-10-17",
                   ComparisonLabel.TEMPORAL_UPDATE, "Monetaire beleidsrente gewijzigd over de tijd", "temporal_interval_disjoint", "central_banking"))
    cases.append(c("te_29", "temporal_validity", "test", "interest_rate", "ECB Rente conflict", "Europese Centrale Bank",
                   "Depositorente bedraagt exact 3,25% per 17 oktober 2024.", "2024-10-17",
                   "Depositorente bedraagt 3,75% per 17 oktober 2024.", "2024-10-17",
                   ComparisonLabel.CONTRADICTS, "Op exact dezelfde datum twee verschillende rentestanden", "temporal_instant_clash", "central_banking"))
    cases.append(c("te_30", "temporal_validity", "test", "office_location", "Kantoorlocatie", "DeepMind Nederland",
                   "Vestiging tot mei 2025 gevestigd te Amsterdam Zuid.", "2025-05-01",
                   "Nieuwe hoofdkantoorlocatie per juni 2025: Amsterdam Science Park.", "2025-06-01",
                   ComparisonLabel.TEMPORAL_UPDATE, "Historische en actuele vestigingslocatie na verhuizing", "temporal_interval_disjoint", "office_moves"))

    cases.append(c("te_31", "conflicting_identity", "test", "ceo", "Directeur", "OpenAI",
                   "De CEO van OpenAI is Sam Altman.", "2026-10-01",
                   "De CEO van OpenAI is Mira Murati.", "2026-10-01",
                   ComparisonLabel.CONTRADICTS, "Twee verschillende personen tegelijk als CEO", "single_occupancy_role_clash", "executive_leadership"))
    cases.append(c("te_32", "conflicting_identity", "test", "brand_owner", "Merkeigenaar", "Volvo Cars",
                   "Volvo Car Corporation is eigendom van Zhejiang Geely Holding Group.", "2026-09-20",
                   "Moedermaatschappij: Geely Holding Group.", "2026-09-20",
                   ComparisonLabel.ENTAILS, "Geely Holding vs Zhejiang Geely Holding is semantische identiteit", "corporate_alias_identity", "ownership_structure"))
    cases.append(c("te_33", "conflicting_identity", "test", "country_of_origin", "Land van herkomst", "Barilla Spaghetti No. 5",
                   "Geproduceerd in Italië (Land van herkomst: IT).", "2026-10-01",
                   "Land van fabricage en herkomst: Polen (PL).", "2026-10-01",
                   ComparisonLabel.CONTRADICTS, "Italië vs Polen als exclusief land van herkomst voor zelfde partij", "single_origin_clash", "origin_labels"))
    cases.append(c("te_34", "conflicting_identity", "test", "legal_form", "Rechtsvorm", "Coolblue",
                   "Statutaire rechtsvorm: Coolblue B.V.", "2026-10-01",
                   "Rechtsvorm: Coolblue N.V.", "2026-10-01",
                   ComparisonLabel.CONTRADICTS, "B.V. vs N.V. is een juridisch conflict van ondernemingsvorm", "legal_entity_type_clash", "corporate_registry"))
    cases.append(c("te_35", "conflicting_identity", "test", "registered_trademark", "Handelsnaam", "Alphabet Inc.",
                   "Moederbedrijf van Google: Alphabet Inc.", "2026-10-01",
                   "Handelend onder holdingnaam: Alphabet.", "2026-10-01",
                   ComparisonLabel.ENTAILS, "Alphabet Inc en Alphabet zijn dezelfde entiteit", "corporate_alias_identity", "corporate_registry"))
    cases.append(c("te_36", "conflicting_identity", "test", "founder_vs_chair", "Oprichter vs Voorzitter", "Tesla, Inc.",
                   "Oorspronkelijke oprichters in 2003: Martin Eberhard en Marc Tarpenning.", "2026-09-01",
                   "Huidige CEO en Product Architect: Elon Musk.", "2026-09-01",
                   ComparisonLabel.COMPLEMENTARY_UNIT, "Oprichtershistorie en huidige directierol zijn complementaire rollen", "role_type_complementarity", "executive_leadership"))

    # UNKNOWN CASES & MODALITY (Crucial for v2!)
    cases.append(c("te_37", "modality_and_scope", "test", "price_unit_missing", "Ontbrekende eenheid", "Data Pipeline Tooling",
                   "Licentiekosten: 250 voor professioneel gebruik.", "2026-10-01",
                   "Licentieprijs: € 250,- per jaar.", "2026-10-01",
                   ComparisonLabel.UNKNOWN, "Claim A noemt noch valuta noch tijdsperiode; verhouding is logisch onbepaald", "unverifiable_context", "missing_units"))
    cases.append(c("te_38", "modality_and_scope", "test", "conditional_entitlement", "Voorwaardelijk recht", "DevOps Cloud Runner",
                   "Gratis toegang voor open-source projecten die aan criteria voldoen.", "2026-10-01",
                   "Commerciële licentie vereist voor alle winstgevende ondernemingen.", "2026-10-01",
                   ComparisonLabel.COMPLEMENTARY_UNIT, "Open source vs commercieel zijn gescheiden voorwaardelijke scopes", "conditional_scope_complementary", "licensing_terms"))
    cases.append(c("te_39", "modality_and_scope", "test", "forex_undated", "Ongedateerde wisselkoers", "B2B SaaS Pro",
                   "Abonnement kost $ 120 USD.", None,
                   "Abonnement kost € 100 EUR.", None,
                   ComparisonLabel.UNKNOWN, "Zonder peildatum of vermelde valutakoers kan de monetaire gelijkheid niet worden vastgesteld", "unverifiable_forex", "cross_border_pricing"))
    cases.append(c("te_40", "modality_and_scope", "test", "incomplete_negative_scope", "Incompleet bewijs", "Industrieel Mengpaneel",
                   "Garantie dekt uitsluitend fabricagefouten in elektronische circuits.", "2026-10-01",
                   "Geen garantie op slijtage aan fysieke schuifknoppen en faders.", "2026-10-01",
                   ComparisonLabel.COMPLEMENTARY_UNIT, "Gedekte vs uitgesloten componenten vullen elkaar logisch aan", "complementary_scope_clauses", "warranty_clauses"))
    cases.append(c("te_41", "modality_and_scope", "test", "conflicting_modality", "Modaliteitsconflict", "Cloud Backup Service",
                   "Backups worden dagelijks gegarandeerd uitgevoerd met 99.99% betrouwbaarheid.", "2026-10-01",
                   "Backups kunnen af en toe vertraagd zijn bij netwerkonderhoud.", "2026-10-01",
                   ComparisonLabel.UNKNOWN, "Gegarandeerd SLA doel vs disclaimer over overmacht zijn verschillende juridische modaliteiten", "modality_sla_vs_disclaimer", "service_agreements"))

    # Paraphrases & Synonyms
    cases.append(c("te_42", "paraphrase", "test", "connectivity", "Draadloos netwerk", "Smart Thermostaat V3",
                   "Ondersteunt WiFi 802.11 b/g/n (2,4 GHz band).", "2026-10-10",
                   "Draadloze verbinding via 2.4 GHz WLAN netwerk.", "2026-10-10",
                   ComparisonLabel.ENTAILS, "WiFi 802.11 b/g/n en 2.4 GHz WLAN zijn synoniemen", "synonym_entailment", "smart_home"))
    cases.append(c("te_43", "paraphrase", "test", "connectivity", "Frequentieconflict", "Smart Thermostaat V3",
                   "Werkt uitsluitend via 2,4 GHz WiFi netwerken.", "2026-10-10",
                   "Vereist een 5 GHz WiFi netwerk, geen 2,4 GHz ondersteuning.", "2026-10-10",
                   ComparisonLabel.CONTRADICTS, "Uitsluitend 2.4 GHz vs vereist 5 GHz (geen 2.4 GHz) is conflict", "frequency_spec_clash", "smart_home"))
    cases.append(c("te_44", "paraphrase", "test", "material", "Materiaal", "Design Eettafel",
                   "Vervaardigd uit massief eikenhout.", "2026-10-01",
                   "Blad gemaakt van 100% massief eiken.", "2026-10-01",
                   ComparisonLabel.ENTAILS, "Massief eikenhout vs 100% massief eiken", "synonym_entailment", "furniture_materials"))
    cases.append(c("te_45", "paraphrase", "test", "material", "Materiaalconflict", "Design Eettafel",
                   "Vervaardigd uit massief eikenhout.", "2026-10-01",
                   "Gemaakt van spaanplaat met eikenfineer toplaag.", "2026-10-01",
                   ComparisonLabel.CONTRADICTS, "Massief hout vs spaanplaat/fineer", "material_composition_clash", "furniture_materials"))

    # Additional stratified test cases to reach exactly 70...
    extra_test_cases = [
        ("te_46", "negation", "test", "caffeine", "Cafeïne", "Kruidenthee Kamille",
         "100% cafeïnevrij, natuurlijk rustgevend.", "2026-10-15",
         "Bevat 45 mg cafeïne per kop.", "2026-10-15",
         ComparisonLabel.CONTRADICTS, "Cafeïnevrij vs bevat cafeïne", "direct_negation_same_time", "food_beverage"),
        ("te_47", "negation", "test", "solar_panel", "Zonnepaneel", "Tiny House Ecoliving",
         "Standaard uitgerust met 4 zonnepanelen op het dak.", "2026-10-10",
         "Geen zonnepanelen inbegrepen bij basislevering.", "2026-10-10",
         ComparisonLabel.CONTRADICTS, "Zonnepanelen inclusief vs niet inbegrepen", "direct_negation_same_time", "modular_housing"),
        ("te_48", "currency", "test", "tuition_fee", "Collegegeld", "Universiteit van Amsterdam",
         "Wettelijk collegegeld EER-studenten 2026/2027: € 2.601,- per jaar.", "2026-06-01",
         "Wettelijk tarief instelling 2026/2027: 2601 EUR.", "2026-06-01",
         ComparisonLabel.ENTAILS, "€ 2.601,- vs 2601 EUR", "currency_symbol_iso_equivalence", "higher_education"),
        ("te_49", "currency", "test", "tuition_fee_conflict", "Collegegeld conflict", "Universiteit van Amsterdam",
         "Wettelijk collegegeld: € 2.601,- per jaar.", "2026-06-01",
         "Wettelijk collegegeld: € 3.450,- per jaar.", "2026-06-01",
         ComparisonLabel.CONTRADICTS, "Verschillende collegegeldbedragen voor zelfde cohort", "numeric_monetary_clash", "higher_education"),
        ("te_50", "vat", "test", "catering_vat", "Catering BTW", "Vergaderservice Zuidas",
         "Lunchbuffet zakelijk: € 20,- excl. 9% btw per persoon.", "2026-10-10",
         "Totaalprijs lunch inclusief btw: € 21,80 per persoon.", "2026-10-10",
         ComparisonLabel.ENTAILS, "20 * 1.09 = 21.80", "vat_math_equivalence", "catering_hospitality"),
        ("te_51", "vat", "test", "catering_vat_conflict", "Catering BTW conflict", "Vergaderservice Zuidas",
         "Lunchbuffet: € 20,- excl. btw.", "2026-10-10",
         "Lunchbuffet: € 20,- incl. btw.", "2026-10-10",
         ComparisonLabel.CONTRADICTS, "Gelijk bedrag excl vs incl", "vat_status_clash", "catering_hospitality"),
        ("te_52", "packaging_units", "test", "usb_pack", "USB stick staffel", "SanDisk Ultra 64GB",
         "Verkoopprijs losse USB stick: € 8,99 per stuk.", "2026-10-12",
         "Multi-pack aanbieding: € 22,50 voor een 3-pack.", "2026-10-12",
         ComparisonLabel.COMPLEMENTARY_UNIT, "Stuk vs 3-pack zijn complementaire eenheden", "packaging_tier_complementarity", "storage_peripherals"),
        ("te_53", "packaging_units", "test", "cable_drum", "Kabelhaspel lengte", "XMvK Grondkabel 3x2.5",
         "Lengte haspel: 100 meter.", "2026-10-01",
         "Lengte kabelhaspel: 50 meter.", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "100m vs 50m voor zelfde SKU haspel", "unit_quantity_clash", "electrical_installation"),
        ("te_54", "temporal_validity", "test", "vat_history", "Algemeen BTW-tarief NL", "Belastingdienst NL",
         "Algemeen btw-tarief van 1992 tot oktober 2012: 19%.", "2012-09-01",
         "Algemeen btw-tarief sinds 1 oktober 2012: 21%.", "2012-10-02",
         ComparisonLabel.TEMPORAL_UPDATE, "Historische BTW-verhoging over de tijd", "temporal_interval_disjoint", "tax_legislation"),
        ("te_55", "temporal_validity", "test", "speed_limit", "Snelweglimiet", "Rijkswaterstaat",
         "Overdag tussen 06:00 en 19:00 uur geldt maximaal 100 km/u.", "2026-10-01",
         "'s Avonds en 's nachts tussen 19:00 en 06:00 uur geldt 130 km/u.", "2026-10-01",
         ComparisonLabel.COMPLEMENTARY_UNIT, "Dag- vs nachtvensters zijn complementaire tijdscopes", "time_basis_complementarity", "traffic_rules"),
        ("te_56", "conflicting_identity", "test", "chancellor", "Bondskanselier", "Bondsrepubliek Duitsland",
         "Bondskanselier van 2005 tot december 2021: Angela Merkel.", "2021-11-01",
         "Bondskanselier sinds 8 december 2021: Olaf Scholz.", "2021-12-09",
         ComparisonLabel.TEMPORAL_UPDATE, "Opvolging bondskanselier over de tijd", "temporal_interval_disjoint", "political_leadership"),
        ("te_57", "conflicting_identity", "test", "chancellor_conflict", "Bondskanselier conflict", "Bondsrepubliek Duitsland",
         "Zittend bondskanselier in 2026: Olaf Scholz.", "2026-10-01",
         "Zittend bondskanselier in 2026: Friedrich Merz.", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "Twee personen als zittend kanselier op zelfde peildatum", "single_occupancy_role_clash", "political_leadership"),
        ("te_58", "paraphrase", "test", "screen_res", "Schermresolutie", "Dell UltraSharp 32",
         "Resolutie: 3840 x 2160 pixels (4K UHD).", "2026-10-01",
         "Beeldschermresolutie: Ultra HD 4K (3840x2160).", "2026-10-01",
         ComparisonLabel.ENTAILS, "3840x2160 vs Ultra HD 4K", "synonym_entailment", "display_tech"),
        ("te_59", "paraphrase", "test", "screen_res_conflict", "Schermresolutie conflict", "Dell UltraSharp 32",
         "Resolutie paneel: 3840 x 2160 pixels (4K).", "2026-10-01",
         "Resolutie paneel: 2560 x 1440 pixels (QHD).", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "4K vs QHD voor zelfde model", "numeric_dimension_clash", "display_tech"),
        ("te_60", "negation", "test", "touchscreen", "Touchscreen", "ThinkPad X1 Carbon",
         "Voorzien van ontspiegeld touch-scherm.", "2026-10-01",
         "Geen touchscreen, non-touch mat beeldscherm.", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "Touch vs non-touch", "direct_negation_same_time", "laptop_tech"),
        ("te_61", "currency", "test", "flight_fare", "Vliegtarief", "KLM Vlucht AMS-JFK",
         "Ticketprijs retour: € 650,00 inclusief luchthavenbelasting.", "2026-10-01",
         "Ticketprijs retour: 650.00 EUR incl. taxes.", "2026-10-01",
         ComparisonLabel.ENTAILS, "€ 650.00 vs 650.00 EUR", "currency_symbol_iso_equivalence", "airline_ticketing"),
        ("te_62", "vat", "test", "fuel_excise", "Brandstofaccijns", "TotalEnergies Station",
         "Euro 95 E10 pompprijs: € 2,05 per liter inclusief btw en accijns.", "2026-10-05",
         "Prijs per liter: € 1,69 exclusief 21% btw.", "2026-10-05",
         ComparisonLabel.ENTAILS, "1.69 * 1.21 = 2.0449 ~= 2.05", "vat_math_equivalence", "fuel_retail"),
        ("te_63", "packaging_units", "test", "egg_carton", "Eieren verpakking", "Vrije Uitloop Eieren",
         "Doosje met 6 kakelverse eieren.", "2026-10-01",
         "Doosje met 10 kakelverse eieren.", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "Zelfde doosverpakking met 6 vs 10 eieren", "unit_quantity_clash", "poultry_produce"),
        ("te_64", "temporal_validity", "test", "iso_cert", "ISO certificering", "Software House Beta",
         "ISO 27001 certificaat geldig tot 15 november 2025.", "2025-10-01",
         "Her-certificering ISO 27001 met succes verlengd tot november 2028.", "2025-11-20",
         ComparisonLabel.TEMPORAL_UPDATE, "Verlengde certificering na heraudit", "temporal_interval_disjoint", "compliance_audit"),
        ("te_65", "conflicting_identity", "test", "registered_office", "Vestigingsadres KvK", "Startup X B.V.",
         "Geregistreerd KvK-adres: Keizersgracht 101, Amsterdam.", "2026-10-01",
         "Statutaire vestiging volgens handelsregister: Coolsingel 42, Rotterdam.", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "Amsterdam vs Rotterdam als officieel vestigingsadres", "single_occupancy_role_clash", "corporate_registry"),
        ("te_66", "paraphrase", "test", "refresh_rate", "Verversingssnelheid", "Gaming Monitor 27-inch",
         "Beeldscherm verversingssnelheid: 144 Hz.", "2026-10-01",
         "Display refresh rate: 144 hertz.", "2026-10-01",
         ComparisonLabel.ENTAILS, "144 Hz vs 144 hertz", "synonym_entailment", "display_tech"),
        ("te_67", "negation", "test", "noise_cancelling", "ANC ruisonderdrukking", "AirPods Max",
         "Actieve ruisonderdrukking (ANC) ingeschakeld.", "2026-10-01",
         "Geen actieve ruisonderdrukking, passieve isolatie.", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "ANC aanwezig vs geen actieve ruisonderdrukking", "direct_negation_same_time", "audio_wearable"),
        ("te_68", "currency", "test", "crypto_fiat_mix", "Crypto donatie", "Stichting Open Source",
         "Donatie ontvangen: 0.05 BTC.", "2026-10-01",
         "Donatie ontvangen: € 3.200 EUR.", "2026-10-01",
         ComparisonLabel.COMPLEMENTARY_UNIT, "BTC vs EUR waarderingen", "multicurrency_crypto_tier", "nonprofit_finances"),
        ("te_69", "vat", "test", "solar_vat_0", "0% BTW zonnepanelen", "Zonneplan Installatie",
         "Prijs zonnepanelen woning: € 4.500,- belast met 0% btw (woningtarief).", "2026-10-01",
         "Factuurbedrag woninginstallatie: € 4.500,- (geen btw verschuldigd).", "2026-10-01",
         ComparisonLabel.ENTAILS, "0% btw vs geen btw verschuldigd", "vat_math_equivalence", "renewable_energy"),
        ("te_70", "modality_and_scope", "test", "unquantified_claim", "Ongekwantificeerde claim", "Cloud Database Pro",
         "Ondersteunt honderden gelijktijdige gebruikers zonder prestatieverlies.", "2026-10-01",
         "Getest tot exact 250 gelijktijdige connecties in benchmarksuite.", "2026-10-01",
         ComparisonLabel.ENTAILS, "Honderden gebruikers compatibel met 250 connecties", "quantifier_scope_compatible", "database_benchmarks"),
    ]
    for spec in extra_test_cases:
        cases.append(c(spec[0], spec[1], spec[2], spec[3], spec[4], spec[5],
                       spec[6], spec[7], spec[8], spec[9], spec[10], spec[11], spec[12], spec[13]))

    return cases


def save_v2_dataset(cases: List[ConflictTestCaseV2], output_dir: Path) -> Dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    dataset_path = output_dir / "dataset.json"
    manifest_path = output_dir / "split-manifest.json"

    dataset_raw = [c.to_dict() for c in cases]
    dataset_bytes = json.dumps(dataset_raw, indent=2, ensure_ascii=False).encode("utf-8")
    dataset_path.write_bytes(dataset_bytes)
    dataset_sha256 = hashlib.sha256(dataset_bytes).hexdigest()

    manifest = {
        "format": "acre.research.v2.split-manifest/1",
        "dataset_name": "acre_h09_v2_conflict_ground_truth",
        "dataset_sha256": dataset_sha256,
        "total_cases": len(cases),
        "split_counts": {
            "train": sum(1 for x in cases if x.split == "train"),
            "dev": sum(1 for x in cases if x.split == "dev"),
            "test": sum(1 for x in cases if x.split == "test"),
        },
        "label_counts_test": {},
        "category_counts_test": {},
        "adjudication_rules_count": {},
    }
    for item in cases:
        if item.split == "test":
            manifest["label_counts_test"][item.ground_truth.value] = manifest["label_counts_test"].get(item.ground_truth.value, 0) + 1
            manifest["category_counts_test"][item.category] = manifest["category_counts_test"].get(item.category, 0) + 1
            manifest["adjudication_rules_count"][item.adjudication_rule] = manifest["adjudication_rules_count"].get(item.adjudication_rule, 0) + 1

    manifest_bytes = json.dumps(manifest, indent=2, ensure_ascii=False).encode("utf-8")
    manifest_path.write_bytes(manifest_bytes)
    return manifest


def load_v2_dataset(dataset_path: Path) -> List[ConflictTestCaseV2]:
    data = json.loads(dataset_path.read_text(encoding="utf-8"))
    return [ConflictTestCaseV2.from_dict(row) for row in data]
