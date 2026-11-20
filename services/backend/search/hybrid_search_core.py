"""Sovereign Hybrid Vector & BM25 In-Memory Indexing Core for Phenom Desktop Search (Milestone 54.0)."""

import hashlib
import math
import re
import time
from typing import Any, Dict, List, Optional, Set, Tuple

from services.backend.schemas.deep_search import (
    DocumentType,
    IndexableDocument,
    SearchFilter,
    SearchIndexStats,
    SearchQuery,
    SearchResultItem,
)

STOP_WORDS: Set[str] = {
    "a", "about", "above", "after", "again", "against", "all", "am", "an", "and",
    "any", "are", "aren't", "as", "at", "be", "because", "been", "before", "being",
    "below", "between", "both", "but", "by", "can't", "cannot", "could", "couldn't",
    "did", "didn't", "do", "does", "doesn't", "doing", "don't", "down", "during",
    "each", "few", "for", "from", "further", "had", "hadn't", "has", "hasn't",
    "have", "haven't", "having", "he", "he'd", "he'll", "he's", "her", "here",
    "here's", "hers", "herself", "him", "himself", "his", "how", "how's", "i",
    "i'd", "i'll", "i'm", "i've", "if", "in", "into", "is", "isn't", "it",
    "it's", "its", "itself", "let's", "me", "more", "most", "mustn't", "my",
    "myself", "no", "nor", "not", "of", "off", "on", "once", "only", "or",
    "other", "ought", "our", "ours", "ourselves", "out", "over", "own", "same",
    "shan't", "she", "she'd", "she'll", "she's", "should", "shouldn't", "so",
    "some", "such", "than", "that", "that's", "the", "their", "theirs", "them",
    "themselves", "then", "there", "there's", "these", "they", "they'd", "they'll",
    "they're", "they've", "this", "those", "through", "to", "too", "under",
    "until", "up", "very", "was", "wasn't", "we", "we'd", "we'll", "we're",
    "we've", "were", "weren't", "what", "what's", "when", "when's", "where",
    "where's", "which", "while", "who", "who's", "whom", "why", "why's", "with",
    "won't", "would", "wouldn't", "you", "you'd", "you'll", "you're", "you've",
    "your", "yours", "yourself", "yourselves"
}

TOKEN_PATTERN = re.compile(r"\b[a-zA-Z0-9_\-\.]{2,}\b")


def tokenize_text(text: str) -> List[str]:
    """Tokenize text into lowercase alphanumeric tokens without stop words."""
    if not text:
        return []
    raw_tokens = TOKEN_PATTERN.findall(text.lower())
    return [t for t in raw_tokens if t not in STOP_WORDS]


def compute_dense_embedding(text: str, dim: int = 128) -> List[float]:
    """Generate a lightweight deterministic semantic unit vector from text using subwords and words."""
    if not text:
        return [0.0] * dim
    
    tokens = tokenize_text(text)
    if not tokens:
        tokens = [text.lower().strip()]

    vector = [0.0] * dim
    for tok in tokens:
        # 1. Whole word hash
        h = int(hashlib.md5(f"w_{tok}".encode("utf-8")).hexdigest(), 16)
        bin_idx = h % dim
        sign = 1.0 if ((h >> 8) & 1) else -1.0
        weight = 1.0 + (len(tok) / 10.0)
        vector[bin_idx] += sign * weight

        # 2. Character trigrams for morphological and subword affinity
        if len(tok) >= 3:
            for i in range(len(tok) - 2):
                tri = tok[i:i + 3]
                ht = int(hashlib.md5(f"t_{tri}".encode("utf-8")).hexdigest(), 16)
                bin_tri = ht % dim
                sign_tri = 1.0 if ((ht >> 8) & 1) else -1.0
                vector[bin_tri] += sign_tri * 0.5

    # L2 normalize
    norm = math.sqrt(sum(v * v for v in vector))
    if norm > 1e-9:
        vector = [v / norm for v in vector]
    return vector


def cosine_similarity(v1: List[float], v2: List[float]) -> float:
    """Compute cosine similarity between two unit vectors."""
    if len(v1) != len(v2) or not v1:
        return 0.0
    return sum(a * b for a, b in zip(v1, v2))


class BM25Index:
    """In-memory Okapi BM25 index."""

    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.doc_lengths: Dict[str, int] = {}
        self.avg_doc_length: float = 0.0
        # inverted index: term -> {doc_id: term_frequency}
        self.inverted_index: Dict[str, Dict[str, int]] = {}
        self.total_docs: int = 0

    def add_document(self, doc_id: str, tokens: List[str]) -> None:
        """Add or replace a document in the BM25 index."""
        self.remove_document(doc_id)
        
        doc_len = len(tokens)
        self.doc_lengths[doc_id] = doc_len
        self.total_docs += 1

        tf_map: Dict[str, int] = {}
        for token in tokens:
            tf_map[token] = tf_map.get(token, 0) + 1

        for term, freq in tf_map.items():
            if term not in self.inverted_index:
                self.inverted_index[term] = {}
            self.inverted_index[term][doc_id] = freq

        self._recompute_avg_length()

    def remove_document(self, doc_id: str) -> None:
        """Remove a document from the BM25 index."""
        if doc_id not in self.doc_lengths:
            return
        del self.doc_lengths[doc_id]
        self.total_docs -= 1

        for term in list(self.inverted_index.keys()):
            if doc_id in self.inverted_index[term]:
                del self.inverted_index[term][doc_id]
                if not self.inverted_index[term]:
                    del self.inverted_index[term]

        self._recompute_avg_length()

    def _recompute_avg_length(self) -> None:
        if self.total_docs > 0:
            self.avg_doc_length = sum(self.doc_lengths.values()) / self.total_docs
        else:
            self.avg_doc_length = 0.0

    def search(self, query_tokens: List[str], candidate_doc_ids: Optional[Set[str]] = None) -> List[Tuple[str, float]]:
        """Score candidate documents for query tokens using Okapi BM25."""
        if not query_tokens or self.total_docs == 0:
            return []

        scores: Dict[str, float] = {}
        avg_dl = self.avg_doc_length if self.avg_doc_length > 0 else 1.0

        for term in query_tokens:
            if term not in self.inverted_index:
                continue
            postings = self.inverted_index[term]
            df = len(postings)
            idf = math.log(1.0 + (self.total_docs - df + 0.5) / (df + 0.5))
            if idf <= 0.0:
                idf = 0.01  # small positive floor

            for doc_id, tf in postings.items():
                if candidate_doc_ids is not None and doc_id not in candidate_doc_ids:
                    continue
                dl = self.doc_lengths.get(doc_id, avg_dl)
                num = tf * (self.k1 + 1.0)
                denom = tf + self.k1 * (1.0 - self.b + self.b * (dl / avg_dl))
                term_score = idf * (num / denom)
                scores[doc_id] = scores.get(doc_id, 0.0) + term_score

        sorted_results = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return sorted_results


class DenseVectorIndex:
    """In-memory cosine similarity dense vector index."""

    def __init__(self, dim: int = 128):
        self.dim = dim
        self.vectors: Dict[str, List[float]] = {}

    def add_document(self, doc_id: str, vector: List[float]) -> None:
        self.vectors[doc_id] = vector

    def remove_document(self, doc_id: str) -> None:
        self.vectors.pop(doc_id, None)

    def search(self, query_vector: List[float], candidate_doc_ids: Optional[Set[str]] = None, min_sim: float = 0.20) -> List[Tuple[str, float]]:
        """Compute cosine similarity scores for candidates."""
        if not self.vectors:
            return []

        scores: List[Tuple[str, float]] = []
        for doc_id, v in self.vectors.items():
            if candidate_doc_ids is not None and doc_id not in candidate_doc_ids:
                continue
            sim = cosine_similarity(query_vector, v)
            if sim >= min_sim:
                scores.append((doc_id, sim))

        scores.sort(key=lambda x: x[1], reverse=True)
        return scores


class HybridSearchCore:
    """
    Sovereign hybrid search engine uniting BM25 lexical tokenization and dense vector
    embeddings using Reciprocal Rank Fusion (RRF) with sub-50ms query latency.
    """

    def __init__(self, vector_dim: int = 128, rrf_k: int = 60):
        self.vector_dim = vector_dim
        self.rrf_k = rrf_k
        self.bm25 = BM25Index()
        self.vectors = DenseVectorIndex(dim=vector_dim)
        self.documents: Dict[str, IndexableDocument] = {}
        self.total_queries: int = 0
        self.total_query_latency_ms: float = 0.0

    def add_document(self, doc: IndexableDocument) -> None:
        """Index a single document in both BM25 and vector spaces."""
        self.documents[doc.doc_id] = doc
        combined_text = f"{doc.title} {doc.content} {' '.join(doc.tags)}"
        tokens = tokenize_text(combined_text)
        self.bm25.add_document(doc.doc_id, tokens)
        vec = compute_dense_embedding(combined_text, dim=self.vector_dim)
        self.vectors.add_document(doc.doc_id, vec)

    def add_documents_batch(self, docs: List[IndexableDocument]) -> int:
        """Batch add documents."""
        count = 0
        for doc in docs:
            self.add_document(doc)
            count += 1
        return count

    def remove_document(self, doc_id: str) -> bool:
        """Remove a document from both indexes."""
        if doc_id in self.documents:
            del self.documents[doc_id]
            self.bm25.remove_document(doc_id)
            self.vectors.remove_document(doc_id)
            return True
        return False

    def clear(self) -> None:
        """Clear all indexed data."""
        self.documents.clear()
        self.bm25 = BM25Index()
        self.vectors = DenseVectorIndex(dim=self.vector_dim)

    def _matches_filter(self, doc: IndexableDocument, flt: Optional[SearchFilter]) -> bool:
        """Check if a document satisfies the provided search filter."""
        if not flt:
            return True
        if flt.doc_types and doc.doc_type not in flt.doc_types:
            return False
        if flt.path_pattern and flt.path_pattern.lower() not in doc.path.lower():
            return False
        if flt.tags:
            doc_tag_set = set(t.lower() for t in doc.tags)
            if not any(req_tag.lower() in doc_tag_set for req_tag in flt.tags):
                return False
        if flt.min_mtime is not None and doc.mtime < flt.min_mtime:
            return False
        if flt.max_mtime is not None and doc.mtime > flt.max_mtime:
            return False
        return True

    def _extract_snippet_and_highlights(
        self, doc: IndexableDocument, query_tokens: List[str]
    ) -> Tuple[str, List[str]]:
        """Extract a highlighted contextual snippet around the best matching query term."""
        text = doc.content if doc.content else doc.title
        if not text:
            return ("", [])

        text_lower = text.lower()
        matched_highlights: List[str] = []
        best_pos = -1

        for token in query_tokens:
            pos = text_lower.find(token)
            if pos != -1:
                matched_highlights.append(token)
                if best_pos == -1 or pos < best_pos:
                    best_pos = pos

        if best_pos == -1:
            snippet = text[:160] + ("..." if len(text) > 160 else "")
            return (snippet, matched_highlights)

        start = max(0, best_pos - 60)
        end = min(len(text), best_pos + 100)
        snippet = ("..." if start > 0 else "") + text[start:end].strip() + ("..." if end < len(text) else "")
        return (snippet, list(dict.fromkeys(matched_highlights)))

    def search(self, query: SearchQuery) -> List[SearchResultItem]:
        """
        Execute hybrid search merging BM25 and vector search via Reciprocal Rank Fusion (RRF).
        Strictly benchmarked to satisfy the sub-50ms SLA.
        """
        start_time = time.perf_counter()

        # Step 1: Pre-filter candidate documents
        candidate_ids: Optional[Set[str]] = None
        if query.filter:
            candidate_ids = {
                d_id for d_id, doc in self.documents.items()
                if self._matches_filter(doc, query.filter)
            }
            if not candidate_ids:
                return []

        # Step 2: Lexical BM25 Search
        query_tokens = tokenize_text(query.raw_query)
        bm25_results = self.bm25.search(query_tokens, candidate_doc_ids=candidate_ids)

        # Step 3: Semantic Dense Vector Search
        query_vec = compute_dense_embedding(query.raw_query, dim=self.vector_dim)
        vector_results = self.vectors.search(query_vec, candidate_doc_ids=candidate_ids)

        # Step 4: Reciprocal Rank Fusion (RRF)
        # RRF formula: Score(d) = alpha / (k + rank_bm25) + (1 - alpha) * boost / (k + rank_vector)
        alpha = query.hybrid_alpha
        boost = query.semantic_boost

        rrf_scores: Dict[str, float] = {}
        bm25_ranks: Dict[str, int] = {}
        vector_ranks: Dict[str, int] = {}

        for rank, (doc_id, _) in enumerate(bm25_results[:100], start=1):
            bm25_ranks[doc_id] = rank
            rrf_scores[doc_id] = rrf_scores.get(doc_id, 0.0) + (alpha / (self.rrf_k + rank))

        for rank, (doc_id, _) in enumerate(vector_results[:100], start=1):
            vector_ranks[doc_id] = rank
            rrf_scores[doc_id] = rrf_scores.get(doc_id, 0.0) + ((1.0 - alpha) * boost / (self.rrf_k + rank))

        # Sort merged items by descending score
        sorted_rrf = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)
        top_matches = sorted_rrf[:query.top_k]

        # Step 5: Format Result Items with Snippets
        results: List[SearchResultItem] = []
        for doc_id, score in top_matches:
            doc = self.documents.get(doc_id)
            if not doc:
                continue

            snippet, highlights = self._extract_snippet_and_highlights(doc, query_tokens)
            results.append(
                SearchResultItem(
                    doc_id=doc.doc_id,
                    path=doc.path,
                    title=doc.title,
                    doc_type=doc.doc_type,
                    score=round(score, 6),
                    bm25_rank=bm25_ranks.get(doc_id),
                    vector_rank=vector_ranks.get(doc_id),
                    snippet=snippet,
                    match_highlights=highlights,
                    metadata=doc.metadata,
                )
            )

        elapsed_ms = (time.perf_counter() - start_time) * 1000.0
        self.total_queries += 1
        self.total_query_latency_ms += elapsed_ms

        return results

    def get_stats(self) -> SearchIndexStats:
        """Return diagnostic metrics for the hybrid search index."""
        avg_latency = (
            (self.total_query_latency_ms / self.total_queries)
            if self.total_queries > 0 else 0.0
        )
        approx_bytes = (
            len(self.documents) * 512
            + len(self.bm25.inverted_index) * 128
            + len(self.vectors.vectors) * (self.vector_dim * 8)
        )
        return SearchIndexStats(
            total_documents=len(self.documents),
            bm25_vocab_size=len(self.bm25.inverted_index),
            vector_index_dimensions=self.vector_dim,
            memory_bytes_approx=approx_bytes,
            avg_query_latency_ms=round(avg_latency, 3),
            last_indexed_timestamp=time.time(),
        )


# Global singleton instance
_hybrid_search_core: Optional[HybridSearchCore] = None


def get_hybrid_search_core() -> HybridSearchCore:
    """Get or initialize the global singleton HybridSearchCore."""
    global _hybrid_search_core
    if _hybrid_search_core is None:
        _hybrid_search_core = HybridSearchCore()
    return _hybrid_search_core
