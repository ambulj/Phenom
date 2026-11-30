"""
test_clipboard_embeddings.py
Unit tests for Phase 63-02: Neural Embedder & Semantic Vector Indexing Engine.
Verifies embedding generation, sub-20ms cosine similarity search, near-duplicate detection,
and capacity pruning.
"""

import time
import numpy as np
import pytest
from services.backend.clipboard.semantic_embedder import SemanticEmbedder
from services.backend.clipboard.vector_index import ClipboardVectorIndex


def test_semantic_embedder_dimension_and_normalization():
    embedder = SemanticEmbedder(dimension=384)
    text = "import numpy as np\nprint('Phenom Sovereign Clipboard')"
    vec = embedder.embed_text(text)

    assert isinstance(vec, np.ndarray)
    assert vec.shape == (384,)
    assert vec.dtype == np.float32

    # L2 norm should be ~1.0
    norm = np.linalg.norm(vec)
    assert abs(norm - 1.0) < 1e-4


def test_semantic_embedder_semantic_similarity_ranking():
    embedder = SemanticEmbedder(dimension=384)

    text_py1 = "def calculate_tax(income, rate): return income * rate"
    text_py2 = "def compute_tax_due(salary, tax_bracket): return salary * tax_bracket"
    text_unrelated = "The weather today in Tokyo is raining heavily."

    v1 = embedder.embed_text(text_py1)
    v2 = embedder.embed_text(text_py2)
    v_unrelated = embedder.embed_text(text_unrelated)

    sim_related = embedder.cosine_similarity(v1, v2)
    sim_unrelated = embedder.cosine_similarity(v1, v_unrelated)

    assert sim_related > sim_unrelated
    assert sim_related > 0.40


def test_vector_index_add_and_search_latency():
    embedder = SemanticEmbedder(dimension=384)
    index = ClipboardVectorIndex(dimension=384, max_capacity=2000)

    # Populate index with 1,000 synthetic items
    for i in range(1000):
        t = f"clipboard snippet number {i} with programming logic and variables"
        vec = embedder.embed_text(t)
        index.add_item(
            item_id=f"clip-{i}",
            embedding=vec,
            timestamp=1000.0 + i,
            metadata={"index": i},
        )

    assert index.size() == 1000

    # Ensure index matrix is prepared
    _ = index.embeddings

    # Benchmark search latency over 1,000 items
    query_text = "programming logic snippet number 500"
    q_vec = embedder.embed_text(query_text)

    t_start = time.perf_counter()
    results = index.search_similarity(q_vec, top_k=5, min_score=0.1)
    t_search_ms = (time.perf_counter() - t_start) * 1000.0

    assert len(results) > 0
    assert t_search_ms < 20.0, f"Search took {t_search_ms:.2f}ms (> 20ms SLA)"

    # Top result should be highly similar
    top_id, top_score, top_meta = results[0]
    assert top_score > 0.70
    assert "clip-" in top_id


def test_vector_index_near_duplicate_detection():
    embedder = SemanticEmbedder(dimension=384)
    index = ClipboardVectorIndex(dimension=384)

    original_text = "https://github.com/microsoft/fluentui/blob/master/README.md"
    vec_orig = embedder.embed_text(original_text)
    index.add_item("clip-orig", vec_orig, metadata={"url": original_text})

    # Near-duplicate text
    near_dup = "https://github.com/microsoft/fluentui/blob/master/README.md"
    vec_dup = embedder.embed_text(near_dup)

    dups = index.find_near_duplicates(vec_dup, threshold=0.95)
    assert len(dups) == 1
    assert dups[0][0] == "clip-orig"
    assert dups[0][1] >= 0.95

    # Completely different text
    diff_text = "Shopping list: Apples, Bananas, Milk, Coffee beans"
    vec_diff = embedder.embed_text(diff_text)
    no_dups = index.find_near_duplicates(vec_diff, threshold=0.95)
    assert len(no_dups) == 0


def test_vector_index_pruning_and_capacity_limit():
    index = ClipboardVectorIndex(dimension=64, max_capacity=5)

    for i in range(10):
        dummy_vec = np.random.randn(64).astype(np.float32)
        index.add_item(
            item_id=f"item-{i}",
            embedding=dummy_vec,
            timestamp=float(i * 10),
        )

    # Capacity should be capped at 5
    assert index.size() == 5
    # Retained items should be the latest (item-5 through item-9)
    assert "item-9" in index.item_ids
    assert "item-8" in index.item_ids
    assert "item-0" not in index.item_ids


def test_vector_index_remove_and_clear():
    index = ClipboardVectorIndex(dimension=32)
    v1 = np.ones(32, dtype=np.float32)
    v2 = np.zeros(32, dtype=np.float32)
    v2[0] = 1.0

    index.add_item("id-1", v1, timestamp=1.0)
    index.add_item("id-2", v2, timestamp=2.0)
    assert index.size() == 2

    assert index.remove_item("id-1") is True
    assert index.size() == 1
    assert "id-1" not in index.item_ids

    index.clear()
    assert index.size() == 0
