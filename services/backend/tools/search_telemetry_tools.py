"""
Phenom Desktop Search Telemetry Tools (Milestone 54 Phase 5).
Requirements: SEARCH-05.1, SEARCH-05.2, SEARCH-05.3

Registers:
- broadcast_search_telemetry (Tier 0)
"""

from typing import Any, Dict, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.search.query_intent_parser import QueryIntentParser


class BroadcastSearchTelemetryArgs(BaseModel):
    query: str = Field(..., description="Query to execute and broadcast telemetry for")
    top_k: int = Field(default=20, ge=1, le=100, description="Max results")


@registry.register(
    name="broadcast_search_telemetry",
    tier=0,
    description="Executes search and formats full telemetry payload for CyberHUD Spotlight modal.",
    args_schema=BroadcastSearchTelemetryArgs,
    preview_fn=lambda a: f"Broadcast search telemetry for query: '{a.get('query', '')}'"
)
def broadcast_search_telemetry(query: str, top_k: int = 20) -> Dict[str, Any]:
    """Execute search and return CyberHUD telemetry payload."""
    plan = QueryIntentParser.execute_plan(query, top_k=top_k)
    return {
        "event_type": "DESKTOP_SEARCH_TELEMETRY",
        "payload": {
            "query": plan.original_query,
            "total_results": plan.total_results,
            "results": [r.model_dump() for r in plan.results],
            "execution_time_ms": plan.execution_time_ms,
            "intent_explanation": plan.intent.explanation,
        }
    }
