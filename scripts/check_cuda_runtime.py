"""Small laptop sanity check for the local PyTorch/CUDA runtime."""

from __future__ import annotations

import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.runtime.hardware import cuda_info, recommended_batch_size, resolve_amp_dtype, select_device


def main() -> int:
    info = cuda_info()
    device = select_device("auto")
    print(f"PyTorch: {torch.__version__}")
    print(f"CUDA runtime: {torch.version.cuda or 'not available'}")
    print(f"Device: {device}")
    if info["available"]:
        print(f"GPU: {info['name']}")
        print(f"VRAM: {info['memory_gb']:.2f} GB")
        print(f"Compute capability: {info['capability']}")
        print(f"AMP dtype: {resolve_amp_dtype(device, 'auto')}")
        print(f"Recommended batch size from 32: {recommended_batch_size(32, device)}")

        x = torch.randn(1024, 1024, device=device)
        y = x @ x
        torch.cuda.synchronize()
        print(f"CUDA kernel check: OK (checksum={y.mean().item():.6f})")
    else:
        print("CUDA is not available; the project can still run on CPU.")
    return 0 if device == "cuda" else 1


if __name__ == "__main__":
    raise SystemExit(main())
