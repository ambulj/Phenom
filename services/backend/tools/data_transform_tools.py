"""
Phenom Data Transform Tools (Milestone 57.0 - Phase 2).
Registers Safety Engine ToolDefinitions for polyglot data conversions:
- convert_clipboard_format (Tier 0): Convert active clipboard content to desired format.
- transform_text_structure (Tier 0): Transform input string between structural formats (JSON/CSV/Markdown/YAML/Python).
"""

from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.schemas.context_interop import (
    DataFormat,
    TransformRequest,
    TransformResult,
)
from services.backend.interop.polyglot_data_transformer import PolyglotDataTransformer
from services.backend.interop.clipboard_history_manager import ClipboardHistoryManager


# ---------------- 1. CONVERT CLIPBOARD FORMAT ----------------

class ConvertClipboardFormatArgs(BaseModel):
    target_format: str = Field(description="Target format: 'JSON', 'CSV', 'MARKDOWN_TABLE', 'YAML', 'PYTHON_LITERAL'")
    update_clipboard: bool = Field(default=False, description="Whether to copy transformed text back to system clipboard")


def preview_convert_clipboard_format(args: Dict[str, Any]) -> str:
    fmt = args.get("target_format", "MARKDOWN_TABLE")
    update = " (and copy to clipboard)" if args.get("update_clipboard", False) else ""
    return f"[Tier 0] Convert Clipboard: Reformat clipboard content to {fmt}{update}"


@registry.register(
    name="convert_clipboard_format",
    tier=0,
    description="Read active clipboard text and losslessly convert it into another data format (e.g. JSON to Markdown Table)",
    args_schema=ConvertClipboardFormatArgs,
    preview_fn=preview_convert_clipboard_format,
)
async def convert_clipboard_format(
    target_format: str,
    update_clipboard: bool = False,
) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    manager = ClipboardHistoryManager.get_instance()
    clip_text = manager.get_active_clipboard()
    if not clip_text:
        return {"status": "empty", "message": "Clipboard is currently empty"}

    try:
        t_fmt = DataFormat(target_format.upper())
    except Exception:
        t_fmt = DataFormat.MARKDOWN_TABLE

    req = TransformRequest(
        source_text=clip_text,
        target_format=t_fmt,
    )
    res = PolyglotDataTransformer.transform(req)

    if update_clipboard and res.success:
        manager.set_system_clipboard(res.transformed_text)

    return {
        "status": "success" if res.success else "failed",
        "result": res.model_dump(),
    }


# ---------------- 2. TRANSFORM TEXT STRUCTURE ----------------

class TransformTextStructureArgs(BaseModel):
    text: str = Field(min_length=1, description="Source raw text or structured string")
    target_format: str = Field(description="Target format: 'JSON', 'CSV', 'MARKDOWN_TABLE', 'YAML', 'PYTHON_LITERAL'")
    source_format: Optional[str] = Field(default=None, description="Optional explicit source format")


def preview_transform_text_structure(args: Dict[str, Any]) -> str:
    fmt = args.get("target_format", "JSON")
    count = len(args.get("text", ""))
    return f"[Tier 0] Transform Structure: Convert {count} characters to {fmt}"


@registry.register(
    name="transform_text_structure",
    tier=0,
    description="Transform input text losslessly between structured formats (JSON, CSV, Markdown tables, YAML, Python)",
    args_schema=TransformTextStructureArgs,
    preview_fn=preview_transform_text_structure,
)
async def transform_text_structure(
    text: str,
    target_format: str,
    source_format: Optional[str] = None,
) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    try:
        t_fmt = DataFormat(target_format.upper())
    except Exception:
        t_fmt = DataFormat.JSON

    s_fmt = None
    if source_format:
        try:
            s_fmt = DataFormat(source_format.upper())
        except Exception:
            s_fmt = None

    req = TransformRequest(
        source_text=text,
        source_format=s_fmt,
        target_format=t_fmt,
    )
    res = PolyglotDataTransformer.transform(req)

    return {
        "status": "success" if res.success else "failed",
        "result": res.model_dump(),
    }
