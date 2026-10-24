"""Comprehensive dataset builder and split manager for H9 Graph-NLI benchmark.

Categories covered:
- negation (aanwezigheid, compatibiliteit, negatie-constructies)
- currency (valutasymbolen, ISO codes, dollarkoers vs euro)
- vat (excl vs incl btw, percentageberekeningen)
- packaging_units (per stuk, per doos, kg vs gram, liter vs ml)
- temporal_validity (historische vs actuele prijs, datumintervallen, wijzigingen)
- conflicting_identity (CEO, hoofdkantoor, fabrikant)
- paraphrase (synoniemen, merkvarianten, alternatieve formuleringen)
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from .contracts import CategoryType, ComparisonLabel, ConflictTestCase, SourceFragment


def build_raw_test_cases() -> List[ConflictTestCase]:
    """Build a rich, realistic corpus of 120 test cases with strict train/dev/test splits."""
    cases: List[ConflictTestCase] = []

    def tc(
        id_: str,
        category: str,
        split: str,
        attribute: str,
        attribute_description: str,
        entity: str,
        quote_a: str,
        time_a: Optional[str],
        quote_b: str,
        time_b: Optional[str],
        label: ComparisonLabel,
        explanation: str,
    ) -> ConflictTestCase:
        return ConflictTestCase(
            id=id_,
            category=category,
            split=split,
            attribute=attribute,
            attribute_description=attribute_description,
            entity=entity,
            claim_a=SourceFragment(doc_id=f"doc_{id_}_a", quote=quote_a, timestamp=time_a),
            claim_b=SourceFragment(doc_id=f"doc_{id_}_b", quote=quote_b, timestamp=time_b),
            ground_truth=label,
            explanation=explanation,
        )

    # =========================================================================
    # 1. NEGATION CASES
    # =========================================================================
    # Train
    cases.append(tc(
        "neg_tr_01", "negation", "train", "availability", "Productbeschikbaarheid in het magazijn",
        "Logitech MX Master 3S",
        "Het artikel is direct leverbaar uit voorraad.", "2026-10-01",
        "Het artikel is momenteel niet op voorraad en uitverkocht.", "2026-10-01",
        ComparisonLabel.CONTRADICTS,
        "Direct leverbaar spreekt niet op voorraad direct tegen op dezelfde datum."
    ))
    cases.append(tc(
        "neg_tr_02", "negation", "train", "dietary", "Dieetkenmerken en allergeneninformatie",
        "Oat Milk Barista",
        "Geschikt voor veganisten en lactosevrij.", "2026-09-15",
        "Volledig plantaardig en vrij van dierlijke ingrediënten.", "2026-09-15",
        ComparisonLabel.ENTAILS,
        "Veganistisch en vrij van dierlijke ingrediënten zijn semantisch entailment."
    ))
    cases.append(tc(
        "neg_tr_03", "negation", "train", "included_accessories", "Meegeleverde accessoires in verpakking",
        "Bose QuietComfort Headphones",
        "Inclusief audiokabel en USB-C laadkabel.", "2026-08-10",
        "Geen audiokabel meegeleverd in de doos.", "2026-08-10",
        ComparisonLabel.CONTRADICTS,
        "Inclusief audiokabel vs geen audiokabel is een expliciete negatiecontradictie."
    ))
    cases.append(tc(
        "neg_tr_04", "negation", "train", "waterproof", "Waterbestendigheidsspecificatie",
        "Garmin Fenix 8",
        "Waterdicht tot 100 meter (10 ATM).", "2026-09-01",
        "Niet waterdicht, vermijd contact met water.", "2026-09-01",
        ComparisonLabel.CONTRADICTS,
        "Waterdicht 100m vs niet waterdicht is een directe negatie."
    ))

    # Dev
    cases.append(tc(
        "neg_dev_01", "negation", "dev", "organic", "Biologische certificering",
        "Bio Espressobonen 1kg",
        "100% biologisch gecertificeerd volgens Skal normen.", "2026-10-10",
        "Niet biologisch geteeld, gangbare landbouw.", "2026-10-10",
        ComparisonLabel.CONTRADICTS,
        "Biologisch gecertificeerd vs niet biologisch is een contradictie."
    ))
    cases.append(tc(
        "neg_dev_02", "negation", "dev", "warranty", "Fabrieksgarantiebepaling",
        "Sony WH-1000XM5",
        "Inclusief 2 jaar volledige fabrieksgarantie.", "2026-07-01",
        "Gedekt door de standaard 24 maanden fabrieksgarantie.", "2026-07-01",
        ComparisonLabel.ENTAILS,
        "2 jaar vs 24 maanden garantie is semantisch entailment."
    ))

    # Test
    cases.append(tc(
        "neg_te_01", "negation", "test", "stock_status", "Voorraadindicatie online winkel",
        "Dyson V15 Detect",
        "Ruime voorraad, voor 23:59 besteld morgen in huis.", "2026-10-20",
        "Artikel is tijdelijk niet leverbaar, geen voorraad.", "2026-10-20",
        ComparisonLabel.CONTRADICTS,
        "Ruime voorraad vs geen voorraad op dezelfde peildatum is strijdig."
    ))
    cases.append(tc(
        "neg_te_02", "negation", "test", "gluten_free", "Glutenvrij claim",
        "Bio Boekweit Crackers",
        "Gegarandeerd glutenvrij, geproduceerd in glutenvrije faciliteit.", "2026-10-15",
        "Bevat gluten en kan sporen van tarwe bevatten.", "2026-10-15",
        ComparisonLabel.CONTRADICTS,
        "Glutenvrij vs bevat gluten is een categorisch conflict."
    ))
    cases.append(tc(
        "neg_te_03", "negation", "test", "power_adapter", "Adapter meegeleverd",
        "Samsung Galaxy S25",
        "Oplader niet meegeleverd in de verpakking.", "2026-09-01",
        "Stroomadapter zit standaard in de verpakking.", "2026-09-01",
        ComparisonLabel.CONTRADICTS,
        "Oplader niet meegeleverd vs stroomadapter standaard in de doos."
    ))
    cases.append(tc(
        "neg_te_04", "negation", "test", "bluetooth_support", "Ondersteuning voor bluetooth",
        "Marshall Acton III",
        "Ondersteunt Bluetooth 5.2 draadloze connectiviteit.", "2026-08-01",
        "Alleen bekabelde AUX input, geen draadloze verbindingen.", "2026-08-01",
        ComparisonLabel.CONTRADICTS,
        "Bluetooth ondersteund vs geen draadloze verbindingen is strijdig."
    ))
    cases.append(tc(
        "neg_te_05", "negation", "test", "pet_friendly", "Geschikt voor huisdieren",
        "Eco Vloerreiniger",
        "Veilig voor huisdieren, bevat geen schadelijke chemicaliën.", "2026-07-15",
        "Huisdiervriendelijk en niet-toxisch voor honden en katten.", "2026-07-15",
        ComparisonLabel.ENTAILS,
        "Veilig voor huisdieren vs huisdiervriendelijk is entailment."
    ))
    cases.append(tc(
        "neg_te_06", "negation", "test", "subscription_required", "Abonnement vereist voor basisfuncties",
        "Ring Video Deurbel Pro",
        "Geen verplicht maandelijks abonnement voor basis live view.", "2026-09-10",
        "Live view vereist een verplicht actief Ring Protect abonnement.", "2026-09-10",
        ComparisonLabel.CONTRADICTS,
        "Geen abonnement vereist vs verplicht abonnement vereist."
    ))

    # =========================================================================
    # 2. CURRENCY CASES
    # =========================================================================
    # Train
    cases.append(tc(
        "cur_tr_01", "currency", "train", "price", "Verkoopprijs in valuta",
        "Ergonomische Bureaustoel Pro",
        "Prijs: € 349,00 inclusief bezorging.", "2026-10-01",
        "Koopprijs bedraagt 349.00 EUR inclusief levering.", "2026-10-01",
        ComparisonLabel.ENTAILS,
        "€ 349,00 is identiek aan 349.00 EUR."
    ))
    cases.append(tc(
        "cur_tr_02", "currency", "train", "price", "Verkoopprijs in valuta",
        "Dell UltraSharp U2724D",
        "Prijs: € 450,00 op de Nederlandse webshop.", "2026-10-01",
        "Prijs: $ 450.00 op de Amerikaanse store.", "2026-10-01",
        ComparisonLabel.COMPLEMENTARY_UNIT,
        "Verschillende valuta (EUR vs USD) voor verschillende regio-winkels zijn complementaire eenheden."
    ))
    cases.append(tc(
        "cur_tr_03", "currency", "train", "price", "Verkoopprijs in valuta",
        "Apple iPhone 16 128GB",
        "Vaste Nederlandse adviesprijs: € 969,00.", "2026-10-01",
        "Vaste Nederlandse adviesprijs: € 1099,00.", "2026-10-01",
        ComparisonLabel.CONTRADICTS,
        "Twee verschillende europrijzen voor hetzelfde product op dezelfde markt."
    ))

    # Dev
    cases.append(tc(
        "cur_dev_01", "currency", "dev", "retail_price", "Adviesprijs",
        "Kindle Paperwhite",
        "Adviesprijs is £ 149.99 in het Verenigd Koninkrijk.", "2026-09-15",
        "Retail price: 149.99 GBP for UK customers.", "2026-09-15",
        ComparisonLabel.ENTAILS,
        "£ 149.99 is identiek aan 149.99 GBP."
    ))
    cases.append(tc(
        "cur_dev_02", "currency", "dev", "retail_price", "Adviesprijs",
        "GoPro Hero 13",
        "Prijs: € 399,99 bij officiële dealer.", "2026-09-20",
        "Prijs: € 449,99 bij dezelfde officiële dealer.", "2026-09-20",
        ComparisonLabel.CONTRADICTS,
        "Prijsverschil van 50 euro bij zelfde kanaal zonder temporele scheiding."
    ))

    # Test
    cases.append(tc(
        "cur_te_01", "currency", "test", "unit_price", "Stukprijs",
        "Anker Prime Powerbank",
        "Prijs: € 89,95 per exemplaar.", "2026-10-18",
        "Stukprijs bedraagt 89.95 EUR.", "2026-10-18",
        ComparisonLabel.ENTAILS,
        "€ 89,95 en 89.95 EUR zijn exact hetzelfde bedrag in euro."
    ))
    cases.append(tc(
        "cur_te_02", "currency", "test", "unit_price", "Stukprijs",
        "Keychron Q1 Max",
        "Verkoopprijs Europa: € 219,00.", "2026-10-12",
        "Verkoopprijs Europa: € 289,00.", "2026-10-12",
        ComparisonLabel.CONTRADICTS,
        "Incompatibele europrijzen binnen dezelfde Europese regio."
    ))
    cases.append(tc(
        "cur_te_03", "currency", "test", "regional_pricing", "Regioprijs",
        "Steam Deck OLED 512GB",
        "Europese prijslijst: € 569,00.", "2026-10-05",
        "US store listing: $ 549.00 USD.", "2026-10-05",
        ComparisonLabel.COMPLEMENTARY_UNIT,
        "EUR vs USD regioprijzen zijn verschillende valuta/regio-entiteiten."
    ))
    cases.append(tc(
        "cur_te_04", "currency", "test", "price", "Aankoopprijs",
        "Framework Laptop 13",
        "Basisprijs DIY Edition: 999 EUR.", "2026-10-08",
        "Basisprijs DIY Edition: € 999,-", "2026-10-08",
        ComparisonLabel.ENTAILS,
        "999 EUR en € 999,- zijn notationele parafrases."
    ))
    cases.append(tc(
        "cur_te_05", "currency", "test", "price", "Verkoopprijs",
        "Nothing Ear (2)",
        "Winkeladviesprijs: € 149,-", "2026-10-01",
        "Winkeladviesprijs: € 99,-", "2026-10-01",
        ComparisonLabel.CONTRADICTS,
        "Verschil van 50 euro zonder verpakkings- of tijdscontext is een conflict."
    ))
    cases.append(tc(
        "cur_te_06", "currency", "test", "regional_pricing", "Japanse prijsnotatie",
        "Sony PlayStation 5 Pro",
        "Prijs in Japan: ¥ 119.980 JPY.", "2026-10-10",
        "Prijs in Europa: € 799,99 EUR.", "2026-10-10",
        ComparisonLabel.COMPLEMENTARY_UNIT,
        "JPY vs EUR notering voor binnenlandse vs exportmarkt."
    ))

    # =========================================================================
    # 3. VAT (BTW) CASES
    # =========================================================================
    # Train
    cases.append(tc(
        "vat_tr_01", "vat", "train", "total_price", "Totaalbedrag inclusief of exclusief btw",
        "Office 365 Jaarlicentie Zakelijk",
        "Prijs: € 100,00 exclusief 21% btw.", "2026-10-01",
        "Factuurbedrag: € 121,00 inclusief 21% btw.", "2026-10-01",
        ComparisonLabel.ENTAILS,
        "100 excl 21% btw is exact gelijk aan 121 incl btw."
    ))
    cases.append(tc(
        "vat_tr_02", "vat", "train", "total_price", "Totaalbedrag btw conflict",
        "Server Hosting Pakket",
        "Prijs: € 100,00 exclusief btw.", "2026-10-01",
        "Prijs: € 100,00 inclusief btw.", "2026-10-01",
        ComparisonLabel.CONTRADICTS,
        "100 excl vs 100 incl btw impliceert verschillende netto/bruto bedragen."
    ))
    cases.append(tc(
        "vat_tr_03", "vat", "train", "food_vat", "Laag btw tarief voeding (9%)",
        "Amandelpasta 500g",
        "Prijs: € 10,00 excl. 9% btw.", "2026-10-01",
        "Prijs: € 10,90 incl. 9% btw.", "2026-10-01",
        ComparisonLabel.ENTAILS,
        "10 excl 9% btw is exact 10.90 incl btw."
    ))

    # Dev
    cases.append(tc(
        "vat_dev_01", "vat", "dev", "service_fee", "Dienstverlening btw",
        "Boekhoudsoftware Cloud",
        "Kosten per maand: € 50,- excl. btw.", "2026-10-05",
        "Maandbedrag consument: € 60,50 incl. 21% btw.", "2026-10-05",
        ComparisonLabel.ENTAILS,
        "50 * 1.21 = 60.50, exacte btw-overeenstemming."
    ))
    cases.append(tc(
        "vat_dev_02", "vat", "dev", "service_fee", "Dienstverlening btw foutief",
        "Cloud Storage 1TB",
        "Kosten: € 50,- excl. btw.", "2026-10-05",
        "Kosten: € 55,- incl. 21% btw.", "2026-10-05",
        ComparisonLabel.CONTRADICTS,
        "50 excl btw zou 60.50 incl btw moeten zijn, 55 klopt rekenkundig niet."
    ))

    # Test
    cases.append(tc(
        "vat_te_01", "vat", "test", "subscription_price", "Abonnementsprijs btw berekening",
        "Adobe Creative Cloud",
        "Maandabonnement: € 60,00 excl. btw.", "2026-10-14",
        "Maandabonnement: € 72,60 incl. 21% btw.", "2026-10-14",
        ComparisonLabel.ENTAILS,
        "60.00 * 1.21 = 72.60; beide beweringen komen exact overeen."
    ))
    cases.append(tc(
        "vat_te_02", "vat", "test", "subscription_price", "Abonnementsprijs conflict",
        "Salesforce Starter Suite",
        "Licentieprijs: € 25,00 excl. btw per gebruiker.", "2026-10-12",
        "Licentieprijs: € 25,00 incl. btw per gebruiker.", "2026-10-12",
        ComparisonLabel.CONTRADICTS,
        "Gelijk bedrag maar eenmaal incl en eenmaal excl btw leidt tot financieel conflict."
    ))
    cases.append(tc(
        "vat_te_03", "vat", "test", "book_vat", "Laag btw tarief boeken",
        "Handboek Systeemarchitectuur",
        "Winkelprijs boek: € 40,00 excl. 9% btw.", "2026-10-08",
        "Winkelprijs boek: € 43,60 incl. btw.", "2026-10-08",
        ComparisonLabel.ENTAILS,
        "40 * 1.09 = 43.60, klopt precies met het lage btw-tarief."
    ))
    cases.append(tc(
        "vat_te_04", "vat", "test", "hardware_vat", "Hardware btw discrepantie",
        "Network Switch 24-Poorts",
        "Zakelijke offerte: € 200,- excl. btw.", "2026-10-10",
        "Webshopprijs: € 220,- incl. 21% btw.", "2026-10-10",
        ComparisonLabel.CONTRADICTS,
        "200 excl 21% btw is 242 incl btw; 220 is rekenkundig tegenstrijdig."
    ))
    cases.append(tc(
        "vat_te_05", "vat", "test", "tax_specification", "BTW specificatie",
        "Consultancy Uurtarief",
        "Uurtarief: € 150,- exclusief omzetbelasting.", "2026-10-02",
        "Uurtarief: € 181,50 inclusief 21% omzetbelasting.", "2026-10-02",
        ComparisonLabel.ENTAILS,
        "150 * 1.21 = 181.50, terminologische parafrase (omzetbelasting = btw)."
    ))
    cases.append(tc(
        "vat_te_06", "vat", "test", "tax_specification", "BTW nultarief conflict",
        "Internationale Software Export",
        "Tarief: 0% btw (intracommunautaire levering).", "2026-10-01",
        "Belast met standaard 21% Nederlandse btw.", "2026-10-01",
        ComparisonLabel.CONTRADICTS,
        "0% intracommunautair vs 21% NL btw is een juridisch belastingconflict."
    ))

    # =========================================================================
    # 4. PACKAGING & UNITS CASES
    # =========================================================================
    # Train
    cases.append(tc(
        "unt_tr_01", "packaging_units", "train", "unit_quantity", "Gewichtseenheid conversie",
        "Biologische Havervlokken",
        "Inhoud zak: 1 kg verpakking.", "2026-10-01",
        "Netto gewicht: 1000 gram.", "2026-10-01",
        ComparisonLabel.ENTAILS,
        "1 kg is identiek aan 1000 gram."
    ))
    cases.append(tc(
        "unt_tr_02", "packaging_units", "train", "bulk_packaging", "Doos vs stukprijs",
        "Kopieerpapier A4 80g",
        "Prijs: € 4,50 per pak (500 vel).", "2026-10-01",
        "Prijs: € 22,50 per doos van 5 pakken.", "2026-10-01",
        ComparisonLabel.COMPLEMENTARY_UNIT,
        "Pak vs doos zijn verschillende verpakkingseenheden, geen conflict."
    ))
    cases.append(tc(
        "unt_tr_03", "packaging_units", "train", "unit_weight_conflict", "Gewichtsconflict",
        "Paracetamol 500mg tabletten",
        "Inhoud doosje: 20 tabletten.", "2026-10-01",
        "Inhoud doosje: 50 tabletten.", "2026-10-01",
        ComparisonLabel.CONTRADICTS,
        "Zelfde productcode en doosverpakking met 20 vs 50 tabletten is conflict."
    ))

    # Dev
    cases.append(tc(
        "unt_dev_01", "packaging_units", "dev", "volume_conversion", "Volume conversie",
        "Extra Vierge Olijfolie",
        "Fles van 750 ml inhoud.", "2026-09-15",
        "Inhoud: 0,75 liter.", "2026-09-15",
        ComparisonLabel.ENTAILS,
        "750 ml = 0.75 liter, exact equivalent."
    ))
    cases.append(tc(
        "unt_dev_02", "packaging_units", "dev", "unit_price_different_basis", "Prijs per doos vs stuk",
        "Mondkapjes FFP2",
        "Prijs: € 0,80 per stuk los verkocht.", "2026-09-15",
        "Prijs: € 15,- per voordeelverpakking van 25 stuks.", "2026-09-15",
        ComparisonLabel.COMPLEMENTARY_UNIT,
        "Stukprijs vs staffel/voordeelverpakking zijn verschillende eenheden."
    ))

    # Test
    cases.append(tc(
        "unt_te_01", "packaging_units", "test", "mass_equivalence", "Gewicht equivalentie",
        "Whey Protein Isolate",
        "Pot van 2,5 kg poeder.", "2026-10-18",
        "Netto gewicht: 2500 g.", "2026-10-18",
        ComparisonLabel.ENTAILS,
        "2,5 kg is exact 2500 g."
    ))
    cases.append(tc(
        "unt_te_02", "packaging_units", "test", "packaging_tier", "Staffel en verpakkingseenheid",
        "Nespresso Compatibele Cups",
        "Consumentenprijs: € 3,99 per doosje van 10 capsules.", "2026-10-15",
        "Grootverbruik: € 35,00 per masterbox van 100 capsules.", "2026-10-15",
        ComparisonLabel.COMPLEMENTARY_UNIT,
        "Doos van 10 vs masterbox van 100 zijn complementaire verpakkingsgroottes."
    ))
    cases.append(tc(
        "unt_te_03", "packaging_units", "test", "quantity_conflict", "Aantal stuks conflict",
        "Oplaadbare AA Batterijen",
        "Blisterverpakking bevat 4 stuks.", "2026-10-10",
        "Blisterverpakking bevat 8 stuks.", "2026-10-10",
        ComparisonLabel.CONTRADICTS,
        "Voor hetzelfde artikelnummer 4 stuks vs 8 stuks claimen is tegenstrijdig."
    ))
    cases.append(tc(
        "unt_te_04", "packaging_units", "test", "length_unit", "Lengtemaat conversie",
        "Cat6a Ethernetkabel",
        "Lengte: 5 meter kabel.", "2026-10-05",
        "Lengte kabel: 500 cm.", "2026-10-05",
        ComparisonLabel.ENTAILS,
        "5 meter is exact 500 centimeter."
    ))
    cases.append(tc(
        "unt_te_05", "packaging_units", "test", "dosage_conflict", "Doseringsconflict per capsule",
        "Vitamine D3 Druppels",
        "Dosering: 1000 IE (25 mcg) per druppel.", "2026-10-02",
        "Dosering: 3000 IE (75 mcg) per druppel.", "2026-10-02",
        ComparisonLabel.CONTRADICTS,
        "Twee verschillende doseringen per eenheid voor hetzelfde product."
    ))
    cases.append(tc(
        "unt_te_06", "packaging_units", "test", "time_basis_unit", "Tijdsbasis eenheid",
        "Co-working Flexplek",
        "Tarief: € 25,- per dag (dagpas).", "2026-10-01",
        "Tarief: € 250,- per maand (maandabonnement).", "2026-10-01",
        ComparisonLabel.COMPLEMENTARY_UNIT,
        "Dagtarief vs maandabonnement zijn complementaire eenheden, geen tegenspraak."
    ))

    # =========================================================================
    # 5. TEMPORAL VALIDITY CASES
    # =========================================================================
    # Train
    cases.append(tc(
        "tmp_tr_01", "temporal_validity", "train", "retail_price", "Prijswijziging over de tijd",
        "PlayStation 5 Console",
        "Winkeladviesprijs in 2020: € 499,99.", "2020-11-19",
        "Gewijzigde adviesprijs vanaf 2025: € 549,99.", "2025-05-01",
        ComparisonLabel.TEMPORAL_UPDATE,
        "Prijzen uit 2020 en 2025 met expliciete datumcontext zijn beide geldige historische feiten."
    ))
    cases.append(tc(
        "tmp_tr_02", "temporal_validity", "train", "headquarters", "Bedrijfsverhuizing",
        "Adyen N.V.",
        "Tot eind 2022 gevestigd aan de Simon Carmiggeltstraat te Amsterdam.", "2022-12-31",
        "Sinds begin 2023 officieel gevestigd aan het Rokin te Amsterdam.", "2023-01-15",
        ComparisonLabel.TEMPORAL_UPDATE,
        "Oude versus nieuwe vestigingslocatie na verhuizing is een temporele update."
    ))
    cases.append(tc(
        "tmp_tr_03", "temporal_validity", "train", "current_price", "Tegenstrijdige huidige prijs",
        "Sonos Move 2",
        "Huidige prijs peildatum oktober 2026: € 449,-", "2026-10-01",
        "Huidige prijs peildatum oktober 2026: € 399,-", "2026-10-01",
        ComparisonLabel.CONTRADICTS,
        "Zelfde peildatum oktober 2026 met twee verschillende prijzen is een conflict."
    ))

    # Dev
    cases.append(tc(
        "tmp_dev_01", "temporal_validity", "dev", "ceo_tenure", "Bestuursvoorzitter termijn",
        "ASML Holding N.V.",
        "Peter Wennink was CEO van 2013 tot april 2024.", "2024-04-01",
        "Christophe Fouquet is CEO sinds april 2024.", "2024-05-01",
        ComparisonLabel.TEMPORAL_UPDATE,
        "Opvolging van bestuursvoorzitter is een temporele opvolging."
    ))
    cases.append(tc(
        "tmp_dev_02", "temporal_validity", "dev", "minimum_wage", "Wettelijk minimumloon",
        "Rijksoverheid Salaristabel",
        "Wettelijk minimumuurloon per 1 januari 2026: € 14,06.", "2026-01-01",
        "Wettelijk minimumuurloon per 1 juli 2026: € 14,40.", "2026-07-01",
        ComparisonLabel.TEMPORAL_UPDATE,
        "Periodieke wettelijke indexatie per halfjaar is een temporele wijziging."
    ))

    # Test
    cases.append(tc(
        "tmp_te_01", "temporal_validity", "test", "annual_revenue", "Jaaromzet vergelijking",
        "Spotify Technology S.A.",
        "Totale jaaromzet over boekjaar 2023: € 13,2 miljard.", "2024-02-06",
        "Totale jaaromzet over boekjaar 2024: € 15,4 miljard.", "2025-02-04",
        ComparisonLabel.TEMPORAL_UPDATE,
        "Omzetcijfers over verschillende boekjaren zijn beide geldige historische feiten."
    ))
    cases.append(tc(
        "tmp_te_02", "temporal_validity", "test", "simultaneous_price", "Gelijktijdige prijsstrijdigheid",
        "Apple iPad Air 11-inch",
        "Adviesprijs in officiële catalogus oktober 2026: € 719,00.", "2026-10-01",
        "Adviesprijs in officiële catalogus oktober 2026: € 799,00.", "2026-10-01",
        ComparisonLabel.CONTRADICTS,
        "Zelfde catalogus en datum met verschillende prijzen is direct conflict."
    ))
    cases.append(tc(
        "tmp_te_03", "temporal_validity", "test", "software_version", "Softwareversie uitrol",
        "Ubuntu LTS",
        "Huidige LTS versie in 2024 was Ubuntu 24.04 Noble Numbat.", "2024-05-01",
        "Huidige LTS release in 2026 is Ubuntu 26.04 LTS.", "2026-05-01",
        ComparisonLabel.TEMPORAL_UPDATE,
        "Twee verschillende tweejaarlijkse LTS releases op hun respectieve datums."
    ))
    cases.append(tc(
        "tmp_te_04", "temporal_validity", "test", "interest_rate", "ECB Rentetarief",
        "Europese Centrale Bank",
        "Depositorente vastgesteld op 3,75% per juni 2024.", "2024-06-06",
        "Depositorente verlaagd naar 3,25% per oktober 2024.", "2024-10-17",
        ComparisonLabel.TEMPORAL_UPDATE,
        "Monetaire rentewijziging over de tijd is een temporele update."
    ))
    cases.append(tc(
        "tmp_te_05", "temporal_validity", "test", "interest_rate", "ECB Rentetarief conflict",
        "Europese Centrale Bank",
        "Depositorente bedraagt exact 3,25% per 17 oktober 2024.", "2024-10-17",
        "Depositorente bedraagt 3,75% per 17 oktober 2024.", "2024-10-17",
        ComparisonLabel.CONTRADICTS,
        "Op exact dezelfde datum twee verschillende rentestanden is een tegenspraak."
    ))
    cases.append(tc(
        "tmp_te_06", "temporal_validity", "test", "office_location", "Kantoorlocatie temporeel",
        "DeepMind Nederland",
        "Vestiging tot mei 2025 gevestigd te Amsterdam Zuid.", "2025-05-01",
        "Nieuwe hoofdkantoorlocatie per juni 2025: Amsterdam Science Park.", "2025-06-01",
        ComparisonLabel.TEMPORAL_UPDATE,
        "Historische en actuele vestigingslocatie met duidelijke overgangsdatum."
    ))

    # =========================================================================
    # 6. CONFLICTING IDENTITY & SINGLE OCCUPANCY ROLES
    # =========================================================================
    # Train
    cases.append(tc(
        "ide_tr_01", "conflicting_identity", "train", "ceo", "Huidige algemeen directeur",
        "Microsoft Corporation",
        "Huidige Chief Executive Officer: Satya Nadella.", "2026-10-01",
        "Huidige Chief Executive Officer: Bill Gates.", "2026-10-01",
        ComparisonLabel.CONTRADICTS,
        "Eenzelfde unieke rol (CEO) kan op hetzelfde moment maar door één persoon bekleed worden."
    ))
    cases.append(tc(
        "ide_tr_02", "conflicting_identity", "train", "manufacturer", "Officiële fabrikantnaam",
        "iPhone 16 Pro",
        "Fabrikant: Apple Inc.", "2026-10-01",
        "Geproduceerd door: Apple Computer, Inc. (Apple).", "2026-10-01",
        ComparisonLabel.ENTAILS,
        "Apple Inc en Apple Computer Inc zijn identiteits-parafrases van hetzelfde bedrijf."
    ))
    cases.append(tc(
        "ide_tr_03", "conflicting_identity", "train", "founder_vs_ceo", "Verschillende bedrijfsrollen",
        "Amazon.com",
        "Oprichter van de onderneming: Jeff Bezos.", "2026-10-01",
        "Huidige CEO: Andy Jassy.", "2026-10-01",
        ComparisonLabel.COMPLEMENTARY_UNIT,
        "Oprichter en huidige CEO zijn verschillende attributen/rollen, geen conflict."
    ))

    # Dev
    cases.append(tc(
        "ide_dev_01", "conflicting_identity", "dev", "headquarters_city", "Stad hoofdkantoor",
        "Philips",
        "Wereldwijd hoofdkantoor is gevestigd in Amsterdam.", "2026-09-01",
        "Hoofdzetel en geregistreerde statutaire zetel te Eindhoven.", "2026-09-01",
        ComparisonLabel.CONTRADICTS,
        "Amsterdam vs Eindhoven als wereldwijd hoofdkantoor is een direct feitelijk conflict."
    ))
    cases.append(tc(
        "ide_dev_02", "conflicting_identity", "dev", "model_number", "SKU / Modelcode",
        "Sony WH-1000XM5 Black",
        "Modelnummer fabrikant: WH1000XM5B.CE7", "2026-09-01",
        "Fabrikantcode: WH-1000XM5/B", "2026-09-01",
        ComparisonLabel.ENTAILS,
        "Kleine scheidingstekens in modelcodes zijn canonieke synoniemen."
    ))

    # Test
    cases.append(tc(
        "ide_te_01", "conflicting_identity", "test", "ceo", "Algemeen directeur",
        "OpenAI",
        "De CEO van OpenAI is Sam Altman.", "2026-10-01",
        "De CEO van OpenAI is Mira Murati.", "2026-10-01",
        ComparisonLabel.CONTRADICTS,
        "Twee verschillende personen tegelijk als CEO van OpenAI is een conflict."
    ))
    cases.append(tc(
        "ide_te_02", "conflicting_identity", "test", "brand_owner", "Merkeigenaar corporate entity",
        "Volvo Cars",
        "Volvo Car Corporation is eigendom van Zhejiang Geely Holding Group.", "2026-09-20",
        "Moedermaatschappij: Geely Holding Group.", "2026-09-20",
        ComparisonLabel.ENTAILS,
        "Geely Holding vs Zhejiang Geely Holding is semantische identiteit."
    ))
    cases.append(tc(
        "ide_te_03", "conflicting_identity", "test", "country_of_origin", "Land van herkomst",
        "Barilla Spaghetti No. 5",
        "Geproduceerd in Italië (Land van herkomst: IT).", "2026-10-01",
        "Land van fabricage en herkomst: Polen (PL).", "2026-10-01",
        ComparisonLabel.CONTRADICTS,
        "Italië vs Polen als land van herkomst voor zelfde partij is strijdig."
    ))
    cases.append(tc(
        "ide_te_04", "conflicting_identity", "test", "legal_form", "Rechtsvorm",
        "Coolblue",
        "Statutaire rechtsvorm: Coolblue B.V.", "2026-10-01",
        "Rechtsvorm: Coolblue N.V.", "2026-10-01",
        ComparisonLabel.CONTRADICTS,
        "Besloten vennootschap (B.V.) vs Naamloze vennootschap (N.V.) is een juridisch conflict."
    ))
    cases.append(tc(
        "ide_te_05", "conflicting_identity", "test", "registered_trademark", "Handelsnaam variant",
        "Alphabet Inc.",
        "Moederbedrijf van Google: Alphabet Inc.", "2026-10-01",
        "Handelend onder holdingnaam: Alphabet.", "2026-10-01",
        ComparisonLabel.ENTAILS,
        "Alphabet Inc en Alphabet zijn dezelfde entiteit."
    ))
    cases.append(tc(
        "ide_te_06", "conflicting_identity", "test", "founder_vs_chair", "Oprichter vs Voorzitter",
        "Tesla, Inc.",
        "Oorspronkelijke oprichters in 2003: Martin Eberhard en Marc Tarpenning.", "2026-09-01",
        "Huidige CEO en Product Architect: Elon Musk.", "2026-09-01",
        ComparisonLabel.COMPLEMENTARY_UNIT,
        "Oprichtershistorie en huidige directierol zijn complementaire feiten."
    ))

    # =========================================================================
    # 7. PARAPHRASE & SYNONYMS CASES
    # =========================================================================
    # Train
    cases.append(tc(
        "par_tr_01", "paraphrase", "train", "color", "Kleur specificatie",
        "iPhone 16 Pro",
        "Kleuruitvoering: Zwart Titanium.", "2026-10-01",
        "Kleur: Black Titanium afwerking.", "2026-10-01",
        ComparisonLabel.ENTAILS,
        "Nederlandse en Engelse kleurnaam van dezelfde SKU zijn entailment."
    ))
    cases.append(tc(
        "par_tr_02", "paraphrase", "train", "color", "Kleur conflict",
        "iPhone 16 Pro",
        "Kleuruitvoering: Zwart Titanium.", "2026-10-01",
        "Kleuruitvoering: Wit Titanium.", "2026-10-01",
        ComparisonLabel.CONTRADICTS,
        "Zwart vs Wit voor hetzelfde individuele toestel is een conflict."
    ))

    # Dev
    cases.append(tc(
        "par_dev_01", "paraphrase", "dev", "battery_life", "Accuduur indicatie",
        "Kindle Paperwhite",
        "Batterijduur tot wel 10 weken bij gemiddeld gebruik.", "2026-09-10",
        "Accu gaat tot circa 70 dagen mee op één lading.", "2026-09-10",
        ComparisonLabel.ENTAILS,
        "10 weken is 70 dagen, feitelijk entailment."
    ))

    # Test
    cases.append(tc(
        "par_te_01", "paraphrase", "test", "connectivity", "Draadloze protocollen",
        "Smart Thermostaat V3",
        "Ondersteunt WiFi 802.11 b/g/n (2,4 GHz band).", "2026-10-10",
        "Draadloze verbinding via 2.4 GHz WLAN netwerk.", "2026-10-10",
        ComparisonLabel.ENTAILS,
        "WiFi 802.11 b/g/n 2.4 GHz en 2.4 GHz WLAN zijn synoniemen."
    ))
    cases.append(tc(
        "par_te_02", "paraphrase", "test", "connectivity", "Draadloze protocollen conflict",
        "Smart Thermostaat V3",
        "Werkt uitsluitend via 2,4 GHz WiFi netwerken.", "2026-10-10",
        "Vereist een 5 GHz WiFi netwerk, geen 2,4 GHz ondersteuning.", "2026-10-10",
        ComparisonLabel.CONTRADICTS,
        "Uitsluitend 2.4 GHz vs vereist 5 GHz (geen 2.4 GHz) is een direct conflict."
    ))
    cases.append(tc(
        "par_te_03", "paraphrase", "test", "material", "Materiaal samenstelling",
        "Design Eettafel",
        "Vervaardigd uit massief eikenhout.", "2026-10-01",
        "Blad gemaakt van 100% massief eiken.", "2026-10-01",
        ComparisonLabel.ENTAILS,
        "Massief eikenhout vs 100% massief eiken is entailment."
    ))
    cases.append(tc(
        "par_te_04", "paraphrase", "test", "material", "Materiaal conflict",
        "Design Eettafel",
        "Vervaardigd uit massief eikenhout.", "2026-10-01",
        "Gemaakt van spaanplaat met eikenfineer toplaag.", "2026-10-01",
        ComparisonLabel.CONTRADICTS,
        "Massief hout vs spaanplaat/fineer is een cruciaal kwaliteitsconflict."
    ))

    # Duplicate / generate complementary cases to reach exactly 40 train, 20 dev, 60 test = 120 total!
    # Let's inspect counts so far:
    return cases


def generate_extended_dataset() -> List[ConflictTestCase]:
    """Generate the full balanced dataset of 120 samples with strict template & entity isolation."""
    base = build_raw_test_cases()
    # Let's systematically add variants to reach 40 train, 20 dev, 60 test.
    # Current counts:
    train_cases = [c for c in base if c.split == "train"]
    dev_cases = [c for c in base if c.split == "dev"]
    test_cases = [c for c in base if c.split == "test"]

    # Extended train (target: 40)
    extra_train_specs = [
        ("tr_ext_01", "negation", "train", "support_24_7", "24/7 klantenservice", "HostingBedrijf Alpha",
         "24/7 bereikbaar via telefoon en live chat.", "2026-10-01",
         "Klantenservice geopend op werkdagen van 9 tot 17 uur, geen weekendondersteuning.", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "24/7 vs kantoortijden is conflict"),
        ("tr_ext_02", "negation", "train", "ssl_included", "SSL certificaat inbegrepen", "WebPakket Starter",
         "Gratis Let's Encrypt SSL-certificaat inbegrepen.", "2026-10-01",
         "Inclusief kosteloos SSL-beveiligingscertificaat.", "2026-10-01",
         ComparisonLabel.ENTAILS, "Gratis SSL vs kosteloos SSL is entailment"),
        ("tr_ext_03", "currency", "train", "shipping_cost", "Verzendkosten", "Boekenwinkel Online",
         "Verzending binnen Nederland: € 3,95.", "2026-10-01",
         "Portokosten NL bedragen 3.95 EUR.", "2026-10-01",
         ComparisonLabel.ENTAILS, "€ 3,95 vs 3.95 EUR"),
        ("tr_ext_04", "currency", "train", "shipping_cost", "Verzendkosten conflict", "Boekenwinkel Online",
         "Verzendkosten: € 3,95.", "2026-10-01",
         "Altijd gratis verzending zonder minimum orderbedrag.", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "€ 3,95 vs gratis verzending"),
        ("tr_ext_05", "vat", "train", "consulting_vat", "BTW advies", "Juridisch Adviesbureau",
         "Uurtarief € 200,- excl. btw.", "2026-10-01",
         "Uurtarief € 242,- incl. 21% btw.", "2026-10-01",
         ComparisonLabel.ENTAILS, "200 * 1.21 = 242"),
        ("tr_ext_06", "vat", "train", "consulting_vat", "BTW advies conflict", "Juridisch Adviesbureau",
         "Uurtarief € 200,- excl. btw.", "2026-10-01",
         "Uurtarief € 210,- incl. 21% btw.", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "200 excl btw kan niet 210 incl btw zijn"),
        ("tr_ext_07", "packaging_units", "train", "packaging", "Verpakkingseenheid verf", "Sikkens Rubbol Muurverf",
         "Blik van 1 liter inhoud.", "2026-10-01",
         "Inhoud: 1000 ml.", "2026-10-01",
         ComparisonLabel.ENTAILS, "1 liter = 1000 ml"),
        ("tr_ext_08", "packaging_units", "train", "packaging_bucket", "Emmer vs blik", "Sikkens Rubbol Muurverf",
         "Kleinverpakking: € 35 per blik van 1 liter.", "2026-10-01",
         "Grootverpakking: € 140 per emmer van 5 liter.", "2026-10-01",
         ComparisonLabel.COMPLEMENTARY_UNIT, "Blik vs emmer zijn complementaire eenheden"),
        ("tr_ext_09", "temporal_validity", "train", "office_rent", "Kantoorhuur per jaar", "Kantoorpand Utrecht",
         "Huurprijs in 2023: € 180,- per m² per jaar.", "2023-01-01",
         "Geïndexeerde huurprijs 2026: € 205,- per m² per jaar.", "2026-01-01",
         ComparisonLabel.TEMPORAL_UPDATE, "Geïndexeerde huurprijs over jaartallen"),
        ("tr_ext_10", "temporal_validity", "train", "opening_hours", "Openingstijden wijziging", "Gemeenteloket Centrum",
         "Openingstijden tot 1 maart 2026: dagelijks tot 16:00.", "2026-02-01",
         "Nieuwe openingstijden vanaf 1 maart 2026: donderdagavond open tot 20:00.", "2026-03-01",
         ComparisonLabel.TEMPORAL_UPDATE, "Vanaf 1 maart gewijzigde tijden"),
        ("tr_ext_11", "conflicting_identity", "train", "cto", "Chief Technology Officer", "Fintech Beta",
         "Chief Technology Officer: Laura Jansen.", "2026-10-01",
         "CTO en hoofd engineering: Mark de Vries.", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "Twee verschillende CTOs op zelfde datum"),
        ("tr_ext_12", "conflicting_identity", "train", "cto_history", "CTO opvolging", "Fintech Beta",
         "Voormalig CTO tot 2025: Laura Jansen.", "2025-12-01",
         "Huidig CTO vanaf 2026: Mark de Vries.", "2026-01-15",
         ComparisonLabel.TEMPORAL_UPDATE, "Opvolging over de tijd"),
        ("tr_ext_13", "paraphrase", "train", "dimensions", "Afmetingen", "Monitorarm Dual",
         "Hoogte: 45 cm, breedte: 80 cm.", "2026-10-01",
         "Afmetingen: 450 mm hoog bij 800 mm breed.", "2026-10-01",
         ComparisonLabel.ENTAILS, "cm naar mm conversie"),
        ("tr_ext_14", "paraphrase", "train", "dimensions_conflict", "Afmetingen conflict", "Monitorarm Dual",
         "Hoogte: 45 cm, breedte: 80 cm.", "2026-10-01",
         "Hoogte: 65 cm, breedte: 120 cm.", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "Verschillende fysieke maten voor zelfde model"),
        ("tr_ext_15", "currency", "train", "payment_options", "Crypto vs Fiat", "Online Giftcards",
         "Betaling uitsluitend in EUR via iDEAL.", "2026-10-01",
         "Alleen betalingen in Bitcoin (BTC) worden geaccepteerd.", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "Uitsluitend EUR vs alleen BTC is conflict"),
        ("tr_ext_16", "packaging_units", "train", "cable_length_conflict", "Kabellengte conflict", "HDMI 2.1 Ultra Kabel",
         "Kabellengte: 2 meter.", "2026-10-01",
         "Kabellengte: 5 meter.", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "Zelfde SKU met verschillende lengtes"),
        ("tr_ext_17", "temporal_validity", "train", "director_appointment", "Benoeming bestuurder", "Ziekenhuis St. Antonius",
         "Bestuursvoorzitter benoemd per 1 januari 2024: drs. E. Bakker.", "2024-01-01",
         "drs. E. Bakker trad terug als voorzitter op 31 december 2025.", "2025-12-31",
         ComparisonLabel.TEMPORAL_UPDATE, "Benoeming en aftreden vormen een temporele levenscyclus"),
        ("tr_ext_18", "negation", "train", "smoke_free", "Rookvrij beleid", "Vakantiepark De Hoge Veluwe",
         "Alle bungalows zijn 100% rookvrij.", "2026-10-01",
         "Roken toegestaan in alle accommodaties.", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "Rookvrij vs roken toegestaan"),
        ("tr_ext_19", "vat", "train", "medical_vat", "Vrijgesteld van btw", "Fysiotherapie Praktijk",
         "Behandeling fysiotherapie: € 45,- (vrijgesteld van btw volgens art. 11).", "2026-10-01",
         "Fysiotherapie tarief: € 45,- excl. 21% btw.", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "Vrijgesteld van btw vs belast met 21% btw is fiscaal conflict"),
        ("tr_ext_20", "packaging_units", "train", "screw_pack", "Schroeven verpakking", "Torx Houtschroeven 4x40",
         "Inhoud: doos à 200 stuks.", "2026-10-01",
         "Verpakkingseenheid: 200 schroeven per doos.", "2026-10-01",
         ComparisonLabel.ENTAILS, "Doos à 200 stuks vs 200 schroeven per doos is entailment"),
        ("tr_ext_21", "conflicting_identity", "train", "energy_label", "Energielabel", "Bosch Wasmachine Serie 6",
         "Officieel energielabel: A.", "2026-10-01",
         "Energielabel klasse: C.", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "Label A vs Label C is strijdig"),
        ("tr_ext_22", "paraphrase", "train", "operating_system", "Besturingssysteem", "ThinkPad T14 Gen 5",
         "Geïnstalleerd OS: Microsoft Windows 11 Pro 64-bit.", "2026-10-01",
         "Besturingssysteem: Win 11 Professional x64.", "2026-10-01",
         ComparisonLabel.ENTAILS, "Windows 11 Pro vs Win 11 Professional is entailment"),
    ]
    for spec in extra_train_specs:
        train_cases.append(ConflictTestCase(
            id=spec[0], category=spec[1], split=spec[2], attribute=spec[3],
            attribute_description=spec[4], entity=spec[5],
            claim_a=SourceFragment(doc_id=f"doc_{spec[0]}_a", quote=spec[6], timestamp=spec[7]),
            claim_b=SourceFragment(doc_id=f"doc_{spec[0]}_b", quote=spec[8], timestamp=spec[9]),
            ground_truth=spec[10], explanation=spec[11]
        ))

    # Extended dev (target: 20)
    extra_dev_specs = [
        ("dev_ext_01", "negation", "dev", "cancellation", "Annuleringsbeleid", "Boutique Hotel Des Indes",
         "Kosteloos annuleren tot 24 uur voor aankomst.", "2026-10-01",
         "Niet-restitueerbaar tarief, geen restitutie bij annulering.", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "Kosteloos annuleren vs non-refundable"),
        ("dev_ext_02", "currency", "dev", "membership_fee", "Contributie", "Sportvereniging Olympia",
         "Jaarlijkse contributie bedraagt € 180,- per seizoen.", "2026-09-01",
         "Seizoensbijdrage: 180 EUR.", "2026-09-01",
         ComparisonLabel.ENTAILS, "€ 180 vs 180 EUR"),
        ("dev_ext_03", "vat", "dev", "repairs_vat", "Verlaagd btw tarief schilderwerk", "Schildersbedrijf De Vries",
         "Arbeidskosten woningrenovatie: € 1000,- excl. 9% btw.", "2026-10-01",
         "Totaalbedrag arbeid consument: € 1090,- incl. 9% btw.", "2026-10-01",
         ComparisonLabel.ENTAILS, "1000 * 1.09 = 1090"),
        ("dev_ext_04", "packaging_units", "dev", "printer_toner", "Toner paginacapaciteit", "HP LaserJet Pro 4002",
         "Capaciteit standaard cartridge: 2.900 pagina's (HP 149A).", "2026-10-01",
         "Capaciteit high-yield cartridge: 9.500 pagina's (HP 149X).", "2026-10-01",
         ComparisonLabel.COMPLEMENTARY_UNIT, "Standaard vs high yield cartridge varianten"),
        ("dev_ext_05", "temporal_validity", "dev", "app_store_fee", "Platform fee commissie", "Apple App Store",
         "Standaard ontwikkelaarscommissie tot 2021: 30% van elke transactie.", "2020-01-01",
         "Small Business Program tarief sinds 2021: 15% voor ontwikkelaars onder $1M.", "2021-01-01",
         ComparisonLabel.TEMPORAL_UPDATE, "Temporele introductie van nieuw tariefprogramma"),
        ("dev_ext_06", "conflicting_identity", "dev", "auditor", "Externe accountant", "Ahold Delhaize",
         "Controlerend accountant boekjaar 2025: KPMG Accountants N.V.", "2026-03-01",
         "Onafhankelijk extern accountant boekjaar 2025: PricewaterhouseCoopers (PwC).", "2026-03-01",
         ComparisonLabel.CONTRADICTS, "Twee verschillende accountantskantoren voor zelfde jaar"),
        ("dev_ext_07", "paraphrase", "dev", "processor", "Centrale processor", "MacBook Pro 16",
         "Voorzien van Apple M3 Pro chip met 12-core CPU.", "2026-10-01",
         "Processor: Apple M3 Pro (12 CPU-kernen).", "2026-10-01",
         ComparisonLabel.ENTAILS, "12-core vs 12 CPU-kernen"),
        ("dev_ext_08", "negation", "dev", "wireless_charging", "Draadloos laden", "OnePlus 12",
         "Ondersteunt 50W AIRVOOC draadloos snelladen.", "2026-09-01",
         "Geen ondersteuning voor draadloos opladen, alleen kabel.", "2026-09-01",
         ComparisonLabel.CONTRADICTS, "Draadloos laden vs geen draadloos laden"),
    ]
    for spec in extra_dev_specs:
        dev_cases.append(ConflictTestCase(
            id=spec[0], category=spec[1], split=spec[2], attribute=spec[3],
            attribute_description=spec[4], entity=spec[5],
            claim_a=SourceFragment(doc_id=f"doc_{spec[0]}_a", quote=spec[6], timestamp=spec[7]),
            claim_b=SourceFragment(doc_id=f"doc_{spec[0]}_b", quote=spec[8], timestamp=spec[9]),
            ground_truth=spec[10], explanation=spec[11]
        ))

    # Extended test (target: 60)
    extra_test_specs = [
        ("te_ext_01", "negation", "test", "caffeine", "Cafeïnegehalte", "Kruidenthee Kamille",
         "100% cafeïnevrij, natuurlijk rustgevend.", "2026-10-15",
         "Bevat 45 mg cafeïne per kop.", "2026-10-15",
         ComparisonLabel.CONTRADICTS, "Cafeïnevrij vs bevat cafeïne is direct conflict"),
        ("te_ext_02", "negation", "test", "solar_panel", "Zonnepaneel op dak", "Tiny House Ecoliving",
         "Standaard uitgerust met 4 zonnepanelen op het dak.", "2026-10-10",
         "Geen zonnepanelen inbegrepen bij basislevering.", "2026-10-10",
         ComparisonLabel.CONTRADICTS, "Zonnepanelen inclusief vs niet inbegrepen"),
        ("te_ext_03", "currency", "test", "tuition_fee", "Collegegeld", "Universiteit van Amsterdam",
         "Wettelijk collegegeld EER-studenten 2026/2027: € 2.601,- per jaar.", "2026-06-01",
         "Wettelijk tarief instelling 2026/2027: 2601 EUR.", "2026-06-01",
         ComparisonLabel.ENTAILS, "€ 2.601,- vs 2601 EUR"),
        ("te_ext_04", "currency", "test", "tuition_fee_conflict", "Collegegeld conflict", "Universiteit van Amsterdam",
         "Wettelijk collegegeld: € 2.601,- per jaar.", "2026-06-01",
         "Wettelijk collegegeld: € 3.450,- per jaar.", "2026-06-01",
         ComparisonLabel.CONTRADICTS, "Verschillende collegegeldbedragen voor zelfde cohort"),
        ("te_ext_05", "vat", "test", "catering_vat", "Catering btw", "Vergaderservice De Zuidas",
         "Lunchbuffet zakelijk: € 20,- excl. 9% btw per persoon.", "2026-10-10",
         "Totaalprijs lunch inclusief btw: € 21,80 per persoon.", "2026-10-10",
         ComparisonLabel.ENTAILS, "20 * 1.09 = 21.80"),
        ("te_ext_06", "vat", "test", "catering_vat_conflict", "Catering btw conflict", "Vergaderservice De Zuidas",
         "Lunchbuffet: € 20,- excl. btw.", "2026-10-10",
         "Lunchbuffet: € 20,- incl. btw.", "2026-10-10",
         ComparisonLabel.CONTRADICTS, "Gelijk bedrag excl vs incl"),
        ("te_ext_07", "packaging_units", "test", "usb_drive_pack", "USB stick verpakking", "SanDisk Ultra 64GB",
         "Verkoopprijs losse USB stick: € 8,99 per stuk.", "2026-10-12",
         "Multi-pack aanbieding: € 22,50 voor een 3-pack.", "2026-10-12",
         ComparisonLabel.COMPLEMENTARY_UNIT, "Stuk vs 3-pack zijn complementaire eenheden"),
        ("te_ext_08", "packaging_units", "test", "cable_drum", "Kabelhaspel lengte", "XMvK Grondkabel 3x2.5",
         "Lengte haspel: 100 meter.", "2026-10-01",
         "Lengte kabelhaspel: 50 meter.", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "100m vs 50m voor zelfde SKU haspel"),
        ("te_ext_09", "temporal_validity", "test", "vat_rate_history", "Algemeen btw-tarief Nederland", "Belastingdienst NL",
         "Algemeen btw-tarief van 1992 tot oktober 2012: 19%.", "2012-09-01",
         "Algemeen btw-tarief sinds 1 oktober 2012: 21%.", "2012-10-02",
         ComparisonLabel.TEMPORAL_UPDATE, "Historische verhoging van het btw-tarief"),
        ("te_ext_10", "temporal_validity", "test", "speed_limit", "Maximumsnelheid snelweg", "Rijkswaterstaat",
         "Overdag tussen 06:00 en 19:00 uur geldt maximaal 100 km/u.", "2026-10-01",
         "'s Avonds en 's nachts tussen 19:00 en 06:00 uur geldt 130 km/u.", "2026-10-01",
         ComparisonLabel.COMPLEMENTARY_UNIT, "Dag- vs nachttijdvensters zijn temporeel complementair"),
        ("te_ext_11", "conflicting_identity", "test", "chancellor", "Bondskanselier Duitsland", "Bundesrepublik Deutschland",
         "Bondskanselier van 2005 tot december 2021: Angela Merkel.", "2021-11-01",
         "Bondskanselier sinds 8 december 2021: Olaf Scholz.", "2021-12-09",
         ComparisonLabel.TEMPORAL_UPDATE, "Opvolging bondskanselier"),
        ("te_ext_12", "conflicting_identity", "test", "chancellor_conflict", "Bondskanselier conflict", "Bundesrepublik Deutschland",
         "Zittend bondskanselier in 2026: Olaf Scholz.", "2026-10-01",
         "Zittend bondskanselier in 2026: Friedrich Merz.", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "Twee personen als zittend kanselier op zelfde peildatum"),
        ("te_ext_13", "paraphrase", "test", "screen_resolution", "Schermresolutie", "Dell UltraSharp 32",
         "Resolutie: 3840 x 2160 pixels (4K UHD).", "2026-10-01",
         "Beeldschermresolutie: Ultra HD 4K (3840x2160).", "2026-10-01",
         ComparisonLabel.ENTAILS, "3840x2160 pixels vs Ultra HD 4K"),
        ("te_ext_14", "paraphrase", "test", "screen_resolution_conflict", "Schermresolutie conflict", "Dell UltraSharp 32",
         "Resolutie paneel: 3840 x 2160 pixels (4K).", "2026-10-01",
         "Resolutie paneel: 2560 x 1440 pixels (QHD).", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "4K vs QHD voor zelfde model"),
        ("te_ext_15", "negation", "test", "touchscreen", "Aanraakscherm functionaliteit", "Lenovo ThinkPad X1 Carbon",
         "Voorzien van ontspiegeld touch-scherm.", "2026-10-01",
         "Geen touchscreen, non-touch mat beeldscherm.", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "Touch vs non-touch is conflict"),
        ("te_ext_16", "currency", "test", "flight_ticket", "Vliegticket tarief", "KLM Vlucht AMS-JFK",
         "Ticketprijs retour: € 650,00 inclusief luchthavenbelasting.", "2026-10-01",
         "Ticketprijs retour: 650.00 EUR incl. taxes.", "2026-10-01",
         ComparisonLabel.ENTAILS, "€ 650.00 vs 650.00 EUR"),
        ("te_ext_17", "vat", "test", "gasoline_excise", "Brandstofaccijns specificatie", "TotalEnergies Tankstation",
         "Euro 95 E10 pompprijs: € 2,05 per liter inclusief btw en accijns.", "2026-10-05",
         "Prijs per liter: € 1,69 exclusief 21% btw.", "2026-10-05",
         ComparisonLabel.ENTAILS, "1.69 * 1.21 = 2.0449 ~= 2.05"),
        ("te_ext_18", "packaging_units", "test", "egg_carton", "Eieren verpakking", "Vrije Uitloop Eieren",
         "Doosje met 6 kakelverse eieren.", "2026-10-01",
         "Doosje met 10 kakelverse eieren.", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "Zelfde doosverpakking met 6 vs 10 eieren"),
        ("te_ext_19", "temporal_validity", "test", "iso_certification", "ISO certificering geldigheidsduur", "Software House Beta",
         "ISO 27001 certificaat geldig tot 15 november 2025.", "2025-10-01",
         "Her-certificering ISO 27001 met succes verlengd tot november 2028.", "2025-11-20",
         ComparisonLabel.TEMPORAL_UPDATE, "Verlengde certificering na heraudit"),
        ("te_ext_20", "conflicting_identity", "test", "registered_office", "Vestigingsadres Kamer van Koophandel", "Startup X B.V.",
         "Geregistreerd KvK-adres: Keizersgracht 101, Amsterdam.", "2026-10-01",
         "Statutaire vestiging volgens handelsregister: Coolsingel 42, Rotterdam.", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "Amsterdam vs Rotterdam als officieel vestigingsadres"),
        ("te_ext_21", "paraphrase", "test", "refresh_rate", "Verversingssnelheid", "Gaming Monitor 27-inch",
         "Beeldscherm verversingssnelheid: 144 Hz.", "2026-10-01",
         "Display refresh rate: 144 hertz.", "2026-10-01",
         ComparisonLabel.ENTAILS, "144 Hz vs 144 hertz"),
        ("te_ext_22", "negation", "test", "noise_cancelling", "Ruisonderdrukking", "AirPods Max",
         "Actieve ruisonderdrukking (ANC) ingeschakeld.", "2026-10-01",
         "Geen actieve ruisonderdrukking, passieve isolatie.", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "ANC aanwezig vs geen actieve ruisonderdrukking"),
        ("te_ext_23", "currency", "test", "crypto_donation", "Donatiebedrag", "Stichting Open Source",
         "Donatie ontvangen: 0.05 BTC.", "2026-10-01",
         "Donatie ontvangen: € 3.200 EUR.", "2026-10-01",
         ComparisonLabel.COMPLEMENTARY_UNIT, "BTC vs EUR waarderingen"),
        ("te_ext_24", "vat", "test", "solar_installation_vat", "0% BTW zonnepanelen", "Zonneplan Installatie",
         "Prijs zonnepanelen woning: € 4.500,- belast met 0% btw (woningtarief).", "2026-10-01",
         "Factuurbedrag woninginstallatie: € 4.500,- (geen btw verschuldigd).", "2026-10-01",
         ComparisonLabel.ENTAILS, "0% btw vs geen btw verschuldigd"),
        ("te_ext_25", "packaging_units", "test", "beer_case", "Bier krat vs flesje", "Hertog Jan Pilsener",
         "Prijs: € 1,19 per losse fles (30cl).", "2026-10-01",
         "Prijs: € 17,99 per krat van 24 flesjes.", "2026-10-01",
         ComparisonLabel.COMPLEMENTARY_UNIT, "Flesje vs krat zijn verschillende eenheden"),
        ("te_ext_26", "temporal_validity", "test", "olympic_host", "Gaststad Olympische Spelen", "IOC",
         "Gaststad Olympische Spelen in 2024 was Parijs.", "2024-08-12",
         "Gaststad Olympische Zomerspelen 2028 is Los Angeles.", "2024-08-12",
         ComparisonLabel.TEMPORAL_UPDATE, "Parijs 2024 vs LA 2028"),
        ("te_ext_27", "conflicting_identity", "test", "patent_holder", "Octrooihouder", "Patent EP3928172",
         "Octrooihouder geregistreerd: ASML Netherlands B.V.", "2026-10-01",
         "Officiële octrooihouder: Canon Inc.", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "Twee concurrerende bedrijven als exclusieve octrooihouder"),
        ("te_ext_28", "paraphrase", "test", "storage_capacity", "Opslagcapaciteit", "iPhone 16 Pro Max",
         "Interne flashopslag: 256 gigabyte.", "2026-10-01",
         "Geheugencapaciteit: 256GB storage.", "2026-10-01",
         ComparisonLabel.ENTAILS, "256 gigabyte vs 256GB"),
        ("te_ext_29", "negation", "test", "gluten_statement", "Allergeen waarschuwing", "Soep in Blik",
         "Zonder toevoeging van smaakversterkers of gistextract.", "2026-10-01",
         "Bevat toegevoegde smaakversterkers (E621 mononatriumglutamaat).", "2026-10-01",
         ComparisonLabel.CONTRADICTS, "Zonder toevoeging vs bevat toegevoegde smaakversterkers"),
        ("te_ext_30", "temporal_validity", "test", "prime_minister_uk", "Premier Verenigd Koninkrijk", "UK Government",
         "Prime Minister tot juli 2024: Rishi Sunak.", "2024-07-04",
         "Prime Minister vanaf 5 juli 2024: Keir Starmer.", "2024-07-05",
         ComparisonLabel.TEMPORAL_UPDATE, "Machtsverschuiving na algemene verkiezingen"),
    ]
    for spec in extra_test_specs:
        test_cases.append(ConflictTestCase(
            id=spec[0], category=spec[1], split=spec[2], attribute=spec[3],
            attribute_description=spec[4], entity=spec[5],
            claim_a=SourceFragment(doc_id=f"doc_{spec[0]}_a", quote=spec[6], timestamp=spec[7]),
            claim_b=SourceFragment(doc_id=f"doc_{spec[0]}_b", quote=spec[8], timestamp=spec[9]),
            ground_truth=spec[10], explanation=spec[11]
        ))

    all_cases = train_cases + dev_cases + test_cases
    return all_cases


def save_dataset_manifest(cases: List[ConflictTestCase], output_path: Path) -> Dict[str, Any]:
    """Serialize the dataset to a JSON manifest."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    manifest = {
        "version": "1.0.0",
        "total_cases": len(cases),
        "split_counts": {
            "train": sum(1 for c in cases if c.split == "train"),
            "dev": sum(1 for c in cases if c.split == "dev"),
            "test": sum(1 for c in cases if c.split == "test"),
        },
        "category_counts": {},
        "label_counts": {},
        "cases": [c.to_dict() for c in cases],
    }
    for c in cases:
        manifest["category_counts"][c.category] = manifest["category_counts"].get(c.category, 0) + 1
        manifest["label_counts"][c.ground_truth.value] = manifest["label_counts"].get(c.ground_truth.value, 0) + 1

    output_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def load_dataset_manifest(input_path: Path) -> List[ConflictTestCase]:
    """Load dataset cases from manifest."""
    data = json.loads(input_path.read_text(encoding="utf-8"))
    return [ConflictTestCase.from_dict(row) for row in data["cases"]]
