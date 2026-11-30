"""
clipboard_tools.py
Autonomous ReAct Goal tools for querying, searching, and recommending clipboard items.
Registered as Tier 0 informational tools in the Safety Registry.
"""

from __future__ import annotations

import time
import logging
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log
from services.backend.schemas.clipboard_schemas import ClipboardFormat
from services.backend.clipboard.clipboard_sentinel import ClipboardSentinel
from services.backend.clipboard.clipboard_storage import ClipboardStorage
from services.backend.clipboard.paste_recommender import PasteRecommender
from services.backend.clipboard.semantic_embedder import SemanticEmbedder
from services.backend.clipboard.vector_index import ClipboardVectorIndex

logger = logging.getLogger(__name__)

# Module-level singletons for tools
_storage = ClipboardStorage()
_sentinel = ClipboardSentinel(storage=_storage)
_embedder = SemanticEmbedder()
_vector_index = ClipboardVectorIndex()
_recommender = PasteRecommender(sentinel=_sentinel)


def get_shared_sentinel() -> ClipboardSentinel:
    return _sentinel


def get_shared_storage() -> ClipboardStorage:
    return _storage


def get_shared_vector_index() -> ClipboardVectorIndex:
    return _vector_index


def get_shared_recommender() -> PasteRecommender:
    return _recommender


class SearchClipboardArgs(BaseModel):
    """Arguments for searching clipboard history."""
    query: str = Field(description="Search term or semantic query")
    limit: int = Field(default=10, ge=1, le=50, description="Maximum items to return")
    format_filter: Optional[str] = Field(default=None, description="Optional format: 'text', 'code', 'url', 'table', 'file_path'")


class GetRecentClipsArgs(BaseModel):
    """Arguments for fetching recent clipboard items."""
    limit: int = Field(default=10, ge=1, le=50, description="Number of recent clips to fetch")
    format_filter: Optional[str] = Field(default=None, description="Optional format: 'text', 'code', 'url', 'table', 'file_path'")


class RecommendPasteArgs(BaseModel):
    """Arguments for predicting the most contextually relevant paste candidate."""
    active_app: Optional[str] = Field(default=None, description="Current foreground process name (e.g. 'code.exe', 'chrome.exe')")
    window_title: Optional[str] = Field(default=None, description="Active window title")


def _preview_search_clipboard(args: Dict[str, Any]) -> str:
    query = args.get("query", "")
    return f"Search clipboard history for '{query}'"


def _preview_get_recent_clips(args: Dict[str, Any]) -> str:
    limit = args.get("limit", 10)
    fmt = args.get("format_filter")
    fmt_str = f" of format '{fmt}'" if fmt else ""
    return f"Retrieve {limit} recent clipboard items{fmt_str}"


def _preview_recommend_paste(args: Dict[str, Any]) -> str:
    app = args.get("active_app", "current active application")
    return f"Predict optimal clipboard paste item for {app}"


@registry.register(
    name="search_clipboard_history",
    tier=0,
    description="Searches clipboard history by keyword or semantic query across past copied text, code, URLs, and tables.",
    args_schema=SearchClipboardArgs,
    preview_fn=_preview_search_clipboard,
)
async def search_clipboard_history(
    query: str,
    limit: int = 10,
    format_filter: Optional[str] = None,
) -> Dict[str, Any]:
    """Searches clipboard history using hybrid text and vector similarity."""
    t_start = time.perf_counter()

    if guardian.is_halted:
        action_log.log_action(
            tool="search_clipboard_history",
            tier=0,
            args={"query": query, "error": "Guardian kill switch is active"},
            decision="denied",
            result_status="FAILED",
            source="tool",
        )
        return {"status": "halted", "error": "GUARDIAN_HALTED", "results": []}

    fmt = None
    if format_filter:
        try:
            fmt = ClipboardFormat(format_filter.strip().lower())
        except Exception:
            pass

    # 1. Text search in SQLite
    matches = _storage.search_items_text(query, limit=limit)
    if fmt:
        matches = [m for m in matches if m.raw_format == fmt]

    # 2. Vector search if available
    q_vec = _embedder.embed_text(query)
    vec_results = _vector_index.search_similarity(q_vec, top_k=limit, min_score=0.40)
    seen_ids = {m.item_id for m in matches}
    for item_id, score, _ in vec_results:
        if item_id not in seen_ids:
            item = _storage.get_item(item_id)
            if item and (not fmt or item.raw_format == fmt):
                matches.append(item)
                seen_ids.add(item_id)
        if len(matches) >= limit:
            break

    duration_ms = (time.perf_counter() - t_start) * 1000.0
    action_log.log_action(
        tool="search_clipboard_history",
        tier=0,
        args={"query": query, "results_count": len(matches), "duration_ms": duration_ms},
        decision="approved",
        result_status="SUCCESS",
        source="tool",
    )

    return {
        "status": "success",
        "query": query,
        "count": len(matches),
        "results": [m.model_dump() for m in matches[:limit]],
        "duration_ms": duration_ms,
    }


@registry.register(
    name="get_recent_clips",
    tier=0,
    description="Retrieves the most recent clipboard history entries with format metadata.",
    args_schema=GetRecentClipsArgs,
    preview_fn=_preview_get_recent_clips,
)
async def get_recent_clips(
    limit: int = 10,
    format_filter: Optional[str] = None,
) -> Dict[str, Any]:
    """Retrieves recent clips from RAM buffer and storage."""
    t_start = time.perf_counter()

    if guardian.is_halted:
        return {"status": "halted", "error": "GUARDIAN_HALTED", "items": []}

    fmt = None
    if format_filter:
        try:
            fmt = ClipboardFormat(format_filter.strip().lower())
        except Exception:
            pass

    clips = _storage.list_items(limit=limit, format_filter=fmt)
    duration_ms = (time.perf_counter() - t_start) * 1000.0

    return {
        "status": "success",
        "count": len(clips),
        "items": [c.model_dump() for c in clips],
        "duration_ms": duration_ms,
    }


@registry.register(
    name="recommend_clipboard_paste",
    tier=0,
    description="Predicts and recommends the top clipboard item for the current active application context.",
    args_schema=RecommendPasteArgs,
    preview_fn=_preview_recommend_paste,
)
async def recommend_clipboard_paste(
    active_app: Optional[str] = None,
    window_title: Optional[str] = None,
) -> Dict[str, Any]:
    """Predicts optimal clipboard snippet based on application affinity."""
    t_start = time.perf_counter()

    if guardian.is_halted:
        return {"status": "halted", "error": "GUARDIAN_HALTED", "recommendation": None}

    rec = _recommender.recommend_top(active_app=active_app, window_title=window_title)
    duration_ms = (time.perf_counter() - t_start) * 1000.0

    if rec:
        item, score = rec
        return {
            "status": "success",
            "has_recommendation": True,
            "confidence_score": score,
            "recommended_item": item.model_dump(),
            "duration_ms": duration_ms,
        }

    return {
        "status": "success",
        "has_recommendation": False,
        "confidence_score": 0.0,
        "recommended_item": None,
        "duration_ms": duration_ms,
    }


# ---------------- LEGACY INTEROP CLIPBOARD TOOLS (Phase 57-01) ----------------

from services.backend.schemas.context_interop import (
    ClipboardContentType,
    ClipboardHistoryResult,
)
from services.backend.interop.clipboard_history_manager import ClipboardHistoryManager


class GetClipboardHistoryArgs(BaseModel):
    limit: int = Field(default=20, ge=1, le=100, description="Maximum number of items to retrieve")
    content_type: Optional[str] = Field(default=None, description="Optional type filter (TEXT, CODE, JSON, CSV, MARKDOWN, URL)")
    search_query: Optional[str] = Field(default=None, description="Substring search query")


def preview_get_clipboard_history(args: Dict[str, Any]) -> str:
    limit = args.get("limit", 20)
    ctype = f" (type={args.get('content_type')})" if args.get("content_type") else ""
    return f"[Tier 0] Query Clipboard History: Retrieve up to {limit} encrypted items{ctype}"


@registry.register(
    name="get_clipboard_history",
    tier=0,
    description="Query encrypted local clipboard history with content type filtering and credential redaction",
    args_schema=GetClipboardHistoryArgs,
    preview_fn=preview_get_clipboard_history,
)
async def get_clipboard_history(
    limit: int = 20,
    content_type: Optional[str] = None,
    search_query: Optional[str] = None,
) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    manager = ClipboardHistoryManager.get_instance()
    parsed_type = None
    if content_type:
        try:
            parsed_type = ClipboardContentType(content_type.upper())
        except Exception:
            parsed_type = None

    items = manager.get_history(limit=limit, content_type=parsed_type, search_query=search_query)
    active_clip = manager.get_active_clipboard()
    preview_snippet = active_clip[:60] + "..." if len(active_clip) > 60 else active_clip

    result = ClipboardHistoryResult(
        items=items,
        total_count=len(items),
        active_clipboard_preview=preview_snippet,
    )

    return {
        "status": "success",
        "result": result.model_dump(),
    }


class SetSystemClipboardArgs(BaseModel):
    text: str = Field(min_length=1, description="Text string to copy to the Windows system clipboard")


def preview_set_system_clipboard(args: Dict[str, Any]) -> str:
    count = len(args.get("text", ""))
    return f"[Tier 1] Set System Clipboard: Copy {count} characters to Windows clipboard"


@registry.register(
    name="set_system_clipboard",
    tier=1,
    description="Copy text to the Windows system clipboard with encrypted history recording and credential check",
    args_schema=SetSystemClipboardArgs,
    preview_fn=preview_set_system_clipboard,
)
async def set_system_clipboard(text: str) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    manager = ClipboardHistoryManager.get_instance()
    manager.set_system_clipboard(text)

    return {
        "status": "success",
        "characters_copied": len(text),
    }


class ClearClipboardHistoryArgs(BaseModel):
    pass


def preview_clear_clipboard_history(args: Dict[str, Any]) -> str:
    return "[Tier 1] Clear Clipboard History: Permanently purge all encrypted clipboard records from memory database"


@registry.register(
    name="clear_clipboard_history",
    tier=1,
    description="Securely delete all stored clipboard history records from the encrypted SQLCipher database",
    args_schema=ClearClipboardHistoryArgs,
    preview_fn=preview_clear_clipboard_history,
)
async def clear_clipboard_history() -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    manager = ClipboardHistoryManager.get_instance()
    deleted_count = manager.clear_history()

    return {
        "status": "success",
        "deleted_count": deleted_count,
    }

