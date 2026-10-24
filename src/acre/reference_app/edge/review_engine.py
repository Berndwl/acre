"""Source-grounded product proposals and deterministic review pattern composition."""
import hashlib
import re
import time
from uuid import uuid4

from .review_contracts import FIELD_LABELS, ReviewInput
from .review_sources import source_document, SourceError
from .review_catalog import SCHEMAS

LABELS = {
    "product_name": r"product(?:naam| name)?|naam|name|title|titel",
    "brand": r"merk|brand|manufacturer|fabrikant",
    "sku": r"artikelnummer|artikelcode|sku|productcode|modelnummer|article number",
    "availability": r"beschikbaarheid|voorraad|availability|stock",
    "person_name": r"naam|name|contactpersoon|contact name",
    "company": r"organisatie|organization|organisation|bedrijf|company",
    "phone": r"telefoon(?:nummer)?|telephone|phone|tel\.?",
    "email": r"e-?mail(?:adres)?|email address",
}
MONEY = re.compile(r"(?P<currency>€|EUR|USD|\$|GBP|£)\s*(?P<amount>\d[\d.,]*(?:[.,]\d{2})?)", re.I)


def money(value):
    match = MONEY.search(value)
    if not match:
        return None
    number = match["amount"].rstrip(".,")
    # Keep exact decimal strings; do not use floating point for money.
    if "," in number and "." in number:
        decimal = "," if number.rfind(",") > number.rfind(".") else "."
        number = number.replace("." if decimal == "," else ",", "").replace(decimal, ".")
    elif "," in number or "." in number:
        separator = "," if "," in number else "."
        groups = number.split(separator)
        if len(groups) > 1 and all(len(group) == 3 for group in groups[1:]):
            number = "".join(groups)
        elif len(groups) == 2:
            number = ".".join(groups)
    if not re.fullmatch(r"\d+(?:\.\d{1,2})?", number):
        return None
    whole, _, fraction = number.partition(".")
    return {"amount": f"{int(whole)}.{fraction.ljust(2, '0')}", "currency": {"€": "EUR", "$": "USD", "£": "GBP"}.get(match["currency"], match["currency"].upper())}


def basis(line):
    found = re.search(r"(?:per|/)\s*(stuk|unit|item|doos(?:\s*\([^)]*\))?|box(?:\s*\([^)]*\))?|verpakking|pack(?:age)?|kg|kilogram|maand|month)\b(?:\s*\([^)]*\))?", line, re.I)
    return found.group().strip() if found else "niet vermeld"


def patterns(document):
    pending = [f for f in document["fields"] if f["status"] in {"ambiguous", "missing"}]
    result = [{"component": "ReviewExtraction", "field_ids": [f["id"] for f in document["fields"]]}]
    if pending and document["status"] == "reviewing":
        field = pending[0]
        result.append({"component": "ClarifyChoice", "field_id": field["id"], "question": f"Welke waarde wil je gebruiken voor {field['label'].lower()}?" if field["candidates"] else f"Wat is de {field['label'].lower()}?", "candidate_ids": [c["id"] for c in field["candidates"]], "allow_manual": True, "allow_skip": True})
    return result


def extract_document(request: ReviewInput, *, source=None, schema_id="product"):
    started = time.perf_counter()
    source = dict(source) if source is not None else source_document(request)
    text = source["text"]
    schema = SCHEMAS[schema_id]
    fields = [{"id": key, "label": label, "candidates": [], "status": "missing", "value": None, "selected_id": None} for key, label in schema["fields"].items()]
    by_id = {f["id"]: f for f in fields}
    rejected_spans = 0
    verified_model_spans = 0

    def add(field_id, start, end, method, score=None, context=None, price_text=None):
        if field_id not in by_id:
            return
        if not (0 <= start < end <= len(text)):
            return
        quote = text[start:end]
        if len(quote) > 500 or not quote.strip():
            return
        value = quote.strip()
        normalized = None
        if field_id == "price":
            normalized = money(price_text or value)
            if not normalized:
                return
            normalized["basis"] = basis(context or quote)
            value = f"{normalized['currency']} {normalized['amount']} · {normalized['basis']}"
        # Equal amounts with different units remain separate candidates.
        candidate_id = hashlib.sha256(f"{field_id}:{value}".encode()).hexdigest()[:20]
        evidence = {"start": start, "end": end, "quote": quote}
        previous = next((c for c in by_id[field_id]["candidates"] if c["id"] == candidate_id), None)
        if previous:
            if evidence not in previous["evidence"]:
                previous["evidence"].append(evidence)
            support = {"method": method, "score": score}
            if support not in previous["support"]:
                previous["support"].append(support)
            return
        if len(by_id[field_id]["candidates"]) >= 20:
            raise SourceError("Meer dan 20 kandidaten voor één veld; selecteer een kortere productbron")
        by_id[field_id]["candidates"].append({"id": candidate_id, "value": value, "normalized": normalized, "method": method, "score": score, "support": [{"method": method, "score": score}], "evidence": [evidence]})

    for field_id, labels in LABELS.items():
        if field_id not in by_id:
            continue
        for match in re.finditer(rf"(?im)^\s*(?:{labels})\s*:\s*([^\n]+)", text):
            add(field_id, match.start(1), match.end(1), "label_rule")
    for match in MONEY.finditer(text):
        start = text.rfind("\n", 0, match.start()) + 1
        end = text.find("\n", match.end())
        end = len(text) if end == -1 else end
        # Whole line as evidence so the unit remains inspectable.
        context = text[start:end]
        if len(list(MONEY.finditer(context))) > 1:
            context = " "  # The line cannot establish which unit belongs to which amount.
        add("price", start, end, "price_rule", context=context, price_text=match.group())
    for field_id, value, _ in source.pop("structured"):
        line = f"[JSON-LD {field_id}] {value}"
        start = text.index(line) + len(f"[JSON-LD {field_id}] ")
        add(field_id, start, start + len(value), "jsonld")
    headings = source.pop("headings", [])
    if "product_name" in by_id and not by_id["product_name"]["candidates"]:
        for heading in headings:
            if heading:
                for match in re.finditer(re.escape(heading), text):
                    add("product_name", match.start(), match.end(), "html_h1")
    if "availability" in by_id and not by_id["availability"]["candidates"]:
        for match in re.finditer(r"\b(?:out of stock|(?:not(?: currently)?|no longer) in stock|in stock|niet(?: meer)? op voorraad|op voorraad|uitverkocht|sold out)\b", text, re.I):
            add("availability", match.start(), match.end(), "stock_rule")
    if "email" in by_id:
        for match in re.finditer(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", text):
            add("email", match.start(), match.end(), "email_rule")

    if request.backend == "gliner":
        if len(text) > 8_000:
            raise SourceError("De experimentele GLiNER-route accepteert maximaal 8.000 tekens")
        from .backends import BACKENDS
        entity_schema = {"product_name": "The name of the product being sold.", "brand": "The product brand or manufacturer.", "sku": "The product SKU or article number.", "price": "A price including its currency symbol or currency code.", "availability": "The availability or stock status of the product.", "person_name": "A contact person's full name.", "email": "An email address.", "phone": "A telephone number.", "company": "The company or organisation name."}
        entity_schema = {key: value for key, value in entity_schema.items() if key in by_id}
        with BACKENDS.lock:
            model = BACKENDS.gliner()
            result = model.extract_entities_long(text, entity_schema, chunk_size=192, chunk_overlap=48, batch_size=1, include_spans=True, include_confidence=True)
        for field_id, entities in result.get("entities", {}).items():
            if field_id not in by_id:
                continue
            for entity in entities:
                quote = entity.get("text", "")
                start, end = entity.get("start", -1), entity.get("end", -1)
                if not quote or not isinstance(start, int) or not isinstance(end, int):
                    rejected_spans += 1
                    continue
                if text[start:end] != quote:
                    # Relocate only an unambiguous verbatim match; never guess an occurrence.
                    if text.count(quote) != 1:
                        rejected_spans += 1
                        continue
                    start, end = text.index(quote), text.index(quote) + len(quote)
                verified_model_spans += 1
                line_start = text.rfind("\n", 0, start) + 1
                line_end = text.find("\n", end)
                context = text[line_start:len(text) if line_end == -1 else line_end]
                if len(list(MONEY.finditer(context))) > 1:
                    context = " "
                add(field_id, start, end, "gliner", entity.get("confidence"), context=context)

    for field in fields:
        field["status"] = "proposed" if len(field["candidates"]) == 1 else "ambiguous" if field["candidates"] else "missing"
    doc = {"protocol": "acre.review/1", "id": str(uuid4()), "revision": 0, "status": "reviewing", "source": source, "fields": fields, "baseline": [{"field_id": f["id"], "status": f["status"], "candidates": f["candidates"]} for f in fields], "events": [], "diagnostics": {"backend": request.backend, "extractor_version": "product-v1", "total_ms": round((time.perf_counter() - started) * 1000, 2), "llm_calls": 0, "verified_model_spans": verified_model_spans, "rejected_spans": rejected_spans, "score_kind": "uncalibrated_model_score" if request.backend == "gliner" else "no_model_scores"}}
    doc["patterns"] = patterns(doc)
    doc["schema"] = {"id": schema_id, "label": schema["label"], "task": schema["task"]}
    doc["instruction"] = request.instruction
    doc['diagnostics']['extractor_version'] = f'{schema_id}-v1'
    return doc
