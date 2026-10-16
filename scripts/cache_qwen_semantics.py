"""
Pre-caches frozen Qwen2.5-0.5B-Instruct semantic unit representations.

Generates the benchmark problem splits and encodes:
- entity_texts -> [N, 896]
- relation_texts -> [M, 896]
- evidence_texts -> [E, 896]
- candidate_texts -> [K, 896]
Saves precomputed tensor bundles to data/qwen_cache/.
"""

import os
import sys
import random
import time
import torch
from typing import List, Dict, Any
from transformers import AutoTokenizer, AutoModelForCausalLM

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.data.graph_deduction import (
    generate_implication_chain_problem,
    GraphDeductionProblem,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_UNKNOWN,
    BELIEF_CONFLICT,
)
from src.data.semantic_renderer import (
    render_symbolic_to_semantic,
    SemanticDeductionProblem,
    TRAIN_DOMAINS,
    HELDOUT_DOMAINS,
)
from src.runtime.hardware import configure_cuda, recommended_batch_size, resolve_amp_dtype, select_device


class QwenSemanticCacher:
    def __init__(
        self,
        model_id: str = "Qwen/Qwen2.5-0.5B-Instruct",
        device: str = "auto",
        batch_size: int | None = None,
    ):
        self.device = select_device(device)
        if self.device == "cuda":
            configure_cuda()
        self.batch_size = recommended_batch_size(batch_size or 64, self.device)
        self.model_dtype = resolve_amp_dtype(self.device, "auto")
        print(
            f"Loading {model_id} on {self.device} "
            f"(batch_size={self.batch_size}, dtype={self.model_dtype})..."
        )
        self.tokenizer = AutoTokenizer.from_pretrained(model_id)
        if self.tokenizer.pad_token is None:
            self.tokenizer.pad_token = self.tokenizer.eos_token
        self.model = AutoModelForCausalLM.from_pretrained(
            model_id,
            dtype=self.model_dtype,
            device_map={"": 0} if self.device == "cuda" else {"": "cpu"},
        )
        self.model.config.use_cache = False
        self.model.eval()
        for p in self.model.parameters():
            p.requires_grad = False
        print(f"Qwen loaded successfully! Hidden size: {self.model.config.hidden_size}")

    @torch.inference_mode()
    def encode_texts(self, texts: List[str], batch_size: int | None = None) -> torch.Tensor:
        if not texts:
            return torch.zeros(0, self.model.config.hidden_size)
        batch_size = batch_size or self.batch_size
        all_embs = []
        for i in range(0, len(texts), batch_size):
            chunk = texts[i:i + batch_size]
            inputs = self.tokenizer(chunk, padding=True, return_tensors="pt", truncation=True, max_length=128).to(self.device)
            out = self.model(**inputs, output_hidden_states=True)
            hidden = out.hidden_states[-1]  # [B, S, D]
            mask = inputs["attention_mask"].unsqueeze(-1).float()
            pooled = (hidden * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1e-8)
            all_embs.append(pooled.float().cpu())
        return torch.cat(all_embs, dim=0)

    def cache_problem(self, prob: SemanticDeductionProblem) -> Dict[str, Any]:
        # Encode units
        entity_embs = self.encode_texts(prob.entity_texts)       # [N, 896]
        relation_embs = self.encode_texts(prob.relation_texts)   # [M, 896]
        evidence_embs = self.encode_texts(prob.evidence_texts)   # [E, 896]
        cand_embs = self.encode_texts(prob.candidate_texts)      # [K, 896]

        sym = prob.symbolic_problem
        return {
            "problem_id": prob.problem_id,
            "domain": prob.domain,
            "template_type": prob.template_type,
            "depth": sym.depth,
            "num_entities": sym.num_entities,
            "entity_embs": entity_embs,
            "relation_embs": relation_embs,
            "evidence_embs": evidence_embs,
            "cand_embs": cand_embs,
            "edges": sym.edges,
            "evidence": sym.evidence,
            "query_candidates": sym.query_candidates,
            "target_viable": sym.target_viable,
            "trajectory_beliefs": sym.trajectory_beliefs,
            "full_text": prob.full_text,
            "entity_texts": prob.entity_texts,
            "relation_texts": prob.relation_texts,
            "candidate_texts": prob.candidate_texts,
        }


def generate_semantic_dataset(
    cacher: QwenSemanticCacher,
    out_dir: str = "data/qwen_cache",
):
    os.makedirs(out_dir, exist_ok=True)
    rng = random.Random(42)

    print("=" * 70)
    print("Generating and Caching Qwen Semantic Datasets")
    print("=" * 70)

    # 1. Training Set: 600 problems (Depths 1–4, Train Domains, Train Templates)
    print("\n[1/7] Caching Training Set (Depths 1-4, Train Templates, Train Domains)...")
    train_cached = []
    for i in range(600):
        d = random.randint(1, 4)
        sym = generate_implication_chain_problem(rng, f"tr_{i}", depth=d, num_entities=max(d+3, 8), support_negation=True, support_contradiction=True)
        sem = render_symbolic_to_semantic(rng, sym, domain=random.choice(TRAIN_DOMAINS), template_type="train")
        train_cached.append(cacher.cache_problem(sem))
        if (i + 1) % 150 == 0:
            print(f"  Processed {i + 1}/600...")
    torch.save(train_cached, os.path.join(out_dir, "train_cached.pt"))
    print(f"Saved {len(train_cached)} training problems.")

    # 2. Test ID: 80 problems
    print("\n[2/7] Caching Test ID...")
    test_id_cached = []
    for i in range(80):
        d = random.randint(1, 4)
        sym = generate_implication_chain_problem(rng, f"test_id_{i}", depth=d, num_entities=max(d+3, 8))
        sem = render_symbolic_to_semantic(rng, sym, domain=random.choice(TRAIN_DOMAINS), template_type="train")
        test_id_cached.append(cacher.cache_problem(sem))
    torch.save(test_id_cached, os.path.join(out_dir, "test_id.pt"))

    # 3. Test Template OOD (Held-out paraphrases): 80 problems
    print("\n[3/7] Caching Template OOD (Held-out paraphrases)...")
    test_template_cached = []
    for i in range(80):
        d = random.randint(1, 4)
        sym = generate_implication_chain_problem(rng, f"test_tmpl_{i}", depth=d, num_entities=max(d+3, 8))
        sem = render_symbolic_to_semantic(rng, sym, domain=random.choice(TRAIN_DOMAINS), template_type="heldout")
        test_template_cached.append(cacher.cache_problem(sem))
    torch.save(test_template_cached, os.path.join(out_dir, "test_template_ood.pt"))

    # 4. Test Domain OOD (Held-out domains: logistics, science, fictional): 80 problems
    print("\n[4/7] Caching Domain OOD (Held-out domains)...")
    test_domain_cached = []
    for i in range(80):
        d = random.randint(1, 4)
        sym = generate_implication_chain_problem(rng, f"test_dom_{i}", depth=d, num_entities=max(d+3, 8))
        sem = render_symbolic_to_semantic(rng, sym, domain=random.choice(HELDOUT_DOMAINS), template_type="train")
        test_domain_cached.append(cacher.cache_problem(sem))
    torch.save(test_domain_cached, os.path.join(out_dir, "test_domain_ood.pt"))

    # 5. Test Depth Extrapolation (Depths 1, 2, 3, 4, 5, 6, 8, 12, 16): 30 per depth
    print("\n[5/7] Caching Depth Extrapolation Suite...")
    depth_cached = {}
    for d in [1, 2, 3, 4, 5, 6, 8, 12, 16]:
        d_list = []
        for i in range(30):
            sym = generate_implication_chain_problem(rng, f"test_d{d}_{i}", depth=d, num_entities=max(d+3, 8))
            sem = render_symbolic_to_semantic(rng, sym, domain=random.choice(TRAIN_DOMAINS), template_type="train")
            d_list.append(cacher.cache_problem(sem))
        depth_cached[d] = d_list
    torch.save(depth_cached, os.path.join(out_dir, "test_depth_cached.pt"))

    # 6. Counterfactual Pairs: 50 pairs differing by 1 fact
    print("\n[6/7] Caching Counterfactual Pairs...")
    cf_pairs = []
    for i in range(50):
        sym_pos = generate_implication_chain_problem(rng, f"cf_{i}_pos", depth=random.randint(2, 4), num_entities=8)
        # Create negative counterfactual: flip evidence from TRUE to FALSE or disconnected
        sym_neg = generate_implication_chain_problem(rng, f"cf_{i}_neg", depth=sym_pos.depth, num_entities=8)
        # Point evidence to non-source
        sym_neg.evidence = {sym_pos.num_entities - 1: BELIEF_TRUE}
        from src.data.graph_deduction import GraphDeductionOracle
        sym_neg.trajectory_beliefs = GraphDeductionOracle.simulate(sym_neg.num_entities, sym_neg.edges, sym_neg.evidence)
        sym_neg.target_viable = [1 if sym_neg.trajectory_beliefs[-1][c] == BELIEF_TRUE else 0 for c in sym_neg.query_candidates]

        dom = random.choice(TRAIN_DOMAINS)
        sem_pos = render_symbolic_to_semantic(rng, sym_pos, domain=dom, template_type="train")
        sem_neg = render_symbolic_to_semantic(rng, sym_neg, domain=dom, template_type="train")
        cf_pairs.append({
            "pos": cacher.cache_problem(sem_pos),
            "neg": cacher.cache_problem(sem_neg),
        })
    torch.save(cf_pairs, os.path.join(out_dir, "test_counterfactual.pt"))

    # 7. Semantic Corruption Tests: 50 problems with controlled corruptions
    print("\n[7/7] Caching Semantic Corruptions...")
    corrupt_cached = []
    for i in range(50):
        sym = generate_implication_chain_problem(rng, f"corr_{i}", depth=random.randint(2, 4), num_entities=8)
        # 1: Normal
        sem_orig = render_symbolic_to_semantic(rng, sym, domain=random.choice(TRAIN_DOMAINS), template_type="train")
        # 2: Sentence reorder (preserves semantics)
        sem_reorder = render_symbolic_to_semantic(rng, sym, domain=sem_orig.domain, template_type="train")
        random.shuffle(sem_reorder.relation_texts)
        # 3: Entity rename (abstract IDs)
        sem_rename = render_symbolic_to_semantic(rng, sym, domain=sem_orig.domain, template_type="train", name_style="random_id")
        # 4: Relation reversal (breaks logic)
        sym_rev = copy.deepcopy(sym)
        sym_rev.edges = [(v, u, r) for u, v, r in sym.edges]
        from src.data.graph_deduction import GraphDeductionOracle
        sym_rev.trajectory_beliefs = GraphDeductionOracle.simulate(sym_rev.num_entities, sym_rev.edges, sym_rev.evidence)
        sym_rev.target_viable = [1 if sym_rev.trajectory_beliefs[-1][c] == BELIEF_TRUE else 0 for c in sym_rev.query_candidates]
        sem_rev = render_symbolic_to_semantic(rng, sym_rev, domain=sem_orig.domain, template_type="train")

        corrupt_cached.append({
            "original": cacher.cache_problem(sem_orig),
            "reordered": cacher.cache_problem(sem_reorder),
            "renamed": cacher.cache_problem(sem_rename),
            "reversed": cacher.cache_problem(sem_rev),
        })
    torch.save(corrupt_cached, os.path.join(out_dir, "test_corruptions.pt"))

    print("\n[+] All semantic datasets successfully cached to", out_dir)


if __name__ == "__main__":
    import copy
    import argparse

    parser = argparse.ArgumentParser(description="Cache Qwen semantic representations")
    parser.add_argument("--device", default="auto", choices=["auto", "cuda", "cpu"])
    parser.add_argument("--batch_size", type=int, default=None)
    parser.add_argument("--model", default="Qwen/Qwen2.5-0.5B-Instruct")
    args = parser.parse_args()
    t0 = time.time()
    cacher = QwenSemanticCacher(model_id=args.model, device=args.device, batch_size=args.batch_size)
    generate_semantic_dataset(cacher)
    print(f"Total caching time: {time.time() - t0:.1f}s")
