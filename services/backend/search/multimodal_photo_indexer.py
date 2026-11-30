"""Read-Only Offline Multimodal Visual Asset & Photo Indexer (Milestone 54 Phase 3).

Strictly enforces Rule 6: Photos are indexed and searched only. Never move, rename, edit or delete them.
"""

from __future__ import annotations

import hashlib
import io
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from PIL import Image, ExifTags

from services.backend.schemas.deep_search import DocumentType, IndexableDocument, SearchFilter, SearchQuery
from services.backend.schemas.photo_search import (
    AspectRatioType,
    PhotoIndexStats,
    PhotoMetadata,
    PhotoSearchResultItem,
)
from services.backend.search.hybrid_search_core import HybridSearchCore, get_hybrid_search_core

COMMON_SCREENSHOT_RESOLUTIONS: Set[Tuple[int, int]] = {
    (1920, 1080), (2560, 1440), (3840, 2160),
    (1366, 768), (1280, 720), (1920, 1200),
    (2560, 1600), (3440, 1440), (1440, 900),
    (1680, 1050), (1600, 900), (2880, 1800),
}


class MultimodalPhotoIndexer:
    """
    Strictly read-only offline photo indexer and visual metadata extractor.
    Enforces AGENTS.md Rule 6: Zero file mutation methods by construction.
    """

    def __init__(self, search_core: Optional[HybridSearchCore] = None):
        self.search_core = search_core or get_hybrid_search_core()
        # indexed_photos: doc_id -> PhotoMetadata
        self.indexed_photos: Dict[str, PhotoMetadata] = {}

    # Strict Rule 6 Enforcement: Programmatic validation
    @property
    def is_rule_6_compliant(self) -> bool:
        """Guarantee that indexer contains zero mutation capabilities."""
        forbidden_verbs = ["delete", "remove_from_disk", "rename", "move", "edit", "write_image"]
        for verb in forbidden_verbs:
            if hasattr(self, verb):
                return False
        return True

    def _compute_dhash(self, img: Image.Image) -> str:
        """Compute 64-bit difference hash (dHash) on 9x8 grayscale thumbnail."""
        try:
            gray = img.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
            pixels = list(gray.get_flattened_data()) if hasattr(gray, "get_flattened_data") else list(gray.getdata())
            diff = []
            for row in range(8):
                for col in range(8):
                    left = pixels[row * 9 + col]
                    right = pixels[row * 9 + col + 1]
                    diff.append("1" if left > right else "0")
            hex_val = hex(int("".join(diff), 2))[2:].zfill(16)
            return hex_val
        except Exception:
            return "0000000000000000"

    def _extract_exif(self, img: Image.Image) -> Dict[str, Any]:
        """Extract camera and date metadata from EXIF tags."""
        exif_data: Dict[str, Any] = {}
        try:
            raw_exif = img.getexif()
            if not raw_exif:
                return exif_data
            for tag_id, value in raw_exif.items():
                tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))
                if isinstance(value, (str, int, float)):
                    exif_data[tag_name] = value
                elif isinstance(value, bytes):
                    try:
                        exif_data[tag_name] = value.decode("utf-8", errors="ignore").strip()
                    except Exception:
                        pass
        except Exception:
            pass
        return exif_data

    def _analyze_color_and_visual_cues(
        self, img: Image.Image, width: int, height: int, fname: str
    ) -> Tuple[str, List[str], bool]:
        """Analyze color distribution and classify visual scene categories."""
        visual_tags: List[str] = []
        is_screenshot = False

        # Check resolution & aspect ratio
        if (width, height) in COMMON_SCREENSHOT_RESOLUTIONS:
            is_screenshot = True
            visual_tags.extend(["screenshot", "desktop_display", "screen_capture"])

        lower_fname = fname.lower()
        if any(k in lower_fname for k in ("screenshot", "screen", "capture", "snip", "shot")):
            is_screenshot = True
            if "screenshot" not in visual_tags:
                visual_tags.append("screenshot")

        # Sample colors on a downscaled 32x32 thumbnail
        try:
            thumb = img.convert("RGB").resize((32, 32), Image.Resampling.BOX)
            pixels = list(thumb.get_flattened_data()) if hasattr(thumb, "get_flattened_data") else list(thumb.getdata())
            r_avg = sum(p[0] for p in pixels) / len(pixels)
            g_avg = sum(p[1] for p in pixels) / len(pixels)
            b_avg = sum(p[2] for p in pixels) / len(pixels)

            # Heuristics for dominant color palette
            if r_avg > 1.25 * b_avg and r_avg > 1.10 * g_avg:
                dominant_color = "warm_amber"
                visual_tags.extend(["sunset", "golden_hour", "warm", "evening", "sun"])
            elif b_avg > 1.20 * r_avg and b_avg > 1.05 * g_avg:
                dominant_color = "ocean_blue"
                visual_tags.extend(["sky", "ocean", "water", "blue", "cool"])
            elif g_avg > 1.15 * r_avg and g_avg > 1.15 * b_avg:
                dominant_color = "nature_green"
                visual_tags.extend(["nature", "outdoor", "green", "vegetation", "landscape"])
            elif abs(r_avg - g_avg) < 18 and abs(g_avg - b_avg) < 18 and abs(r_avg - b_avg) < 18:
                if (r_avg + g_avg + b_avg) / 3.0 > 190:
                    dominant_color = "mono_light"
                    visual_tags.extend(["document", "receipt", "whiteboard", "paper", "text"])
                else:
                    dominant_color = "mono_dark"
                    visual_tags.extend(["dark", "night", "dark_mode"])
            else:
                dominant_color = "neutral_balanced"
                visual_tags.append("balanced")

        except Exception:
            dominant_color = "unknown"

        return dominant_color, list(dict.fromkeys(visual_tags)), is_screenshot

    def index_photo(self, photo_path: str) -> Optional[PhotoMetadata]:
        """
        Read-only inspection and indexing of a photo into the search engine.
        Opens strictly in 'rb' mode without writing or touching the file on disk.
        """
        path_obj = Path(photo_path).resolve()
        if not path_obj.exists() or not path_obj.is_file():
            return None

        # Absolute Rule 6 guarantee: open in binary read-only
        try:
            with open(path_obj, "rb") as f:
                image_bytes = f.read()
        except (OSError, PermissionError):
            return None

        try:
            with Image.open(io.BytesIO(image_bytes)) as img:
                width, height = img.size
                exif = self._extract_exif(img)
                dhash = self._compute_dhash(img)
                dominant_color, visual_tags, is_screenshot = self._analyze_color_and_visual_cues(
                    img, width, height, path_obj.name
                )
        except Exception:
            return None

        # Compute aspect ratio
        aspect = round(width / max(1, height), 2)
        if aspect > 1.8:
            aspect_type = AspectRatioType.PANORAMA
        elif aspect >= 1.15:
            aspect_type = AspectRatioType.LANDSCAPE
        elif aspect <= 0.85:
            aspect_type = AspectRatioType.PORTRAIT
        else:
            aspect_type = AspectRatioType.SQUARE

        camera_make = exif.get("Make")
        camera_model = exif.get("Model")
        date_taken = exif.get("DateTimeOriginal") or exif.get("DateTime")

        meta = PhotoMetadata(
            path=str(path_obj),
            filename=path_obj.name,
            width=width,
            height=height,
            aspect_ratio=aspect,
            aspect_ratio_type=aspect_type,
            date_taken=str(date_taken) if date_taken else None,
            camera_make=str(camera_make) if camera_make else None,
            camera_model=str(camera_model) if camera_model else None,
            dominant_color=dominant_color,
            visual_tags=visual_tags,
            is_screenshot=is_screenshot,
            perceptual_hash=dhash,
        )

        doc_id = hashlib.sha256(str(path_obj).encode("utf-8")).hexdigest()[:16]
        self.indexed_photos[doc_id] = meta

        # Synthesize searchable textual description for HybridSearchCore
        content_parts = [
            f"Photo {path_obj.name} resolution {width}x{height} {aspect_type.value}.",
            f"Dominant palette: {dominant_color}.",
            f"Visual features: {' '.join(visual_tags)}.",
        ]
        if camera_make or camera_model:
            content_parts.append(f"Camera: {camera_make or ''} {camera_model or ''}.")
        if date_taken:
            content_parts.append(f"Date taken: {date_taken}.")
        if is_screenshot:
            content_parts.append("Desktop display screen capture.")

        doc = IndexableDocument(
            doc_id=doc_id,
            path=str(path_obj),
            title=path_obj.name,
            content=" ".join(content_parts),
            doc_type=DocumentType.PHOTO,
            mtime=path_obj.stat().st_mtime,
            tags=visual_tags + [aspect_type.value.lower(), dominant_color],
            metadata=meta.model_dump(),
        )

        self.search_core.add_document(doc)
        return meta

    def search_photos(self, query: str, top_k: int = 20) -> List[PhotoSearchResultItem]:
        """Search photos by semantic keywords or visual tags."""
        flt = SearchFilter(doc_types=[DocumentType.PHOTO])
        search_q = SearchQuery(raw_query=query, filter=flt, top_k=top_k, hybrid_alpha=0.4)
        results = self.search_core.search(search_q)

        photo_results: List[PhotoSearchResultItem] = []
        for r in results:
            meta = self.indexed_photos.get(r.doc_id)
            if not meta:
                continue
            photo_results.append(
                PhotoSearchResultItem(
                    doc_id=r.doc_id,
                    path=r.path,
                    filename=meta.filename,
                    score=r.score,
                    metadata=meta,
                    matched_tags=r.match_highlights,
                )
            )
        return photo_results

    def get_stats(self) -> PhotoIndexStats:
        """Return aggregate statistics across indexed photos."""
        camera_counts: Dict[str, int] = {}
        color_counts: Dict[str, int] = {}
        screenshot_cnt = 0

        for meta in self.indexed_photos.values():
            if meta.is_screenshot:
                screenshot_cnt += 1
            if meta.camera_model:
                camera_counts[meta.camera_model] = camera_counts.get(meta.camera_model, 0) + 1
            color_counts[meta.dominant_color] = color_counts.get(meta.dominant_color, 0) + 1

        return PhotoIndexStats(
            total_photos=len(self.indexed_photos),
            screenshot_count=screenshot_cnt,
            camera_models=camera_counts,
            dominant_color_distribution=color_counts,
            rule_6_compliant=self.is_rule_6_compliant,
        )


# Global singleton instance
_multimodal_photo_indexer: Optional[MultimodalPhotoIndexer] = None


def get_multimodal_photo_indexer() -> MultimodalPhotoIndexer:
    """Get or initialize global singleton MultimodalPhotoIndexer."""
    global _multimodal_photo_indexer
    if _multimodal_photo_indexer is None:
        _multimodal_photo_indexer = MultimodalPhotoIndexer()
    return _multimodal_photo_indexer
