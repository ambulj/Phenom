"""Query intent schemas for Phenom Desktop Search (Milestone 54 Phase 4)."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from services.backend.schemas.deep_search import DocumentType, SearchFilter, SearchResultItem


class ParsedQueryIntent(BaseModel):
    """Structured search intent extracted from natural language query."""
    raw_query: str = Field(..., description="Original raw user query")
    cleaned_keywords: str = Field(..., description="Core keywords after operator stripping")
    expanded_terms: List[str] = Field(default_factory=list, description="Synonyms and related concept terms")
    doc_types: Optional[List[DocumentType]] = Field(default=None, description="Extracted document type filters")
    extensions: Optional[List[str]] = Field(default=None, description="Extracted file extension filters (e.g. ['py', 'md'])")
    path_pattern: Optional[str] = Field(default=None, description="Extracted path or directory filter")
    tags: Optional[List[str]] = Field(default=None, description="Extracted tag filters")
    min_mtime: Optional[float] = Field(default=None, description="Earliest timestamp constraint")
    max_mtime: Optional[float] = Field(default=None, description="Latest timestamp constraint")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Confidence of intent parser")
    explanation: str = Field(default="", description="Human-readable explanation of query plan")


class QueryPlanExplanation(BaseModel):
    """Detailed breakdown of how a natural language query is executed."""
    original_query: str = Field(..., description="Original query")
    intent: ParsedQueryIntent = Field(..., description="Parsed structured intent")
    applied_filter: SearchFilter = Field(..., description="Constructed SearchFilter")
    expanded_query_string: str = Field(..., description="Final query string passed to hybrid engine")
    total_results: int = Field(default=0, description="Total matching documents found")
    results: List[SearchResultItem] = Field(default_factory=list, description="Top ranked result items")
    execution_time_ms: float = Field(default=0.0, description="Total execution time in milliseconds")
