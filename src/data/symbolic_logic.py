"""
Pure Symbolic Deduction Engine & Dataset Generator for CR-LDT.

Implements formal propositional logic deduction without natural language:
- Discrete proposition symbols (S_0, S_1, ...)
- Forward-chaining deductive closure oracle
- Variable reasoning depth (1 to 16)
- Candidate set scaling (4 to 64)
- Symbol permutation invariance
- Rules: Modus Ponens (A -> B), Conjunction (A & B -> C), and Refutation (X refutes H_k).
"""

from __future__ import annotations
import random
from dataclasses import dataclass, field
from typing import List, Set, Dict, Tuple, Any, Optional
import numpy as np
import torch
import torch.nn as nn


@dataclass
class SymbolicProblem:
    problem_id: str
    depth: int
    num_candidates: int
    facts: List[int]                     # Initial true fact symbol IDs
    rules: List[Tuple[Tuple[int, ...], int]]  # ((premise1, ...), conclusion)
    refutations: List[Tuple[int, int]]   # (trigger_fact_id, refuted_candidate_idx)
    candidates: List[int]                # Candidate hypothesis symbol IDs
    viable_candidates: List[int]         # Ground truth viable candidate indices
    eliminated_candidates: List[int]     # Ground truth eliminated candidate indices
    contradiction: bool
    is_uncertain: bool
    trajectory_viable: List[List[int]]   # Step-by-step surviving candidate indices


class SymbolicDeductionOracle:
    """
    Exact, sound forward-chaining deduction engine computing deductive closure.
    """

    @staticmethod
    def forward_chain(
        initial_facts: Set[int],
        rules: List[Tuple[Tuple[int, ...], int]],
        refutations: List[Tuple[int, int]],
        num_candidates: int,
        max_steps: int = 20,
    ) -> Tuple[Set[int], List[Set[int]]]:
        """
        Computes the deduction trajectory step-by-step.
        Returns:
            (derived_facts, trajectory_surviving_hypotheses)
        """
        known_facts = set(initial_facts)
        active_candidates = set(range(num_candidates))
        trajectory = [set(active_candidates)]

        for _ in range(max_steps):
            new_fact_derived = False
            # 1. Apply forward chaining rules
            for premises, conclusion in rules:
                if conclusion not in known_facts and all(p in known_facts for p in premises):
                    known_facts.add(conclusion)
                    new_fact_derived = True

            # 2. Check refutations triggered by newly known facts
            newly_eliminated = set()
            for trigger, cand_idx in refutations:
                if trigger in known_facts and cand_idx in active_candidates:
                    newly_eliminated.add(cand_idx)

            if newly_eliminated:
                active_candidates = active_candidates - newly_eliminated
                trajectory.append(set(active_candidates))
            elif new_fact_derived:
                trajectory.append(set(active_candidates))
            else:
                # Fixed point reached (closure)
                break

        return known_facts, trajectory


def generate_symbolic_problem(
    rng: random.Random,
    problem_id: str,
    depth: int = 3,
    num_candidates: int = 8,
    symbol_pool_size: int = 128,
    allow_contradiction: bool = True,
) -> SymbolicProblem:
    """
    Generates a deterministic multi-step propositional deduction problem with guaranteed depth.
    """
    symbols = list(range(symbol_pool_size))
    rng.shuffle(symbols)

    # Reserve candidate symbol IDs
    cand_symbols = symbols[:num_candidates]
    available_facts = symbols[num_candidates:]

    # Construct a deduction DAG of length `depth`
    # Path: F_0 -> F_1 -> F_2 -> ... -> F_depth
    path_len = depth + 1
    chain_facts = available_facts[:path_len]
    distractor_facts = available_facts[path_len:path_len + 10]

    initial_facts = [chain_facts[0]]
    rules = []
    # Add chain rules: F_i -> F_{i+1} or (F_i & D_j -> F_{i+1})
    for i in range(depth):
        if rng.random() < 0.3 and len(distractor_facts) > 0:
            # Conjunction rule: chain[i] & distractor -> chain[i+1]
            d = rng.choice(distractor_facts)
            initial_facts.append(d)
            rules.append(((chain_facts[i], d), chain_facts[i + 1]))
        else:
            # Modus Ponens: chain[i] -> chain[i+1]
            rules.append(((chain_facts[i],), chain_facts[i + 1]))

    # Target surviving count
    if allow_contradiction and rng.random() < 0.15:
        target_survivors = 0
    elif rng.random() < 0.5:
        target_survivors = 1
    else:
        target_survivors = rng.randint(2, min(3, num_candidates - 1))

    candidates_to_eliminate = num_candidates - target_survivors
    elim_indices = rng.sample(range(num_candidates), candidates_to_eliminate)
    surv_indices = [i for i in range(num_candidates) if i not in elim_indices]

    # Distribute refutations across the depth chain so candidates are pruned at successive steps
    refutations = []
    for step_i, c_idx in enumerate(elim_indices):
        trigger_step = min(step_i % depth + 1, depth)
        refutations.append((chain_facts[trigger_step], c_idx))

    # Add distractor rules that don't fire
    for _ in range(3):
        if len(distractor_facts) >= 2:
            r_in = rng.sample(distractor_facts, 2)
            rules.append(((r_in[0],), r_in[1]))

    # Verify with oracle
    derived, traj = SymbolicDeductionOracle.forward_chain(
        set(initial_facts), rules, refutations, num_candidates, max_steps=depth + 5
    )

    final_survivors = sorted(list(traj[-1]))
    final_eliminated = sorted([i for i in range(num_candidates) if i not in final_survivors])

    return SymbolicProblem(
        problem_id=problem_id,
        depth=depth,
        num_candidates=num_candidates,
        facts=sorted(initial_facts),
        rules=rules,
        refutations=refutations,
        candidates=cand_symbols,
        viable_candidates=final_survivors,
        eliminated_candidates=final_eliminated,
        contradiction=(len(final_survivors) == 0),
        is_uncertain=(len(final_survivors) > 1),
        trajectory_viable=[sorted(list(s)) for s in traj],
    )


class SymbolicEncoder(nn.Module):
    """
    Neural encoder mapping discrete logic problem sequences to continuous representations.
    Zero natural language text; pure learned symbol embeddings.
    """

    def __init__(self, vocab_size: int = 256, embed_dim: int = 128):
        super().__init__()
        self.vocab_size = vocab_size
        self.embed_dim = embed_dim
        self.symbol_embedding = nn.Embedding(vocab_size, embed_dim)
        self.rule_proj = nn.Linear(embed_dim * 2, embed_dim)

    def encode_problem(
        self,
        facts: List[List[int]],
        rules: List[List[Tuple[Tuple[int, ...], int]]],
        device: str,
    ) -> torch.Tensor:
        """Encodes state (facts + rules) as pooled continuous embedding: [B, D]."""
        batch_size = len(facts)
        state_embeds = []

        for b in range(batch_size):
            f_tokens = torch.tensor(facts[b], dtype=torch.long, device=device)
            f_emb = self.symbol_embedding(f_tokens)  # [N_facts, D]

            rule_embeds = []
            for premises, conc in rules[b]:
                p_t = torch.tensor(premises[0], dtype=torch.long, device=device)
                c_t = torch.tensor(conc, dtype=torch.long, device=device)
                pair = torch.cat([self.symbol_embedding(p_t), self.symbol_embedding(c_t)], dim=-1)
                rule_embeds.append(self.rule_proj(pair))

            if rule_embeds:
                all_emb = torch.cat([f_emb, torch.stack(rule_embeds)], dim=0)
            else:
                all_emb = f_emb

            state_embeds.append(all_emb.mean(dim=0))

        return torch.stack(state_embeds)  # [B, D]

    def encode_candidates(
        self,
        candidate_ids: List[List[int]],
        device: str,
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        """Encodes candidate hypotheses: [B, K, D], mask: [B, K]."""
        B = len(candidate_ids)
        max_k = max(len(c) for c in candidate_ids)
        cand_tensor = torch.zeros(B, max_k, self.embed_dim, device=device)
        cand_mask = torch.zeros(B, max_k, dtype=torch.bool, device=device)

        for b in range(B):
            k = len(candidate_ids[b])
            c_toks = torch.tensor(candidate_ids[b], dtype=torch.long, device=device)
            cand_tensor[b, :k] = self.symbol_embedding(c_toks)
            cand_mask[b, :k] = True

        return cand_tensor, cand_mask
