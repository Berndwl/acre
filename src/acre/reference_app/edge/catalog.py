"""Small composable patterns built exclusively from the shadcn registry."""
import hashlib
import json

CATALOG = [
    {"id": "Metrics", "title": "Kerncijfers", "description": "KPI metric cards total revenue omzet inkomsten gebruikers users conversion conversie statistieken kerncijfers dashboard overview overzicht", "primitives": ["Card", "Badge"]},
    {"id": "DataTable", "title": "Gegevens", "description": "Searchable table tabel data rows columns orders bestellingen klanten customers facturen invoices overzicht list lijst", "primitives": ["Table", "Input", "Badge"]},
    {"id": "BarChart", "title": "Verdeling", "description": "Bar chart grafiek staafdiagram trend omzet revenue per month maand vergelijken compare sales verkopen verdeling", "primitives": ["Card", "Progress"]},
    {"id": "Tasks", "title": "Taken", "description": "Interactive task todo checklist takenlijst taken afvinken planning werkzaamheden checkboxes project", "primitives": ["Checkbox", "Progress", "Button"]},
    {"id": "Form", "title": "Contactformulier", "description": "Form formulier contact feedback signup aanmelden registreren registration input naam name email bericht message datum date", "primitives": ["Input", "Label", "Textarea", "Button"]},
    {"id": "Settings", "title": "Instellingen", "description": "Settings instellingen preferences voorkeuren notifications meldingen notificaties privacy toggles switches schakelaar", "primitives": ["Switch", "Label", "Separator"]},
    {"id": "Pricing", "title": "Abonnementen", "description": "Pricing prijzen prijsplannen abonnementen subscriptions plans pakketten tarieven starter pro enterprise", "primitives": ["Card", "Badge", "Button"]},
    {"id": "Summary", "title": "Samenvatting", "description": "Summary samenvatting uitleg tekst text note notitie toelichting beschrijving information informatie", "primitives": ["Card", "Alert"]},
]

EXAMPLES = [
    {"title": "Omzet in beeld", "description": "Van vraag naar samengesteld dashboard", "prompt": "Toon kerncijfers en een grafiek van de omzet per maand", "followup": "Voeg een tabel met bestellingen toe"},
    {"title": "Een nieuw contact", "description": "Een formulier dat je direct kunt invullen", "prompt": "Maak een contactformulier met naam, email en bericht", "followup": "Voeg instellingen voor meldingen toe"},
    {"title": "Ruimte voor focus", "description": "Een interactieve checklist in het gesprek", "prompt": "Maak een takenlijst voor mijn project", "followup": "Voeg kerncijfers toe"},
    {"title": "Kies je abonnement", "description": "Vergelijk plannen naast elkaar", "prompt": "Vergelijk de prijzen van abonnementen", "followup": "Voeg een contactformulier toe"},
]

DATA_EXAMPLES = [
    {"title": "Echte fietsverhuur", "description": "731 dagen aan echte UCI-waarnemingen", "prompt": "Toon kerncijfers en een grafiek van verhuur per maand in 2011", "followup": "Voeg een tabel van verhuur per maand toe", "dataset_id": "bike-sharing"},
    {"title": "Twee reeksen vergelijken", "description": "Aparte instanties, dezelfde databron", "prompt": "Toon twee grafieken per maand voor geregistreerde en incidentele gebruikers", "followup": "Wijzig alleen de tweede grafiek naar per jaar", "dataset_id": "bike-sharing"},
]

DEMOS = {
    "Metrics": {"items": [{"label": "Omzet", "value": "€ 24.580", "detail": "+12,8% deze maand"}, {"label": "Bestellingen", "value": "384", "detail": "+8,2% deze maand"}, {"label": "Conversie", "value": "3,6%", "detail": "+0,4 procentpunt"}]},
    "DataTable": {"columns": ["Bestelling", "Klant", "Status", "Bedrag"], "rows": [["ORD-1024", "Noor de Vries", "Betaald", "€ 249"], ["ORD-1025", "Milan Bakker", "In behandeling", "€ 129"], ["ORD-1026", "Sara Visser", "Betaald", "€ 389"], ["ORD-1027", "Adam Smit", "Verzonden", "€ 79"]]},
    "BarChart": {"items": [{"label": month, "value": value} for month, value in [("Jan", 12400.0), ("Feb", 17800.0), ("Mrt", 15200.0), ("Apr", 21900.0), ("Mei", 19600.0), ("Jun", 24580.0)]]},
    "Tasks": {"items": [{"label": "Scope afstemmen", "done": True}, {"label": "Eerste ontwerp bespreken", "done": False}, {"label": "Prototype testen", "done": False}, {"label": "Feedback verwerken", "done": False}]},
    "Form": {"fields": [{"name": "name", "label": "Naam", "kind": "text", "required": True}, {"name": "email", "label": "E-mailadres", "kind": "email", "required": True}, {"name": "message", "label": "Bericht", "kind": "textarea", "required": False}], "submit": "Bewaren in deze sessie"},
    "Settings": {"items": [{"label": "E-mailmeldingen", "description": "Ontvang updates in je inbox", "enabled": True}, {"label": "Pushmeldingen", "description": "Meldingen op dit apparaat", "enabled": False}, {"label": "Wekelijkse samenvatting", "description": "Je week in één overzicht", "enabled": True}]},
    "Pricing": {"plans": [{"name": "Starter", "price": "€ 0 / maand", "features": ["1 project", "Basisoverzichten"]}, {"name": "Pro", "price": "€ 19 / maand", "features": ["Onbeperkte projecten", "Uitgebreide inzichten", "Teamtoegang"]}, {"name": "Business", "price": "€ 49 / maand", "features": ["Alles van Pro", "Prioriteitsondersteuning", "Beheerfuncties"]}]},
    "Summary": {"text": ""},
}


def fingerprint():
    return hashlib.sha256(json.dumps(CATALOG, sort_keys=True).encode()).hexdigest()
