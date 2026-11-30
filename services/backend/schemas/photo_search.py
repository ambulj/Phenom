"""Photo search schemas for Phenom Desktop Search (Milestone 54 Phase 3).

Enforces Rule 6: Photos are indexed and searched only.
"""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class AspectRatioType(str, Enum):
    """Aspect ratio category for photos."""
    LANDSCAPE = "LANDSCAPE"
    PORTRAIT = "PORTRAIT"
    SQUARE = "SQUARE"
    PANORAMA = "PANORAMA"


class PhotoMetadata(BaseModel):
    """Extracted EXIF and visual features for a photo."""
    path: str = Field(..., description="Absolute path to photo")
    filename: str = Field(..., description="File name")
    width: int = Field(default=0, description="Image width in pixels")
    height: int = Field(default=0, description="Image height in pixels")
    aspect_ratio: float = Field(default=1.0, description="Aspect ratio width / height")
    aspect_ratio_type: AspectRatioType = Field(default=AspectRatioType.LANDSCAPE)
    date_taken: Optional[str] = Field(default=None, description="ISO timestamp from EXIF DateTimeOriginal")
    camera_make: Optional[str] = Field(default=None, description="Camera manufacturer (e.g. Sony, Apple, Canon)")
    camera_model: Optional[str] = Field(default=None, description="Camera model (e.g. iPhone 15 Pro, A7 IV)")
    dominant_color: str = Field(default="neutral", description="Primary color tone (warm_amber, ocean_blue, nature_green, mono_dark, mono_light)")
    visual_tags: List[str] = Field(default_factory=list, description="Visual concept tags (sunset, screenshot, document, nature)")
    is_screenshot: bool = Field(default=False, description="Whether image has desktop screenshot characteristics")
    perceptual_hash: str = Field(default="", description="64-bit difference hash for visual similarity")


class PhotoSearchResultItem(BaseModel):
    """Single photo search result item."""
    doc_id: str = Field(..., description="Unique document ID in search index")
    path: str = Field(..., description="File path")
    filename: str = Field(..., description="File name")
    score: float = Field(..., description="Relevance score")
    metadata: PhotoMetadata = Field(..., description="Extracted photo metadata")
    matched_tags: List[str] = Field(default_factory=list, description="Matched visual or metadata tags")


class PhotoIndexStats(BaseModel):
    """Aggregate statistics for indexed photos."""
    total_photos: int = Field(default=0, description="Total indexed photos")
    screenshot_count: int = Field(default=0, description="Number of detected screenshots")
    camera_models: Dict[str, int] = Field(default_factory=dict, description="Distribution of camera models")
    dominant_color_distribution: Dict[str, int] = Field(default_factory=dict, description="Color category counts")
    rule_6_compliant: bool = Field(default=True, description="Strict Rule 6 guarantee: read-only, 0 mutations")
