"""Offline Local Query Expander for Phenom Desktop Search (Milestone 54 Phase 4).

100% offline local semantic domain thesaurus. Expands engineering and desktop queries
with relevant synonyms without cloud LLM calls (Rule 4).
"""

from __future__ import annotations

import re
from typing import Dict, List, Set

DOMAIN_THESAURUS: Dict[str, List[str]] = {
    # Engineering & Code
    "bug": ["issue", "error", "defect", "failure", "traceback"],
    "error": ["bug", "exception", "failure", "traceback", "crash"],
    "test": ["pytest", "spec", "suite", "unit_test", "benchmark"],
    "benchmark": ["sla", "latency", "throughput", "performance"],
    "ui": ["frontend", "component", "fluent", "react", "hud", "modal", "view"],
    "frontend": ["ui", "react", "typescript", "fluent", "component"],
    "backend": ["fastapi", "service", "python", "server", "router"],
    "api": ["endpoint", "router", "schema", "request", "response"],
    "auth": ["authentication", "token", "session", "credential", "login"],
    "kill switch": ["guardian", "emergency", "halt", "shutdown", "sla"],
    "guardian": ["kill switch", "emergency", "halt", "sla", "safety"],
    "safety": ["guardian", "tier", "sandbox", "approval", "invariant"],
    "search": ["query", "indexer", "bm25", "vector", "spotlight"],
    "voice": ["audio", "speech", "tts", "whisper", "soundstage", "vad"],
    "speech": ["voice", "audio", "whisper", "tts", "clone"],
    "database": ["sqlite", "sqlcipher", "store", "db", "record"],
    "memory": ["knowledge_graph", "episodic", "temporal", "recall", "vault"],
    "notes": ["vault", "markdown", "obsidian", "doc"],
    "docs": ["documentation", "readme", "architecture", "handbook"],
    "swarm": ["agent", "worktree", "consensus", "auction", "refactor"],
    "refactor": ["ast", "transformer", "cleanup", "syntax", "swarm"],
    "photo": ["image", "picture", "screenshot", "exif", "visual"],
    "screenshot": ["screen_capture", "desktop_display", "snip"],
    "sunset": ["golden_hour", "evening", "warm_amber"],
    "receipt": ["invoice", "bill", "document", "mono_light"],
}


class LocalQueryExpander:
    """Expands queries using an in-memory engineering and desktop thesaurus."""

    @classmethod
    def expand_query(cls, keywords: str, max_expansions: int = 4) -> List[str]:
        """Find related concept expansions for given query keywords."""
        if not keywords:
            return []

        lower_query = keywords.lower().strip()
        tokens = re.findall(r"\b[a-zA-Z0-9_\-]+\b", lower_query)
        expanded: Set[str] = set()

        # Multi-word phrase check (e.g. "kill switch")
        for phrase, synonyms in DOMAIN_THESAURUS.items():
            if " " in phrase and phrase in lower_query:
                for syn in synonyms:
                    if syn not in tokens:
                        expanded.add(syn)

        # Single-token check
        for tok in tokens:
            if tok in DOMAIN_THESAURUS:
                for syn in DOMAIN_THESAURUS[tok]:
                    if syn not in tokens:
                        expanded.add(syn)

        sorted_expansions = sorted(expanded)
        return sorted_expansions[:max_expansions]

    @classmethod
    def synthesize_expanded_query(cls, keywords: str, max_expansions: int = 4) -> str:
        """Combine original keywords with top expansions."""
        expansions = cls.expand_query(keywords, max_expansions=max_expansions)
        if not expansions:
            return keywords
        return f"{keywords} {' '.join(expansions)}"
