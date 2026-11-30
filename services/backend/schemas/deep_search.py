"""Deep Search schemas for Phenom Sovereign Desktop Search Engine (Milestone 54.0)."""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class DocumentType(str, Enum):
    """Categorized document types for desktop indexing."""
    CODE = "CODE"
    NOTE = "NOTE"
    DOCUMENT = "DOCUMENT"
    CONFIG = "CONFIG"
    PHOTO = "PHOTO"
    UNKNOWN = "UNKNOWN"


class IndexableDocument(BaseModel):
    """Represents a document indexed by the deep search engine."""
    doc_id: str = Field(..., description="Unique document ID (e.g. SHA256 or relative path hash)")
    path: str = Field(..., description="Absolute or normalized path to the file")
    title: str = Field(..., description="Display title or filename")
    content: str = Field(default="", description="Sanitized text content for indexing")
    doc_type: DocumentType = Field(default=DocumentType.UNKNOWN, description="Document type")
    mtime: float = Field(default=0.0, description="Filesystem modification timestamp")
    tags: List[str] = Field(default_factory=list, description="Associated tags or classifications")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Arbitrary file metadata")


class SearchFilter(BaseModel):
    """Filters applied to search queries."""
    doc_types: Optional[List[DocumentType]] = Field(default=None, description="Filter by document type")
    path_pattern: Optional[str] = Field(default=None, description="Substring or glob pattern to filter path")
    tags: Optional[List[str]] = Field(default=None, description="Required tags")
    min_mtime: Optional[float] = Field(default=None, description="Earliest modification timestamp")
    max_mtime: Optional[float] = Field(default=None, description="Latest modification timestamp")


class SearchQuery(BaseModel):
    """Input query parameters for hybrid search."""
    raw_query: str = Field(..., min_length=1, description="Raw user search query string")
    filter: Optional[SearchFilter] = Field(default=None, description="Optional facet filters")
    top_k: int = Field(default=20, ge=1, le=200, description="Maximum number of results to return")
    hybrid_alpha: float = Field(default=0.5, ge=0.0, le=1.0, description="Weight: 1.0 = 100% BM25, 0.0 = 100% vector")
    semantic_boost: float = Field(default=1.0, ge=0.1, le=5.0, description="Multiplier for semantic relevance")


class SearchResultItem(BaseModel):
    """Ranked search result item returned to callers or CyberHUD."""
    doc_id: str = Field(..., description="Unique document ID")
    path: str = Field(..., description="File path")
    title: str = Field(..., description="Document title")
    doc_type: DocumentType = Field(..., description="Document classification")
    score: float = Field(..., description="Unified RRF or hybrid relevance score")
    bm25_rank: Optional[int] = Field(default=None, description="Rank from BM25 lexical stage (1-indexed)")
    vector_rank: Optional[int] = Field(default=None, description="Rank from vector semantic stage (1-indexed)")
    snippet: str = Field(default="", description="Contextual snippet around best match")
    match_highlights: List[str] = Field(default_factory=list, description="Matched keywords or phrases")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Associated document metadata")


class SearchIndexStats(BaseModel):
    """Metrics and diagnostics for the in-memory search index."""
    total_documents: int = Field(default=0, description="Total indexed documents")
    bm25_vocab_size: int = Field(default=0, description="Number of unique terms in inverted index")
    vector_index_dimensions: int = Field(default=64, description="Dimensionality of dense vector index")
    memory_bytes_approx: int = Field(default=0, description="Approximate in-memory footprint in bytes")
    avg_query_latency_ms: float = Field(default=0.0, description="Average query latency in milliseconds")
    last_indexed_timestamp: Optional[float] = Field(default=None, description="Timestamp of last index update")


class IndexingStatus(BaseModel):
    """Crawler or indexer status."""
    is_indexing: bool = Field(default=False, description="Whether background indexing is active")
    indexed_count: int = Field(default=0, description="Count of indexed files in current pass")
    last_index_time: Optional[float] = Field(default=None, description="Timestamp of last indexing run")
    errors: List[str] = Field(default_factory=list, description="Errors encountered during indexing")
