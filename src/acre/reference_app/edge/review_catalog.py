"""One server-owned registry of executable tasks, schemas and UI patterns."""
from .review_contracts import FIELD_LABELS, EXAMPLE

SCHEMAS = {
    "product": {"id": "product", "label": "Productgegevens", "task": "extract_product", "description": "Extract product information from a shop, webshop or product page: product name, brand, SKU article number, price and availability. Productgegevens, merk, artikelnummer, stukprijs, doosprijs, voorraad.", "fields": FIELD_LABELS},
    "contact": {"id": "contact", "label": "Contactgegevens", "task": "extract_contact", "description": "Extract contact details from a business card, email signature or contact page: person name, email address, telephone number and company. Visitekaartje, contactpersoon, naam, e-mailadres, telefoon en organisatie.", "fields": {"person_name": "Naam", "email": "E-mailadres", "phone": "Telefoonnummer", "company": "Organisatie"}},
}
TASKS = [
    {"id": "extract_product", "description": SCHEMAS["product"]["description"]},
    {"id": "extract_contact", "description": SCHEMAS["contact"]["description"]},
    {"id": "unsupported", "description": "Other tasks outside extraction: write or execute code, book travel, send messages, change system settings, weather questions, translate a document, summarize news. Andere taken dan productgegevens of contactgegevens extraheren."},
]
PATTERNS = [
    {"id": "ReviewExtraction", "description": "Review extracted field proposals and exact source evidence; confirm, correct or skip values. Controleer gevonden gegevens en bronbewijs."},
    {"id": "ClarifyChoice", "description": "Ask the user to resolve missing or ambiguous field values; select among grounded candidates. Vraag om een keuze of ontbrekende gegevens."},
]
CONTACT_EXAMPLE = """Naam: Noor van Dijk
Organisatie: Northwind Design
E-mail: noor@example.org
Telefoon: +31 20 123 4567"""
EXAMPLES = [
    {"title": "Twee prijzen", "instruction": "Haal productgegevens op en laat mij de juiste prijs kiezen.", "content": EXAMPLE},
    {"title": "Visitekaartje", "instruction": "Haal de contactgegevens uit dit visitekaartje.", "content": CONTACT_EXAMPLE},
]
