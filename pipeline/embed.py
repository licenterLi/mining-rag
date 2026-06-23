"""Embedding 封装 — 可换模型，统一接口，bge-m3 双语"""

from __future__ import annotations

import hashlib
import os
from typing import Protocol

from config import settings


class Embedder(Protocol):
    """Embedding 模型接口"""
    def encode(self, texts: list[str]) -> list[list[float]]: ...
    @property
    def dim(self) -> int: ...


class BGEEmbedder:
    """BGE-M3 双语 embedding — 生产方案"""

    def __init__(self, model_name: str = "BAAI/bge-m3", device: str = "cpu"):
        self._model_name = model_name
        self._device = device
        self._model = None

    @property
    def dim(self) -> int:
        return settings.embedding_dim

    def _lazy_load(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
            self._model = SentenceTransformer(self._model_name, device=self._device)

    def encode(self, texts: list[str]) -> list[list[float]]:
        self._lazy_load()
        embeddings = self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return embeddings.tolist()


class HashFallbackEmbedder:
    """轻量 fallback — 免模型下载，快速验证管线"""

    def __init__(self, dim: int = 256):
        self._dim = dim

    @property
    def dim(self) -> int:
        return self._dim

    def encode(self, texts: list[str]) -> list[list[float]]:
        """用 deterministic hash 模拟向量，保证相同文本产生相同向量"""
        vectors = []
        for text in texts:
            vec = [0.0] * self._dim
            for i in range(self._dim):
                seed = hashlib.sha256(f"{text}:{i}".encode()).digest()
                val = int.from_bytes(seed[:4], "big") / (2**32)
                vec[i] = val * 2 - 1  # [-1, 1]
            # 归一化
            norm = sum(v * v for v in vec) ** 0.5
            vectors.append([v / norm for v in vec])
        return vectors


def get_embedder(use_real: bool = False) -> Embedder:
    """工厂：返回 embedder 实例"""
    if use_real:
        return BGEEmbedder(settings.embedding_model, settings.embedding_device)
    return HashFallbackEmbedder(dim=settings.embedding_dim)
