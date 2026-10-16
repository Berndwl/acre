"""Context-Aware Semantic Extraction and Role Parser (Phase 7 Hardening).

Distinguishes:
1. User instructions & actions (VIEW_EXISTING vs CREATE_DRAFT)
2. Existing data references vs new draft payloads to create
3. Filters, constraints, and categories (FILTER_BY, QUALIFIES)
4. Illustrative examples (EXAMPLE_OF)
5. Excluded items (EXCLUDES)
6. Quoted literal titles
7. Entity attributes (HAS_ATTRIBUTE: priority, status)
8. Ambiguous inputs requiring uncertainty escalation

Operates in conjunction with:
- CanonicalSemanticGraph
- Bounded Semantic Decision Maker (EmbeddingGemma2ChoiceProvider)
- StructuredActionGuardrail
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from acre.developer_platform.decision_maker import (
    DecisionCandidate,
    DecisionRequest,
    EmbeddingGemma2ChoiceProvider,
)
from acre.structured_semantics.canonical_graph import (
    ActionPolarity,
    ExecutionPolicy,
    ProvenanceType,
    SemanticNode,
    SemanticNodeType,
    SemanticRelationType,
)


@dataclass
class ContextualRoleAnalysis:
    """Detailed structural role analysis of a user query."""
    raw_query: str
    action_kind: str  # "VIEW_EXISTING" | "CREATE_DRAFT" | "AMBIGUOUS"
    resource: str  # "task" | "shopping" | "file" | "contact" | "expense" | "general"
    category: Optional[str] = None  # e.g. "household"
    filters: List[str] = field(default_factory=list)  # e.g. ["cleaning", "cooking"] when filtering
    examples: List[str] = field(default_factory=list)  # e.g. ["cleaning", "cooking"] when illustrative examples
    exclusions: List[str] = field(default_factory=list)  # e.g. ["cooking"]
    draft_payloads: List[str] = field(default_factory=list)  # e.g. ["cleaning", "cooking"] when creating draft
    attributes: Dict[str, Any] = field(default_factory=dict)  # e.g. {"priority": "high"}
    literal_titles: List[str] = field(default_factory=list)  # e.g. ["Show my tasks for today"]
    is_ambiguous: bool = False
    decision_confidence: float = 1.0


class ContextualRoleParser:
    """Multilingual context-aware semantic extractor for collection domains."""

    # Explicit Action Imperatives (Multilingual fast-path signals)
    CREATE_IMPERATIVES = [
        "create", "make", "add", "new", "generate", "compose", "draft", "construct",
        "maak", "creëer", "creeer", "voeg toe", "nieuw", "nieuwe",
        "erstelle", "anlegen", "hinzufügen", "neue", "neuer",
        "créer", "creer", "ajoute", "ajouter", "nouvelle", "nouveau",
        "crear", "añadir", "anadir", "agrega", "agregar", "nuevo", "nueva",
        "创建", "新建", "添加", "加上",
    ]

    VIEW_IMPERATIVES = [
        "show", "display", "view", "list", "see", "check", "inspect", "retrieve",
        "toon", "bekijk", "laat zien", "geef", "zoek", "haal op",
        "zeige", "anzeigen", "ansehen", "abrufen", "sehen",
        "afficher", "montrer", "voir", "consulter", "affiche",
        "mostrar", "muestra", "ver", "consultar", "listar",
        "显示", "查看", "查询", "看一下",
    ]

    # Exemplar / Example Markers (Cross-Lingual)
    EXEMPLAR_MARKERS = [
        r"\b(?:such\s+as|for\s+example|e\.g\.|like)\b",
        r"\b(?:zoals|bijvoorbeeld|b\.v\.)\b",
        r"\b(?:wie|beispielsweise|zum\s+beispiel|z\.b\.)\b",
        r"\b(?:comme|par\s+exemple|p\.ex\.)\b",
        r"\b(?:como|por\s+ejemplo|p\.ej\.)\b",
        r"(?:比如|例如|像是|像)",
    ]

    # Filter / Scope Restriction Markers
    FILTER_MARKERS = [
        r"\b(?:only|just|solely)\b",
        r"\b(?:alleen|slechts|enkel)\b",
        r"\b(?:nur|lediglich|bloß)\b",
        r"\b(?:seulement|uniquement)\b",
        r"\b(?:solo|solamente|únicamente)\b",
        r"(?:只|仅|只有)",
    ]

    # Priority Attributes
    PRIORITY_PATTERNS = [
        (r"\b(?:high\s+priority|priority\s+high|prio\s*1|urgent|urgente|hoge\s+prioriteit|prioriteit\s+hoog|hohe[rn]?\s+priorität|priorität\s+hoch|haute\s+priorité|priorité\s+haute|alta\s+prioridad|prioridad\s+alta|高优先级|紧急)\b", "high"),
        (r"\b(?:medium\s+priority|gemiddelde\s+prioriteit|mittlere[rn]?\s+priorität|moyenne\s+priorité|priorité\s+moyenne|media\s+prioridad|prioridad\s+media|中优先级)\b", "medium"),
        (r"\b(?:low\s+priority|lage\s+prioriteit|niedrige[rn]?\s+priorität|basse\s+priorité|priorité\s+basse|baja\s+prioridad|prioridad\s+baja|低优先级)\b", "low"),
    ]

    def __init__(self, decision_provider: Optional[EmbeddingGemma2ChoiceProvider] = None) -> None:
        self.decision_provider = decision_provider or EmbeddingGemma2ChoiceProvider()
        self._action_candidates = [
            DecisionCandidate(
                "VIEW_EXISTING",
                "View, show, display, list, check, inspect, or filter existing records without creating new items."
            ),
            DecisionCandidate(
                "CREATE_DRAFT",
                "Create, add, make, compose, generate, or construct new items or a new draft list."
            ),
        ]

    def parse(self, query: str) -> ContextualRoleAnalysis:
        """Parses a query into contextual roles, distinguishing instructions from payload."""
        q_clean = query.strip()
        q_low = q_clean.lower()

        # ── 1. Quoted Literal Strings (e.g. exact task titles)
        literal_titles: List[str] = []
        for m in re.finditer(r'["“\']([^"”\']+)["”\']', q_clean):
            cand = m.group(1).strip()
            if cand and cand not in literal_titles:
                literal_titles.append(cand)

        # ── 2. Attributes (Priority, etc.)
        attributes: Dict[str, Any] = {}
        for pat, prio_val in self.PRIORITY_PATTERNS:
            if re.search(pat, q_low):
                attributes["priority"] = prio_val
                break

        # ── 3. Excluded Items
        exclusions: List[str] = []
        m_excl = re.search(
            r"\b(?:exclude|excluding|but\s+not|but\s+exclude|sluit\s+uit|maar\s+geen|zonder|without|ohne|schließe\s+aus|außer|ausser|sauf|sans|sin|排除|不包含)\s+([^,.;\n]+)",
            q_clean,
            re.IGNORECASE,
        )
        if m_excl:
            raw_excl = m_excl.group(1).strip().strip(".!?,")
            # Split if multiple excluded items
            for p in re.split(r"[,;•]|\b(?:en|and|und|et|y|和)\b", raw_excl):
                clean_p = p.strip()
                if clean_p and clean_p not in exclusions:
                    exclusions.append(clean_p)

        # ── 4. Action Kind Determination: VIEW_EXISTING vs CREATE_DRAFT
        action_kind, is_ambiguous, confidence = self._determine_action(q_clean, q_low)

        # ── 5. Domain Resource Determination
        resource = "general"
        if any(k in q_low for k in ["boodschappen", "shopping", "groceries", "einkauf", "koop", "buy", "achète", "compra", "买"]):
            resource = "shopping"
        elif any(k in q_low for k in ["taak", "taken", "task", "tasks", "aufgabe", "aufgaben", "tâche", "tâches", "tarea", "tareas", "任务", "todo"]):
            resource = "task"
        elif any(k in q_low for k in ["bestand", "bestanden", "file", "files", "fichier", "archivo", "datei", "文件"]):
            resource = "file"
        elif any(k in q_low for k in ["contact", "contacten", "contacts", "kontakte", "联系人"]):
            resource = "contact"
        elif any(k in q_low for k in ["expense", "uitgave", "kosten", "dépense", "gasto", "支出"]):
            resource = "expense"

        # ── 6. Exemplar / Example Extraction
        examples: List[str] = []
        for pat in self.EXEMPLAR_MARKERS:
            m_ex = re.search(pat + r"\s+([^.;\n]+)", q_clean, re.IGNORECASE)
            if m_ex:
                tail = m_ex.group(1).strip()
                # Truncate before exclusion with word boundary
                for excl_word in ["but not", "but exclude", "maar geen", "sluit uit", "without", "ohne", "außer", "ausser", "sans", "sin", "排除"]:
                    m_trunc = re.search(r"\b" + re.escape(excl_word) + r"\b", tail, re.IGNORECASE)
                    if m_trunc:
                        tail = tail[:m_trunc.start()]
                # Split exemplar items
                parts = re.split(r"[,;•，、]|\b(?:en|and|und|et|y|以及|和)\b", tail)
                for p in parts:
                    clean_p = p.strip().strip(".!?,")
                    if len(clean_p) > 1 and clean_p.lower() not in [e.lower() for e in exclusions]:
                        examples.append(clean_p)
                break

        # ── 7. Filter Clause Extraction (e.g. "Show only cleaning and cooking tasks")
        filters: List[str] = []
        has_filter_marker = any(re.search(pat, q_low) for pat in self.FILTER_MARKERS)
        if has_filter_marker and action_kind == "VIEW_EXISTING":
            m_filt = re.search(r"(?:only|alleen|nur|seulement|solo|只)\s+([^.;\n]+?)\s+(?:tasks?|taken|aufgaben|tâches?|tareas?|任务)", q_clean, re.IGNORECASE)
            if m_filt:
                filt_tail = m_filt.group(1).strip()
                parts = re.split(r"[,;•，、]|\b(?:en|and|und|et|y|以及|和)\b", filt_tail)
                for p in parts:
                    clean_p = p.strip().strip(".!?,")
                    if len(clean_p) > 1 and clean_p.lower() not in [e.lower() for e in exclusions]:
                        filters.append(clean_p)

        # ── 8. Category / Scope Qualifier Extraction (e.g. "household tasks")
        category: Optional[str] = None
        m_cat = re.search(
            r"\b(?:which\s+are|die\s+zijn|die|welche|qui\s+sont|que\s+son|waaronder)\s+([a-zA-Z\u4e00-\u9fff\s]+?)\s+(?:like|such\s+as|zoals|wie|comme|como|比如|例如)\b",
            q_clean,
            re.IGNORECASE,
        )
        if m_cat:
            raw_cat = m_cat.group(1).strip()
            # Remove redundant words like "tasks"
            raw_cat = re.sub(r"\b(?:tasks?|taken|aufgaben|tâches?|tareas?|任务)\b", "", raw_cat, flags=re.IGNORECASE).strip()
            if raw_cat:
                category = raw_cat
        else:
            # Check for direct adjective qualifiers before tasks: "household tasks", "huishoudelijke taken", "private tasks"
            m_qual = re.search(r"\b([a-zA-Z\u4e00-\u9fff]+)\s+(?:tasks?|taken|aufgaben|tâches?|tareas?|任务)\b", q_clean, re.IGNORECASE)
            if m_qual:
                cand_cat = m_qual.group(1).strip().lower()
                stopwords = {
                    "my", "the", "all", "our", "some", "these", "this", "a", "an",
                    "mijn", "de", "het", "een", "alle", "onze", "deze", "dit",
                    "meine", "mein", "die", "der", "das", "eine", "einer", "alle",
                    "mes", "mon", "ma", "le", "la", "les", "un", "une",
                    "mis", "mi", "el", "la", "los", "las", "un", "una",
                    "我的", "这些", "show", "create", "toon", "maak", "zeige", "erstelle"
                }
                if cand_cat not in stopwords and cand_cat not in [f.lower() for f in filters]:
                    category = cand_cat

        # ── 9. Draft Payloads Extraction (ONLY for CREATE_DRAFT or literal titles)
        draft_payloads: List[str] = []
        if action_kind == "CREATE_DRAFT":
            if literal_titles:
                draft_payloads = list(literal_titles)
            else:
                tail = q_clean
                # Check for explicit named task: "called X", "named X", "genaamd X", "appelée X"
                m_named = re.search(
                    r"\b(?:called|named|genaamd|namens|titre|llamado|llamada|appelée|appelé|名为|叫作|叫)\s+([^,.;\n]+?)(?:\s+(?:with|met|avec|con|mit|de|具有|的)\s+|$)",
                    tail,
                    re.IGNORECASE,
                )
                if m_named:
                    cand_name = m_named.group(1).strip().strip(".!?,:; ")
                    for pat, _ in self.PRIORITY_PATTERNS:
                        cand_name = re.sub(pat, "", cand_name, flags=re.IGNORECASE).strip()
                    if cand_name:
                        draft_payloads = [cand_name]
                else:
                    for marker in [":", "：", "with ", "met ", "avec ", "con ", "mit ", "containing ", "bevattende "]:
                        if marker in tail.lower():
                            pos = tail.lower().find(marker)
                            after_marker = tail[pos + len(marker):]
                            # Only treat as items delimiter if NOT just an attribute clause
                            is_attr = any(re.search(pat, after_marker.lower()) for pat, _ in self.PRIORITY_PATTERNS)
                            if not is_attr or "," in after_marker or " and " in after_marker:
                                tail = after_marker
                                break
                    else:
                        # Strip creation verbs + nouns at the start
                        tail = re.sub(
                            r"^(?:create|make|add|maak|creëer|erstelle|créer|crear|创建)\s+(?:a\s+|an\s+|een\s+|eine\s+|un\s+|una\s+|de\s+|het\s+)?(?:task\s+list|takenlijst|taak|tasks?|taken|aufgabe|aufgaben|tâche|tâches?|tarea|tareas?|任务列表|任务)?(?:\s+(?:for\s+today|voor\s+vandaag|für\s+heute|pour\s+aujourd'hui|para\s+hoy|今天))?\s*(?:with|met|avec|con|mit|:)?\s*",
                            "",
                            tail,
                            flags=re.IGNORECASE,
                        ).strip()

                    parts = re.split(r"[,;•\n\r，、；]|\b(?:en|and|und|et|y|以及|和)\b", tail)
                    for p in parts:
                        clean_p = p.strip().strip(".!?,:;，、 ")
                        # Remove priority suffix from item text if present
                        for pat, _ in self.PRIORITY_PATTERNS:
                            clean_p = re.sub(pat, "", clean_p, flags=re.IGNORECASE).strip()
                        clean_p = re.sub(r"^(?:called|named|genaamd|namens|titre|llamado|llamada|appelée|appelé|名为|叫作|叫)\s+", "", clean_p, flags=re.IGNORECASE).strip()
                        clean_p = re.sub(r"^(?:koop|buy|kaufe|achète|compra|买|om te halen|halen)\s+", "", clean_p, flags=re.IGNORECASE).strip()
                        if len(clean_p) > 1 and clean_p.lower() not in [e.lower() for e in exclusions]:
                            # Prevent instruction text from leaking into draft payload
                            if not any(v in clean_p.lower() for v in ["show my tasks", "toon mijn taken", "zeige meine aufgaben"]):
                                draft_payloads.append(clean_p)

        return ContextualRoleAnalysis(
            raw_query=query,
            action_kind=action_kind,
            resource=resource,
            category=category,
            filters=filters,
            examples=examples,
            exclusions=exclusions,
            draft_payloads=draft_payloads,
            attributes=attributes,
            literal_titles=literal_titles,
            is_ambiguous=is_ambiguous,
            decision_confidence=confidence,
        )

    def _determine_action(self, query: str, q_low: str) -> Tuple[str, bool, float]:
        """Classifies action as VIEW_EXISTING vs CREATE_DRAFT with bounded decision model."""
        has_create_verb = any(re.search(r"\b" + re.escape(v) + r"\b", q_low) for v in self.CREATE_IMPERATIVES if not (len(v) == 1 and ord(v) > 127)) or any(v in q_low for v in ["创建", "新建", "添加", "加上"])
        has_view_verb = any(re.search(r"\b" + re.escape(v) + r"\b", q_low) for v in self.VIEW_IMPERATIVES if not (len(v) == 1 and ord(v) > 127)) or any(v in q_low for v in ["显示", "查看", "查询"])

        # Check for declarative list composition (e.g. "Takenlijst met...", "Task list with...", "任务列表：...")
        has_list_composition = bool(re.search(
            r"(?:task\s*list|takenlijst|tasks?|taken|aufgaben|tâches?|tareas?|boodschappenlijst|shopping\s*list|groceries|checklist|liste|lista|任务列表|清单)\s*(?:with|met|avec|con|mit|:|：)",
            query,
            re.IGNORECASE,
        ))
        if has_list_composition and not has_view_verb:
            return "CREATE_DRAFT", False, 0.98

        # Check for ambiguity: no action verbs at all
        if not has_create_verb and not has_view_verb:
            return "AMBIGUOUS", True, 0.5

        if has_view_verb and not has_create_verb:
            return "VIEW_EXISTING", False, 0.98

        if has_create_verb and not has_view_verb:
            return "CREATE_DRAFT", False, 0.98

        # Both verbs present: use EmbeddingGemma2ChoiceProvider to resolve dominant intent
        try:
            dec_res = self.decision_provider.choose(
                DecisionRequest(
                    context=query,
                    instructions="Is the user asking to view/filter existing data or create/compose new draft items?"
                ),
                self._action_candidates,
            )
            return dec_res.selected_id, False, dec_res.confidence
        except Exception:
            return "VIEW_EXISTING", False, 0.70
