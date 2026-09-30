"""
LogicalRuleGate: Belief-Gated Signed Rule Firing for CR-LDT v4.1.

Implements the fundamental architectural principle:
    Representation != Proof
    H proposes. B proves.
    Rules fire ONLY when explicit lattice beliefs satisfy their antecedents.

Supports signed literals and four signed rule forms:
    1. A -> B        (antecedent: POSITIVE, consequent: POSITIVE) [Type 0]
    2. A -> NOT B    (antecedent: POSITIVE, consequent: NEGATIVE) [Type 1]
    3. NOT A -> B    (antecedent: NEGATIVE, consequent: POSITIVE) [Type 2]
    4. NOT A -> NOT B (antecedent: NEGATIVE, consequent: NEGATIVE) [Type 3]

Configurable conflict policies:
    - Policy A (evidence_preserving): CONFLICT satisfies both positive and negative antecedents.
    - Policy B (conservative): CONFLICT blocks rule firing until contradiction is resolved.
"""

from __future__ import annotations
import torch
import torch.nn as nn
from typing import Tuple, Optional, Union

# Categorical Epistemic States
BELIEF_UNKNOWN = 0
BELIEF_TRUE = 1
BELIEF_FALSE = 2
BELIEF_CONFLICT = 3
NUM_BELIEF_STATES = 4

# Signed Rule Types
RULE_POS_POS = 0   # A -> B
RULE_POS_NEG = 1   # A -> NOT B
RULE_NEG_POS = 2   # NOT A -> B
RULE_NEG_NEG = 3   # NOT A -> NOT B
NUM_SIGNED_RULES = 4

# Literals & Polarities
POLARITY_POSITIVE = 1  # requires TRUE
POLARITY_NEGATIVE = 2  # requires FALSE

POLICY_EVIDENCE_PRESERVING = "evidence_preserving"
POLICY_CONSERVATIVE = "conservative"


def get_antecedent_polarity(rule_type: Union[int, torch.Tensor]) -> Union[int, torch.Tensor]:
    """Returns POLARITY_POSITIVE (1) for rules 0,1 and POLARITY_NEGATIVE (2) for rules 2,3."""
    if isinstance(rule_type, int):
        return POLARITY_POSITIVE if rule_type in (0, 1) else POLARITY_NEGATIVE
    else:
        return torch.where((rule_type == 0) | (rule_type == 1), POLARITY_POSITIVE, POLARITY_NEGATIVE)


def get_consequent_polarity(rule_type: Union[int, torch.Tensor]) -> Union[int, torch.Tensor]:
    """Returns POLARITY_POSITIVE (1) for rules 0,2 and POLARITY_NEGATIVE (2) for rules 1,3."""
    if isinstance(rule_type, int):
        return POLARITY_POSITIVE if rule_type in (0, 2) else POLARITY_NEGATIVE
    else:
        return torch.where((rule_type == 0) | (rule_type == 2), POLARITY_POSITIVE, POLARITY_NEGATIVE)


class LogicalRuleGate(nn.Module):
    """
    Belief-Gated Rule Eligibility Module.
    
    Determines whether a directed rule edge may propagate messages and authorize
    deductions based strictly on the source node's 4-valued lattice belief state.
    Does NOT depend on neural hidden representations H.
    """

    def __init__(
        self,
        conflict_policy: str = POLICY_EVIDENCE_PRESERVING,
        belief_threshold: float = 0.5,
    ):
        super().__init__()
        assert conflict_policy in (POLICY_EVIDENCE_PRESERVING, POLICY_CONSERVATIVE), \
            f"Unknown conflict policy: {conflict_policy}"
        self.conflict_policy = conflict_policy
        self.belief_threshold = belief_threshold

    def forward(
        self,
        b_src: torch.Tensor,
        rule_type: torch.Tensor,
        gate_mode: str = "hard",
        conflict_policy: Optional[str] = None,
    ) -> torch.Tensor:
        """
        Computes the rule eligibility gate.
        
        Args:
            b_src: [..., 4] Source node categorical belief distribution:
                   (UNKNOWN, TRUE, FALSE, CONFLICT)
            rule_type: [...] LongTensor with rule types in {0, 1, 2, 3}
            gate_mode: 'hard' (binary 0.0 or 1.0) or 'soft' (differentiable confidence in [0, 1])
            conflict_policy: Optional override ('evidence_preserving' or 'conservative')
            
        Returns:
            gate: [...] FloatTensor in [0.0, 1.0] indicating whether each rule may fire.
        """
        policy = conflict_policy if conflict_policy is not None else self.conflict_policy
        
        p_true = b_src[..., BELIEF_TRUE]
        p_false = b_src[..., BELIEF_FALSE]
        p_conf = b_src[..., BELIEF_CONFLICT]
        
        # Determine antecedent requirement:
        # Rule types 0, 1 require POSITIVE antecedent (TRUE)
        # Rule types 2, 3 require NEGATIVE antecedent (FALSE)
        is_neg_antecedent = (rule_type == RULE_NEG_POS) | (rule_type == RULE_NEG_NEG)
        
        if gate_mode == "hard":
            th = self.belief_threshold
            if policy == POLICY_EVIDENCE_PRESERVING:
                pos_satisfied = (p_true >= th) | (p_conf >= th)
                neg_satisfied = (p_false >= th) | (p_conf >= th)
            else:
                # Conservative: conflict blocks rule firing
                pos_satisfied = (p_true >= th) & (p_conf < th)
                neg_satisfied = (p_false >= th) & (p_conf < th)
                
            gate = torch.where(is_neg_antecedent, neg_satisfied.float(), pos_satisfied.float())
        else:
            # Soft confidence gate ablation
            if policy == POLICY_EVIDENCE_PRESERVING:
                pos_conf = torch.clamp(p_true + p_conf, 0.0, 1.0)
                neg_conf = torch.clamp(p_false + p_conf, 0.0, 1.0)
            else:
                pos_conf = torch.clamp(p_true * (1.0 - p_conf), 0.0, 1.0)
                neg_conf = torch.clamp(p_false * (1.0 - p_conf), 0.0, 1.0)
                
            gate = torch.where(is_neg_antecedent, neg_conf, pos_conf)
            
        return gate
