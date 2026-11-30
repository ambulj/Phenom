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


class BoundingBox(BaseModel):
    """Bounding box coordinates for an interactive element on screen."""
    x: float = Field(default=0.0, description="X coordinate in pixels")
    y: float = Field(default=0.0, description="Y coordinate in pixels")
    width: float = Field(default=0.0, description="Width in pixels")
    height: float = Field(default=0.0, description="Height in pixels")


class InteractiveElement(BaseModel):
    """Actionable DOM element with coordinate and selector mapping."""
    index: int = Field(description="Sequential index of element")
    tag_name: str = Field(description="HTML tag name (e.g., 'button', 'a', 'input')")
    element_type: str = Field(description="Classification: 'button', 'link', 'input', 'select', etc.")
    selector: str = Field(description="Unique or CSS selector for targeting the element")
    text_label: str = Field(default="", description="Visible text or aria-label")
    placeholder: Optional[str] = Field(default=None, description="Placeholder text for inputs")
    is_visible: bool = Field(default=True, description="Whether element is visible in viewport")
    is_clickable: bool = Field(default=True, description="Whether element can be clicked")
    bounding_box: BoundingBox = Field(default_factory=BoundingBox, description="Coordinate bounding box")


class ExtractedContent(BaseModel):
    """Clean markdown content extracted from a web page."""
    url: str = Field(description="Source URL")
    title: str = Field(default="", description="Page title")
    markdown: str = Field(description="Sanitized and converted markdown representation")
    headings: List[str] = Field(default_factory=list, description="Extracted heading outlines")
    extracted_length_chars: int = Field(default=0, description="Length of extracted markdown text")
    clutter_removed_nodes: int = Field(default=0, description="Number of boilerplate or clutter elements stripped")


class ExtractedInteractiveElements(BaseModel):
    """Collection of interactive DOM elements mapped on a page."""
    url: str = Field(description="Source URL")
    total_elements: int = Field(default=0, description="Total number of interactive elements discovered")
    elements: List[InteractiveElement] = Field(default_factory=list, description="List of mapped elements")


class CheckoutRiskCategory(str, Enum):
    SAFE = "SAFE"
    CART_ADDITION = "CART_ADDITION"
    CHECKOUT_PAYMENT = "CHECKOUT_PAYMENT"
    FINANCIAL_CREDENTIAL = "FINANCIAL_CREDENTIAL"
    PASSWORD_ENTRY = "PASSWORD_ENTRY"


class BarrierAssessment(BaseModel):
    """Assessment produced by the anti-checkout safety shield."""
    allowed: bool = Field(description="Whether the requested browser action is permissible")
    category: CheckoutRiskCategory = Field(description="Risk classification")
    matched_pattern: Optional[str] = Field(default=None, description="Regex or pattern that triggered classification")
    risk_explanation: str = Field(description="Human-readable safety explanation")


class PageFinancialRiskReport(BaseModel):
    """Report detailing detected payment, checkout, or credential risks on a web page."""
    url: str = Field(description="Scanned page URL")
    is_checkout_detected: bool = Field(description="Whether checkout flow or purchase forms were detected")
    is_payment_modal_present: bool = Field(description="Whether credit card or payment gateway modals are present")
    detected_fields: List[str] = Field(default_factory=list, description="List of detected financial/password input labels")
    detected_checkout_buttons: List[str] = Field(default_factory=list, description="Detected purchase or checkout buttons")
    detected_cart_buttons: List[str] = Field(default_factory=list, description="Detected allowable cart-filling buttons")


class ActionShieldResult(BaseModel):
    """Result of an action executed through the safety shield."""
    action_executed: bool = Field(description="Whether the browser action was safely executed")
    category: CheckoutRiskCategory = Field(description="Risk category evaluated")
    message: str = Field(description="Detailed outcome or block explanation")
    selector: str = Field(description="Target DOM selector")


class ResearchRequest(BaseModel):
    """Request for autonomous multi-source web research distillation."""
    topic: str = Field(description="Topic or question to research")
    urls: List[str] = Field(description="List of target website URLs to inspect")
    max_sources: int = Field(default=5, ge=1, le=20, description="Maximum number of sources to crawl")
    tags: List[str] = Field(default_factory=lambda: ["research"], description="Tags for Obsidian frontmatter")
    save_to_vault: bool = Field(default=True, description="Whether to write distilled note to vault/research/")


class DistilledResearchNote(BaseModel):
    """Synthesized research note formatted for Obsidian vault."""
    topic: str = Field(description="Research topic")
    title: str = Field(description="Clean note title")
    file_path: Optional[str] = Field(default=None, description="Absolute file path in Obsidian vault")
    frontmatter: Dict[str, Any] = Field(default_factory=dict, description="YAML frontmatter metadata")
    executive_summary: str = Field(description="High-level synthesized summary")
    key_findings: List[str] = Field(default_factory=list, description="Bullet points of key takeaways")
    data_points: List[str] = Field(default_factory=list, description="Metrics, figures, and technical specs")
    citations: List[Dict[str, str]] = Field(default_factory=list, description="List of source URLs and titles")
    full_markdown: str = Field(description="Complete generated Obsidian markdown note")
    saved_to_vault: bool = Field(default=False, description="Whether the note was saved to disk")


