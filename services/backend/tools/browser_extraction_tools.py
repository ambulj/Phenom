"""
Phenom Browser Content & DOM Extraction Tools (Milestone 55.0 - Phase 2).
Registers Safety Engine ToolDefinitions for semantic page extraction:
- extract_page_content_markdown (Tier 0): Strip clutter and convert active page into Markdown.
- extract_interactive_dom_elements (Tier 0): Map actionable buttons, links, inputs with coordinates.
"""

from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.browser.playwright_session_manager import session_manager
from services.backend.browser.dom_semantic_extractor import dom_extractor
from services.backend.schemas.browser_copilot import SessionStatus


# ---------------- 1. EXTRACT PAGE CONTENT MARKDOWN ----------------

class ExtractPageContentMarkdownArgs(BaseModel):
    session_id: str = Field(description="ID of the active browser session to extract content from")


def preview_extract_page_content_markdown(args: Dict[str, Any]) -> str:
    session_id = args.get("session_id", "unknown")
    return f"[Tier 0] Extract Page Markdown: Convert session '{session_id}' active DOM to clean Markdown"


@registry.register(
    name="extract_page_content_markdown",
    tier=0,
    description="Clean DOM, strip boilerplate/ads/banners, and convert active web page into structured Markdown",
    args_schema=ExtractPageContentMarkdownArgs,
    preview_fn=preview_extract_page_content_markdown,
)
async def extract_page_content_markdown(session_id: str) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Extraction blocked: Guardian Kill Switch is active")

    session = session_manager._sessions.get(session_id)
    if not session or session.status != SessionStatus.ACTIVE:
        raise KeyError(f"Active browser session '{session_id}' not found")

    raw_html = await session.page.content()
    title = await session.page.title()
    url = session.page.url

    extracted = dom_extractor.extract_content(raw_html=raw_html, url=url, title=title)
    return extracted.model_dump()


# ---------------- 2. EXTRACT INTERACTIVE DOM ELEMENTS ----------------

class ExtractInteractiveDomElementsArgs(BaseModel):
    session_id: str = Field(description="ID of the active browser session to map interactive elements from")


def preview_extract_interactive_dom_elements(args: Dict[str, Any]) -> str:
    session_id = args.get("session_id", "unknown")
    return f"[Tier 0] Extract Interactive Elements: Map buttons, inputs, and links for session '{session_id}'"


@registry.register(
    name="extract_interactive_dom_elements",
    tier=0,
    description="Map actionable interactive DOM elements (buttons, links, inputs) with bounding box coordinates and selectors",
    args_schema=ExtractInteractiveDomElementsArgs,
    preview_fn=preview_extract_interactive_dom_elements,
)
async def extract_interactive_dom_elements(session_id: str) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Extraction blocked: Guardian Kill Switch is active")

    session = session_manager._sessions.get(session_id)
    if not session or session.status != SessionStatus.ACTIVE:
        raise KeyError(f"Active browser session '{session_id}' not found")

    result = await dom_extractor.extract_interactive_elements(session.page)
    return result.model_dump()
