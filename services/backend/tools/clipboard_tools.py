"""
Phenom Clipboard Tools (Milestone 57.0 - Phase 1).
Registers Safety Engine ToolDefinitions for encrypted clipboard history and OS clipboard operations:
- get_clipboard_history (Tier 0): Query recent encrypted clipboard records.
- set_system_clipboard (Tier 1): Set system clipboard text with preview.
- clear_clipboard_history (Tier 1): Purge encrypted clipboard records from database.
"""

from typing import Dict, Any, Optional, List
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.schemas.context_interop import (
    ClipboardContentType,
    ClipboardItem,
    ClipboardHistoryResult,
)
from services.backend.interop.clipboard_history_manager import ClipboardHistoryManager


# ---------------- 1. GET CLIPBOARD HISTORY ----------------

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


# ---------------- 2. SET SYSTEM CLIPBOARD ----------------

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


# ---------------- 3. CLEAR CLIPBOARD HISTORY ----------------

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
