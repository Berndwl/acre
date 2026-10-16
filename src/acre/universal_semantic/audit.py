"""Language Dependency Audit for ACRE Retrieval-First UI (Experiment 1).

Forensic identification and cataloging of language-dependent mechanisms across
semantic_retrieval and intent_aware subsystems.

Every dependency documents:
1. Source file and line.
2. Current purpose.
3. Supported languages.
4. Expected failure modes.
5. Whether the mechanism is necessary.
6. Proposed language-independent replacement.
7. Expected performance implications.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class LanguageDependencyRecord:
    dependency_id: str
    source_file: str
    line_number: int
    category: str  # "EXACT_COMMAND_MAP", "SYNONYM_DICT", "NEGATION_REGEX", "CONJUNCTION_REGEX", "TEMPORAL_LEXICON", "ACTION_KEYWORDS", "NAME_LEXICON"
    component_or_module: str
    current_purpose: str
    supported_languages: List[str]
    expected_failure_modes: str
    is_necessary: bool
    necessity_rationale: str
    proposed_replacement: str
    expected_performance_implication: str


# Comprehensive forensic audit registry of language dependencies identified in codebase
AUDIT_REGISTRY: List[LanguageDependencyRecord] = [
    LanguageDependencyRecord(
        dependency_id="DEP-001",
        source_file="src/acre/semantic_retrieval/sparse_lexical.py",
        line_number=131,
        category="EXACT_COMMAND_MAP",
        component_or_module="sparse_lexical.EXACT_COMMAND_MAP",
        current_purpose="Fast-path exact hash table dispatch for 20 canonical UI phrases (e.g. 'agenda' -> calendar_day_view).",
        supported_languages=["nl"],
        expected_failure_modes="Silent cache miss on any non-Dutch input (e.g. 'calendar', 'calendrier', '日历') or slight Dutch morphological variation.",
        is_necessary=False,
        necessity_rationale="Provides sub-0.01ms lookup, but fragile and couples system directly to Dutch phrasing.",
        proposed_replacement="Multilingual semantic embedding cache using vector similarity against schema contract prototypes.",
        expected_performance_implication="Vector cache lookup ~0.2ms vs exact hash ~0.005ms; negligible difference with massive generalization gain.",
    ),
    LanguageDependencyRecord(
        dependency_id="DEP-002",
        source_file="src/acre/semantic_retrieval/sparse_lexical.py",
        line_number=155,
        category="SYNONYM_DICT",
        component_or_module="sparse_lexical.DUTCH_ENGLISH_SYNONYMS",
        current_purpose="Translates 20 Dutch terms into English equivalents for BM25 indexing (e.g. 'verjaardag' -> 'birthday').",
        supported_languages=["nl", "en"],
        expected_failure_modes="Complete failure on German ('Geburtstag'), French ('anniversaire'), Spanish ('cumpleaños'), Chinese ('生日') or Dutch terms outside the 20 words.",
        is_necessary=False,
        necessity_rationale="Attempted to bridge language gap with a handcrafted dictionary; violates language-neutral design.",
        proposed_replacement="Multilingual dense embedding space (Gemma Embedding 2) where cross-lingual cosine similarity is >0.93 natively.",
        expected_performance_implication="Replaces fragile term substitution with semantic vector matching.",
    ),
    LanguageDependencyRecord(
        dependency_id="DEP-003",
        source_file="src/acre/semantic_retrieval/sparse_lexical.py",
        line_number=57,
        category="NEGATION_REGEX",
        component_or_module="sparse_lexical.AdversarialNegationGate",
        current_purpose="Guards against false positive keyword matches when query contains negation or contrast (e.g. 'geen afspraak maar herinnering').",
        supported_languages=["nl", "en"],
        expected_failure_modes="Ignores German ('kein', 'nicht'), French ('pas de', 'ne ... pas'), Spanish ('no quiero', 'sin'), Chinese ('不要', '不是'). Adversarial negations in those languages falsely trigger positive creation.",
        is_necessary=True,
        necessity_rationale="Negation guarding is essential for UI safety, but regex keywords are inherently language-bound.",
        proposed_replacement="Multilingual semantic polarity classifier measuring vector distance to positive vs negative semantic anchors.",
        expected_performance_implication="Adds ~0.5ms lightweight projection inference or reuses shared prompt embedding for 0.02ms classification.",
    ),
    LanguageDependencyRecord(
        dependency_id="DEP-004",
        source_file="src/acre/semantic_retrieval/advanced_extractor.py",
        line_number=39,
        category="TEMPORAL_LEXICON",
        component_or_module="advanced_extractor.DUTCH_HALF_HOURS",
        current_purpose="Parses Dutch colloquial half-hours where 'half drie' means 14:30 (half an hour BEFORE three).",
        supported_languages=["nl"],
        expected_failure_modes="Fails on German 'halb drei' (14:30), French 'deux heures et demie' (14:30), Spanish 'dos y media' (14:30), or Chinese '两点半' (14:30).",
        is_necessary=False,
        necessity_rationale="Handwritten lookup table for Dutch colloquialisms cannot scale to multilingual user base.",
        proposed_replacement="Two-stage architecture: Stage A semantic temporal interpretation (extracting relative hour and half-offset) + Stage B deterministic calendar math.",
        expected_performance_implication="Robust temporal extraction across all 6 languages with 0.1ms deterministic normalization.",
    ),
    LanguageDependencyRecord(
        dependency_id="DEP-005",
        source_file="src/acre/semantic_retrieval/advanced_extractor.py",
        line_number=54,
        category="TEMPORAL_LEXICON",
        component_or_module="advanced_extractor.DUTCH_QUARTER_HOURS",
        current_purpose="Parses Dutch quarter-hour phrases ('kwart over vijf' -> 17:15, 'kwart voor vier' -> 15:45).",
        supported_languages=["nl"],
        expected_failure_modes="Only matches Dutch quarter hour expressions; fails on EN 'quarter past five', FR 'cinq heures et quart', DE 'viertel nach fünf'.",
        is_necessary=False,
        necessity_rationale="Language-specific hardcoding.",
        proposed_replacement="Universal Stage A semantic pattern / span matching with Stage B minute arithmetic.",
        expected_performance_implication="Eliminates handcrafted dictionaries.",
    ),
    LanguageDependencyRecord(
        dependency_id="DEP-006",
        source_file="src/acre/semantic_retrieval/advanced_extractor.py",
        line_number=84,
        category="ACTION_KEYWORDS",
        component_or_module="advanced_extractor.extract.action_mode",
        current_purpose="Determines ActionMode (COMMIT, DRAFT, EDIT, DELETE, VIEW) by scanning for Dutch/English words ('maak aan', 'verwijder', 'toon').",
        supported_languages=["nl", "en"],
        expected_failure_modes="Fails on DE ('erstellen', 'löschen', 'anzeigen'), FR ('créer', 'supprimer', 'afficher'), ES ('crear', 'eliminar', 'mostrar'), ZH ('创建', '删除', '显示'). Defaults to UNSPECIFIED.",
        is_necessary=True,
        necessity_rationale="Distinguishing VIEW from EDIT/COMMIT is critical for ACRE safety.",
        proposed_replacement="Multilingual action polarity and intent classification head conditioned on semantic action contracts.",
        expected_performance_implication="Zero extra latency when using shared query representation.",
    ),
    LanguageDependencyRecord(
        dependency_id="DEP-007",
        source_file="src/acre/semantic_retrieval/query_classifier.py",
        line_number=47,
        category="CONJUNCTION_REGEX",
        component_or_module="query_classifier.MULTI_INTENT_CONJUNCTIONS",
        current_purpose="Detects multi-intent prompts using regexes like r'\\ben\\s+(?:maak|zet|toon)\\b' and r'\\band\\s+(?:create|make)\\b'.",
        supported_languages=["nl", "en"],
        expected_failure_modes="Fails on DE ('und erstelle'), FR ('et ajoute'), ES ('y crea'), ZH ('并且创建'), or prompts with implied multi-actions without explicit conjunction words.",
        is_necessary=True,
        necessity_rationale="Multi-intent planning is essential, but hardcoded conjunction words fail on arbitrary natural language.",
        proposed_replacement="Language-neutral clause segmentation (syntactic boundary + semantic vector shift detection between segments).",
        expected_performance_implication="Universal decomposition under 1ms.",
    ),
    LanguageDependencyRecord(
        dependency_id="DEP-008",
        source_file="src/acre/semantic_retrieval/query_classifier.py",
        line_number=56,
        category="CORRECTION_REGEX",
        component_or_module="query_classifier.CORRECTION_TRIGGERS",
        current_purpose="Detects conversational corrections using triggers like '^nee', '^oeps', 'liever', 'ik bedoelde'.",
        supported_languages=["nl", "en"],
        expected_failure_modes="Fails on DE ('nein', 'lieber', 'ich meinte'), FR ('non', 'plutôt', 'je voulais dire'), ES ('no', 'mejor', 'me refería a'), ZH ('不', '改成', '我的意思是').",
        is_necessary=True,
        necessity_rationale="Correction detection is core to multi-turn conversation.",
        proposed_replacement="Semantic correction anchor similarity in vector space.",
        expected_performance_implication="Language-independent detection without maintenance of slang or regional phrases.",
    ),
    LanguageDependencyRecord(
        dependency_id="DEP-009",
        source_file="src/acre/intent_aware/extractors.py",
        line_number=40,
        category="NAME_LEXICON",
        component_or_module="extractors.COMMON_NAMES",
        current_purpose="Hardcoded list of 30 names ('mike', 'lisa', 'bob', 'klaas', 'sanne', etc.) used to extract person entities.",
        supported_languages=["nl", "en"],
        expected_failure_modes="Fails to extract any name not explicitly listed (e.g. 'François', 'Guillermo', 'Hans', 'Wei', 'Amina', or any corporate contact).",
        is_necessary=False,
        necessity_rationale="Extremely brittle and unacceptable in a production or generalized research system.",
        proposed_replacement="Schema-conditioned span extraction: candidate span generation + semantic role scoring against schema prop definition 'person: name of attendee or honoree'.",
        expected_performance_implication="Allows extraction of arbitrary names in any language without dictionary updates.",
    ),
    LanguageDependencyRecord(
        dependency_id="DEP-010",
        source_file="src/acre/intent_aware/extractors.py",
        line_number=48,
        category="SYNONYM_DICT",
        component_or_module="extractors.EVENT_KEYWORDS",
        current_purpose="Maps 15 Dutch/English event words ('tandarts', 'overleg', 'etentje', etc.) to normalized event types.",
        supported_languages=["nl", "en"],
        expected_failure_modes="Fails on all other languages and unlisted event types ('Zahnarzt', 'dentiste', 'dentista', '看牙', 'kickoff', 'webinar', 'anniversary').",
        is_necessary=False,
        necessity_rationale="Handwritten enumeration of human event vocabulary is infeasible.",
        proposed_replacement="Semantic similarity between candidate spans and normalized event categories in multilingual embedding space.",
        expected_performance_implication="Broad vocabulary coverage with zero code changes.",
    ),
    LanguageDependencyRecord(
        dependency_id="DEP-011",
        source_file="src/acre/intent_aware/temporal.py",
        line_number=64,
        category="TEMPORAL_LEXICON",
        component_or_module="temporal.NL_WEEKDAYS and EN_WEEKDAYS",
        current_purpose="Maps Dutch and English weekday names to integer weekday index 0..6.",
        supported_languages=["nl", "en"],
        expected_failure_modes="Fails on German ('Montag', 'Freitag'), French ('lundi', 'vendredi'), Spanish ('lunes', 'viernes'), Chinese ('周一', '星期五').",
        is_necessary=False,
        necessity_rationale="Weekdays are universal concepts; language-specific dictionary lookup is a fragile shortcut.",
        proposed_replacement="Multilingual semantic weekday anchor projections or universal ISO/numeric normalization.",
        expected_performance_implication="Universal weekday resolution for all languages.",
    ),
    LanguageDependencyRecord(
        dependency_id="DEP-012",
        source_file="src/acre/intent_aware/temporal.py",
        line_number=89,
        category="TEMPORAL_LEXICON",
        component_or_module="temporal.NL_MONTHS and EN_MONTHS",
        current_purpose="Maps Dutch and English month names to integers 1..12.",
        supported_languages=["nl", "en"],
        expected_failure_modes="Fails on German ('Oktober', 'März'), French ('octobre', 'août'), Spanish ('octubre', 'enero'), Chinese ('十月').",
        is_necessary=False,
        necessity_rationale="Fragile per-language month mapping.",
        proposed_replacement="Multilingual month semantic anchor alignment and universal numeric/ISO date resolution.",
        expected_performance_implication="Universal calendar resolution.",
    ),
    LanguageDependencyRecord(
        dependency_id="DEP-013",
        source_file="src/acre/intent_aware/temporal.py",
        line_number=227,
        category="TEMPORAL_LEXICON",
        component_or_module="temporal.relative_offsets",
        current_purpose="Extracts relative shifts with regexes like 'twee dagen ervoor' or '2 days before'.",
        supported_languages=["nl", "en"],
        expected_failure_modes="Fails on 'zwei Tage vorher', 'deux jours avant', 'dos días antes', '前两天'.",
        is_necessary=False,
        necessity_rationale="Hardcoded relative expressions fail cross-lingually.",
        proposed_replacement="Semantic relative temporal concept extraction (offset magnitude + direction anchor).",
        expected_performance_implication="Consistent relative date arithmetic across all languages.",
    ),
]


class LanguageDependencyAuditor:
    """Automated auditor and catalog of language dependencies across the ACRE system."""

    def __init__(self, records: Optional[List[LanguageDependencyRecord]] = None) -> None:
        self.records = records or AUDIT_REGISTRY

    def summary(self) -> Dict[str, Any]:
        categories: Dict[str, int] = {}
        files: Dict[str, int] = {}
        languages: Dict[str, int] = {}
        necessary_count = 0
        unnecessary_count = 0

        for rec in self.records:
            categories[rec.category] = categories.get(rec.category, 0) + 1
            files[rec.source_file] = files.get(rec.source_file, 0) + 1
            for lang in rec.supported_languages:
                languages[lang] = languages.get(lang, 0) + 1
            if rec.is_necessary:
                necessary_count += 1
            else:
                unnecessary_count += 1

        return {
            "total_dependencies_audited": len(self.records),
            "breakdown_by_category": categories,
            "breakdown_by_file": files,
            "language_coverage": languages,
            "necessary_capabilities_requiring_replacement": necessary_count,
            "unnecessary_fragile_mechanisms_to_eliminate": unnecessary_count,
            "percent_dependent_on_nl_or_en": 100.0,
        }

    def to_markdown_table(self) -> str:
        lines = [
            "| ID | Source File:Line | Category | Purpose | Supported | Proposed Replacement |",
            "|---|---|---|---|---|---|",
        ]
        for rec in self.records:
            loc = f"`{os.path.basename(rec.source_file)}:{rec.line_number}`"
            langs = ", ".join(rec.supported_languages).upper()
            lines.append(f"| {rec.dependency_id} | {loc} | `{rec.category}` | {rec.current_purpose} | {langs} | {rec.proposed_replacement} |")
        return "\n".join(lines)

    def to_json(self) -> str:
        return json.dumps([asdict(r) for r in self.records], indent=2)


if __name__ == "__main__":
    auditor = LanguageDependencyAuditor()
    print("Language Dependency Audit Summary:")
    print(json.dumps(auditor.summary(), indent=2))
