"""
Pydantic Schemas for Sovereign Autonomous Local Browser Co-Pilot (Milestone 55.0).
Provides data structures for session configuration, navigation telemetry,
page metadata, and session lifecycle tracking.
"""

from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class BrowserLaunchMode(str, Enum):
    HEADLESS = "HEADLESS"
    HEADFUL = "HEADFUL"


class SessionStatus(str, Enum):
    INITIALIZING = "INITIALIZING"
    ACTIVE = "ACTIVE"
    IDLE = "IDLE"
    TERMINATED = "TERMINATED"
    CRASHED = "CRASHED"


class BrowserConfig(BaseModel):
    """Configuration for launching an ephemeral Playwright browser session."""
    mode: BrowserLaunchMode = Field(default=BrowserLaunchMode.HEADLESS, description="Headless or Headful launch mode")
    viewport_width: int = Field(default=1280, ge=640, le=3840, description="Viewport width in pixels")
    viewport_height: int = Field(default=800, ge=480, le=2160, description="Viewport height in pixels")
    user_agent: Optional[str] = Field(
        default="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 Phenom/55.0",
        description="Browser user agent string"
    )
    block_ads_and_trackers: bool = Field(default=True, description="Intercept and drop known ad and telemetry domains")
    block_heavy_media: bool = Field(default=False, description="Intercept and drop video/audio streams to minimize bandwidth")
    timeout_ms: int = Field(default=30000, ge=1000, le=120000, description="Navigation and action timeout in milliseconds")
    ephemeral_profile: bool = Field(default=True, description="Strict zero-trace ephemeral profile shredded upon disposal")


class PageMetadata(BaseModel):
    """Metadata captured from an active or navigated web page."""
    url: str = Field(description="Active page URL")
    title: str = Field(default="", description="Active page title")
    http_status: Optional[int] = Field(default=None, description="HTTP response status code")
    dom_content_loaded_ms: float = Field(default=0.0, description="DOM content loaded duration in ms")
    total_blocked_requests: int = Field(default=0, description="Number of ad/tracker network requests dropped")
    has_password_fields: bool = Field(default=False, description="Detected presence of password input elements")
    has_payment_fields: bool = Field(default=False, description="Detected presence of checkout or credit card inputs")


class NavigationResult(BaseModel):
    """Result of a browser navigation command."""
    session_id: str = Field(description="ID of the browser session")
    success: bool = Field(description="Whether navigation succeeded")
    metadata: PageMetadata = Field(description="Captured page metadata")
    error_message: Optional[str] = Field(default=None, description="Error message if navigation failed")


class BrowserSessionSummary(BaseModel):
    """High-level summary of an active or terminated browser session."""
    session_id: str = Field(description="Unique session identifier")
    mode: BrowserLaunchMode = Field(description="Headless or Headful launch mode")
    status: SessionStatus = Field(description="Current lifecycle status")
    active_url: Optional[str] = Field(default=None, description="Currently loaded URL")
    page_title: Optional[str] = Field(default=None, description="Currently loaded page title")
    started_at: str = Field(description="ISO timestamp of session launch")
    blocked_request_count: int = Field(default=0, description="Total ads/trackers blocked in this session")
    ephemeral_data_dir: Optional[str] = Field(default=None, description="Path to temporary session user data directory")
