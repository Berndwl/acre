"""Model architectures, spatial geometric feature extractors, and scorers for H5 v2."""
from __future__ import annotations

import hashlib
import io
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch
import torch.nn as nn
from PIL import Image

from .dataset import DOMNode, PageData, crop_node_region


def compute_spatial_geometry_features_v2(
    anchor: DOMNode,
    candidate: DOMNode,
    page_width: float = 800.0,
    page_height: float = 650.0,
) -> np.ndarray:
    """Computes normalized 2D spatial and DOM-tree geometric features between anchor and candidate.

    Features (dimension = 10):
    0: delta_x (normalized by page_width)
    1: delta_y (normalized by page_height)
    2: euclidean_distance (normalized 2D distance)
    3: collinear_y (vertical alignment error: 0 is perfectly aligned horizontally)
    4: collinear_x (horizontal alignment error: 0 is perfectly aligned vertically)
    5: is_to_right (1.0 if candidate is to the right of anchor, else 0.0)
    6: is_below (1.0 if candidate is below anchor, else 0.0)
    7: dom_tree_depth_diff (normalized depth difference)
    8: dom_tree_index_diff (normalized index difference)
    9: candidate_aspect_ratio (width / (height + 1e-4) / 10.0)
    """
    anchor_cx = anchor.x + anchor.width / 2.0
    anchor_cy = anchor.y + anchor.height / 2.0
    cand_cx = candidate.x + candidate.width / 2.0
    cand_cy = candidate.y + candidate.height / 2.0

    dx = (cand_cx - anchor_cx) / max(1.0, page_width)
    dy = (cand_cy - anchor_cy) / max(1.0, page_height)
    dist_2d = math.sqrt(dx * dx + dy * dy)

    collinear_y = abs(cand_cy - anchor_cy) / max(1.0, page_height)
    collinear_x = abs(cand_cx - anchor_cx) / max(1.0, page_width)

    is_to_right = 1.0 if cand_cx >= anchor_cx else 0.0
    is_below = 1.0 if cand_cy >= anchor_cy else 0.0

    depth_diff = abs(candidate.tree_depth - anchor.tree_depth) / 10.0
    index_diff = (candidate.tree_index - anchor.tree_index) / 50.0
    aspect_ratio = candidate.width / max(1.0, candidate.height) / 10.0

    return np.array(
        [
            dx,
            dy,
            dist_2d,
            collinear_y,
            collinear_x,
            is_to_right,
            is_below,
            depth_diff,
            index_diff,
            aspect_ratio,
        ],
        dtype=np.float32,
    )


class DOMProximityScorer:
    """Baseline 1: Strong deterministic DOM tree + reading-order proximity rules."""

    def __init__(self):
        self.name = "DOM-Proximity Rules"

    def score_pair(self, anchor: DOMNode, candidate: DOMNode) -> float:
        idx_diff = candidate.tree_index - anchor.tree_index
        reading_order_bonus = 1.5 if idx_diff > 0 else 0.2
        idx_score = reading_order_bonus / (1.0 + abs(idx_diff))

        depth_diff = abs(candidate.tree_depth - anchor.tree_depth)
        depth_score = 1.0 / (1.0 + depth_diff)

        # Lexical heuristics for values
        text = candidate.text
        value_like = 0.0
        if any(c.isdigit() for c in text):
            value_like += 0.5
        if any(c in text for c in ["€", "$", "£", "%"]):
            value_like += 0.8
        if 1 <= len(text.split()) <= 10:
            value_like += 0.3

        return float(idx_score * 2.0 + depth_score + value_like)


class EmbeddingExtractorV2:
    """Extracts and caches text and multimodal regional embeddings with EmbeddingGemma 2."""

    def __init__(
        self,
        model_path: str = r"C:\Users\bernd\.cache\huggingface\hub\models--google--embeddinggemma-2\snapshots\914f7f89142e33e77833254d9c9b90c3cef7303b",
        cache_file: Optional[Path] = None,
        device: str = "cuda" if torch.cuda.is_available() else "cpu",
        mrl_dim: int = 256,
    ):
        self.model_path = model_path
        self.cache_file = cache_file
        self.device = device
        self.mrl_dim = mrl_dim
        self.model = None
        self.processor = None
        self.cache: Dict[str, torch.Tensor] = {}
        if self.cache_file and self.cache_file.exists():
            try:
                self.cache = torch.load(self.cache_file, map_location="cpu", weights_only=False)
            except Exception as e:
                print(f"Warning: could not load embedding cache: {e}")
                self.cache = {}

    def save_cache(self):
        if self.cache_file:
            self.cache_file.parent.mkdir(parents=True, exist_ok=True)
            torch.save(self.cache, self.cache_file)

    def load_model(self):
        if self.model is not None:
            return
        from transformers import AutoModel, EmbeddingGemma2Processor

        print(f"Loading EmbeddingGemma 2 from {self.model_path} onto {self.device}...")
        self.processor = EmbeddingGemma2Processor.from_pretrained(self.model_path)
        self.model = AutoModel.from_pretrained(
            self.model_path,
            dtype=torch.bfloat16,
            device_map=self.device,
        )
        self.model.eval()

    def get_text_embedding(self, text: str) -> np.ndarray:
        cache_key = f"txt__{text}"
        if cache_key in self.cache:
            return self.cache[cache_key].numpy()

        self.load_model()
        inputs = self.processor(text=text, return_tensors="pt").to(self.device)
        with torch.no_grad():
            outputs = self.model(**inputs)
            hidden = outputs.last_hidden_state
            mask = inputs["attention_mask"].unsqueeze(-1)
            emb = (hidden * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1e-6)
            vec = emb[:, : self.mrl_dim]
            vec = torch.nn.functional.normalize(vec, p=2, dim=-1)
            vec_cpu = vec[0].float().cpu()

        self.cache[cache_key] = vec_cpu
        return vec_cpu.numpy()

    def get_multimodal_embedding(self, image: Image.Image, text: str) -> np.ndarray:
        buf = io.BytesIO()
        image.save(buf, format="PNG")
        h = hashlib.sha256(buf.getvalue() + text.encode()).hexdigest()[:16]
        cache_key = f"mm__{h}"
        if cache_key in self.cache:
            return self.cache[cache_key].numpy()

        self.load_model()
        prompt = f"<|image|> {text}"
        inputs = self.processor(text=prompt, images=image, return_tensors="pt").to(self.device)
        with torch.no_grad():
            outputs = self.model(**inputs)
            hidden = outputs.last_hidden_state
            mask = inputs["attention_mask"].unsqueeze(-1)
            emb = (hidden * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1e-6)
            vec = emb[:, : self.mrl_dim]
            vec = torch.nn.functional.normalize(vec, p=2, dim=-1)
            vec_cpu = vec[0].float().cpu()

        self.cache[cache_key] = vec_cpu
        return vec_cpu.numpy()


class TextOnlyScorer:
    """Baseline 2: Bi-encoder cosine similarity on text embeddings."""

    def __init__(self, extractor: EmbeddingExtractorV2):
        self.name = "Text-Only Bi-Encoder"
        self.extractor = extractor

    def score_pair(self, anchor: DOMNode, candidate: DOMNode) -> float:
        v_a = self.extractor.get_text_embedding(anchor.text)
        v_c = self.extractor.get_text_embedding(candidate.text)
        return float(np.dot(v_a, v_c))


class GeometryOnlyScorer:
    """Baseline 3: Pure 2D spatial & tree geometry without semantic text."""

    def __init__(self):
        self.name = "Geometry-Only Scorer"
        # Prior weights favoring proximity, horizontal alignment, and candidate being to the right/below
        self.weights = np.array(
            [0.0, 0.0, -3.5, -4.0, 0.0, 1.5, 0.8, -0.5, -0.2, 0.1],
            dtype=np.float32,
        )

    def train_weights(self, train_pairs: List[Tuple[DOMNode, DOMNode, float]]):
        X = []
        y = []
        for anchor, cand, target in train_pairs:
            geom = compute_spatial_geometry_features_v2(anchor, cand)
            X.append(geom)
            y.append(target)
        X = np.array(X, dtype=np.float32)
        y = np.array(y, dtype=np.float32)
        reg = 1e-2 * np.eye(X.shape[1])
        w = np.linalg.solve(X.T @ X + reg, X.T @ y)
        self.weights = w

    def score_pair(self, anchor: DOMNode, candidate: DOMNode) -> float:
        geom = compute_spatial_geometry_features_v2(anchor, candidate)
        return float(np.dot(self.weights, geom))


class TextGeometryScorer:
    """Baseline 4: Text embeddings + 10D Spatial Geometry features."""

    def __init__(self, extractor: EmbeddingExtractorV2):
        self.name = "Text + Geometrie (Text+Spatial)"
        self.extractor = extractor
        self.weights = np.array(
            [1.5, 0.0, 0.0, -2.5, -3.0, 0.0, 1.2, 0.5, -0.8, -0.4, 0.2],
            dtype=np.float32,
        )

    def train_weights(self, train_pairs: List[Tuple[DOMNode, DOMNode, float]]):
        X = []
        y = []
        for anchor, cand, target in train_pairs:
            text_sim = float(np.dot(self.extractor.get_text_embedding(anchor.text), self.extractor.get_text_embedding(cand.text)))
            geom = compute_spatial_geometry_features_v2(anchor, cand)
            feat = np.concatenate([[text_sim], geom])
            X.append(feat)
            y.append(target)
        X = np.array(X, dtype=np.float32)
        y = np.array(y, dtype=np.float32)
        reg = 1e-2 * np.eye(X.shape[1])
        w = np.linalg.solve(X.T @ X + reg, X.T @ y)
        self.weights = w

    def score_pair(self, anchor: DOMNode, candidate: DOMNode) -> float:
        text_sim = float(np.dot(self.extractor.get_text_embedding(anchor.text), self.extractor.get_text_embedding(candidate.text)))
        geom = compute_spatial_geometry_features_v2(anchor, candidate)
        feat = np.concatenate([[text_sim], geom])
        return float(np.dot(self.weights, feat))


class CropTextScorer:
    """Ablation 5: Multimodal regional image crop embeddings + text (no spatial geometry coordinates)."""

    def __init__(self, extractor: EmbeddingExtractorV2):
        self.name = "Crop + Tekst (Multimodal Crop, No Geometry)"
        self.extractor = extractor

    def score_pair(self, anchor: DOMNode, candidate: DOMNode, screenshot_path: str, pixel_mode: str = "normal") -> float:
        anchor_crop = crop_node_region(screenshot_path, anchor)
        cand_crop = crop_node_region(screenshot_path, candidate)

        if pixel_mode == "masked":
            # Mask pixels with neutral solid gray image
            cand_crop = Image.new("RGB", cand_crop.size, color=(128, 128, 128))
            anchor_crop = Image.new("RGB", anchor_crop.size, color=(128, 128, 128))

        v_a = self.extractor.get_multimodal_embedding(anchor_crop, anchor.text)
        v_c = self.extractor.get_multimodal_embedding(cand_crop, candidate.text)
        return float(np.dot(v_a, v_c))


class FullFusionScorer(nn.Module):
    """Model 6: Full Fusion (DOM-VG v2) combining Text + 10D Geometry + Multimodal Crops."""

    def __init__(self, extractor: EmbeddingExtractorV2, geom_dim: int = 10):
        super().__init__()
        self.name = "Full Fusion (DOM-VG v2)"
        self.extractor = extractor
        self.geom_dim = geom_dim

        # Input: text_cos (1) + geom_feats (10) + mm_cos (1) + mm_text_dist (1) = 13 dims
        self.fusion_mlp = nn.Sequential(
            nn.Linear(13, 32),
            nn.ReLU(),
            nn.Dropout(0.1),
            nn.Linear(32, 1),
        )

    def extract_features(
        self,
        anchor: DOMNode,
        candidate: DOMNode,
        screenshot_path: str,
        pixel_mode: str = "normal",
        permuted_crop: Optional[Image.Image] = None,
    ) -> np.ndarray:
        anchor_crop = crop_node_region(screenshot_path, anchor)
        cand_crop = permuted_crop if permuted_crop is not None else crop_node_region(screenshot_path, candidate)

        if pixel_mode == "masked":
            # Ablation: pixels completely erased to verify visual dependence
            cand_crop = Image.new("RGB", cand_crop.size, color=(128, 128, 128))
            anchor_crop = Image.new("RGB", anchor_crop.size, color=(128, 128, 128))

        v_mm_a = self.extractor.get_multimodal_embedding(anchor_crop, anchor.text)
        v_mm_c = self.extractor.get_multimodal_embedding(cand_crop, candidate.text)
        mm_cos = float(np.dot(v_mm_a, v_mm_c))

        v_txt_a = self.extractor.get_text_embedding(anchor.text)
        v_txt_c = self.extractor.get_text_embedding(candidate.text)
        txt_cos = float(np.dot(v_txt_a, v_txt_c))

        geom = compute_spatial_geometry_features_v2(anchor, candidate)
        mm_text_diff = float(np.linalg.norm(v_mm_c - v_txt_c))

        return np.concatenate([[txt_cos], geom, [mm_cos, mm_text_diff]]).astype(np.float32)

    def fit_on_train(self, train_features: List[np.ndarray], train_labels: List[float], epochs: int = 35):
        self.train()
        X = torch.tensor(np.array(train_features), dtype=torch.float32)
        y = torch.tensor(np.array(train_labels), dtype=torch.float32).unsqueeze(-1)

        optimizer = torch.optim.AdamW(self.fusion_mlp.parameters(), lr=0.01, weight_decay=1e-4)
        criterion = nn.BCEWithLogitsLoss(pos_weight=torch.tensor([4.0]))

        for epoch in range(epochs):
            optimizer.zero_grad()
            preds = self.fusion_mlp(X)
            loss = criterion(preds, y)
            loss.backward()
            optimizer.step()

        self.eval()

    def score_pair(
        self,
        anchor: DOMNode,
        candidate: DOMNode,
        screenshot_path: str,
        pixel_mode: str = "normal",
        permuted_crop: Optional[Image.Image] = None,
    ) -> float:
        feat = self.extract_features(anchor, candidate, screenshot_path, pixel_mode=pixel_mode, permuted_crop=permuted_crop)
        with torch.no_grad():
            t_feat = torch.tensor(feat, dtype=torch.float32).unsqueeze(0)
            score = self.fusion_mlp(t_feat).item()
        return float(score)
