"""
paste_recommender.py
Cross-application context-aware clipboard ranking & paste recommendation engine.
Correlates foreground application type and window titles with clipboard item formats.
"""

import time
from typing import List, Tuple, Optional, Dict, Any
from services.backend.schemas.clipboard_schemas import ClipboardItem, ClipboardFormat
from services.backend.clipboard.clipboard_sentinel import ClipboardSentinel

# Application affinity mapping
APP_AFFINITIES: Dict[str, List[ClipboardFormat]] = {
    "coding": [ClipboardFormat.CODE, ClipboardFormat.FILE_PATH],
    "browser": [ClipboardFormat.URL, ClipboardFormat.TEXT],
    "terminal": [ClipboardFormat.CODE, ClipboardFormat.FILE_PATH],
    "tabular": [ClipboardFormat.TABLE, ClipboardFormat.TEXT],
    "document": [ClipboardFormat.TEXT, ClipboardFormat.TABLE, ClipboardFormat.URL],
}

PROCESS_CATEGORY_MAP: Dict[str, str] = {
    "code.exe": "coding",
    "devenv.exe": "coding",
    "pycharm64.exe": "coding",
    "idea64.exe": "coding",
    "sublime_text.exe": "coding",
    "chrome.exe": "browser",
    "msedge.exe": "browser",
    "firefox.exe": "browser",
    "brave.exe": "browser",
    "powershell.exe": "terminal",
    "windowsterminal.exe": "terminal",
    "cmd.exe": "terminal",
    "bash.exe": "terminal",
    "excel.exe": "tabular",
    "calc.exe": "tabular",
    "winword.exe": "document",
    "notepad.exe": "document",
    "obsidian.exe": "document",
}


class PasteRecommender:
    """Ranks and recommends the most contextually relevant clipboard item for active application."""

    def __init__(self, sentinel: Optional[ClipboardSentinel] = None):
        self.sentinel = sentinel

    @staticmethod
    def classify_app_category(process_name: Optional[str], window_title: Optional[str] = None) -> str:
        """Determines workflow category from process name and window title."""
        if process_name:
            proc_lower = process_name.strip().lower()
            if proc_lower in PROCESS_CATEGORY_MAP:
                return PROCESS_CATEGORY_MAP[proc_lower]
            for p, cat in PROCESS_CATEGORY_MAP.items():
                if p.replace(".exe", "") in proc_lower:
                    return cat

        if window_title:
            t_lower = window_title.lower()
            if any(k in t_lower for k in [".py", ".ts", ".tsx", ".js", ".cpp", ".rs", "visual studio"]):
                return "coding"
            if any(k in t_lower for k in ["http", "chrome", "edge", "youtube", "github"]):
                return "browser"
            if any(k in t_lower for k in ["terminal", "powershell", "bash"]):
                return "terminal"
            if any(k in t_lower for k in ["excel", "sheet", "csv", "table"]):
                return "tabular"

        return "document"

    def rank_candidates(
        self,
        candidates: List[ClipboardItem],
        active_app: Optional[str] = None,
        window_title: Optional[str] = None,
    ) -> List[Tuple[ClipboardItem, float]]:
        """
        Ranks candidate items based on affinity with active app and temporal recency.
        Returns list of (ClipboardItem, confidence_score) sorted descending.
        """
        if not candidates:
            return []

        category = self.classify_app_category(active_app, window_title)
        preferred_formats = APP_AFFINITIES.get(category, [ClipboardFormat.TEXT])

        now = time.time()
        scored_items: List[Tuple[ClipboardItem, float]] = []

        for item in candidates:
            # 1. Base Score
            score = 0.50

            # 2. Format Affinity (+0.30 if matches active app domain)
            if item.raw_format in preferred_formats:
                score += 0.30

            # 3. Temporal Recency (decay over 1 hour)
            age_seconds = max(0.0, now - item.timestamp)
            if age_seconds < 300.0:  # < 5 minutes
                score += 0.15
            elif age_seconds < 3600.0:  # < 1 hour
                score += 0.05

            # 4. Same app penalty (-0.10: copying inside an app usually means you just copied it,
            # whereas pasting in a different app implies cross-app loom transfer)
            if active_app and item.source_app and active_app.lower() == item.source_app.lower():
                score -= 0.05

            score_clamped = min(1.0, max(0.0, score))
            scored_items.append((item, score_clamped))

        scored_items.sort(key=lambda x: x[1], reverse=True)
        return scored_items

    def recommend_top(
        self,
        active_app: Optional[str] = None,
        window_title: Optional[str] = None,
        limit_pool: int = 20,
    ) -> Optional[Tuple[ClipboardItem, float]]:
        """Finds the single best paste recommendation for the current workspace context."""
        if not self.sentinel:
            return None

        candidates = self.sentinel.get_recent_clips(limit=limit_pool)
        ranked = self.rank_candidates(candidates, active_app=active_app, window_title=window_title)
        if ranked:
            return ranked[0]
        return None
