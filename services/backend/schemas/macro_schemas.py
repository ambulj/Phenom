"""
Phenom Cross-Application GUI Macro Schemas
Defines Pydantic models for Windows UI Automation (UIA) element anchoring,
multi-attribute fingerprint selectors, and deterministic semantic macro steps.
"""

from __future__ import annotations

import time
import uuid
from enum import Enum
from typing import Dict, Any, List, Optional, Tuple
from pydantic import BaseModel, Field


class ControlTypeEnum(str, Enum):
    BUTTON = "Button"
    EDIT = "Edit"
    TEXT = "Text"
    WINDOW = "Window"
    PANE = "Pane"
    LIST = "List"
    LIST_ITEM = "ListItem"
    MENU = "Menu"
    MENU_ITEM = "MenuItem"
    TAB = "Tab"
    TAB_ITEM = "TabItem"
    CHECK_BOX = "CheckBox"
    COMBO_BOX = "ComboBox"
    DOCUMENT = "Document"
    CUSTOM = "Custom"
    GROUP = "Group"
    TREE = "Tree"
    TREE_ITEM = "TreeItem"
    HYPERLINK = "Hyperlink"
    UNKNOWN = "Unknown"


class BoundingBox(BaseModel):
    """Bounding box coordinates of a UI control."""
    left: int
    top: int
    right: int
    bottom: int
    width: int = 0
    height: int = 0

    def model_post_init(self, __context: Any) -> None:
        if self.width == 0:
            self.width = max(0, self.right - self.left)
        if self.height == 0:
            self.height = max(0, self.bottom - self.top)

    @property
    def center(self) -> Tuple[int, int]:
        return (self.left + self.width // 2, self.top + self.height // 2)


class UIAElementAnchor(BaseModel):
    """Immutable snapshot of a resolved Windows UI Automation element."""
    automation_id: Optional[str] = None
    name: Optional[str] = None
    control_type: str = "Unknown"
    class_name: Optional[str] = None
    bounding_box: Optional[BoundingBox] = None
    window_title: Optional[str] = None
    process_name: Optional[str] = None
    process_id: Optional[int] = None
    is_enabled: bool = True
    is_visible: bool = True
    hierarchy_depth: int = 0
    cached_at: float = Field(default_factory=time.time)

    @property
    def center(self) -> Optional[Tuple[int, int]]:
        return self.bounding_box.center if self.bounding_box else None


class ElementSelectorFingerprint(BaseModel):
    """
    Multi-attribute resilient selector fingerprint.
    Survives window repositioning, resizing, and DPI scaling.
    """
    automation_id: Optional[str] = None
    name: Optional[str] = None
    control_type: Optional[str] = None
    class_name: Optional[str] = None
    window_title_pattern: Optional[str] = None
    process_name: Optional[str] = None
    relative_path: Optional[str] = None
    fallback_coords: Optional[Tuple[int, int]] = None

    def match_score(self, anchor: UIAElementAnchor) -> float:
        """
        Calculates similarity match score [0.0, 1.0] between fingerprint and anchor.
        - Exact automation_id match: +0.45
        - Exact or case-insensitive name match: +0.30
        - Control type match: +0.15
        - Class name match: +0.10
        """
        score = 0.0

        if self.automation_id and anchor.automation_id:
            if self.automation_id == anchor.automation_id:
                score += 0.45
            else:
                return 0.0  # Mismatched explicit automation_id is disqualifying

        if self.name and anchor.name:
            if self.name == anchor.name:
                score += 0.30
            elif self.name.lower() in anchor.name.lower():
                score += 0.20

        if self.control_type and anchor.control_type:
            if self.control_type.lower() == anchor.control_type.lower():
                score += 0.15

        if self.class_name and anchor.class_name:
            if self.class_name.lower() == anchor.class_name.lower():
                score += 0.10

        return min(1.0, score)


class SemanticActionType(str, Enum):
    UIA_CLICK = "uia_click"
    UIA_DOUBLE_CLICK = "uia_double_click"
    UIA_RIGHT_CLICK = "uia_right_click"
    UIA_TYPE_TEXT = "uia_type_text"
    UIA_KEY_COMBO = "uia_key_combo"
    UIA_SCROLL = "uia_scroll"
    WAIT_FOR_ELEMENT = "wait_for_element"
    ASSERT_VALUE = "assert_value"
    WINDOW_FOCUS = "window_focus"


class SemanticMacroStep(BaseModel):
    """Deterministic, self-verifying macro step definition."""
    step_id: str = Field(default_factory=lambda: f"step-{uuid.uuid4().hex[:6]}")
    action_type: SemanticActionType
    selector: Optional[ElementSelectorFingerprint] = None
    fallback_coords: Optional[Tuple[int, int]] = None
    input_text: Optional[str] = None
    key_combo: Optional[str] = None
    scroll_direction: Optional[str] = "down"  # up, down, left, right
    scroll_amount: int = 3
    expected_value: Optional[str] = None
    assertion_property: Optional[str] = "name"  # name, value, is_enabled
    delay_ms: float = 100.0
    timeout_ms: float = 5000.0
    step_label: Optional[str] = None


class MacroParameterDefinition(BaseModel):
    """Dynamic parameter definition for template macros."""
    name: str
    type: str = "string"  # string, int, float, bool
    description: Optional[str] = None
    default_value: Optional[Any] = None
    required: bool = True


class MacroDefinition(BaseModel):
    """Complete, persisted macro workflow definition."""
    macro_id: str = Field(default_factory=lambda: f"macro-{uuid.uuid4().hex[:8]}")
    name: str
    description: Optional[str] = "Cross-Application GUI Automation Workflow"
    parameters: List[MacroParameterDefinition] = Field(default_factory=list)
    steps: List[SemanticMacroStep] = Field(default_factory=list)
    created_at: float = Field(default_factory=time.time)
    updated_at: float = Field(default_factory=time.time)
