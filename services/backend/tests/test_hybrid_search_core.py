"""Unit tests and sub-50ms SLA benchmark for Sovereign Hybrid Search Core (Phase 54-01)."""

import time
import pytest

from services.backend.safety.registry import registry
from services.backend.schemas.deep_search import (
    DocumentType,
    IndexableDocument,
    SearchFilter,
    SearchQuery,
)
from services.backend.search.hybrid_search_core import (
    HybridSearchCore,
    compute_dense_embedding,
    cosine_similarity,
    tokenize_text,
)
import services.backend.tools.deep_search_core_tools as search_tools


@pytest.fixture
def clean_search_core():
    """Provides a fresh HybridSearchCore instance for isolated testing."""
    core = HybridSearchCore(vector_dim=64, rrf_k=60)
    yield core
    core.clear()


def test_tokenizer_and_vector_embeddings():
    """Verify text tokenization and unit vector embedding generation."""
    text = "Phenom is an autonomous Windows 11 desktop assistant with Jarvis persona!"
    tokens = tokenize_text(text)
    assert "phenom" in tokens
    assert "autonomous" in tokens
    assert "windows" in tokens
    assert "is" not in tokens  # Stop word removed

    vec1 = compute_dense_embedding("machine learning neural network", dim=64)
    vec2 = compute_dense_embedding("deep learning neural network", dim=64)
    vec3 = compute_dense_embedding("baking chocolate chip cookies recipe", dim=64)

    assert len(vec1) == 64
    sim_similar = cosine_similarity(vec1, vec2)
    sim_dissimilar = cosine_similarity(vec1, vec3)
    assert sim_similar > sim_dissimilar


def test_bm25_lexical_scoring(clean_search_core: HybridSearchCore):
    """Test BM25 keyword matching and ranking accuracy."""
    docs = [
        IndexableDocument(
            doc_id="doc_1",
            path="vault/quantum_computing.md",
            title="Quantum Computing Primer",
            content="Qubits and superposition allow quantum computers to solve Shor algorithm.",
            doc_type=DocumentType.NOTE,
        ),
        IndexableDocument(
            doc_id="doc_2",
            path="services/backend/neural.py",
            title="Neural Audio Engine",
            content="Local Whisper transcription and streaming voice synthesizer for Phenom.",
            doc_type=DocumentType.CODE,
        ),
        IndexableDocument(
            doc_id="doc_3",
            path="docs/recipes.txt",
            title="Sourdough Bread",
            content="Flour water salt and sourdough starter fermented overnight.",
            doc_type=DocumentType.DOCUMENT,
        ),
    ]
    clean_search_core.add_documents_batch(docs)

    # BM25-heavy query (alpha = 1.0)
    query = SearchQuery(raw_query="quantum qubits superposition", hybrid_alpha=1.0)
    results = clean_search_core.search(query)

    assert len(results) > 0
    assert results[0].doc_id == "doc_1"
    assert results[0].bm25_rank == 1
    assert "qubits" in results[0].match_highlights or "quantum" in results[0].match_highlights


def test_hybrid_rrf_blending(clean_search_core: HybridSearchCore):
    """Test that Reciprocal Rank Fusion merges BM25 and vector results correctly."""
    docs = [
        IndexableDocument(
            doc_id="doc_exact",
            path="src/router.py",
            title="Network Routing Engine",
            content="Packet routing and gateway proxy configuration.",
            doc_type=DocumentType.CODE,
        ),
        IndexableDocument(
            doc_id="doc_semantic",
            path="notes/telecom.md",
            title="Data Communication Protocols",
            content="Transmission pipelines switching fabrics and transport layer architectures.",
            doc_type=DocumentType.NOTE,
        ),
    ]
    clean_search_core.add_documents_batch(docs)

    # Hybrid alpha = 0.5
    query = SearchQuery(raw_query="packet routing transmission", hybrid_alpha=0.5, top_k=5)
    results = clean_search_core.search(query)

    assert len(results) >= 2
    doc_ids = [r.doc_id for r in results]
    assert "doc_exact" in doc_ids
    assert "doc_semantic" in doc_ids


def test_filter_enforcement(clean_search_core: HybridSearchCore):
    """Test filtering by doc_type, path substring, and tags."""
    docs = [
        IndexableDocument(
            doc_id="code_1",
            path="services/backend/guardian.py",
            title="Guardian Kill Switch",
            content="Emergency halt sub-25ms SLA execution.",
            doc_type=DocumentType.CODE,
            tags=["safety", "sla"],
            mtime=1000.0,
        ),
        IndexableDocument(
            doc_id="note_1",
            path="vault/safety_notes.md",
            title="Safety Protocol Overview",
            content="Detailed notes on Guardian sub-25ms SLA execution.",
            doc_type=DocumentType.NOTE,
            tags=["safety", "documentation"],
            mtime=2000.0,
        ),
        IndexableDocument(
            doc_id="doc_other",
            path="docs/architecture.docx",
            title="Phenom Architecture",
            content="System architecture overview.",
            doc_type=DocumentType.DOCUMENT,
            tags=["architecture"],
            mtime=3000.0,
        ),
    ]
    clean_search_core.add_documents_batch(docs)

    # Filter for CODE only
    flt_code = SearchFilter(doc_types=[DocumentType.CODE])
    results_code = clean_search_core.search(SearchQuery(raw_query="guardian safety", filter=flt_code))
    assert len(results_code) == 1
    assert results_code[0].doc_id == "code_1"

    # Filter by path pattern
    flt_vault = SearchFilter(path_pattern="vault/")
    results_vault = clean_search_core.search(SearchQuery(raw_query="guardian safety", filter=flt_vault))
    assert len(results_vault) == 1
    assert results_vault[0].doc_id == "note_1"

    # Filter by tag
    flt_tag = SearchFilter(tags=["documentation"])
    results_tag = clean_search_core.search(SearchQuery(raw_query="safety", filter=flt_tag))
    assert len(results_tag) == 1
    assert results_tag[0].doc_id == "note_1"


def test_snippet_extraction_and_highlights(clean_search_core: HybridSearchCore):
    """Test snippet generation with context windows and highlights."""
    long_content = (
        "Alpha beta gamma delta. Here is some preliminary introductory context. "
        "The critical vulnerability was discovered in the consensus validation algorithm "
        "when multiple concurrent peers submitted conflicting ballots simultaneously. "
        "Omega theta epsilon zeta."
    )
    doc = IndexableDocument(
        doc_id="sec_report",
        path="reports/security_audit.md",
        title="Security Audit Finding",
        content=long_content,
        doc_type=DocumentType.NOTE,
    )
    clean_search_core.add_document(doc)

    results = clean_search_core.search(SearchQuery(raw_query="consensus validation algorithm"))
    assert len(results) == 1
    res = results[0]
    assert "consensus" in res.snippet.lower()
    assert "vulnerability" in res.snippet.lower() or "validation" in res.snippet.lower()
    assert len(res.match_highlights) > 0


def test_sub_50ms_query_latency_sla_benchmark(clean_search_core: HybridSearchCore):
    """
    Benchmark hybrid search over 1,000 synthetic documents across 100 queries.
    Asserts both Mean and Max query latencies satisfy the < 50.0 ms hard SLA.
    """
    # 1. Populate 1,000 synthetic documents
    docs: list[IndexableDocument] = []
    topics = ["kernel", "graphics", "audio", "database", "network", "compiler", "security", "memory", "async", "parser"]
    for i in range(1000):
        t1 = topics[i % len(topics)]
        t2 = topics[(i * 3) % len(topics)]
        docs.append(
            IndexableDocument(
                doc_id=f"synth_{i}",
                path=f"workspace/{t1}/module_{i}.py",
                title=f"Module {i} ({t1.capitalize()} {t2.capitalize()})",
                content=f"High performance {t1} driver optimizing {t2} throughput and reducing cache misses.",
                doc_type=DocumentType.CODE if i % 2 == 0 else DocumentType.NOTE,
                tags=[t1, t2],
                mtime=1700000000.0 + i,
            )
        )
    clean_search_core.add_documents_batch(docs)
    assert clean_search_core.get_stats().total_documents == 1000

    # 2. Benchmark 100 queries
    query_terms = [
        "kernel graphics driver",
        "audio buffer latency",
        "database query optimization",
        "network socket transmission",
        "compiler AST transformation",
        "security kill switch",
        "memory allocation profiling",
        "async event loop",
        "parser tokenization grammar",
        "cache misses throughput",
    ]

    latencies_ms: list[float] = []
    for i in range(100):
        q_str = query_terms[i % len(query_terms)]
        t0 = time.perf_counter()
        res = clean_search_core.search(SearchQuery(raw_query=q_str, top_k=20, hybrid_alpha=0.5))
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(elapsed_ms)
        assert len(res) > 0

    mean_latency = sum(latencies_ms) / len(latencies_ms)
    max_latency = max(latencies_ms)
    sorted_lats = sorted(latencies_ms)
    p99_latency = sorted_lats[int(len(sorted_lats) * 0.99)]

    print(f"\n[Hybrid Search SLA Benchmark] Mean: {mean_latency:.3f}ms, P99: {p99_latency:.3f}ms, Max: {max_latency:.3f}ms")
    assert mean_latency < 25.0, f"Mean latency {mean_latency:.3f}ms exceeded 25ms threshold"
    assert max_latency < 50.0, f"Max latency {max_latency:.3f}ms exceeded 50.0ms SLA"


def test_registered_deep_search_core_tools():
    """Verify registration and Tier levels of Phase 54-01 tools."""
    tool_query = registry.get("query_desktop_search_index")
    tool_inspect = registry.get("inspect_search_index_metrics")
    tool_add = registry.get("add_documents_to_search_index")

    assert tool_query is not None
    assert tool_query.tier == 0

    assert tool_inspect is not None
    assert tool_inspect.tier == 0

    assert tool_add is not None
    assert tool_add.tier == 1

    # Test invoking tool functions directly
    add_res = tool_add.handler_fn(
        documents=[
            {
                "doc_id": "test_tool_doc",
                "path": "test/path.md",
                "title": "Tool Test Document",
                "content": "Verifying tool integration in Phenom safety registry.",
                "doc_type": "NOTE",
            }
        ]
    )
    assert add_res["success"] is True
    assert add_res["added_count"] == 1

    query_res = tool_query.handler_fn(query="safety registry integration")
    assert query_res["total_results"] >= 1
    assert query_res["results"][0]["doc_id"] == "test_tool_doc"

    stats_res = tool_inspect.handler_fn()
    assert stats_res["total_documents"] >= 1
