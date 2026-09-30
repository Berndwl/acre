"""
Semantic Backbone Module.
Encapsulates frozen foundation models (Qwen, MiniLM, etc.) for encoding states and candidates.
"""

from __future__ import annotations
import torch
import torch.nn as nn
from transformers import AutoTokenizer, AutoModel
from typing import List, Dict, Any, Optional, Tuple


class SemanticBackbone(nn.Module):
    """
    Language model backbone for extracting semantic embeddings of states and candidates.
    Supports freezing, attention-mask pooling, and normalized embeddings.
    """

    def __init__(
        self,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        freeze: bool = True,
        device: str = "cpu",
    ):
        super().__init__()
        self.model_name = model_name
        self.device = device
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.encoder = AutoModel.from_pretrained(model_name)
        self.hidden_dim = self.encoder.config.hidden_size

        if freeze:
            for p in self.encoder.parameters():
                p.requires_grad = False
            self.encoder.eval()

        self.freeze = freeze
        self.to(device)

    def mean_pooling(self, model_output, attention_mask: torch.Tensor) -> torch.Tensor:
        """Mean pooling with attention mask weighting."""
        token_embeddings = model_output[0]  # [B, L, D]
        input_mask_expanded = attention_mask.unsqueeze(-1).expand(token_embeddings.size()).float()
        sum_embeddings = torch.sum(token_embeddings * input_mask_expanded, dim=1)
        sum_mask = torch.clamp(input_mask_expanded.sum(dim=1), min=1e-9)
        return sum_embeddings / sum_mask

    @torch.no_grad()
    def encode_texts(self, texts: List[str], batch_size: int = 64) -> torch.Tensor:
        """
        Encode a list of text strings into normalized sentence embeddings.
        Returns: Tensor of shape [N, hidden_dim]
        """
        all_embeddings = []
        for i in range(0, len(texts), batch_size):
            batch_texts = texts[i:i + batch_size]
            encoded = self.tokenizer(
                batch_texts,
                padding=True,
                truncation=True,
                max_length=256,
                return_tensors="pt",
            ).to(self.device)

            outputs = self.encoder(**encoded)
            pooled = self.mean_pooling(outputs, encoded["attention_mask"])
            normalized = torch.nn.functional.normalize(pooled, p=2, dim=1)
            all_embeddings.append(normalized.cpu())

        return torch.cat(all_embeddings, dim=0)
