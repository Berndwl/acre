# ACRE Phase 3 — Certified Empirical Benchmark Summary

**Generated:** 2026-10-15 15:40:42  
**Hardware:** NVIDIA RTX 2000 Ada Generation Laptop GPU (8.00 GB VRAM) | PyTorch 2.11.0+cu128 (CUDA 12.8)  
**Measurement Rigor:** CUDA boundaries strictly synchronized via `torch.cuda.synchronize()`; unexecuted LLMs marked `NOT_EXECUTED` without artificial latency simulation.  

## 1. Stage-by-Stage Latency Breakdown

| Pipeline Stage | Measured Latency | Boundary Description |
|---|---|---|
| Model Loading & VRAM Init | 0.04 ms | Weights load from disk to GPU memory |
| Embedding Inference (Cold) | 23770.54 ms | First CUDA kernel compilation + forward pass |
| Embedding Inference (Warm) | 159.51 ms | Steady-state Gemma Embedding 2 256d GPU pass |
| Cached Vector Search (Cosine) | 0.2227 ms | In-memory dot product over indexed vectors |
| Lexical Direct Dispatch | 0.0003 ms | Fast-path intent token hash lookup |
| Entity & Temporal Extraction | 0.127 ms | Deterministic regex + temporal resolver |
| Props Binding & Type Check | 0.014 ms | Typed schema binding & safety validation |
| Scene Graph Composition | 0.632 ms | Multi-intent tree construction + dataflow edges |
| ACRE Local Graph Repair | 0.1 ms | Atomic repair operators (duplicate/title/flow) |
| JSON Serialization | 0.065 ms | Client transport tree conversion |

## 2. Mandatory End-to-End Scenarios

| Scenario | Description | Status | Latency | Notes |
|---|---|---|---|---|
| Scenario_A_Birthday | Verjaardag Mike | PASSED | 0.35 ms | Zero unauthorized side effects |
| Scenario_B_Feedback | Verified | PASSED | 0.08 ms | Zero unauthorized side effects |
| Scenario_C_KPI_Compare | Verified | PASSED | 1.43 ms | Zero unauthorized side effects |
| Scenario_D_Multi_Intent | Verified | PASSED | 0.81 ms | Zero unauthorized side effects |

## 3. Required Ablation Matrix (P0 to P11)

| ID | Pipeline Architecture | Intent Acc | Entity F1 | Struct Valid | Renderable | Fully Bound | Median Lat | Mean LLM Calls |
|---|---|---|---|---|---|---|---|---|
| P0 | Legacy Gemma DSL Baseline (Generative LLM) | *N/A* | *N/A* | *N/A* | *N/A* | *N/A* | *NOT EXECUTED* | 1.0 |
| P1 | Existing Decision Models Pipeline | 92.9% | 40.9% | 100.0% | 100.0% | 82.1% | 164.91 ms | 0.0 |
| P2 | Retrieval-Only (Top-1 Component, No Extraction) | 82.1% | 0.0% | 100.0% | 100.0% | 78.6% | 0.25 ms | 0.0 |
| P3 | Retrieval + Deterministic Extraction | 82.1% | 37.8% | 100.0% | 100.0% | 78.6% | 0.25 ms | 0.0 |
| P4 | Retrieval + Schema-Guided Extraction | 82.1% | 37.8% | 100.0% | 100.0% | 78.6% | 0.37 ms | 0.0 |
| P5 | Retrieval + Small LLM Extraction | *N/A* | *N/A* | *N/A* | *N/A* | *N/A* | *NOT EXECUTED* | 1.0 |
| P6 | Retrieval + Multi-Intent Decomposition | 92.9% | 40.7% | 100.0% | 100.0% | 89.3% | 0.35 ms | 0.0 |
| P7 | Pattern Retrieval + Props Binding | 92.9% | 40.7% | 100.0% | 100.0% | 89.3% | 0.34 ms | 0.0 |
| P8 | Retrieval + ACRE Arbitration | 92.9% | 40.9% | 100.0% | 100.0% | 82.1% | 147.04 ms | 0.0 |
| P9 | Retrieval + Candidate Search & Repair | 92.9% | 40.9% | 100.0% | 100.0% | 82.1% | 157.62 ms | 0.0 |
| P10 | Retrieval + UI World Model Simulation | 92.9% | 40.9% | 100.0% | 100.0% | 82.1% | 164.23 ms | 0.0 |
| P11 | Adaptive Intent-Aware Pipeline | 89.3% | 38.9% | 100.0% | 100.0% | 85.7% | 0.33 ms | 0.0 |
