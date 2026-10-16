"""Portable CUDA and memory policy for local training and inference.

The research code was originally run on a 16 GB RTX 5070 Ti.  Keep hardware
selection in one place so an 8 GB Ada laptop GPU can use the same code without
requiring a machine-specific edit in every benchmark script.
"""

from __future__ import annotations

from typing import Any, Dict

import torch


def cuda_info() -> Dict[str, Any]:
    """Return a small, serializable description of the first CUDA device."""
    if not torch.cuda.is_available():
        return {
            "available": False,
            "name": None,
            "memory_gb": 0.0,
            "capability": None,
        }

    props = torch.cuda.get_device_properties(0)
    return {
        "available": True,
        "name": props.name,
        "memory_gb": props.total_memory / (1024**3),
        "capability": f"{props.major}.{props.minor}",
    }


def configure_cuda() -> None:
    """Enable safe throughput defaults supported by current PyTorch CUDA builds."""
    if not torch.cuda.is_available():
        return

    # Ada supports TF32 for float32 matrix multiplications.  This does not
    # change the explicit FP16/BF16 autocast path and improves the fallback
    # float32 path used by some research scripts.
    torch.backends.cuda.matmul.allow_tf32 = True
    torch.backends.cudnn.allow_tf32 = True
    torch.set_float32_matmul_precision("high")


def select_device(requested: str = "auto") -> str:
    """Select and verify a device, falling back to CPU when CUDA is unusable."""
    requested = requested.lower().strip()
    if requested not in {"auto", "cuda", "cpu"}:
        raise ValueError(f"Unsupported device '{requested}'. Use auto, cuda, or cpu.")
    if requested == "cpu" or not torch.cuda.is_available():
        return "cpu"

    try:
        probe = torch.zeros(1, device="cuda")
        _ = probe + 1
        del probe
        return "cuda"
    except Exception as exc:
        info = cuda_info()
        print(
            f"[!] CUDA device '{info['name']}' was detected but a test kernel failed: {exc}"
        )
        print("    Falling back to CPU execution.")
        return "cpu"


def recommended_batch_size(requested: int, device: str = "cuda") -> int:
    """Return a conservative batch size for the available GPU memory.

    The models in this repository are small, but cached semantic embedding
    generation and benchmark tensors can briefly raise peak memory.  The
    8 GB tier uses at most half of the old 32/64-example defaults, leaving
    headroom for the driver, desktop compositor and model loading.
    """
    requested = max(1, int(requested))
    if device != "cuda" or not torch.cuda.is_available():
        return requested

    memory_gb = cuda_info()["memory_gb"]
    if memory_gb <= 8.5:
        return min(requested, 16)
    if memory_gb <= 12.0:
        return min(requested, 32)
    return requested


def resolve_amp_dtype(device: str, requested: str = "auto") -> torch.dtype:
    """Resolve ``auto``, ``bf16`` and ``fp16`` to a PyTorch dtype."""
    requested = requested.lower().strip()
    if requested not in {"auto", "bf16", "fp16"}:
        raise ValueError(f"Unsupported amp_dtype '{requested}'. Use auto, bf16, or fp16.")
    if device != "cuda":
        return torch.float32
    if requested == "bf16" or (requested == "auto" and torch.cuda.is_bf16_supported()):
        return torch.bfloat16
    return torch.float16
