"""
Phenom Natural Language Deep Search Tools (Milestone 54 Phase 4).
Requirements: SEARCH-04.1, SEARCH-04.2, SEARCH-04.3

Registers:
- parse_and_execute_deep_search (Tier 0)
- explain_search_query_plan (Tier 0)
"""

from typing import Any, Dict, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.search.query_intent_parser import QueryIntentParser


class ParseAndExecuteDeepSearchArgs(BaseModel):
    query: str = Field(..., min_length=1, description="Natural language search prompt (e.g. 'find python files modified this week about consensus')")
    top_k: int = Field(default=20, ge=1, le=100, description="Max results to return")


class ExplainSearchQueryPlanArgs(BaseModel):
    query: str = Field(..., min_length=1, description="Search query string to analyze")


@registry.register(
    name="parse_and_execute_deep_search",
    tier=0,
    description="Parses natural language query into structured facets and executes hybrid desktop search with sub-50ms SLA.",
    args_schema=ParseAndExecuteDeepSearchArgs,
    preview_fn=lambda a: f"Execute deep search: '{a.get('query', '')}'"
)
def parse_and_execute_deep_search(query: str, top_k: int = 20) -> Dict[str, Any]:
    """Execute natural language search query."""
    plan = QueryIntentParser.execute_plan(query, top_k=top_k)
    return plan.model_dump()


@registry.register(
    name="explain_search_query_plan",
    tier=0,
    description="Explains how a search query is parsed into filters, keywords, and local concept expansions.",
    args_schema=ExplainSearchQueryPlanArgs,
    preview_fn=lambda a: f"Explain search query plan: '{a.get('query', '')}'"
)
def explain_search_query_plan(query: str) -> Dict[str, Any]:
    """Explain parsed intent and filters without execution."""
    intent = QueryIntentParser.parse_intent(query)
    return {
        "query": query,
        "intent": intent.model_dump(),
    }
