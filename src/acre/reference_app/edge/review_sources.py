"""Bounded public page import and inert HTML-to-evidence conversion."""
from __future__ import annotations

import hashlib
import http.client
import ipaddress
import json
import re
import socket
import ssl
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from .review_contracts import ReviewInput

MAX_BYTES = 2_000_000
MAX_TEXT = 60_000


class SourceError(ValueError):
    pass


def public_addresses(host, port):
    try:
        addresses = list(dict.fromkeys(item[4][0] for item in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)))
    except OSError as exc:
        raise SourceError("De hostnaam kon niet worden gevonden") from exc
    ips = [ipaddress.ip_address(ip) for ip in addresses]
    if not ips or any(not ip.is_global or ip.is_multicast or ip.is_reserved for ip in ips):
        raise SourceError("Gebruik een openbare productpagina; lokale en private adressen zijn niet toegestaan")
    return addresses


class PinnedHTTP(http.client.HTTPConnection):
    def __init__(self, host, port, address, secure):
        super().__init__(host, port, timeout=8)
        self.address, self.secure = address, secure

    def connect(self):
        # Connect to the validated address, without a second DNS resolution of host.
        family = socket.AF_INET6 if ":" in self.address else socket.AF_INET
        sock = socket.socket(family, socket.SOCK_STREAM)
        sock.settimeout(self.timeout)
        try:
            sock.connect((self.address, self.port))
            self.sock = ssl.create_default_context().wrap_socket(sock, server_hostname=self.host) if self.secure else sock
        except Exception:
            sock.close()
            raise


def fetch_public(url):
    for _ in range(4):
        try:
            parts = urlsplit(url)
            port = parts.port or (443 if parts.scheme == "https" else 80)
        except ValueError as exc:
            raise SourceError("Ongeldige URL") from exc
        if parts.scheme not in {"https", "http"} or not parts.hostname or parts.username is not None or parts.password is not None or port != (443 if parts.scheme == "https" else 80):
            raise SourceError("Gebruik een http(s)-URL zonder inloggegevens op de standaardpoort")
        if any(ord(c) < 33 for c in url) or len(url) > 2048:
            raise SourceError("Ongeldige URL")
        addresses = public_addresses(parts.hostname, port)
        connection = PinnedHTTP(parts.hostname, port, addresses[0], parts.scheme == "https")
        try:
            target = parts.path or "/"
            if parts.query:
                target += "?" + parts.query
            connection.request("GET", target, headers={"User-Agent": "ACRE-Review/1", "Accept": "text/html,text/plain", "Accept-Encoding": "identity"})
            response = connection.getresponse()
            if response.status in {301, 302, 303, 307, 308}:
                location = response.getheader("Location")
                if not location:
                    raise SourceError("De pagina verwijst naar een ontbrekende locatie")
                url = urljoin(url, location)
                continue
            if response.status != 200:
                raise SourceError(f"De pagina antwoordt met HTTP {response.status}. Plak de brontekst als alternatief.")
            mime = (response.getheader("Content-Type") or "").split(";")[0].strip().lower()
            if mime not in {"text/plain", "text/html", "application/xhtml+xml"}:
                raise SourceError("Alleen HTML en platte tekst worden ondersteund")
            if response.getheader("Content-Encoding", "identity").lower() != "identity":
                raise SourceError("Deze pagina vereist compressie; plak de tekst of HTML als alternatief")
            raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise SourceError("De pagina is groter dan 2 MB")
            charset = response.headers.get_content_charset() or "utf-8"
            try:
                text = raw.decode(charset, errors="replace")
            except LookupError:
                text = raw.decode("utf-8", errors="replace")
            return text, "text" if mime == "text/plain" else "html", url
        except (OSError, http.client.HTTPException, UnicodeError) as exc:
            raise SourceError("De pagina kon niet worden opgehaald. Plak de tekst of HTML als alternatief.") from exc
        finally:
            connection.close()
    raise SourceError("Te veel doorverwijzingen")


class EvidenceHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.jsonld = [], []
        self.hidden = 0
        self.script = None
        self.script_parts = []
        self.heading_parts = None
        self.headings = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in {"script", "style", "svg", "iframe", "noscript", "template"}:
            if tag == "script" and not self.hidden and attrs.get("type", "").lower() == "application/ld+json":
                self.script, self.script_parts = True, []
            self.hidden += 1
        if not self.hidden and tag in {"div", "p", "br", "li", "tr", "h1", "h2", "dt", "dd", "section"}:
            self.parts.append("\n")
        if tag == "h1" and not self.hidden:
            self.heading_parts = []

    def handle_endtag(self, tag):
        if tag == "h1" and self.heading_parts is not None:
            self.headings.append(re.sub(r"\s+", " ", "".join(self.heading_parts)).strip())
            self.heading_parts = None
        if tag in {"script", "style", "svg", "iframe", "noscript", "template"}:
            if tag == "script" and self.script:
                try:
                    self.jsonld.append(json.loads("".join(self.script_parts)))
                except (ValueError, RecursionError):
                    pass
                self.script = None
            self.hidden = max(0, self.hidden - 1)
        if not self.hidden:
            self.parts.append("\n" if tag in {"div", "p", "li", "tr", "h1", "h2", "dt", "dd", "section"} else " ")

    def handle_data(self, data):
        if self.script:
            self.script_parts.append(data)
        elif not self.hidden:
            self.parts.append(data)
            if self.heading_parts is not None:
                self.heading_parts.append(data)


def products_in(value):
    """Only top-level Product / @graph Product, not nested recommendation trees."""
    if isinstance(value, list):
        return [p for item in value for p in products_in(item)]
    if not isinstance(value, dict):
        return []
    kind = value.get("@type", [])
    if kind == "Product" or isinstance(kind, list) and "Product" in kind:
        return [value]
    return products_in(value.get("@graph", []))


def source_document(request: ReviewInput):
    raw, kind, url = request.content, request.kind, None
    if kind == "url":
        raw, kind, url = fetch_public(raw.strip())
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    structured = []
    headings = []
    if kind == "html":
        parser = EvidenceHTML()
        try:
            parser.feed(text)
        except (RecursionError, ValueError) as exc:
            raise SourceError("Deze HTML kon niet worden gelezen") from exc
        text = "\n".join(line for part in "".join(parser.parts).splitlines() if (line := re.sub(r"[ \t]+", " ", part).strip()))
        headings = parser.headings
        products = [p for data in parser.jsonld for p in products_in(data)]
        # Multiple independently described products cannot safely share one field set.
        unique = {json.dumps(p, sort_keys=True, ensure_ascii=False): p for p in products}
        if len(unique) > 1:
            raise SourceError("Deze bron bevat meerdere producten. Plak de gegevens van één product.")
        if unique:
            product = next(iter(unique.values()))
            for field, value in [("product_name", product.get("name")), ("brand", product.get("brand")), ("sku", product.get("sku"))]:
                if isinstance(value, dict):
                    value = value.get("name")
                if isinstance(value, (str, int)) and str(value).strip():
                    structured.append((field, str(value), {}))
            offers = product.get("offers", [])
            offers = offers if isinstance(offers, list) else [offers]
            for offer in offers[:20]:
                if not isinstance(offer, dict):
                    continue
                price, currency = offer.get("price"), offer.get("priceCurrency", "")
                if isinstance(price, (str, int, float)):
                    structured.append(("price", f"{currency} {price}".strip(), {"basis": "niet vermeld"}))
                availability = offer.get("availability")
                if isinstance(availability, str):
                    structured.append(("availability", availability, {}))
        # A separately labelled representation of supplied JSON-LD is part of canonical evidence.
        for field, value, metadata in structured:
            text += f"\n[JSON-LD {field}] {value}"
    if not text.strip():
        raise SourceError("Geen leesbare tekst gevonden")
    if len(text) > MAX_TEXT:
        raise SourceError("De bron bevat meer dan 60.000 tekens; selecteer één product")
    return {"kind": request.kind, "url": url, "text": text, "sha256": hashlib.sha256(text.encode()).hexdigest(), "input_sha256": hashlib.sha256(raw.encode()).hexdigest(), "created_at": datetime.now(timezone.utc).isoformat(), "structured": structured, "headings": headings}
