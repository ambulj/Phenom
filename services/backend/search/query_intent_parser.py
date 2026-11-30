"""Natural Language Query Intent Parser for Phenom Desktop Search (Milestone 54 Phase 4).

Decomposes free-form prompts into structured facets (file types, date ranges,
directory paths, keywords) and local expansions without cloud egress (Rule 4).
"""

from __future__ import annotations

import datetime
from pathlib import Path
import re
import time
from typing import List, Optional, Set, Tuple

from services.backend.schemas.deep_search import DocumentType, SearchFilter
from services.backend.schemas.query_intent import ParsedQueryIntent, QueryPlanExplanation
from services.backend.search.hybrid_search_core import HybridSearchCore, get_hybrid_search_core
from services.backend.search.query_expander import LocalQueryExpander

TYPE_MAP = {
    "code": DocumentType.CODE,
    "note": DocumentType.NOTE,
    "notes": DocumentType.NOTE,
    "doc": DocumentType.DOCUMENT,
    "docs": DocumentType.DOCUMENT,
    "document": DocumentType.DOCUMENT,
    "config": DocumentType.CONFIG,
    "photo": DocumentType.PHOTO,
    "photos": DocumentType.PHOTO,
    "image": DocumentType.PHOTO,
    "screenshot": DocumentType.PHOTO,
    "screenshots": DocumentType.PHOTO,
}


class QueryIntentParser:
    """Parses natural language and operator-rich queries into structured search facets."""

    @classmethod
    def _parse_date(cls, date_str: str) -> Optional[float]:
        """Convert YYYY-MM-DD string to unix timestamp."""
        try:
            dt = datetime.datetime.strptime(date_str, "%Y-%m-%d")
            return dt.replace(tzinfo=datetime.timezone.utc).timestamp()
        except Exception:
            return None

    @classmethod
    def parse_intent(cls, raw_query: str) -> ParsedQueryIntent:
        """Parse natural language query into structured ParsedQueryIntent."""
        if not raw_query:
            return ParsedQueryIntent(raw_query="", cleaned_keywords="", explanation="Empty query")

        query_text = raw_query.strip()
        doc_types: Set[DocumentType] = set()
        extensions: Set[str] = set()
        tags: Set[str] = set()
        path_pattern: Optional[str] = None
        min_mtime: Optional[float] = None
        max_mtime: Optional[float] = None
        explanations: List[str] = []

        now = time.time()
        start_of_today = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()

        # 1. Explicit Operators Extraction
        # type:(code|note|photo|...)
        type_matches = re.findall(r"(?i)\btype:([a-zA-Z0-9_]+)\b", query_text)
        for tm in type_matches:
            dt = TYPE_MAP.get(tm.lower())
            if dt:
                doc_types.add(dt)
                explanations.append(f"Filtered by type: {dt.value}")
        query_text = re.sub(r"(?i)\btype:[a-zA-Z0-9_]+\b", " ", query_text)

        # ext:(py|ts|md|...)
        ext_matches = re.findall(r"(?i)\bext:([a-zA-Z0-9_]+)\b", query_text)
        for em in ext_matches:
            extensions.add(em.lower())
            explanations.append(f"Filtered by extension: .{em.lower()}")
        query_text = re.sub(r"(?i)\bext:[a-zA-Z0-9_]+\b", " ", query_text)

        # in:path or path:pattern
        path_match = re.search(r"(?i)\b(?:in|path):([^\s]+)\b", query_text)
        if path_match:
            path_pattern = path_match.group(1).replace("\\", "/")
            explanations.append(f"Restricted to path: '{path_pattern}'")
            query_text = re.sub(r"(?i)\b(?:in|path):[^\s]+\b", " ", query_text)

        # tag:tagname
        tag_matches = re.findall(r"(?i)\btag:([a-zA-Z0-9_\-]+)\b", query_text)
        for tg in tag_matches:
            tags.add(tg.lower())
            explanations.append(f"Filtered by tag: #{tg.lower()}")
        query_text = re.sub(r"(?i)\btag:[a-zA-Z0-9_\-]+\b", " ", query_text)

        # after:YYYY-MM-DD
        after_match = re.search(r"(?i)\bafter:(\d{4}-\d{2}-\d{2})\b", query_text)
        if after_match:
            t_after = cls._parse_date(after_match.group(1))
            if t_after:
                min_mtime = t_after
                explanations.append(f"Modified after: {after_match.group(1)}")
            query_text = re.sub(r"(?i)\bafter:\d{4}-\d{2}-\d{2}\b", " ", query_text)

        # before:YYYY-MM-DD
        before_match = re.search(r"(?i)\bbefore:(\d{4}-\d{2}-\d{2})\b", query_text)
        if before_match:
            t_before = cls._parse_date(before_match.group(1))
            if t_before:
                max_mtime = t_before
                explanations.append(f"Modified before: {before_match.group(1)}")
            query_text = re.sub(r"(?i)\bbefore:\d{4}-\d{2}-\d{2}\b", " ", query_text)

        # 2. Natural Language Temporal Patterns
        lower_q = query_text.lower()
        if re.search(r"\b(today)\b", lower_q):
            min_mtime = max(min_mtime or 0.0, start_of_today)
            explanations.append("Time range: Today")
            query_text = re.sub(r"\b(today)\b", " ", query_text, flags=re.IGNORECASE)

        elif re.search(r"\b(yesterday)\b", lower_q):
            min_mtime = max(min_mtime or 0.0, start_of_today - 86400.0)
            max_mtime = min(max_mtime or float("inf"), start_of_today)
            explanations.append("Time range: Yesterday")
            query_text = re.sub(r"\b(yesterday)\b", " ", query_text, flags=re.IGNORECASE)

        elif re.search(r"\b(this week|past week|last 7 days)\b", lower_q):
            min_mtime = max(min_mtime or 0.0, now - (7 * 86400.0))
            explanations.append("Time range: Past 7 days")
            query_text = re.sub(r"\b(this week|past week|last 7 days)\b", " ", query_text, flags=re.IGNORECASE)

        elif re.search(r"\b(last week)\b", lower_q):
            min_mtime = max(min_mtime or 0.0, now - (14 * 86400.0))
            max_mtime = min(max_mtime or float("inf"), now - (7 * 86400.0))
            explanations.append("Time range: Last week")
            query_text = re.sub(r"\b(last week)\b", " ", query_text, flags=re.IGNORECASE)

        elif re.search(r"\b(this month|past month|last 30 days)\b", lower_q):
            min_mtime = max(min_mtime or 0.0, now - (30 * 86400.0))
            explanations.append("Time range: Past 30 days")
            query_text = re.sub(r"\b(this month|past month|last 30 days)\b", " ", query_text, flags=re.IGNORECASE)

        # 3. Natural Language Language & Format Hints
        lower_rem = query_text.lower()
        if re.search(r"\b(python files?|python code)\b", lower_rem):
            doc_types.add(DocumentType.CODE)
            extensions.add("py")
            explanations.append("Inferred Python code files (.py)")
            query_text = re.sub(r"\b(python files?|python code)\b", " ", query_text, flags=re.IGNORECASE)

        elif re.search(r"\b(typescript files?|typescript code)\b", lower_rem):
            doc_types.add(DocumentType.CODE)
            extensions.add("ts")
            extensions.add("tsx")
            explanations.append("Inferred TypeScript code files (.ts, .tsx)")
            query_text = re.sub(r"\b(typescript files?|typescript code)\b", " ", query_text, flags=re.IGNORECASE)

        elif re.search(r"\b(notes?|markdown notes?)\b", lower_rem):
            doc_types.add(DocumentType.NOTE)
            extensions.add("md")
            explanations.append("Inferred Markdown notes (.md)")
            query_text = re.sub(r"\b(notes?|markdown notes?)\b", " ", query_text, flags=re.IGNORECASE)

        elif re.search(r"\b(photos?|pictures?)\b", lower_rem):
            doc_types.add(DocumentType.PHOTO)
            explanations.append("Inferred Photos")
            query_text = re.sub(r"\b(photos?|pictures?)\b", " ", query_text, flags=re.IGNORECASE)

        elif re.search(r"\b(screenshots?)\b", lower_rem):
            doc_types.add(DocumentType.PHOTO)
            tags.add("screenshot")
            explanations.append("Inferred Desktop Screenshots")
            query_text = re.sub(r"\b(screenshots?)\b", " ", query_text, flags=re.IGNORECASE)

        # Strip action prefixes: "find", "search for", "show me", "locate", "list"
        cleaned_keywords = re.sub(r"(?i)\b(find|search for|search|show me|locate|list|get|where is)\b", " ", query_text)
        cleaned_keywords = re.sub(r"\s+", " ", cleaned_keywords).strip()

        # 4. Local Query Expansion
        expanded = LocalQueryExpander.expand_query(cleaned_keywords, max_expansions=3)
        if expanded:
            explanations.append(f"Expanded concepts: {', '.join(expanded)}")

        return ParsedQueryIntent(
            raw_query=raw_query,
            cleaned_keywords=cleaned_keywords,
            expanded_terms=expanded,
            doc_types=list(doc_types) if doc_types else None,
            extensions=list(extensions) if extensions else None,
            path_pattern=path_pattern,
            tags=list(tags) if tags else None,
            min_mtime=min_mtime,
            max_mtime=max_mtime,
            confidence=0.95 if explanations else 0.85,
            explanation="; ".join(explanations) if explanations else "Standard keyword match",
        )

    @classmethod
    def execute_plan(
        cls, raw_query: str, search_core: Optional[HybridSearchCore] = None, top_k: int = 20
    ) -> QueryPlanExplanation:
        """Parse natural language query, expand keywords, apply filters, and execute hybrid search."""
        start_time = time.perf_counter()
        core = search_core or get_hybrid_search_core()
        intent = cls.parse_intent(raw_query)

        # Construct SearchFilter
        flt = SearchFilter(
            doc_types=intent.doc_types,
            path_pattern=intent.path_pattern,
            tags=intent.tags,
            min_mtime=intent.min_mtime,
            max_mtime=intent.max_mtime,
        )

        # Build expanded query string
        expanded_query_str = (
            f"{intent.cleaned_keywords} {' '.join(intent.expanded_terms)}"
            if intent.expanded_terms else intent.cleaned_keywords
        )
        if not expanded_query_str.strip():
            expanded_query_str = intent.raw_query

        from services.backend.schemas.deep_search import SearchQuery
        search_q = SearchQuery(
            raw_query=expanded_query_str,
            filter=flt,
            top_k=top_k,
            hybrid_alpha=0.5,
        )

        results = core.search(search_q)

        # Filter by file extension if specified in intent
        if intent.extensions:
            ext_set = set(e.lstrip(".").lower() for e in intent.extensions)
            results = [r for r in results if Path(r.path).suffix.lstrip(".").lower() in ext_set]

        elapsed_ms = (time.perf_counter() - start_time) * 1000.0

        return QueryPlanExplanation(
            original_query=raw_query,
            intent=intent,
            applied_filter=flt,
            expanded_query_string=expanded_query_str,
            total_results=len(results),
            results=results,
            execution_time_ms=round(elapsed_ms, 3),
        )
