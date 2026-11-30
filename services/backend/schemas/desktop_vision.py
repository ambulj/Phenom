"""
Pydantic Schemas for Sovereign Desktop Screen Vision & Windows UIA Automation (Milestone 56.0).
Provides data structures for Windows UIA controls, bounding coordinates,
active window metadata, and desktop hierarchy trees.
"""

from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class UIAControlType(str, Enum):
    BUTTON = "BUTTON"
    EDIT = "EDIT"
    DOCUMENT = "DOCUMENT"
    WINDOW = "WINDOW"
    MENU_ITEM = "MENU_ITEM"
    COMBO_BOX = "COMBO_BOX"
    TAB_ITEM = "TAB_ITEM"
    LIST_ITEM = "LIST_ITEM"
    CHECK_BOX = "CHECK_BOX"
    RADIO_BUTTON = "RADIO_BUTTON"
    TEXT = "TEXT"
    PANE = "PANE"
    TITLE_BAR = "TITLE_BAR"
    CUSTOM = "CUSTOM"
    UNKNOWN = "UNKNOWN"


class UIABoundingBox(BaseModel):
    """Bounding box coordinates of a desktop element in screen pixels."""
    left: int = Field(default=0, description="Left coordinate in screen pixels")
    top: int = Field(default=0, description="Top coordinate in screen pixels")
    right: int = Field(default=0, description="Right coordinate in screen pixels")
    bottom: int = Field(default=0, description="Bottom coordinate in screen pixels")
    width: int = Field(default=0, description="Element width in pixels")
    height: int = Field(default=0, description="Element height in pixels")
    center_x: int = Field(default=0, description="Horizontal center coordinate")
    center_y: int = Field(default=0, description="Vertical center coordinate")


class AccessibleControl(BaseModel):
    """Accessible UI element resolved via Microsoft UI Automation."""
    control_id: str = Field(description="Unique or synthesized identifier")
    name: str = Field(default="", description="Accessible name or label")
    automation_id: str = Field(default="", description="Windows AutomationId if declared")
    class_name: str = Field(default="", description="Window or control class name")
    control_type: UIAControlType = Field(default=UIAControlType.UNKNOWN, description="UIA control classification")
    bounding_box: UIABoundingBox = Field(default_factory=UIABoundingBox, description="Screen coordinates")
    is_enabled: bool = Field(default=True, description="Whether control is enabled and interactive")
    is_keyboard_focusable: bool = Field(default=False, description="Whether control can receive focus")
    has_keyboard_focus: bool = Field(default=False, description="Whether control currently has focus")
    depth: int = Field(default=0, description="Tree depth relative to root window")
    child_count: int = Field(default=0, description="Direct children count")


class WindowInfo(BaseModel):
    """Metadata representing an open or active desktop application window."""
    hwnd: int = Field(description="Window handle (HWND)")
    title: str = Field(default="", description="Window title bar text")
    class_name: str = Field(default="", description="Window class name")
    process_id: int = Field(default=0, description="Process ID (PID)")
    process_name: str = Field(default="", description="Binary or executable name")
    is_visible: bool = Field(default=True, description="Whether window is visible")
    is_active: bool = Field(default=False, description="Whether window is foreground/active")
    bounding_box: UIABoundingBox = Field(default_factory=UIABoundingBox, description="Window frame bounds")


class DesktopHierarchy(BaseModel):
    """Aggregated desktop layout containing active window and accessible controls."""
    active_window: Optional[WindowInfo] = Field(default=None, description="Current foreground window")
    open_windows: List[WindowInfo] = Field(default_factory=list, description="List of top-level application windows")
    total_controls: int = Field(default=0, description="Count of parsed controls in active tree")
    controls: List[AccessibleControl] = Field(default_factory=list, description="Flattened or hierarchical controls")
    scan_duration_ms: float = Field(default=0.0, description="Tree traversal latency in milliseconds")


class ControlSearchQuery(BaseModel):
    """Query parameters to locate a native control in the active window."""
    name: Optional[str] = Field(default=None, description="Exact or fuzzy name to match")
    automation_id: Optional[str] = Field(default=None, description="AutomationId string to match")
    control_type: Optional[UIAControlType] = Field(default=None, description="Control type filter")
    class_name: Optional[str] = Field(default=None, description="Class name filter")
    fuzzy: bool = Field(default=True, description="Whether to perform case-insensitive substring matching")
    max_results: int = Field(default=10, ge=1, le=100, description="Maximum number of matches to return")



class OCRToken(BaseModel):
    """Text token extracted via in-memory local OCR."""
    text: str = Field(description="Recognized text content")
    confidence: float = Field(ge=0.0, le=1.0, description="Confidence score from OCR model")
    bounding_box: UIABoundingBox = Field(description="Bounding box coordinates in image/screen space")


class ScreenPerceptionResult(BaseModel):
    """Result of visual screen/window perception."""
    hwnd: Optional[int] = Field(default=None, description="Window handle if scoped to a window")
    width: int = Field(default=0, description="Image width in pixels")
    height: int = Field(default=0, description="Image height in pixels")
    token_count: int = Field(default=0, description="Total number of extracted tokens")
    tokens: List[OCRToken] = Field(default_factory=list, description="Extracted OCR text tokens")
    scan_duration_ms: float = Field(default=0.0, description="Perception latency in milliseconds")


class GroundingMatch(BaseModel):
    """Visual or accessible element grounded to screen pixel coordinates."""
    query: str = Field(description="Original search text or target description")
    matched_text: str = Field(description="Actual matched text or label")
    confidence: float = Field(default=1.0, description="Matching confidence score")
    bounding_box: UIABoundingBox = Field(description="Bounding box coordinates")
    center_x: int = Field(description="Target center X coordinate for clicking")
    center_y: int = Field(description="Target center Y coordinate for clicking")
    source: str = Field(default="UIA", description="Perception source: 'UIA' or 'OCR'")



class DesktopActionType(str, Enum):
    """Supported native desktop automation action types."""
    CLICK_CONTROL = "CLICK_CONTROL"
    CLICK_COORDINATES = "CLICK_COORDINATES"
    TYPE_TEXT = "TYPE_TEXT"
    FOCUS_WINDOW = "FOCUS_WINDOW"


class DesktopActionRequest(BaseModel):
    """Specification for a native desktop input action."""
    action_type: DesktopActionType = Field(description="Action type to dispatch")
    hwnd: Optional[int] = Field(default=None, description="Target window HWND")
    control_id: Optional[str] = Field(default=None, description="Target accessible control ID")
    target_name: Optional[str] = Field(default=None, description="Target label, button text, or element description")
    x: Optional[int] = Field(default=None, description="Screen X coordinate for coordinate clicks")
    y: Optional[int] = Field(default=None, description="Screen Y coordinate for coordinate clicks")
    text: Optional[str] = Field(default=None, description="Text string to type")
    reason: str = Field(default="", description="Operator or agent rationale for executing this desktop action")


class DesktopActionResult(BaseModel):
    """Outcome of a dispatched desktop automation action."""
    success: bool = Field(description="Whether the action dispatched successfully")
    action_type: DesktopActionType = Field(description="Action type executed")
    target_description: str = Field(description="Description of target control or coordinates")
    execution_duration_ms: float = Field(default=0.0, description="Dispatch latency in milliseconds")
    error_message: Optional[str] = Field(default=None, description="Error details if action failed or blocked")



class WorkflowStep(BaseModel):
    """Single step in an automated or recorded cross-application desktop workflow."""
    step_number: int = Field(ge=1, description="Sequential step index")
    timestamp_iso: str = Field(description="ISO 8601 timestamp of step execution")
    window_title: str = Field(description="Target application window title")
    process_name: str = Field(description="Target process executable name")
    action_type: str = Field(description="Action dispatched, e.g. CLICK, TYPE, FOCUS")
    target_name: str = Field(description="Label or description of targeted element")
    details: Dict[str, Any] = Field(default_factory=dict, description="Metadata or coordinates")


class RecordedWorkflow(BaseModel):
    """Complete sequence of cross-application desktop interactions."""
    session_id: str = Field(description="Unique workflow recording session ID")
    title: str = Field(description="Descriptive title of workflow procedure")
    created_at: str = Field(description="Session start timestamp")
    duration_seconds: float = Field(default=0.0, description="Total recording duration")
    total_steps: int = Field(default=0, description="Step count")
    involved_apps: List[str] = Field(default_factory=list, description="Unique process names involved")
    steps: List[WorkflowStep] = Field(default_factory=list, description="Recorded interaction steps")


class WorkflowSummary(BaseModel):
    """Distilled workflow summary persisted to Obsidian vault."""
    slug: str = Field(description="Filesystem-safe identifier")
    title: str = Field(description="Title of procedure")
    vault_path: str = Field(description="Relative path inside Obsidian vault")
    step_count: int = Field(description="Number of steps documented")
    apps: List[str] = Field(default_factory=list, description="Applications used")
    markdown_content: str = Field(description="Complete Obsidian Markdown note with YAML frontmatter")
