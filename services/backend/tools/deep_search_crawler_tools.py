"""
Phenom Incremental Search Crawler Tools (Milestone 54 Phase 2).
Requirements: SEARCH-02.1, SEARCH-02.2, SEARCH-02.3

Registers:
- trigger_incremental_reindex (Tier 1)
- configure_search_crawler_roots (Tier 1)
- inspect_crawler_status (Tier 0)
"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.search.incremental_crawler import get_incremental_crawler


class TriggerIncrementalReindexArgs(BaseModel):
    root_dir: Optional[str] = Field(default=None, description="Optional single root directory to crawl; defaults to configured roots")


class ConfigureSearchCrawlerRootsArgs(BaseModel):
    roots: List[str] = Field(..., description="List of directory paths to index and watch")


class InspectCrawlerStatusArgs(BaseModel):
    pass


@registry.register(
    name="trigger_incremental_reindex",
    tier=1,
    description="Executes an incremental filesystem crawl across monitored roots with mtime change detection.",
    args_schema=TriggerIncrementalReindexArgs,
    preview_fn=lambda a: f"Trigger incremental search reindex on {a.get('root_dir', 'all configured roots')}"
)
def trigger_incremental_reindex(root_dir: Optional[str] = None) -> Dict[str, Any]:
    """Execute incremental re-indexing."""
    crawler = get_incremental_crawler()
    if root_dir:
        report = crawler.crawl_directory(root_dir)
    else:
        report = crawler.crawl_all_configured()
    return report.model_dump()


@registry.register(
    name="configure_search_crawler_roots",
    tier=1,
    description="Configures monitored workspace root directories for the incremental deep search crawler.",
    args_schema=ConfigureSearchCrawlerRootsArgs,
    preview_fn=lambda a: f"Configure search crawler roots: {', '.join(a.get('roots', []))}"
)
def configure_search_crawler_roots(roots: List[str]) -> Dict[str, Any]:
    """Configure search roots."""
    crawler = get_incremental_crawler()
    valid_roots = crawler.configure_roots(roots)
    return {
        "success": True,
        "configured_roots": valid_roots,
        "total_roots": len(valid_roots),
    }


@registry.register(
    name="inspect_crawler_status",
    tier=0,
    description="Inspects crawler diagnostics, tracked files count, and last execution summary.",
    args_schema=InspectCrawlerStatusArgs,
    preview_fn=lambda _: "Inspect deep search crawler status"
)
def inspect_crawler_status() -> Dict[str, Any]:
    """Inspect crawler state."""
    crawler = get_incremental_crawler()
    last_report_dict = crawler.last_crawl_report.model_dump() if crawler.last_crawl_report else None
    return {
        "tracked_roots": crawler.tracked_roots,
        "tracked_files_count": len(crawler.tracked_mtimes),
        "last_crawl_report": last_report_dict,
    }
