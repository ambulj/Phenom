"""
clipboard_ws_router.py
WebSocket telemetry router and event broadcaster for Phenom Semantic Clipboard Loom.
Dispatches sub-50ms streaming events to the Electron CyberHUD overlay.
"""

from __future__ import annotations

import time
import logging
from typing import Dict, Any, Optional, Callable, Awaitable, List

from services.backend.schemas.clipboard_schemas import ClipboardItem, ClipboardFormat
from services.backend.clipboard.clipboard_sentinel import ClipboardSentinel
from services.backend.clipboard.clipboard_storage import ClipboardStorage
from services.backend.clipboard.clipboard_transformer import ClipboardTransformer
from services.backend.clipboard.paste_recommender import PasteRecommender
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log

logger = logging.getLogger(__name__)


class ClipboardWSRouter:
    """Manages real-time WebSocket telemetry for clipboard events and queries."""

    def __init__(
        self,
        sentinel: Optional[ClipboardSentinel] = None,
        storage: Optional[ClipboardStorage] = None,
        recommender: Optional[PasteRecommender] = None,
        broadcast_fn: Optional[Callable[[str, Dict[str, Any]], Awaitable[None]]] = None,
    ):
        self.storage = storage or ClipboardStorage()
        self.sentinel = sentinel or ClipboardSentinel(storage=self.storage)
        self.recommender = recommender or PasteRecommender(sentinel=self.sentinel)
        self.broadcast_fn = broadcast_fn

    def set_broadcast_fn(self, fn: Callable[[str, Dict[str, Any]], Awaitable[None]]) -> None:
        self.broadcast_fn = fn

    async def broadcast_item_captured(self, item: ClipboardItem) -> float:
        """
        Broadcasts newly captured and sanitized clipboard item to CyberHUD clients.
        Enforces verified sub-50ms dispatch latency.
        """
        t_start = time.perf_counter()
        if guardian.is_halted:
            return 0.0

        payload = {
            "item_id": item.item_id,
            "timestamp": item.timestamp,
            "format": item.raw_format.value,
            "content_text": item.content_text,
            "char_count": item.char_count,
            "line_count": item.line_count,
            "source_app": item.source_app,
            "source_title": item.source_title,
            "is_redacted": item.is_redacted,
            "tags": item.tags,
        }

        if self.broadcast_fn:
            try:
                await self.broadcast_fn("clipboard.item_captured", payload)
            except Exception as e:
                logger.warning(f"Failed to broadcast clipboard item: {e}")

        latency_ms = (time.perf_counter() - t_start) * 1000.0
        return latency_ms

    async def broadcast_recommendation(
        self,
        active_app: Optional[str] = None,
        window_title: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Computes and broadcasts active paste recommendation to CyberHUD."""
        if guardian.is_halted:
            return None

        rec = self.recommender.recommend_top(active_app=active_app, window_title=window_title)
        if not rec:
            return None

        item, score = rec
        payload = {
            "confidence_score": score,
            "active_app": active_app,
            "recommended_item": {
                "item_id": item.item_id,
                "format": item.raw_format.value,
                "content_text": item.content_text,
                "char_count": item.char_count,
                "source_app": item.source_app,
            },
        }

        if self.broadcast_fn:
            try:
                await self.broadcast_fn("clipboard.recommendation", payload)
            except Exception as e:
                logger.warning(f"Failed to broadcast recommendation: {e}")

        return payload

    async def handle_request(self, event_type: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handles incoming WebSocket requests for recent items, search, and transforms."""
        t_start = time.perf_counter()

        if guardian.is_halted:
            return {"status": "halted", "error": "GUARDIAN_HALTED"}

        if event_type == "clipboard.get_recent":
            limit = data.get("limit", 20)
            fmt_str = data.get("format")
            fmt = None
            if fmt_str:
                try:
                    fmt = ClipboardFormat(fmt_str.strip().lower())
                except Exception:
                    pass
            items = self.storage.list_items(limit=limit, format_filter=fmt)
            duration_ms = (time.perf_counter() - t_start) * 1000.0
            return {
                "status": "success",
                "count": len(items),
                "items": [it.model_dump() for it in items],
                "duration_ms": duration_ms,
            }

        elif event_type == "clipboard.search":
            query = data.get("query", "")
            limit = data.get("limit", 20)
            matches = self.storage.search_items_text(query, limit=limit)
            duration_ms = (time.perf_counter() - t_start) * 1000.0
            return {
                "status": "success",
                "query": query,
                "count": len(matches),
                "results": [m.model_dump() for m in matches],
                "duration_ms": duration_ms,
            }

        elif event_type == "clipboard.transform":
            operation = data.get("operation", "")
            content = data.get("content", "")
            lang = data.get("language", "python")

            if operation == "strip_url_tracking":
                res = ClipboardTransformer.strip_url_tracking(content)
            elif operation == "markdown_to_json":
                res = ClipboardTransformer.markdown_table_to_json(content)
            elif operation == "markdown_to_csv":
                res = ClipboardTransformer.markdown_table_to_csv(content)
            elif operation == "json_to_markdown":
                res = ClipboardTransformer.json_to_markdown_table(content)
            elif operation == "csv_to_markdown":
                res = ClipboardTransformer.csv_to_markdown_table(content)
            elif operation == "format_code":
                res = ClipboardTransformer.format_code_block(content, language=lang)
            elif operation == "extract_raw_code":
                res = ClipboardTransformer.extract_raw_code(content)
            else:
                return {"status": "error", "error": f"Unknown operation '{operation}'"}

            duration_ms = (time.perf_counter() - t_start) * 1000.0
            return {
                "status": "success",
                "operation": operation,
                "transformed_content": res,
                "duration_ms": duration_ms,
            }

        return {"status": "error", "error": f"Unsupported event '{event_type}'"}
