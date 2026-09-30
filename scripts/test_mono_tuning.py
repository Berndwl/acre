import sys, os, torch
sys.path.insert(0, ".")
from scripts.run_100_overfit_test import extract_100_deterministic_dataset, evaluate_overfit
from src.models import build_model
from src.training.losses import DeductionLoss
from torch.utils.data import DataLoader
from src.data.dataset import collate_deduction_batch

ds = extract_100_deterministic_dataset("data/tiny/train.jsonl", "data/tiny/train_embeddings.pt")
loader = DataLoader(ds, batch_size=25, shuffle=True, collate_fn=collate_deduction_batch)
eval_loader = DataLoader(ds, batch_size=100, shuffle=False, collate_fn=collate_deduction_batch)

torch.manual_seed(42)
model = build_model("lattice", input_dim=384, hidden_dim=128, proj_dim=128, num_recurrent_steps=4, monotonic_refinement=True)
opt = torch.optim.AdamW(model.parameters(), lr=3e-3, weight_decay=1e-4)
sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=150, eta_min=1e-5)
loss_fn = DeductionLoss(weight_contrastive=0.5, weight_viability=1.0, weight_step=0.2, weight_monotonic=0.0, weight_contradiction=0.25)

for ep in range(1, 151):
    model.train()
    for b in loader:
        opt.zero_grad()
        out = model(state_embeddings=b["state_embeddings"], candidate_embeddings=b["candidate_embeddings"], candidate_mask=b["candidate_mask"])
        l = loss_fn(out, b)["loss"]
        l.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
    sched.step()
    if ep in [30, 60, 90, 110, 120, 130, 140, 150]:
        m = evaluate_overfit(model, eval_loader, "cpu")
        print(f"Epoch {ep:3d} | Exact: {m['exact_acc']*100:.2f}% | F1: {m['f1']*100:.2f}% | Brier: {m['brier']:.4f}")

print("\n--- Threshold sweep on overfit model ---")
for thresh in [0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.70]:
    m = evaluate_overfit(model, eval_loader, "cpu", threshold=thresh)
    print(f"Thresh {thresh:.2f} -> Exact: {m['exact_acc']*100:.2f}% | F1: {m['f1']*100:.2f}% | P: {m['precision']*100:.2f}% | R: {m['recall']*100:.2f}%")

