"""
Phenom Autonomous Deep Web Research & Obsidian Vault Distiller Tools (Milestone 55.0 - Phase 4).
Registers Safety Engine ToolDefinitions:
- conduct_web_research_and_distill (Tier 1): Autonomous crawl, local synthesis, and Obsidian note write.
- inspect_vault_research_notes (Tier 0): Read-only listing of research notes in Obsidian vault.
"""

from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.browser.research_vault_distiller import vault_distiller


# ---------------- 1. CONDUCT WEB RESEARCH AND DISTILL ----------------

class ConductWebResearchAndDistillArgs(BaseModel):
    topic: str = Field(description="Subject or question to research across web destinations")
    urls: List[str] = Field(description="Target web URLs to crawl and distill")
    tags: Optional[List[str]] = Field(default=None, description="Tags for Obsidian frontmatter")
    save_to_vault: bool = Field(default=True, description="Whether to write distilled note to vault/research/")


def preview_conduct_web_research_and_distill(args: Dict[str, Any]) -> str:
    topic = args.get("topic", "unknown")
    urls = args.get("urls", [])
    count = len(urls)
    save = "and write to Obsidian vault" if args.get("save_to_vault", True) else "without saving"
    return f"[Tier 1] Deep Web Research: Crawl {count} sources on '{topic}' {save}"


@registry.register(
    name="conduct_web_research_and_distill",
    tier=1,
    description="Autonomous multi-page research crawler: extracts clean content, distills takeaways locally (Rule 4), and saves to vault/research/",
    args_schema=ConductWebResearchAndDistillArgs,
    preview_fn=preview_conduct_web_research_and_distill,
)
async def conduct_web_research_and_distill(
    topic: str,
    urls: List[str],
    tags: Optional[List[str]] = None,
    save_to_vault: bool = True
) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Research operation halted: Guardian Kill Switch is active")

    note = await vault_distiller.conduct_research(
        topic=topic,
        urls=urls,
        tags=tags,
        save=save_to_vault,
    )
    return note.model_dump()


# ---------------- 2. INSPECT VAULT RESEARCH NOTES ----------------

class InspectVaultResearchNotesArgs(BaseModel):
    limit: int = Field(default=20, ge=1, le=100, description="Max notes to list")


def preview_inspect_vault_research_notes(args: Dict[str, Any]) -> str:
    return "[Tier 0] Inspect Vault Notes: List research notes saved in Obsidian vault"


@registry.register(
    name="inspect_vault_research_notes",
    tier=0,
    description="Inspect and list all synthesized research notes saved in vault/research/ (read-only)",
    args_schema=InspectVaultResearchNotesArgs,
    preview_fn=preview_inspect_vault_research_notes,
)
async def inspect_vault_research_notes(limit: int = 20) -> Dict[str, Any]:
    notes = vault_distiller.list_vault_research_notes()
    return {
        "total_notes": len(notes),
        "notes": notes[:limit],
    }
