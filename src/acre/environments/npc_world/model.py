"""
Epistemic NPC World: Private NPC World Model.
Guarantees strict isolation: each NPC has its own private beliefs, provenance chains,
conflicts, trust metadata, and curiosity VOI.
"""

from __future__ import annotations
import time
from typing import Dict, List, Any, Optional, Set
from dataclasses import dataclass, field

from src.acre.core.statuses import EpistemicStatus, ProposalPriority, ProvenanceType
from src.acre.core.types import Observation, Hypothesis, Belief, Action, ProvenanceRecord
from src.acre.core.reasoner import EpistemicReasoner


@dataclass
class RumourNode:
    """Representation of an item of information diffusing through social networks."""
    statement_id: str
    fact: str
    original_source: str
    current_holder: str
    hop_count: int
    provenance_chain: List[str] # ["Alice (SAW)", "Bob (TOLD)", "Charlie (HEARD)"]
    distortion_level: str = "ACCURATE" # ACCURATE, INCOMPLETE, MISTAKEN, DECEPTIVE
    trust_assessment: str = "HIGH" # HIGH, MEDIUM, LOW

    def to_dict(self) -> Dict[str, Any]:
        return {
            "statement_id": self.statement_id,
            "fact": self.fact,
            "original_source": self.original_source,
            "current_holder": self.current_holder,
            "hop_count": self.hop_count,
            "provenance_chain": self.provenance_chain,
            "distortion_level": self.distortion_level,
            "trust_assessment": self.trust_assessment,
        }


class NPCWorldModel:
    """
    Private epistemic world model maintained by a single NPC.
    Never shares state with other NPCs unless explicitly communicated.
    """

    def __init__(self, character_id: str, name: str, role: str):
        self.character_id = character_id
        self.name = name
        self.role = role

        # Private epistemic stores
        self.reasoner = EpistemicReasoner()
        self.observations: List[Observation] = []
        self.heard_rumours: Dict[str, RumourNode] = {}
        self.hypotheses: Dict[str, Hypothesis] = {}
        self.trust_scores: Dict[str, str] = {
            "Alice": "HIGH",
            "Bob": "HIGH",
            "Charlie": "MEDIUM",
            "Diana": "VERY_HIGH",
            "camera_feed": "VERY_HIGH",
            "access_log": "VERY_HIGH",
        }
        self.curiosity_actions: List[Action] = []

    def witness_event(self, fact_var: str, value: Any, source: str = "direct_sight"):
        """Records an event directly witnessed by this NPC."""
        prov = ProvenanceRecord(
            origin_type=ProvenanceType.DIRECT_OBSERVATION,
            source_entity=self.name,
            timestamp=time.time(),
            hop_count=0,
            reliability="VERY_HIGH",
            notes="Directly witnessed by character",
        )
        obs = Observation(
            id=f"obs_{self.character_id}_{fact_var}_{int(time.time()*1000)}",
            variable=fact_var,
            value=value,
            source=source,
            provenance=prov,
        )
        self.observations.append(obs)
        val_str = "TRUE" if value in (1, True, "TRUE") else "FALSE"
        self.reasoner.assert_evidence(fact_var, val_str, prov)
        self.reasoner.forward_chain()

    def receive_statement(
        self,
        sender_id: str,
        fact_var: str,
        value: Any,
        original_source: str,
        hop_count: int,
        provenance_chain: List[str],
    ):
        """Receives testimony or rumour from another NPC."""
        sender_trust = self.trust_scores.get(sender_id, "MEDIUM")
        new_chain = list(provenance_chain) + [f"{self.name} (HEARD_FROM_{sender_id})"]

        rumour = RumourNode(
            statement_id=f"stmt_{fact_var}_{int(time.time()*1000)}",
            fact=f"{fact_var} = {value}",
            original_source=original_source,
            current_holder=self.name,
            hop_count=hop_count + 1,
            provenance_chain=new_chain,
            trust_assessment=sender_trust,
        )
        self.heard_rumours[fact_var] = rumour

        prov = ProvenanceRecord(
            origin_type=ProvenanceType.RUMOUR if hop_count > 1 else ProvenanceType.TESTIMONY,
            source_entity=sender_id,
            hop_count=hop_count + 1,
            reliability=sender_trust,
            parent_records=[f"Source: {original_source}"],
            notes=f"Reported by {sender_id}",
        )
        obs = Observation(
            id=f"obs_heard_{self.character_id}_{fact_var}",
            variable=fact_var,
            value=value,
            source=f"heard_from_{sender_id}",
            provenance=prov,
        )
        self.observations.append(obs)

        # Assert evidence in Belnap reasoner. If conflicting, reasoner gracefully transitions to CONFLICT.
        val_str = "TRUE" if value in (1, True, "TRUE") else "FALSE"
        self.reasoner.assert_evidence(fact_var, val_str, prov)
        self.reasoner.forward_chain()

    def get_public_model_summary(self) -> Dict[str, Any]:
        """Returns the private state of this NPC for display in the UI."""
        beliefs = self.reasoner.beliefs
        knows = [b.entity for b in beliefs.values() if b.state == "TRUE"]
        suspects = [h.description for h in self.hypotheses.values() if h.status.value in ("HYPOTHESIZED", "TESTING")]
        conflicts = [b.entity for b in beliefs.values() if b.state == "CONFLICT"]

        return {
            "character_id": self.character_id,
            "name": self.name,
            "role": self.role,
            "knows": knows,
            "suspects": suspects,
            "conflicts": conflicts,
            "beliefs": {k: b.to_dict() for k, b in beliefs.items()},
            "rumours": {k: r.to_dict() for k, r in self.heard_rumours.items()},
            "trust_scores": dict(self.trust_scores),
        }
