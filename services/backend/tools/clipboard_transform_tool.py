"""
clipboard_transform_tool.py
Safety Tier 1 tool for zero-shot clipboard content transformations.
Registered in Safety Registry with human preview generation and Guardian interlocks.
"""

from __future__ import annotations

import time
import logging
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log
from services.backend.clipboard.clipboard_transformer import ClipboardTransformer

logger = logging.getLogger(__name__)


class SynthesizeClipboardTransformArgs(BaseModel):
    """Arguments for synthesizing clipboard format transformations."""
    operation: str = Field(
        description="Transformation type: 'strip_url_tracking', 'markdown_to_json', 'markdown_to_csv', 'json_to_markdown', 'csv_to_markdown', 'format_code', 'extract_raw_code'"
    )
    content: str = Field(description="Input text content to transform")
    language: Optional[str] = Field(default="python", description="Target programming language for code formatting")


def _preview_clipboard_transform(args: Dict[str, Any]) -> str:
    op = args.get("operation", "unknown_operation")
    content = args.get("content", "")
    return f"Transform clipboard content via '{op}' ({len(content)} characters)"


@registry.register(
    name="synthesize_clipboard_transform",
    tier=1,
    description="Transforms clipboard content between structured formats (Markdown tables, JSON, CSV, clean URLs, and code blocks).",
    args_schema=SynthesizeClipboardTransformArgs,
    preview_fn=_preview_clipboard_transform,
)
async def synthesize_clipboard_transform(
    operation: str,
    content: str,
    language: Optional[str] = "python",
) -> Dict[str, Any]:
    """Applies structured zero-shot transformations under Guardian supervision."""
    t_start = time.perf_counter()

    # 1. Guardian Check (< 25ms SLA)
    if guardian.is_halted:
        action_log.log_action(
            tool="synthesize_clipboard_transform",
            tier=1,
            args={"operation": operation, "error": "Guardian kill switch is active"},
            decision="denied",
            result_status="FAILED",
            source="tool",
        )
        return {
            "status": "halted",
            "error": "GUARDIAN_HALTED",
            "message": "Cannot transform clipboard: Guardian kill switch is active.",
        }

    op_normalized = operation.strip().lower()
    try:
        if op_normalized == "strip_url_tracking":
            result = ClipboardTransformer.strip_url_tracking(content)
        elif op_normalized == "markdown_to_json":
            result = ClipboardTransformer.markdown_table_to_json(content)
        elif op_normalized == "markdown_to_csv":
            result = ClipboardTransformer.markdown_table_to_csv(content)
        elif op_normalized == "json_to_markdown":
            result = ClipboardTransformer.json_to_markdown_table(content)
        elif op_normalized == "csv_to_markdown":
            result = ClipboardTransformer.csv_to_markdown_table(content)
        elif op_normalized == "format_code":
            result = ClipboardTransformer.format_code_block(content, language=language or "python")
        elif op_normalized == "extract_raw_code":
            result = ClipboardTransformer.extract_raw_code(content)
        else:
            raise ValueError(f"Unsupported transformation operation: '{operation}'")

        duration_ms = (time.perf_counter() - t_start) * 1000.0

        action_log.log_action(
            tool="synthesize_clipboard_transform",
            tier=1,
            args={
                "operation": op_normalized,
                "input_chars": len(content),
                "output_chars": len(result),
                "duration_ms": duration_ms,
            },
            decision="approved",
            result_status="SUCCESS",
            source="tool",
        )

        return {
            "status": "success",
            "operation": op_normalized,
            "transformed_content": result,
            "duration_ms": duration_ms,
        }

    except Exception as e:
        duration_ms = (time.perf_counter() - t_start) * 1000.0
        action_log.log_action(
            tool="synthesize_clipboard_transform",
            tier=1,
            args={"operation": op_normalized, "error": str(e)},
            decision="approved",
            result_status="ERROR",
            source="tool",
            error=str(e),
        )
        return {
            "status": "error",
            "operation": op_normalized,
            "error": str(e),
            "duration_ms": duration_ms,
        }
