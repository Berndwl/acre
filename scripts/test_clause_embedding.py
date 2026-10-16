import sys
sys.stdout.reconfigure(encoding='utf-8')
import numpy as np
import re
from acre.developer_platform.embeddings import EmbeddingGemma2Embeddings

data = np.load('src/acre/reference_app/catalog_embeddings.npz')
cat_vecs = data['embeddings']
cat_ids = list(data['component_ids'])

embedder = EmbeddingGemma2Embeddings(local_files_only=True, device='cuda')

multi_queries = [
    "Zeige meine Aufgaben für heute und den Terminplan für morgen",
    "显示今天的待办任务和明天的日程安排",
    "Show my tasks for today, add a team lunch at 12:00, and show cloud spend breakdown",
]

def split_clauses(text):
    # Split on standard punctuation and coordinating conjunctions
    parts = re.split(r"(?:[;,，；。]|\s+(?:and|und|et|y|en|以及|和)\s+)", text)
    return [p.strip() for p in parts if len(p.strip()) > 1]

for q in multi_queries:
    clauses = split_clauses(q)
    print(f"\nQuery: {q}")
    print(f"Clauses: {clauses}")
    for c in clauses:
        q_vec = np.array(embedder.embed([c], role='QUERY'), dtype=np.float32)
        q_norm = np.linalg.norm(q_vec, axis=1, keepdims=True)
        q_norm[q_norm == 0] = 1.0
        q_vec = q_vec / q_norm
        sims = np.dot(cat_vecs, q_vec.T).squeeze()
        top_indices = np.argsort(-sims)[:2]
        matches = [(cat_ids[i], round(float(sims[i]), 3)) for i in top_indices]
        print(f"   Clause '{c}' -> {matches}")
