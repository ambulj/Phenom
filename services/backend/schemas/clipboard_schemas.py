"""
clipboard_schemas.py
Pydantic schemas for Phenom Sovereign Neural Semantic Clipboard (Milestone 63).
"""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ClipboardFormat(str, Enum):
    """Classification of clipboard content format."""
    TEXT = "text"
    CODE = "code"
    URL = "url"
    FILE_PATH = "file_path"
    TABLE = "table"
    IMAGE = "image"
    UNKNOWN = "unknown"


class RedactionType(str, Enum):
    """Categories of detected sensitive data."""
    API_KEY = "api_key"
    BEARER_TOKEN = "bearer_token"
    PRIVATE_KEY = "private_key"
    PASSWORD = "password"
    CREDIT_CARD = "credit_card"


class RedactedSpan(BaseModel):
    """Details of a detected and redacted sensitive span."""
    redaction_type: RedactionType
    start: int
    end: int
    mask: str


class RedactionReport(BaseModel):
    """Outcome of privacy redaction scanning."""
    original_char_count: int
    sanitized_text: str
    redactions: List[RedactedSpan] = Field(default_factory=list)
    has_redactions: bool = False


class ClipboardItem(BaseModel):
    """Canonical representation of an ingested and sanitized clipboard entry."""
    item_id: str
    timestamp: float
    raw_format: ClipboardFormat
    content_text: str
    char_count: int
    line_count: int
    source_app: Optional[str] = None
    source_title: Optional[str] = None
    language_hint: Optional[str] = None
    is_redacted: bool = False
    redactions: List[RedactedSpan] = Field(default_factory=list)
    tags: List[str] = Field(default_factory=list)
    content_hash: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ClipboardQueryFilter(BaseModel):
    """Query parameters for retrieving or searching clipboard history."""
    query: Optional[str] = None
    format_filter: Optional[ClipboardFormat] = None
    source_app: Optional[str] = None
    is_redacted: Optional[bool] = None
    limit: int = Field(default=50, ge=1, le=500)
    offset: int = Field(default=0, ge=0)
