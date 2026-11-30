"""
Pydantic Schemas for Cross-Process Context Fusion & Intelligent Clipboard Pipeline (Milestone 57.0).
Defines data contracts for clipboard management, structural data transformations,
active multi-app context snapshots, and safe cross-process data piping.
"""

from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class ClipboardContentType(str, Enum):
    """Categorization of clipboard content format."""
    TEXT = "TEXT"
    CODE = "CODE"
    JSON = "JSON"
    CSV = "CSV"
    MARKDOWN = "MARKDOWN"
    URL = "URL"
    UNKNOWN = "UNKNOWN"


class ClipboardItem(BaseModel):
    """A single captured entry in the encrypted clipboard history."""
    item_id: str = Field(description="Unique UUID identifier for this clipboard entry")
    content: str = Field(description="Captured content (with credentials redacted)")
    original_length: int = Field(ge=0, description="Character count before redaction")
    content_type: ClipboardContentType = Field(default=ClipboardContentType.TEXT, description="Detected content type")
    timestamp_iso: str = Field(description="ISO 8601 recording timestamp")
    is_redacted: bool = Field(default=False, description="Whether sensitive credentials were stripped")
    source_app: Optional[str] = Field(default=None, description="Application process that originated the copy")


class ClipboardHistoryQuery(BaseModel):
    """Query parameters to filter encrypted clipboard history."""
    limit: int = Field(default=20, ge=1, le=100, description="Max items to retrieve")
    content_type: Optional[ClipboardContentType] = Field(default=None, description="Optional type filter")
    search_query: Optional[str] = Field(default=None, description="Substring search query")


class ClipboardHistoryResult(BaseModel):
    """Result of querying encrypted clipboard history."""
    items: List[ClipboardItem] = Field(default_factory=list, description="Retrieved clipboard records")
    total_count: int = Field(default=0, description="Total matching items in database")
    active_clipboard_preview: str = Field(default="", description="Snippet of current active clipboard")


class DataFormat(str, Enum):
    """Supported structural data formats for polyglot transformer."""
    JSON = "JSON"
    CSV = "CSV"
    MARKDOWN_TABLE = "MARKDOWN_TABLE"
    YAML = "YAML"
    PYTHON_LITERAL = "PYTHON_LITERAL"
    HTML_TABLE = "HTML_TABLE"
    PLAIN_TEXT = "PLAIN_TEXT"


class TransformRequest(BaseModel):
    """Request to convert text from one structured format to another."""
    source_text: str = Field(description="Input raw or structured data string")
    source_format: Optional[DataFormat] = Field(default=None, description="Optional source format (auto-detected if None)")
    target_format: DataFormat = Field(description="Desired output format")


class TransformResult(BaseModel):
    """Result of structural data transformation."""
    success: bool = Field(description="Whether transformation succeeded")
    detected_format: DataFormat = Field(description="Inferred or declared input format")
    target_format: DataFormat = Field(description="Result format")
    transformed_text: str = Field(description="Converted data representation")
    row_count: Optional[int] = Field(default=None, description="Number of items or rows transformed")
    execution_duration_ms: float = Field(default=0.0, description="Transformation latency in milliseconds")
    error_message: Optional[str] = Field(default=None, description="Error details if parsing failed")


class ContextSnapshot(BaseModel):
    """Fused real-time multi-application state snapshot."""
    active_window_title: str = Field(description="Foreground application title")
    active_process_name: str = Field(description="Foreground executable name")
    active_hwnd: int = Field(description="Foreground window handle")
    browser_url: Optional[str] = Field(default=None, description="Active browser URL if browser is active")
    browser_title: Optional[str] = Field(default=None, description="Active browser page title")
    editor_file_path: Optional[str] = Field(default=None, description="Active IDE or editor file path")
    recent_clipboard_snippet: str = Field(description="Sanitized preview of latest clipboard content")
    timestamp_iso: str = Field(description="Capture timestamp")


class DataPipeRequest(BaseModel):
    """Request to safely inject data into a target application window."""
    target_hwnd: Optional[int] = Field(default=None, description="Target window HWND")
    target_process: Optional[str] = Field(default=None, description="Target process name (e.g. 'code.exe', 'notepad.exe')")
    data_to_pipe: str = Field(description="Data payload to inject")
    restore_clipboard: bool = Field(default=True, description="Whether to restore user's previous clipboard after paste")
    reason: str = Field(default="Cross-application data pipe", description="Rationale for injection")


class DataPipeResult(BaseModel):
    """Outcome of cross-application data piping."""
    success: bool = Field(description="Whether data was safely piped")
    target_application: str = Field(description="Target application name or title")
    characters_piped: int = Field(description="Total characters dispatched")
    execution_duration_ms: float = Field(default=0.0, description="Dispatch latency")
    clipboard_restored: bool = Field(default=True, description="Whether original clipboard was restored")
    error_message: Optional[str] = Field(default=None, description="Error message if blocked or failed")
