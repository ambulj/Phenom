"""
Phenom Sovereign Deep Search Core Tools (Milestone 54 Phase 1).
Requirements: SEARCH-01.1, SEARCH-01.2, SEARCH-01.3

Registers:
- query_desktop_search_index (Tier 0)
- inspect_search_index_metrics (Tier 0)
- add_documents_to_search_index (Tier 1)
"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.schemas.deep_search import (
    DocumentType,
    IndexableDocument,
    SearchFilter,
    SearchIndexStats,
    SearchQuery,
    SearchResultItem,
)
from services.backend.search.hybrid_search_core import get_hybrid_search_core


class QueryDesktopSearchIndexArgs(BaseModel):
    query: str = Field(..., min_length=1, description="Search query string")
    doc_types: Optional[List[str]] = Field(default=None, description="Optional document types to filter (CODE, NOTE, DOCUMENT, CONFIG, PHOTO)")
    path_pattern: Optional[str] = Field(default=None, description="Optional path pattern or substring")
    tags: Optional[List[str]] = Field(default=None, description="Optional tags filter")
    top_k: int = Field(default=20, ge=1, le=100, description="Max results")
    hybrid_alpha: float = Field(default=0.5, ge=0.0, le=1.0, description="1.0 = BM25 only, 0.0 = Vector only")


class InspectSearchIndexMetricsArgs(BaseModel):
    pass


class AddDocumentsToSearchIndexArgs(BaseModel):
    documents: List[Dict[str, Any]] = Field(..., description="List of document dicts matching IndexableDocument schema")


@registry.register(
    name="query_desktop_search_index",
    tier=0,
    description="Queries local in-memory hybrid search index (BM25 + dense vector RRF) with sub-50ms SLA.",
    args_schema=QueryDesktopSearchIndexArgs,
    preview_fn=lambda a: f"Query desktop search index: '{a.get('query', '')}'"
)
def query_desktop_search_index(
    query: str,
    doc_types: Optional[List[str]] = None,
    path_pattern: Optional[str] = None,
    tags: Optional[List[str]] = None,
    top_k: int = 20,
    hybrid_alpha: float = 0.5,
) -> Dict[str, Any]:
    """Execute hybrid search over local desktop index."""
    core = get_hybrid_search_core()

    parsed_doc_types: Optional[List[DocumentType]] = None
    if doc_types:
        parsed_doc_types = []
        for dt_str in doc_types:
            try:
                parsed_doc_types.append(DocumentType(dt_str.upper()))
            except ValueError:
                pass

    flt = None
    if parsed_doc_types or path_pattern or tags:
        flt = SearchFilter(
            doc_types=parsed_doc_types,
            path_pattern=path_pattern,
            tags=tags,
        )

    search_query = SearchQuery(
        raw_query=query,
        filter=flt,
        top_k=top_k,
        hybrid_alpha=hybrid_alpha,
    )

    results = core.search(search_query)
    return {
        "query": query,
        "total_results": len(results),
        "results": [r.model_dump() for r in results],
    }


@registry.register(
    name="inspect_search_index_metrics",
    tier=0,
    description="Returns diagnostic metrics and statistics for the in-memory hybrid search index.",
    args_schema=InspectSearchIndexMetricsArgs,
    preview_fn=lambda _: "Inspect local search index metrics"
)
def inspect_search_index_metrics() -> Dict[str, Any]:
    """Inspect in-memory search index stats."""
    core = get_hybrid_search_core()
    stats = core.get_stats()
    return stats.model_dump()


@registry.register(
    name="add_documents_to_search_index",
    tier=1,
    description="Adds or updates a batch of documents in the desktop search index.",
    args_schema=AddDocumentsToSearchIndexArgs,
    preview_fn=lambda a: f"Add {len(a.get('documents', []))} documents to local deep search index"
)
def add_documents_to_search_index(documents: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Add documents to index."""
    core = get_hybrid_search_core()
    parsed_docs: List[IndexableDocument] = []
    errors: List[str] = []

    for d in documents:
        try:
            parsed_docs.append(IndexableDocument(**d))
        except Exception as e:
            errors.append(f"Invalid doc '{d.get('doc_id', 'unknown')}': {str(e)}")

    added_count = core.add_documents_batch(parsed_docs)
    return {
        "success": len(errors) == 0,
        "added_count": added_count,
        "errors": errors,
        "total_documents": len(core.documents),
    }
