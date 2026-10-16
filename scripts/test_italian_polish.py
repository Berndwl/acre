import sys
sys.stdout.reconfigure(encoding='utf-8')
import numpy as np
from acre.developer_platform.embeddings import EmbeddingGemma2Embeddings

data = np.load('src/acre/reference_app/catalog_embeddings.npz')
cat_vecs = data['embeddings']
cat_ids = list(data['component_ids'])

embedder = EmbeddingGemma2Embeddings(local_files_only=True, device='cuda')

test_queries = [
    ("Mostrami il grafico a barre delle spese cloud per categoria", "Italian bar chart"),
    ("Pokaż tabelę danych aktywnych kont klientów", "Polish data table"),
    ("Mostrami il carrello degli acquisti con il checkout", "Italian shopping cart"),
    ("Ustaw termostat na 21 stopni w salonie", "Polish thermostat"),
    ("Zeige das Agile Sprint Kanban Board", "German kanban"),
    ("Créer un formulaire de saisie pour ticket", "French form"),
]

for q, desc in test_queries:
    q_vec = np.array(embedder.embed([q], role='QUERY'), dtype=np.float32)
    q_norm = np.linalg.norm(q_vec, axis=1, keepdims=True)
    q_norm[q_norm == 0] = 1.0
    q_vec = q_vec / q_norm
    sims = np.dot(cat_vecs, q_vec.T).squeeze()
    top_indices = np.argsort(-sims)[:3]
    top_matches = [(cat_ids[i], round(float(sims[i]), 3)) for i in top_indices]
    print(f'{desc} ("{q}") -> Top: {top_matches}')
