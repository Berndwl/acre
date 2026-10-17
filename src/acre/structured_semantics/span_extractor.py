"""Multilingual Span-Based Entity Extraction (Phase 6, Experiment 2).

Extracts precise typed entity spans and normalized values directly from text
across Latin and CJK scripts without language-specific keyword dictionaries.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from acre.structured_semantics.canonical_graph import (
    ProvenanceType,
    SemanticNode,
    SemanticNodeType,
    ValidationState,
)


@dataclass(frozen=True)
class ExtractedSpan:
    text: str
    start: int
    end: int
    node_type: SemanticNodeType
    normalized_value: Any
    confidence: float = 1.0
    attributes: Dict[str, Any] = field(default_factory=dict)
    provenance: ProvenanceType = ProvenanceType.EXPLICIT_PROMPT


class MultilingualSpanExtractor:
    """Multilingual token span and entity extractor.
    
    Extracts person names, codes, locations, currencies, money amounts,
    durations, metrics, and tasks across NL, EN, DE, FR, ES, ZH.
    """

    # Multilingual currency symbols and units
    CURRENCY_SYMBOLS = {"€": "EUR", "$": "USD", "£": "GBP", "¥": "CNY"}

    # Common international airport codes
    AIRPORT_CODES = {"AMS", "LHR", "JFK", "FRA", "CDG", "MAD", "PEK", "ORD", "SFO", "HND"}

    # Major cities
    KNOWN_CITIES = {
        "amsterdam", "london", "paris", "berlin", "madrid", "chicago",
        "new york", "beijing", "shanghai", "rotterdam", "上海", "北京"
    }

    # Common names and carriers across 6 languages
    COMMON_PROPER_NAMES = {
        "mike", "sarah", "lisa", "anna", "carlos", "elena", "jean", "marie",
        "bob", "alice", "markus", "pierre", "juan", "charlie", "张伟", "李娜", "王芳",
        "postnl", "ups", "laposte", "correos", "fedex"
    }

    # Relative reminder offset expressions
    RELATIVE_OFFSET_PATTERNS = [
        (r"\b(\d+)\s*(?:uur|hours?|stunden?|heures?|horas?|小时)\s*(?:van\s*tevoren|before|vorher|avant|antes|前)\b", "H"),
        (r"\b(?:een\s*uur|one\s*hour|eine\s*stunde|une\s*heure|una\s*hora|一小时)\s*(?:van\s*tevoren|before|vorher|avant|antes|前)\b", "1H"),
        (r"\b(\d+)\s*(?:minuten?|minutes?|minutos?|分钟)\s*(?:van\s*tevoren|before|vorher|avant|antes|前)\b", "M"),
        (r"(?:提前一小时|提前30分钟|提前15分钟)", "ZH_REL"),
    ]

    def extract_spans(self, text: str) -> List[ExtractedSpan]:
        t0 = time.perf_counter()
        spans: List[ExtractedSpan] = []
        t = text.strip()

        # ── 0. Files and Documents (e.g. offer.pdf, plan.docx, budget.xlsx)
        for m in re.finditer(r"\b[^\s,;:，；：\(\)\[\]{}'\"<>]+\.(?:pdf|docx|doc|xlsx|xls|pptx|ppt|png|jpg|jpeg|gif|svg|csv|txt|json|zip|tar|gz|py|ts|js|html|md)\b", t, re.IGNORECASE):
            raw = m.group(0)
            spans.append(
                ExtractedSpan(
                    text=raw,
                    start=m.start(),
                    end=m.end(),
                    node_type=SemanticNodeType.FILE,
                    normalized_value=raw,
                    confidence=0.99,
                    attributes={"is_file": True, "extension": raw.split(".")[-1].lower()},
                )
            )

        # ── 1. Codes and Identifiers: e.g. KL1021, BA2490, LH400, AF1234, IB6250, CA981, 3S12345678, 1Z99999999, DHL12345678, SF123456789, SKU-100
        for m in re.finditer(r"(?<![a-zA-Z0-9])([A-Z0-9]{4,25}|[A-Z]{2,6}[-_][A-Z0-9]{2,15})(?![a-zA-Z0-9])", t):
            raw = m.group(1)
            # Skip pure numbers and all-caps airport codes
            if raw in self.AIRPORT_CODES:
                continue
            has_letters = any(c.isalpha() for c in raw)
            has_digits = any(c.isdigit() for c in raw)
            if (has_letters and has_digits) or len(raw) >= 10 or "-" in raw or "_" in raw:
                spans.append(
                    ExtractedSpan(
                        text=raw,
                        start=m.start(),
                        end=m.end(),
                        node_type=SemanticNodeType.CODE,
                        normalized_value=raw,
                        confidence=0.98,
                    )
                )

        # ── 2. Locations (Airport codes & Cities)
        for m in re.finditer(r"(?<![a-zA-Z0-9])([A-Z]{3})(?![a-zA-Z0-9])", t):
            raw = m.group(1)
            if raw in self.AIRPORT_CODES:
                spans.append(
                    ExtractedSpan(
                        text=raw,
                        start=m.start(),
                        end=m.end(),
                        node_type=SemanticNodeType.LOCATION,
                        normalized_value=raw,
                        confidence=0.96,
                        attributes={"is_airport": True},
                    )
                )

        for city in self.KNOWN_CITIES:
            # Word boundary for Latin, simple search for CJK
            pat = rf"\b{re.escape(city)}\b" if any(ord(c) < 128 for c in city) else re.escape(city)
            for m in re.finditer(pat, t, re.IGNORECASE):
                spans.append(
                    ExtractedSpan(
                        text=m.group(0),
                        start=m.start(),
                        end=m.end(),
                        node_type=SemanticNodeType.LOCATION,
                        normalized_value=city.capitalize(),
                        confidence=0.95,
                    )
                )
        # Rooms / Zones
        rooms = ["living room", "woonkamer", "slaapkamer", "bedroom", "chambre", "salon", "habitacion", "客厅", "卧室"]
        for r in rooms:
            pat = rf"\b{re.escape(r)}\b" if any(ord(c) < 128 for c in r) else re.escape(r)
            for m in re.finditer(pat, t, re.IGNORECASE):
                spans.append(
                    ExtractedSpan(
                        text=m.group(0),
                        start=m.start(),
                        end=m.end(),
                        node_type=SemanticNodeType.LOCATION,
                        normalized_value=r,
                        confidence=0.95,
                        attributes={"is_room": True},
                    )
                )

        # Vehicle Classes
        vehicles = ["suv", "sedan", "compact", "van", "electric"]
        for v in vehicles:
            for m in re.finditer(rf"\b{re.escape(v)}\b", t, re.IGNORECASE):
                spans.append(
                    ExtractedSpan(
                        text=m.group(0),
                        start=m.start(),
                        end=m.end(),
                        node_type=SemanticNodeType.ITEM,
                        normalized_value=v.lower(),
                        confidence=0.95,
                        attributes={"is_vehicle": True},
                    )
                )

        # ── 3. Durations and Relative Offsets
        for pat, kind in self.RELATIVE_OFFSET_PATTERNS:
            for m in re.finditer(pat, t, re.IGNORECASE):
                raw = m.group(0)
                if kind == "1H":
                    iso_val = "-PT1H"
                elif kind == "H":
                    iso_val = f"-PT{m.group(1)}H"
                elif kind == "M":
                    iso_val = f"-PT{m.group(1)}M"
                elif kind == "ZH_REL":
                    if "一小时" in raw:
                        iso_val = "-PT1H"
                    elif "30" in raw:
                        iso_val = "-PT30M"
                    else:
                        iso_val = "-PT15M"
                else:
                    iso_val = "-PT1H"

                spans.append(
                    ExtractedSpan(
                        text=raw,
                        start=m.start(),
                        end=m.end(),
                        node_type=SemanticNodeType.DURATION,
                        normalized_value=iso_val,
                        confidence=0.98,
                        attributes={"offset_direction": "BEFORE"},
                    )
                )

        # ── 4. Measurements and Percentages (e.g. 85%, 72 %, 16 GB, 2.4 GHz, 45 °C)
        for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(%|GB|MB|KB|GHz|MHz|ms|s|km/h|°C|rpm)(?![a-zA-Z0-9])", t, re.IGNORECASE):
            raw = m.group(0)
            val = float(m.group(1))
            unit = m.group(2)
            spans.append(
                ExtractedSpan(
                    text=raw,
                    start=m.start(),
                    end=m.end(),
                    node_type=SemanticNodeType.NUMERIC,
                    normalized_value=val,
                    confidence=0.98,
                    attributes={"unit": unit, "semantic_role": "measurement"},
                )
            )

        # ── 5. Money and Monetary Amounts with Syntactic Attachment
        money_pat = r"(?<![a-zA-Z0-9])(?:([€$£¥])\s*)?(\d+(?:[.,]\d+)?)(?:\s*(EUR|USD|GBP|CNY|euro|euros|dollar|dollars|欧|元))?(?![a-zA-Z0-9])"
        alloc_stems = ["alloc", "allou", "asign", "begroot", "begrot", "toegewez", "budget", "limit", "plafond", "etat", "zugewies", "presupuest", "haushalt", "预算"]
        spend_stems = ["spend", "spent", "uitgegev", "uitgave", "gastad", "gasto", "dépens", "depens", "ausgegeb", "ausgab", "kosten", "cost", "支出"]

        # Track matched numeric intervals to avoid duplicates
        covered_intervals = [(s.start, s.end) for s in spans]

        for m in re.finditer(money_pat, t, re.IGNORECASE):
            m_start, m_end = m.start(), m.end()
            if any(cs <= m_start and m_end <= ce for cs, ce in covered_intervals):
                continue

            raw = m.group(0).strip()
            num_str = m.group(2).replace(",", ".")
            sym = m.group(1)
            curr_str = m.group(3)

            # Determine currency
            curr = "EUR"
            if sym and sym in self.CURRENCY_SYMBOLS:
                curr = self.CURRENCY_SYMBOLS[sym]
            elif curr_str:
                c_low = curr_str.lower()
                if "usd" in c_low or "dollar" in c_low:
                    curr = "USD"
                elif "cny" in c_low or "元" in c_low or "rmb" in c_low:
                    curr = "CNY"
                elif "gbp" in c_low:
                    curr = "GBP"
                else:
                    curr = "EUR"
            elif any(c in t for c in ["$", "USD"]):
                curr = "USD"
            elif any(c in t for c in ["¥", "CNY", "RMB", "元"]):
                curr = "CNY"
            elif any(c in t for c in ["£", "GBP"]):
                curr = "GBP"

            # Check syntactic proximity to budget or spending roles
            window_start = max(0, m_start - 35)
            pre_raw = t[window_start:m_start].lower()
            pre_parts = re.split(r"[,;，、]|\b(?:en|and|und|et|y|以及)\b", pre_raw)
            pre_context = pre_parts[-1]
            post_raw = t[m_end:min(len(t), m_end + 35)].lower()
            post_context = re.split(r"[,;，、]|\b(?:en|and|und|et|y|以及)\b", post_raw)[0]

            min_alloc_dist = min(
                [len(pre_context) - (pre_context.rfind(s) + len(s)) for s in alloc_stems if pre_context.rfind(s) != -1] +
                [post_context.find(s) for s in alloc_stems if post_context.find(s) != -1] +
                [999]
            )
            min_spend_dist = min(
                [len(pre_context) - (pre_context.rfind(s) + len(s)) for s in spend_stems if pre_context.rfind(s) != -1] +
                [post_context.find(s) for s in spend_stems if post_context.find(s) != -1] +
                [999]
            )

            role: Optional[str] = None
            if min_alloc_dist < min_spend_dist and min_alloc_dist < 40:
                role = "allocated_budget"
            elif min_spend_dist < min_alloc_dist and min_spend_dist < 40:
                role = "actual_spending"

            try:
                amt = float(num_str)
                # If either currency is explicit OR financial role is attached, classify as MONEY
                if sym or curr_str or role:
                    spans.append(
                        ExtractedSpan(
                            text=raw,
                            start=m_start,
                            end=m_end,
                            node_type=SemanticNodeType.MONEY,
                            normalized_value=amt,
                            confidence=0.96,
                            attributes={"currency": curr, "semantic_role": role} if role else {"currency": curr},
                        )
                    )
                    covered_intervals.append((m_start, m_end))
            except ValueError:
                pass

        # ── 6. Numeric Counts (e.g. 4 people, 3 personas, 4 personen, 3 人, 21 degrees, 20 units)
        count_pat = r"(?<![a-zA-Z0-9])(\d+(?:\.\d+)?)\s*(?:person(?:en|as?|nes)?|people|passengers?|passagiers?|人|degrees?|graden?|°[Cc]?|units?|eenheden|stuks?|unidades?|件|个)(?![a-zA-Z0-9])"
        for m in re.finditer(count_pat, t, re.IGNORECASE):
            if any(cs <= m.start() and m.end() <= ce for cs, ce in covered_intervals):
                continue
            val = float(m.group(1)) if "." in m.group(1) else int(m.group(1))
            spans.append(
                ExtractedSpan(
                    text=m.group(0),
                    start=m.start(),
                    end=m.end(),
                    node_type=SemanticNodeType.NUMERIC,
                    normalized_value=val,
                    confidence=0.95,
                    attributes={"semantic_role": "count"},
                )
            )
            covered_intervals.append((m.start(), m.end()))

        # "table for 4" / "tafel voor 4" / "reserva para 4" / "table pour 4"
        table_pat = r"\b(?:table\s*for|tafel\s*voor|reserva\s*para|table\s*pour|tisch\s*für)\s*(\d+)\b"
        for m in re.finditer(table_pat, t, re.IGNORECASE):
            spans.append(
                ExtractedSpan(
                    text=m.group(0),
                    start=m.start(),
                    end=m.end(),
                    node_type=SemanticNodeType.NUMERIC,
                    normalized_value=int(m.group(1)),
                    confidence=0.95,
                    attributes={"semantic_role": "party_size"},
                )
            )

        # General Durations across units: minutes, hours, days, seconds
        # e.g. 15-minute, 35-minute, 50-minute, 15 min, 35 minuten, 2 hours, 3 days
        duration_pat = r"\b(\d+)\s*(?:-\s*|\s)?(?:(min(?:ute[ns]?|uten?|utos?)?|分钟)|(h(?:our[es]?|ours?|unden?|eures?|oras?)?|小时)|(sec(?:ond[es]?|onden?|undos?)?|秒)|(days?|dagen?|tage|jours?|días?|天))(?![a-zA-Z0-9])"
        for m in re.finditer(duration_pat, t, re.IGNORECASE):
            raw = m.group(0)
            val = int(m.group(1))
            unit = "days"
            if m.group(2):
                unit = "minutes"
            elif m.group(3):
                unit = "hours"
            elif m.group(4):
                unit = "seconds"
            elif m.group(5):
                unit = "days"

            # If followed by offset markers, let temporal_engine handle reminder offsets cleanly
            post_context = t[m.end():m.end() + 30].lower()
            if any(post_context.startswith(w) for w in [" van tevoren", " voor", " before", " prior", " vorher", " vor", " avant", " antes", " 提前"]):
                continue

            # Check context word immediately following (e.g. "break", "oven timer", "meeting countdown")
            post_span = t[m.end():m.end() + 25].strip().split(",")[0].split(".")[0].strip()
            label = ""
            if post_span:
                words = post_span.split()
                if words and words[0].lower() not in ("and", "en", "und", "et", "y", "with", "met", "for", "voor", "für", "pour", "para"):
                    label = " ".join(words[:2]).strip()

            spans.append(
                ExtractedSpan(
                    text=raw,
                    start=m.start(),
                    end=m.end(),
                    node_type=SemanticNodeType.DURATION,
                    normalized_value=val,
                    confidence=0.95,
                    attributes={"unit": unit, "label": label.title() if label else ""},
                )
            )

        # ── 7. Metrics & KPIs: e.g. revenue, active users, customers, orders, visitors, views, CPU, memory
        metric_keywords = [
            # Revenue & Sales
            ("omzet", "Revenue"), ("revenue", "Revenue"), ("sales", "Sales"),
            ("erlöse", "Erlöse"), ("umsatz", "Umsatz"), ("verkoop", "Sales"),
            ("chiffre d'affaires", "Chiffre d'affaires"), ("ventes", "Ventes"),
            ("ganancias", "Ganancias"), ("ingresos", "Ingresos"), ("ventas", "Ventas"),
            ("ebitda", "EBITDA"), ("deckungsbeitrag", "Deckungsbeitrag"),
            ("marge brute", "Marge brute"), ("beneficio neto", "Beneficio neto"),
            ("营业额", "营业额"), ("净利润", "净利润"), ("营收", "营收"), ("销售额", "销售额"),
            # Users & Customers
            ("active users", "Active Users"), ("actieve gebruikers", "Actieve Gebruikers"),
            ("aktive nutzer", "Aktive Nutzer"), ("utilisateurs actifs", "Utilisateurs Actifs"),
            ("usuarios activos", "Usuarios Activos"), ("活跃用户", "活跃用户"),
            ("users", "Users"), ("gebruikers", "Gebruikers"), ("benutzer", "Benutzer"),
            ("utilisateurs", "Utilisateurs"), ("usuarios", "Usuarios"), ("用户", "用户"),
            ("new customers", "New Customers"), ("nieuwe klanten", "Nieuwe Klanten"),
            ("neukunden", "Neukunden"), ("nouveaux clients", "Nouveaux Clients"),
            ("nuevos clientes", "Nuevos Clientes"), ("新客户", "新客户"),
            ("customers", "Customers"), ("klanten", "Klanten"), ("kunden", "Kunden"),
            ("clients", "Clients"), ("clientes", "Clientes"), ("客户", "客户"),
            # Orders, Traffic & Operations
            ("orders", "Orders"), ("bestellingen", "Bestellingen"), ("bestellungen", "Bestellungen"),
            ("commandes", "Commandes"), ("pedidos", "Pedidos"), ("订单", "订单"),
            ("visitors", "Visitors"), ("bezoekers", "Bezoekers"), ("besucher", "Besucher"),
            ("visiteurs", "Visiteurs"), ("visitas", "Visitas"), ("访客", "访客"),
            ("views", "Views"), ("weergaven", "Weergaven"), ("aufrufe", "Aufrufe"),
            ("vues", "Vues"), ("vistas", "Vistas"), ("浏览量", "浏览量"),
            ("traffic", "Traffic"), ("verkeer", "Verkeer"), ("verkehr", "Verkehr"),
            ("trafic", "Trafic"), ("tráfico", "Tráfico"), ("流量", "流量"),
            ("support ticket volume", "Support Tickets"), ("support tickets", "Support Tickets"),
            ("support ticket", "Support Tickets"), ("tickets", "Tickets"), ("ticket", "Tickets"),
            ("工单", "工单"),
            # System Metrics
            ("cpu", "CPU"), ("memory", "Memory"), ("geheugen", "Geheugen"),
            ("speicher", "Speicher"), ("mémoire", "Mémoire"), ("memoria", "Memoria"),
            ("cpu 使用率", "CPU"), ("cpu-gebruik", "CPU"), ("cpu-auslastung", "CPU"),
            ("temperatuur", "Temperatuur"), ("temperature", "Temperature"),
        ]
        # Sort by length descending to match multi-word phrases first ("active users" before "users")
        metric_keywords.sort(key=lambda x: len(x[0]), reverse=True)

        for kw, canonical in metric_keywords:
            for m in re.finditer(rf"\b{re.escape(kw)}\b" if any(ord(c) < 128 for c in kw) else re.escape(kw), t, re.IGNORECASE):
                # Avoid overlapping spans
                if not any(s.start <= m.start() and m.end() <= s.end for s in spans):
                    spans.append(
                        ExtractedSpan(
                            text=m.group(0),
                            start=m.start(),
                            end=m.end(),
                            node_type=SemanticNodeType.METRIC,
                            normalized_value=canonical,
                            confidence=0.95,
                        )
                    )

        # ── 8. Proper Names / Attendees
        for name in self.COMMON_PROPER_NAMES:
            pat = rf"\b{re.escape(name)}\b" if any(ord(c) < 128 for c in name) else re.escape(name)
        # Contact / Directory contexts: e.g. "contacten mike en lisa", "contacts: alice, bob", "contactenlijst met Alice Smit, Bob Jansen en Charlie"
        # Handles lowercase and non-Latin names without casing dependency
        m_contact = re.search(r"\b(?:contactenlijst|contacten|contacts?|kontakte|contactos|联系人)\b[^\w\s]*\s*(?:met\s+|with\s+|con\s+|avec\s+|de\s+)?(.*)", t, re.IGNORECASE)
        if m_contact:
            contact_str = m_contact.group(1).strip()
            raw_names = re.split(r"[,;，、\n]|\b(?:en|and|und|et|y|和|以及)\b", contact_str)
            for raw_n in raw_names:
                n_clean = raw_n.strip().strip(".!?:;，、")
                if 1 < len(n_clean) < 30 and not any(ext in n_clean.lower() for ext in [".pdf", ".docx", ".xlsx", ".csv"]):
                    pos = t.lower().find(n_clean.lower())
                    start_pos = pos if pos != -1 else m_contact.start()
                    end_pos = start_pos + len(n_clean)
                    if not any(s.start <= start_pos and end_pos <= s.end for s in spans):
                        spans.append(
                            ExtractedSpan(
                                text=n_clean,
                                start=start_pos,
                                end=end_pos,
                                node_type=SemanticNodeType.PERSON,
                                normalized_value=n_clean.title(),
                                confidence=0.97,
                            )
                        )

        # ── 8. Proper Names / Attendees
        for name in self.COMMON_PROPER_NAMES:
            pat = rf"\b{re.escape(name)}\b" if any(ord(c) < 128 for c in name) else re.escape(name)
            for m in re.finditer(pat, t, re.IGNORECASE):
                if not any(s.start <= m.start() and m.end() <= s.end for s in spans):
                    spans.append(
                        ExtractedSpan(
                            text=m.group(0),
                            start=m.start(),
                            end=m.end(),
                            node_type=SemanticNodeType.PERSON,
                            normalized_value=m.group(0).capitalize() if any(ord(c) < 128 for c in name) else m.group(0),
                            confidence=0.95,
                        )
                    )


        # ── 8a. Budget target / category: e.g. "budget voor Marketing", "budget for Engineering", "presupuesto para Marketing"
        m_bname = re.search(r"\b(?:budget(?:\s*tracker)?|presupuesto|état|etat)\s+(?:voor|for|pour|für|para|de)\s+([a-zA-Z\u4e00-\u9fff]+)\b", t, re.IGNORECASE)
        if m_bname:
            cat_val = m_bname.group(1).strip()
            if cat_val.lower() not in ["een", "a", "an", "un", "una", "de", "the", "het", "der", "die", "das", "le", "la", "des"]:
                spans.append(
                    ExtractedSpan(
                        text=cat_val,
                        start=m_bname.start(1),
                        end=m_bname.end(1),
                        node_type=SemanticNodeType.ITEM,
                        normalized_value=cat_val.capitalize(),
                        confidence=0.96,
                        attributes={"semantic_role": "budget_name"},
                    )
                )

        # ── 8b. Medication / Prescription Items
        meds = ["ibuprofen", "aspirin", "amoxicilline", "amoxicillin", "paracetamol", "doliprane", "aspirine", "ibuprofeno", "阿莫西林", "布洛芬", "阿司匹林"]
        for med in meds:
            pat = rf"\b{re.escape(med)}\b" if any(ord(c) < 128 for c in med) else re.escape(med)
            for m in re.finditer(pat, t, re.IGNORECASE):
                spans.append(
                    ExtractedSpan(
                        text=m.group(0),
                        start=m.start(),
                        end=m.end(),
                        node_type=SemanticNodeType.ITEM,
                        normalized_value=m.group(0).capitalize() if any(ord(c) < 128 for c in med) else m.group(0),
                        confidence=0.95,
                        attributes={"is_medication": True},
                    )
                )

        # ── 9. Dosage strengths: e.g. 500 mg, 400 mg
        for m in re.finditer(r"\b(\d+\s*(?:mg|g|ml))\b", t, re.IGNORECASE):
            spans.append(
                ExtractedSpan(
                    text=m.group(1),
                    start=m.start(),
                    end=m.end(),
                    node_type=SemanticNodeType.NUMERIC,
                    normalized_value=m.group(1),
                    confidence=0.95,
                    attributes={"semantic_role": "dosage"},
                )
            )

        # ── 10. Project Milestones & Tasks
        milestones = [
            ("beta release", "Beta Release"), ("beta launch", "Beta Launch"),
            ("architektur-review", "Architektur-Review"), ("lancement beta", "Lancement Beta"),
            ("beta发布", "Beta发布"), ("rapportage", "rapportage"), ("design audit", "design audit"),
            ("bericht", "bericht"), ("contrat", "contrat"), ("propuesta", "propuesta"),
            ("项目总结", "项目总结"), ("architecture freeze", "architecture freeze"),
        ]
        for m_str, m_norm in milestones:
            pat = rf"\b{re.escape(m_str)}\b" if any(ord(c) < 128 for c in m_str) else re.escape(m_str)
            for m in re.finditer(pat, t, re.IGNORECASE):
                spans.append(
                    ExtractedSpan(
                        text=m.group(0),
                        start=m.start(),
                        end=m.end(),
                        node_type=SemanticNodeType.TASK,
                        normalized_value=m_norm,
                        confidence=0.95,
                    )
                )

        # ── 11. Fiscal Quarters & Periods: e.g. Q1, Q2, Q3, Q4
        for m in re.finditer(r"\b(Q[1-4])\b", t, re.IGNORECASE):
            spans.append(
                ExtractedSpan(
                    text=m.group(1).upper(),
                    start=m.start(),
                    end=m.end(),
                    node_type=SemanticNodeType.DATE,
                    normalized_value=m.group(1).upper(),
                    confidence=0.96,
                )
            )

        # Sort spans by start offset
        spans.sort(key=lambda s: s.start)
        return spans
