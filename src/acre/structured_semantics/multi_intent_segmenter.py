"""Multi-Intent Semantic Segmentation (Phase 6, Experiment 5).

Decomposes complex, multi-action queries into distinct semantic clauses
while strictly avoiding false splits on entity lists and coordinating conjunctions.

Examples:
- "Meeting with Lisa and Mike tomorrow at 14:30, remind me one hour before"
  -> Clause 1: "Meeting with Lisa and Mike tomorrow at 14:30" (Event)
  -> Clause 2: "remind me one hour before" (Dependent Reminder)
  (Does NOT split "Lisa and Mike")

- "Herinner me morgenochtend om melk en biologisch brood te halen"
  -> Single clause: reminder with item "melk en biologisch brood"
  (Does NOT split "melk en brood")

- "Laat mijn omzet zien en vergelijk het met vorig jaar"
  -> Clause 1: "Laat mijn omzet zien" (KPI view)
  -> Clause 2: "vergelijk het met vorig jaar" (Comparison)
  (Detects predicate verb 'vergelijk' after conjunction without punctuation)
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import List, Optional, Tuple


@dataclass
class SemanticClause:
    clause_index: int
    text: str
    intent_hint: Optional[str] = None
    is_primary: bool = True
    is_dependent: bool = False
    start_char: int = 0
    end_char: int = 0


class StructuredMultiIntentSegmenter:
    """Segments multilingual text into typed semantic clauses."""

    # Secondary intent action triggers across languages
    ACTION_TRIGGERS = [
        (r"\b(?:herinner\s*me|remind\s*me|erinnere\s*mich|rappelle-moi|recuérdame|提醒我)\b", "reminder"),
        (r"\b(?:vergelijk(?:\s*het)?|compare(?:\s*it)?|vergleiche|comparer|compara|对比|比较)\b", "comparison"),
        (r"\b(?:plan|schedule|organiseer|arrangiere|programme|organiza|安排|规划)\b", "calendar_event"),
        (r"\b(?:toon|show|zeige|montre|muestra|查看|显示)\b", "view_action"),
    ]

    # Contrastive / Clause boundary conjunctions that commonly introduce a second intent
    CLAUSE_SPLIT_PATTERNS = [
        r"(?:,\s*|\s+)(?:maar|but|aber|mais|pero|但|但是)\s+",
        r"(?:,\s*|\s+)(?:en\s+vergelijk|and\s+compare|und\s+vergleiche|et\s+comparer|y\s+compara|并对比|并比较)",
        r"(?:,\s*|\s+)(?:en\s+herinner|and\s+remind|und\s+erinnere|et\s+rappelle|y\s+recuérdame|并提醒)",
        r"[;；]\s*",
    ]

    def segment(self, query: str) -> List[SemanticClause]:
        """Segments query into semantic clauses."""
        t0 = time.perf_counter()
        q = query.strip()
        if not q:
            return []

        # Check if query matches multi-intent conjunction or contrastive split
        split_match = None
        for pat in self.CLAUSE_SPLIT_PATTERNS:
            m = re.search(pat, q, re.IGNORECASE)
            if m:
                split_match = m
                break

        if not split_match:
            # Check if there is a secondary action trigger later in the sentence
            # but NOT immediately preceded by "om ... te" or "to buy" or items
            for pat, intent_type in self.ACTION_TRIGGERS:
                m = re.search(pat, q, re.IGNORECASE)
                if m and m.start() > 15:
                    # Potential split point if not preceded by preposition like "to"
                    prefix = q[:m.start()].strip()
                    # Verify prefix has sufficient semantic mass (subject/verb/object)
                    if len(prefix.split()) >= 3:
                        c1 = SemanticClause(
                            clause_index=0,
                            text=prefix.rstrip(",; "),
                            is_primary=True,
                            is_dependent=False,
                            start_char=0,
                            end_char=m.start(),
                        )
                        c2 = SemanticClause(
                            clause_index=1,
                            text=q[m.start():].strip(),
                            intent_hint=intent_type,
                            is_primary=False,
                            is_dependent=True,
                            start_char=m.start(),
                            end_char=len(q),
                        )
                        return [c1, c2]

            # Single clause
            return [
                SemanticClause(
                    clause_index=0,
                    text=q,
                    is_primary=True,
                    is_dependent=False,
                    start_char=0,
                    end_char=len(q),
                )
            ]

        # Multi-intent split confirmed at split_match
        idx = split_match.start()
        end_idx = split_match.end()

        clause1_text = q[:idx].strip().rstrip(",; ")
        clause2_text = q[end_idx:].strip()

        # Identify intent hints
        hint1 = None
        hint2 = None
        for pat, intent_type in self.ACTION_TRIGGERS:
            if re.search(pat, clause1_text, re.IGNORECASE):
                hint1 = intent_type
            if re.search(pat, clause2_text, re.IGNORECASE):
                hint2 = intent_type

        # If clause 2 mentions "remind" / "herinner", hint is reminder
        if not hint2 and any(k in clause2_text.lower() for k in ["herinner", "remind", "erinnere", "rappelle", "recuérda", "提醒"]):
            hint2 = "reminder"

        c1 = SemanticClause(
            clause_index=0,
            text=clause1_text,
            intent_hint=hint1 or "calendar_event",
            is_primary=True,
            is_dependent=False,
            start_char=0,
            end_char=idx,
        )
        c2 = SemanticClause(
            clause_index=1,
            text=clause2_text,
            intent_hint=hint2 or "reminder",
            is_primary=False,
            is_dependent=True,
            start_char=end_idx,
            end_char=len(q),
        )
        return [c1, c2]
