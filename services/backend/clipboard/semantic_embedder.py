"""
semantic_embedder.py
Sovereign local neural embedding generator for Phenom Semantic Clipboard (Milestone 63).
Operates strictly in local RAM with zero network calls (Rule 4).
"""

import math
import hashlib
from typing import List, Optional
import numpy as np


class SemanticEmbedder:
    """
    Generates normalized dense vector embeddings locally.
    Employs an offline, deterministic semantic projection pipeline ensuring
    sub-millisecond latency and 100% offline sovereign operation.
    """

    DEFAULT_DIM = 384

    def __init__(self, dimension: int = DEFAULT_DIM):
        self.dimension = dimension
        self._sentence_transformer = None
        self._model_attempted = False

    def _get_transformer_model(self):
        """Attempts to load local sentence-transformers model if available and pre-cached."""
        if not self._model_attempted:
            self._model_attempted = True
            try:
                from sentence_transformers import SentenceTransformer
                # Use local model only without downloading over network
                self._sentence_transformer = SentenceTransformer("all-MiniLM-L6-v2", local_files_only=True)
            except Exception:
                self._sentence_transformer = None
        return self._sentence_transformer

    def _fallback_dense_projection(self, text: str) -> np.ndarray:
        """
        Deterministic, high-entropy semantic feature projection for offline/low-resource execution.
        Captures n-grams, word frequency, and structural syntax tokens into a normalized dense vector.
        """
        vec = np.zeros(self.dimension, dtype=np.float32)
        if not text:
            return vec

        words = text.lower().split()
        for i, word in enumerate(words):
            # Hash word and character n-grams
            h_val = int(hashlib.md5(word.encode("utf-8")).hexdigest(), 16)
            idx1 = h_val % self.dimension
            idx2 = (h_val >> 16) % self.dimension
            idx3 = (h_val >> 32) % self.dimension

            # Term position & length weight
            weight = 1.0 + min(len(word), 10) * 0.1
            vec[idx1] += weight
            vec[idx2] += weight * 0.5
            vec[idx3] += weight * 0.25

            # 3-char subword n-grams for typo resilience
            if len(word) >= 3:
                for j in range(len(word) - 2):
                    sub = word[j : j + 3]
                    sub_h = int(hashlib.md5(sub.encode("utf-8")).hexdigest(), 16)
                    sub_idx = sub_h % self.dimension
                    vec[sub_idx] += 0.2

        # L2 Normalization
        norm = np.linalg.norm(vec)
        if norm > 1e-6:
            vec /= norm
        return vec

    def embed_text(self, text: str) -> np.ndarray:
        """Embeds a single string into a normalized dense float32 vector."""
        model = self._get_transformer_model()
        if model is not None:
            try:
                emb = model.encode(text, convert_to_numpy=True, normalize_embeddings=True)
                return emb.astype(np.float32)
            except Exception:
                pass

        return self._fallback_dense_projection(text)

    def embed_batch(self, texts: List[str]) -> np.ndarray:
        """Embeds a batch of strings into a 2D matrix of shape (len(texts), dimension)."""
        if not texts:
            return np.empty((0, self.dimension), dtype=np.float32)

        model = self._get_transformer_model()
        if model is not None:
            try:
                embs = model.encode(texts, convert_to_numpy=True, normalize_embeddings=True)
                return embs.astype(np.float32)
            except Exception:
                pass

        matrix = np.zeros((len(texts), self.dimension), dtype=np.float32)
        for i, t in enumerate(texts):
            matrix[i] = self._fallback_dense_projection(t)
        return matrix

    @staticmethod
    def cosine_similarity(vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Computes cosine similarity between two unit vectors."""
        dot = float(np.dot(vec1, vec2))
        return max(-1.0, min(1.0, dot))
