"""
Phenom Multimodal Photo Search Tools (Milestone 54 Phase 3).
Requirements: SEARCH-03.1, SEARCH-03.2, SEARCH-03.3
Strictly enforces Rule 6: Read-only indexing & search only.

Registers:
- search_photos_multimodal (Tier 0)
- inspect_photo_index_stats (Tier 0)
- index_photo_file (Tier 1)
"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.search.multimodal_photo_indexer import get_multimodal_photo_indexer


class SearchPhotosMultimodalArgs(BaseModel):
    query: str = Field(..., min_length=1, description="Natural language visual query (e.g. 'sunset', 'screenshot', 'receipt', 'camera:Sony')")
    top_k: int = Field(default=20, ge=1, le=100, description="Max results")


class InspectPhotoIndexStatsArgs(BaseModel):
    pass


class IndexPhotoFileArgs(BaseModel):
    path: str = Field(..., description="Absolute path of the photo to index (read-only)")


@registry.register(
    name="search_photos_multimodal",
    tier=0,
    description="Searches local indexed photos using visual tags, scenes, color palettes, and EXIF metadata (Rule 6 compliant).",
    args_schema=SearchPhotosMultimodalArgs,
    preview_fn=lambda a: f"Search photos: '{a.get('query', '')}'"
)
def search_photos_multimodal(query: str, top_k: int = 20) -> Dict[str, Any]:
    """Search photos via multimodal indexer."""
    indexer = get_multimodal_photo_indexer()
    results = indexer.search_photos(query, top_k=top_k)
    return {
        "query": query,
        "total_results": len(results),
        "results": [r.model_dump() for r in results],
        "rule_6_guarantee": "Strict Rule 6 guarantee: Read-only inspection and search only; zero file mutations."
    }


@registry.register(
    name="inspect_photo_index_stats",
    tier=0,
    description="Inspects photo search index metrics, camera distributions, and verifies Rule 6 compliance.",
    args_schema=InspectPhotoIndexStatsArgs,
    preview_fn=lambda _: "Inspect photo search index stats"
)
def inspect_photo_index_stats() -> Dict[str, Any]:
    """Inspect photo index stats."""
    indexer = get_multimodal_photo_indexer()
    stats = indexer.get_stats()
    return stats.model_dump()


@registry.register(
    name="index_photo_file",
    tier=1,
    description="Performs read-only visual and EXIF feature extraction and indexes a photo (Rule 6 compliant).",
    args_schema=IndexPhotoFileArgs,
    preview_fn=lambda a: f"Index photo (read-only): {a.get('path', '')}"
)
def index_photo_file(path: str) -> Dict[str, Any]:
    """Index single photo in read-only mode."""
    indexer = get_multimodal_photo_indexer()
    meta = indexer.index_photo(path)
    if not meta:
        return {
            "success": False,
            "error": f"Failed reading or decoding photo at '{path}' (read-only mode preserved)",
        }
    return {
        "success": True,
        "metadata": meta.model_dump(),
        "rule_6_verified": indexer.is_rule_6_compliant,
    }
