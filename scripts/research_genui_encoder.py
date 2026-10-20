"""Compare existing Gemma loading with the model card's text-only profile.

Research-only: does not change the production embedding provider or its index.
Uses cached model files only; writes measurements, not a model checkpoint.
"""
import gc
import json
from pathlib import Path
import statistics
import time

import numpy as np
import torch
from sentence_transformers import SentenceTransformer

PROMPTS = [
    "Toon omzet per maand en vergelijk met vorig jaar",
    "Voeg een tweede grafiek toe, behoud de eerste",
    "Verwijder alleen de tabel met verlopen facturen",
    "Show a filterable list of customers grouped by country",
    "Maak een contactformulier met naam en email",
    "Laat verhuur zien per maand met de gegevens uit de dataset",
    "Zet de twee grafieken naast elkaar op desktop",
    "Geen grafiek, maar een tabel met alle transacties",
]


def main():
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.bfloat16 if device == "cuda" and torch.cuda.is_bf16_supported() else torch.float32
    results, embeddings = [], []
    for name, options in [("existing-default", {}), ("text-only", {"vision_config": None, "audio_config": None})]:
        if device == "cuda":
            torch.cuda.empty_cache()
            torch.cuda.reset_peak_memory_stats()
        started = time.perf_counter()
        model = SentenceTransformer("google/embeddinggemma-2", device=device, model_kwargs={"torch_dtype": dtype}, config_kwargs=options, local_files_only=True)
        load_ms = (time.perf_counter() - started) * 1000
        parameter_count = sum(parameter.numel() for parameter in model.parameters())
        model.encode(["Warmup query"], prompt_name="SearchQuery", normalize_embeddings=True, truncate_dim=256, show_progress_bar=False)
        times, vectors = [], []
        for prompt in PROMPTS:
            if device == "cuda":
                torch.cuda.synchronize()
            started = time.perf_counter()
            vector = model.encode([prompt], prompt_name="SearchQuery", normalize_embeddings=True, truncate_dim=256, show_progress_bar=False)
            if device == "cuda":
                torch.cuda.synchronize()
            times.append((time.perf_counter() - started) * 1000)
            vectors.append(vector[0])
        vectors = np.asarray(vectors, dtype=np.float32)
        embeddings.append(vectors / np.linalg.norm(vectors, axis=1, keepdims=True))
        results.append({"profile": name, "device": device, "device_name": torch.cuda.get_device_name() if device == "cuda" else "CPU", "dtype": str(dtype), "parameters_loaded": parameter_count, "load_ms": round(load_ms, 2), "warm_query_median_ms": round(statistics.median(times), 2), "warm_query_times_ms": [round(value, 2) for value in times], "gpu_allocated_mb": round(torch.cuda.memory_allocated() / 2**20, 1) if device == "cuda" else None, "gpu_peak_allocated_mb": round(torch.cuda.max_memory_allocated() / 2**20, 1) if device == "cuda" else None})
        del model
        gc.collect()
    report = {"note": "Small local microbenchmark, eight queries per profile, no quality benchmark; exclude first Python/import startup and HTTP/render time. GPU allocated memory is PyTorch allocated memory, not total process VRAM. Cross-profile cosines use FP32 L2-renormalized vectors.", "results": results, "same_query_cosines": np.clip(np.sum(embeddings[0] * embeddings[1], axis=1), -1, 1).tolist(), "max_abs_vector_difference": float(np.max(np.abs(embeddings[0] - embeddings[1])))}
    output = Path(__file__).resolve().parents[1] / "results/genui_research_2026_10_20/encoder_profiles.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
