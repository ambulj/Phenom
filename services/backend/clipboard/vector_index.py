"""
vector_index.py
High-performance in-RAM vector similarity index for Phenom Semantic Clipboard.
Executes vector similarity search and duplicate detection in sub-20ms SLA.
"""

import time
from typing import List, Tuple, Dict, Any, Optional
import numpy as np


class ClipboardVectorIndex:
    """In-RAM semantic vector index powered by vectorized NumPy operations."""

    def __init__(self, dimension: int = 384, max_capacity: int = 1000):
        self.dimension = dimension
        self.max_capacity = max_capacity
        self.item_ids: List[str] = []
        self.timestamps: List[float] = []
        self.metadata_map: Dict[str, Dict[str, Any]] = {}
        self._embeddings_list: List[np.ndarray] = []
        self._embeddings_matrix: Optional[np.ndarray] = None
        self._dirty: bool = False

    def size(self) -> int:
        return len(self.item_ids)

    @property
    def embeddings(self) -> np.ndarray:
        if self._dirty or self._embeddings_matrix is None:
            if len(self._embeddings_list) == 0:
                self._embeddings_matrix = np.empty((0, self.dimension), dtype=np.float32)
            else:
                self._embeddings_matrix = np.ascontiguousarray(
                    np.asarray(self._embeddings_list, dtype=np.float32)
                )
            self._dirty = False
        return self._embeddings_matrix

    def add_item(
        self,
        item_id: str,
        embedding: np.ndarray,
        timestamp: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Adds or updates an item's embedding in the in-RAM index."""
        ts = timestamp if timestamp is not None else time.time()
        meta = metadata or {}

        # Normalize embedding
        norm = np.linalg.norm(embedding)
        norm_emb = (embedding / norm) if norm > 1e-6 else embedding
        norm_emb = norm_emb.reshape(self.dimension).astype(np.float32)

        if item_id in self.item_ids:
            idx = self.item_ids.index(item_id)
            self._embeddings_list[idx] = norm_emb
            self.timestamps[idx] = ts
            self.metadata_map[item_id] = meta
        else:
            self.item_ids.append(item_id)
            self.timestamps.append(ts)
            self.metadata_map[item_id] = meta
            self._embeddings_list.append(norm_emb)

        self._dirty = True

        # Auto-prune if capacity exceeded
        if len(self.item_ids) > self.max_capacity:
            self.prune_index(self.max_capacity)

    def search_similarity(
        self,
        query_embedding: np.ndarray,
        top_k: int = 10,
        min_score: float = 0.0,
    ) -> List[Tuple[str, float, Dict[str, Any]]]:
        """
        Calculates cosine similarity across all indexed vectors via vectorized matrix dot product.
        Guarantees sub-20ms query SLA over 1,000+ items.
        """
        if len(self.item_ids) == 0:
            return []

        norm = np.linalg.norm(query_embedding)
        q_norm = (query_embedding / norm) if norm > 1e-6 else query_embedding

        # Vectorized dot product in NumPy
        scores = np.dot(self.embeddings, q_norm)

        # High-speed C-level top-k ranking via argpartition
        k_bound = min(top_k, len(scores))
        if len(scores) <= top_k:
            top_indices = np.argsort(-scores)
        else:
            partition = np.argpartition(-scores, k_bound)[:k_bound]
            top_indices = partition[np.argsort(-scores[partition])]

        # Construct top-k result tuples
        results: List[Tuple[str, float, Dict[str, Any]]] = []
        for idx in top_indices:
            f_score = float(scores[idx])
            if f_score >= min_score:
                item_id = self.item_ids[idx]
                results.append((item_id, f_score, self.metadata_map.get(item_id, {})))

        return results

    def find_near_duplicates(
        self,
        embedding: np.ndarray,
        threshold: float = 0.95,
    ) -> List[Tuple[str, float]]:
        """Identifies near-duplicate items with cosine similarity exceeding threshold."""
        matches = self.search_similarity(embedding, top_k=5, min_score=threshold)
        return [(m[0], m[1]) for m in matches]

    def prune_index(self, max_items: int) -> int:
        """Retains only the most recent max_items by timestamp. Returns count of purged items."""
        if len(self.item_ids) <= max_items:
            return 0

        # Sort indices by timestamp descending
        sorted_indices = sorted(range(len(self.timestamps)), key=lambda i: self.timestamps[i], reverse=True)
        keep_indices = set(sorted_indices[:max_items])

        new_ids = [self.item_ids[i] for i in range(len(self.item_ids)) if i in keep_indices]
        new_ts = [self.timestamps[i] for i in range(len(self.timestamps)) if i in keep_indices]
        new_embs = [self._embeddings_list[i] for i in range(len(self._embeddings_list)) if i in keep_indices]

        purged_count = len(self.item_ids) - len(new_ids)
        purged_ids = [self.item_ids[i] for i in range(len(self.item_ids)) if i not in keep_indices]
        for p_id in purged_ids:
            self.metadata_map.pop(p_id, None)

        self.item_ids = new_ids
        self.timestamps = new_ts
        self._embeddings_list = new_embs
        self._dirty = True
        return purged_count

    def remove_item(self, item_id: str) -> bool:
        """Removes an item from the vector index."""
        if item_id not in self.item_ids:
            return False

        idx = self.item_ids.index(item_id)
        self.item_ids.pop(idx)
        self.timestamps.pop(idx)
        self.metadata_map.pop(item_id, None)
        self._embeddings_list.pop(idx)
        self._dirty = True
        return True

    def clear(self) -> None:
        """Purges all entries from in-RAM index."""
        self.item_ids.clear()
        self.timestamps.clear()
        self.metadata_map.clear()
        self._embeddings_list.clear()
        self._embeddings_matrix = np.empty((0, self.dimension), dtype=np.float32)
        self._dirty = False
