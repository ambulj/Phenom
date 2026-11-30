"""
spatial_workspace_schemas.py
Pydantic schemas for Phenom Autonomous Multi-Modal Spatial Screen Workspace
and Visual Document Annotation Sentinel (Milestone 65).
"""

from enum import Enum
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field


class DocumentElementType(str, Enum):
    """Categorical type of visual document element."""
    HEADING = "heading"
    PARAGRAPH = "paragraph"
    TABLE = "table"
    FIGURE = "figure"
    SIGNATURE_BLOCK = "signature_block"
    HEADER_FOOTER = "header_footer"
    CALLOUT = "callout"


class AnnotationType(str, Enum):
    """Visual markup annotation types."""
    HIGHLIGHT = "highlight"
    STICKY_NOTE = "sticky_note"
    STAMP = "stamp"
    REDACTION = "redaction"
    POINTER_LASER = "pointer_laser"


class BoundingBox2D(BaseModel):
    """Normalized geometric bounding box [0.0, 1.0] relative to page width and height."""
    x: float = Field(ge=0.0, le=1.0, description="Normalized horizontal origin (left)")
    y: float = Field(ge=0.0, le=1.0, description="Normalized vertical origin (top)")
    w: float = Field(ge=0.0, le=1.0, description="Normalized width")
    h: float = Field(ge=0.0, le=1.0, description="Normalized height")

    @property
    def center_x(self) -> float:
        return self.x + self.w / 2.0

    @property
    def center_y(self) -> float:
        return self.y + self.h / 2.0

    def contains(self, px: float, py: float) -> bool:
        """Checks if a point (px, py) is inside this bounding box."""
        return (self.x <= px <= self.x + self.w) and (self.y <= py <= self.y + self.h)


class DocumentElementBox(BaseModel):
    """Geometric and semantic metadata for a single grounded document element."""
    element_id: str
    page_index: int = Field(ge=0, description="Zero-indexed document page number")
    element_type: DocumentElementType
    text_content: str = Field(default="", description="Sanitized extracted text snippet")
    bbox: BoundingBox2D
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class PageLayout(BaseModel):
    """Spatial layout configuration of a single document page."""
    page_index: int = Field(ge=0)
    width_px: int = Field(ge=1, description="Native page width in pixels")
    height_px: int = Field(ge=1, description="Native page height in pixels")
    elements: List[DocumentElementBox] = Field(default_factory=list)


class DocumentSpatialMap(BaseModel):
    """Complete spatial layout map of an open or processed document."""
    document_id: str
    title: str
    format: str = Field(description="Document format: pdf, docx, pptx, xlsx")
    page_count: int = Field(ge=1)
    pages: List[PageLayout] = Field(default_factory=list)
    created_at: float
    total_elements_count: int = 0


class AnnotationItem(BaseModel):
    """Visual markup annotation definition."""
    annotation_id: str
    document_id: str
    page_index: int = Field(ge=0)
    annotation_type: AnnotationType
    bbox: BoundingBox2D
    color: str = Field(default="#fef08a", description="Hex color code or RGBA string")
    content: Optional[str] = Field(default=None, description="Comment text or stamp label")
    created_by: str = Field(default="phenom_sentinel")
    created_at: float
    is_redacted: bool = False


class SpatialDwellState(BaseModel):
    """Real-time cursor pointer dwell state over a document."""
    document_id: str
    page_index: int
    cursor_x: float = Field(ge=0.0, le=1.0)
    cursor_y: float = Field(ge=0.0, le=1.0)
    active_element_id: Optional[str] = None
    dwell_duration_s: float = Field(ge=0.0)
    is_reading_focus: bool = False
    timestamp: float
