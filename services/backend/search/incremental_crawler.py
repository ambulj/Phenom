"""Incremental Filesystem Crawler for Phenom Desktop Search (Milestone 54 Phase 2).

Traverses workspace roots with mtime change detection, file classification,
strict privacy redaction (Rules 4, 8, 11), and index maintenance.
"""

from __future__ import annotations

import hashlib
import os
import time
from pathlib import Path
from typing import Dict, List, Optional, Set
from pydantic import BaseModel, Field

from services.backend.schemas.deep_search import DocumentType, IndexableDocument
from services.backend.search.hybrid_search_core import HybridSearchCore, get_hybrid_search_core
from services.backend.search.search_privacy_redactor import SearchPrivacyRedactor

EXCLUDED_DIR_NAMES: Set[str] = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    "dist",
    "build",
    ".planning",
    ".phenom_worktrees",
    ".next",
    ".turbo",
    "target",
    ".idea",
    ".vscode",
}

EXCLUDED_EXTENSIONS: Set[str] = {
    ".pyc", ".pyd", ".exe", ".dll", ".so", ".dylib", ".bin",
    ".iso", ".zip", ".tar", ".gz", ".7z", ".lock", ".ico", ".woff", ".woff2"
}

EXTENSION_MAP: Dict[str, DocumentType] = {
    ".md": DocumentType.NOTE,
    ".markdown": DocumentType.NOTE,
    ".py": DocumentType.CODE,
    ".ts": DocumentType.CODE,
    ".tsx": DocumentType.CODE,
    ".js": DocumentType.CODE,
    ".jsx": DocumentType.CODE,
    ".rs": DocumentType.CODE,
    ".go": DocumentType.CODE,
    ".c": DocumentType.CODE,
    ".cpp": DocumentType.CODE,
    ".h": DocumentType.CODE,
    ".hpp": DocumentType.CODE,
    ".cs": DocumentType.CODE,
    ".html": DocumentType.CODE,
    ".css": DocumentType.CODE,
    ".json": DocumentType.CONFIG,
    ".yaml": DocumentType.CONFIG,
    ".yml": DocumentType.CONFIG,
    ".toml": DocumentType.CONFIG,
    ".ini": DocumentType.CONFIG,
    ".cfg": DocumentType.CONFIG,
    ".txt": DocumentType.DOCUMENT,
    ".csv": DocumentType.DOCUMENT,
    ".rst": DocumentType.DOCUMENT,
    ".png": DocumentType.PHOTO,
    ".jpg": DocumentType.PHOTO,
    ".jpeg": DocumentType.PHOTO,
    ".webp": DocumentType.PHOTO,
    ".gif": DocumentType.PHOTO,
    ".bmp": DocumentType.PHOTO,
}

MAX_FILE_BYTES = 2 * 1024 * 1024  # 2 MB ceiling


class CrawlReport(BaseModel):
    """Execution summary of an incremental crawl pass."""
    roots: List[str] = Field(default_factory=list)
    added_count: int = 0
    updated_count: int = 0
    deleted_count: int = 0
    skipped_count: int = 0
    redacted_secrets_count: int = 0
    duration_ms: float = 0.0
    errors: List[str] = Field(default_factory=list)


class IncrementalFileCrawler:
    """Incremental filesystem crawler with mtime tracking and privacy sanitization."""

    def __init__(self, search_core: Optional[HybridSearchCore] = None):
        self.search_core = search_core or get_hybrid_search_core()
        # tracked_mtimes: path -> mtime
        self.tracked_mtimes: Dict[str, float] = {}
        # tracked_roots: list of directories
        self.tracked_roots: List[str] = []
        self.last_crawl_report: Optional[CrawlReport] = None

    def configure_roots(self, roots: List[str]) -> List[str]:
        """Configure normalized list of root directories to monitor."""
        valid_roots: List[str] = []
        for r in roots:
            p = Path(r).resolve()
            if p.exists() and p.is_dir():
                valid_roots.append(str(p))
        self.tracked_roots = valid_roots
        return self.tracked_roots

    def _determine_doc_type(self, path: Path) -> DocumentType:
        """Classify document type based on file extension."""
        ext = path.suffix.lower()
        return EXTENSION_MAP.get(ext, DocumentType.UNKNOWN)

    def _extract_title(self, path: Path, content: str) -> str:
        """Extract a clean display title from content or filename."""
        if path.suffix.lower() in (".md", ".markdown"):
            for line in content.splitlines()[:5]:
                stripped = line.strip()
                if stripped.startswith("# "):
                    return stripped[2:].strip()
        return path.name

    def crawl_directory(self, root_dir: str) -> CrawlReport:
        """Traverse a single root directory incrementally."""
        start_time = time.perf_counter()
        report = CrawlReport(roots=[root_dir])
        root_path = Path(root_dir).resolve()

        if not root_path.exists() or not root_path.is_dir():
            report.errors.append(f"Root directory does not exist: {root_dir}")
            return report

        seen_paths: Set[str] = set()

        for dirpath, dirnames, filenames in os.walk(str(root_path)):
            # Prune excluded directories in-place to prevent traversing them
            dirnames[:] = [d for d in dirnames if d not in EXCLUDED_DIR_NAMES]

            for fname in filenames:
                file_path = Path(dirpath) / fname
                ext = file_path.suffix.lower()

                if ext in EXCLUDED_EXTENSIONS:
                    continue

                norm_path = str(file_path.resolve())
                seen_paths.add(norm_path)

                try:
                    stat = file_path.stat()
                except (OSError, PermissionError):
                    report.skipped_count += 1
                    continue

                if stat.st_size > MAX_FILE_BYTES:
                    report.skipped_count += 1
                    continue

                mtime = stat.st_mtime
                prev_mtime = self.tracked_mtimes.get(norm_path)

                if prev_mtime is not None and prev_mtime >= mtime:
                    # Unmodified file
                    report.skipped_count += 1
                    continue

                # File is new or updated
                is_new = prev_mtime is None
                doc_type = self._determine_doc_type(file_path)

                if doc_type == DocumentType.PHOTO:
                    # Image files will be handled by Phase 54-03 multimodal indexer
                    self.tracked_mtimes[norm_path] = mtime
                    continue

                try:
                    with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                        raw_content = f.read()
                except Exception as e:
                    report.errors.append(f"Failed reading {file_path.name}: {str(e)}")
                    report.skipped_count += 1
                    continue

                # Step: Privacy Sanitization
                redaction = SearchPrivacyRedactor.sanitize(raw_content)
                if redaction.had_secrets:
                    report.redacted_secrets_count += redaction.redaction_count

                doc_id = hashlib.sha256(norm_path.encode("utf-8")).hexdigest()[:16]
                title = self._extract_title(file_path, redaction.sanitized_text)

                doc = IndexableDocument(
                    doc_id=doc_id,
                    path=norm_path,
                    title=title,
                    content=redaction.sanitized_text,
                    doc_type=doc_type,
                    mtime=mtime,
                    tags=[ext.lstrip("."), doc_type.value.lower()],
                    metadata={
                        "size_bytes": stat.st_size,
                        "redacted_categories": redaction.categories_redacted,
                    },
                )

                self.search_core.add_document(doc)
                self.tracked_mtimes[norm_path] = mtime

                if is_new:
                    report.added_count += 1
                else:
                    report.updated_count += 1

        # Detect deleted files under this root
        for tracked_path in list(self.tracked_mtimes.keys()):
            if tracked_path.startswith(str(root_path)):
                if tracked_path not in seen_paths:
                    del self.tracked_mtimes[tracked_path]
                    doc_id = hashlib.sha256(tracked_path.encode("utf-8")).hexdigest()[:16]
                    self.search_core.remove_document(doc_id)
                    report.deleted_count += 1

        report.duration_ms = (time.perf_counter() - start_time) * 1000.0
        return report

    def crawl_all_configured(self) -> CrawlReport:
        """Execute incremental crawl across all configured roots."""
        start_time = time.perf_counter()
        combined_report = CrawlReport(roots=list(self.tracked_roots))

        for root in self.tracked_roots:
            rep = self.crawl_directory(root)
            combined_report.added_count += rep.added_count
            combined_report.updated_count += rep.updated_count
            combined_report.deleted_count += rep.deleted_count
            combined_report.skipped_count += rep.skipped_count
            combined_report.redacted_secrets_count += rep.redacted_secrets_count
            combined_report.errors.extend(rep.errors)

        combined_report.duration_ms = (time.perf_counter() - start_time) * 1000.0
        self.last_crawl_report = combined_report
        return combined_report


# Global singleton instance
_incremental_crawler: Optional[IncrementalFileCrawler] = None


def get_incremental_crawler() -> IncrementalFileCrawler:
    """Get or initialize global singleton IncrementalFileCrawler."""
    global _incremental_crawler
    if _incremental_crawler is None:
        _incremental_crawler = IncrementalFileCrawler()
    return _incremental_crawler
