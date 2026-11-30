"""
holo_workspace_schemas.py
Pydantic schemas for Phenom Sovereign 3D Holo-Workspace & CyberHUD Adaptive Sensory Canvas (Milestone 66).
Models 3D camera waypoints, spatial transforms, holographic cards, and dynamic GPU power states.
"""

from __future__ import annotations

import math
import time
import re
from enum import Enum
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field


class Rule8ViolationError(Exception):
    """Raised when spatial workspace content violates Rule 8 anti-checkout restrictions."""
    pass


_CHECKOUT_PATTERN = re.compile(
    r"(?i)(?:\b|_)(checkout|pay|payment|purchase|buy|order|credit.?card|cvv|billing|stripe|paypal)(?:\b|_)",
)


def enforce_anti_checkout(text: str) -> None:
    """Enforces Rule 8 anti-checkout restrictions on card contents and search titles."""
    if _CHECKOUT_PATTERN.search(text):
        raise Rule8ViolationError(
            f"Rule 8 Violation: Payment, checkout, or billing directive detected in holographic workspace: '{text}'"
        )


class HoloCardType(str, Enum):
    """Categorical type for 3D holographic workspace cards."""
    GOAL_DAG = "goal_dag"
    SPOTLIGHT = "spotlight"
    WIDGET = "widget"
    MEDIA_SENSORY = "media_sensory"
    DOCUMENT_SPATIAL = "document_spatial"
    SYSTEM_VITALS = "system_vitals"
    MEMORY_LOOM = "memory_loom"


class CameraNavigationMode(str, Enum):
    """Camera navigation interaction mode."""
    ORBIT = "orbit"
    WAYPOINT = "waypoint"
    PAN_ZOOM = "pan_zoom"
    PARALLAX = "parallax"


class Vector3D(BaseModel):
    """3-dimensional vector in Three.js world space coordinates."""
    x: float = Field(default=0.0)
    y: float = Field(default=0.0)
    z: float = Field(default=0.0)

    def distance_to(self, other: Vector3D) -> float:
        """Euclidean distance to another Vector3D."""
        dx = self.x - other.x
        dy = self.y - other.y
        dz = self.z - other.z
        return math.sqrt(dx * dx + dy * dy + dz * dz)

    def lerp(self, target: Vector3D, alpha: float) -> Vector3D:
        """Linear interpolation between self and target with factor alpha [0.0, 1.0]."""
        alpha_clamped = max(0.0, min(1.0, alpha))
        return Vector3D(
            x=self.x + (target.x - self.x) * alpha_clamped,
            y=self.y + (target.y - self.y) * alpha_clamped,
            z=self.z + (target.z - self.z) * alpha_clamped,
        )


class CameraWaypoint(BaseModel):
    """Named spatial camera viewpoint preset for instantaneous or animated focus shifts."""
    waypoint_id: str
    name: str
    position: Vector3D
    target: Vector3D = Field(default_factory=Vector3D)
    fov: float = Field(default=60.0, ge=20.0, le=120.0)
    duration_ms: float = Field(default=800.0, ge=100.0, le=5000.0)


class HoloCard3D(BaseModel):
    """Holographic 3D card floating in spatial workspace canvas."""
    card_id: str
    title: str
    card_type: HoloCardType
    position: Vector3D
    rotation: Vector3D = Field(default_factory=Vector3D)
    scale: Vector3D = Field(default_factory=lambda: Vector3D(x=1.0, y=1.0, z=1.0))
    is_billboard: bool = Field(default=True, description="Automatically face camera on hover/focus")
    depth_hover: float = Field(default=0.0, ge=0.0, le=2.0, description="Z-axis lift on cursor hover")
    is_focused: bool = False
    metadata: Dict[str, Any] = Field(default_factory=dict)


class GPUPowerState(str, Enum):
    """Dynamic GPU throttling and render loop power profiles."""
    ACTIVE_120FPS = "active_120fps"
    ACTIVE_60FPS = "active_60fps"
    IDLE_15FPS = "idle_15fps"
    GAMING_PAUSED = "gaming_paused"


class HoloWorkspaceState(BaseModel):
    """Complete serialized telemetry state of the 3D Holo-Workspace canvas."""
    active_waypoint: str = "sector_overview"
    camera_mode: CameraNavigationMode = CameraNavigationMode.ORBIT
    camera_position: Vector3D = Field(default_factory=lambda: Vector3D(x=0.0, y=6.0, z=14.0))
    camera_target: Vector3D = Field(default_factory=Vector3D)
    gpu_power_state: GPUPowerState = GPUPowerState.ACTIVE_60FPS
    fps_limit: int = Field(default=60, ge=0, le=144)
    cards: List[HoloCard3D] = Field(default_factory=list)
    timestamp: float = Field(default_factory=time.time)


# Predefined Spatial Waypoints
DEFAULT_WAYPOINTS: Dict[str, CameraWaypoint] = {
    "sector_overview": CameraWaypoint(
        waypoint_id="sector_overview",
        name="Overview Orbit",
        position=Vector3D(x=0.0, y=6.0, z=14.0),
        target=Vector3D(x=0.0, y=0.0, z=0.0),
        fov=60.0,
    ),
    "sector_goal_dag": CameraWaypoint(
        waypoint_id="sector_goal_dag",
        name="Goal ReAct DAG",
        position=Vector3D(x=0.0, y=2.0, z=7.5),
        target=Vector3D(x=0.0, y=1.0, z=0.0),
        fov=50.0,
    ),
    "sector_memory_loom": CameraWaypoint(
        waypoint_id="sector_memory_loom",
        name="Memory Loom",
        position=Vector3D(x=-8.0, y=3.0, z=5.0),
        target=Vector3D(x=-3.0, y=0.5, z=0.0),
        fov=55.0,
    ),
    "sector_media_sensory": CameraWaypoint(
        waypoint_id="sector_media_sensory",
        name="Media & Sensory Radar",
        position=Vector3D(x=8.0, y=3.0, z=5.0),
        target=Vector3D(x=3.0, y=0.5, z=0.0),
        fov=55.0,
    ),
    "sector_system_vitals": CameraWaypoint(
        waypoint_id="sector_system_vitals",
        name="System Vitals",
        position=Vector3D(x=0.0, y=9.5, z=4.0),
        target=Vector3D(x=0.0, y=2.0, z=0.0),
        fov=55.0,
    ),
}
