"""
Phenom Proactive Desktop Copilot Schemas
Pydantic v2 data models for workspace observation, semantic delta detection,
and predictive goal proposals.
"""

from __future__ import annotations

import time
from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class WorkspaceCategory(str, Enum):
    """Categorized domain of active foreground application."""
    CODING = "coding"
    FINANCE = "finance"
    BROWSER = "browser"
    DOCUMENT = "document"
    TERMINAL = "terminal"
    GENERAL = "general"


class DeltaType(str, Enum):
    """Semantic type of workspace context transition."""
    WINDOW_SWITCH = "window_switch"
    DOCUMENT_OPEN = "document_open"
    CATEGORY_SHIFT = "category_shift"
    IDLE = "idle"


class WorkspaceContext(BaseModel):
    """Snapshot of current foreground desktop window and application state."""
    window_title: str = Field(default="", description="Foreground window title text")
    process_name: str = Field(default="", description="Executable name (e.g. Code.exe, excel.exe)")
    process_id: int = Field(default=0, description="Process identifier PID")
    document_path: Optional[str] = Field(default=None, description="Active file/document path if resolved")
    category: WorkspaceCategory = Field(default=WorkspaceCategory.GENERAL, description="Workspace category")
    timestamp: float = Field(default_factory=time.time, description="Observation timestamp")


class ContextTransitionEvent(BaseModel):
    """Emitted when workspace context transitions and remains stable."""
    event_id: str = Field(description="Unique transition event ID")
    previous_context: Optional[WorkspaceContext] = Field(default=None, description="Prior workspace context")
    current_context: WorkspaceContext = Field(description="New stabilized workspace context")
    delta_type: DeltaType = Field(description="Classification of transition delta")
    stabilized_after_sec: float = Field(description="Duration context was held before event fired")
    timestamp: float = Field(default_factory=time.time, description="Event emission timestamp")


class ProactiveSuggestion(BaseModel):
    """Proactive goal suggestion synthesized by the Copilot."""
    suggestion_id: str = Field(description="Unique suggestion ID")
    trigger_event_id: str = Field(description="Originating context transition event ID")
    category: WorkspaceCategory = Field(description="Relevant workspace category")
    goal_title: str = Field(description="Short human-friendly title of proposed goal")
    goal_prompt: str = Field(description="Detailed prompt suitable for ReActGoalOrchestrator")
    confidence: float = Field(description="Suggestion confidence score [0.0, 1.0]")
    proposed_tools: List[str] = Field(default_factory=list, description="Tools expected to be used")
    acoustic_cue: Optional[str] = Field(default=None, description="Polite phrase spoken aloud by TTS")
    created_at: float = Field(default_factory=time.time, description="Creation timestamp")
    dismissed: bool = Field(default=False, description="Whether user dismissed this proposal")
    accepted: bool = Field(default=False, description="Whether user accepted this proposal")
