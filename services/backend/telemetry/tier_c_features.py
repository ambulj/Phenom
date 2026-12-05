"""
Phenom Tier C Features (Items 25-34)
Enforces SAFETY.md Section 167:
- #25 Pre-fetching strictly Tier 0 read-only (tier > 0 rejected)
- #26 Ghost cursor preview strictly non-auto-dismiss (explicit confirm/cancel)
- #30/#31 Focus density strictly biometric-free (typing cadence + app-switch rate)
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# 25. Tier 0-Only Anticipatory Pre-Fetching
# ---------------------------------------------------------------------------

class PrefetchRequest(BaseModel):
    key: str = Field(min_length=1, max_length=120)
    source: str = Field(min_length=1, max_length=120)
    tier: int = 0


class PrefetchEntry(BaseModel):
    id: str
    key: str
    source: str
    tier: Literal[0] = 0
    cached_at: str


_prefetch_cache: Dict[str, PrefetchEntry] = {}


def queue_prefetch(req: PrefetchRequest) -> PrefetchEntry:
    if req.tier != 0:
        raise ValueError("SAFETY.md Section 167 violation: speculative pre-fetching is restricted to Tier 0 read-only.")
    entry = PrefetchEntry(
        id=str(uuid.uuid4()),
        key=req.key.strip(),
        source=req.source.strip(),
        tier=0,
        cached_at=datetime.now(timezone.utc).isoformat(),
    )
    _prefetch_cache[entry.key] = entry
    return entry


def list_prefetch_cache() -> List[PrefetchEntry]:
    return list(_prefetch_cache.values())


# ---------------------------------------------------------------------------
# 26. Non-Auto-Dismiss Ghost Cursor Preview
# ---------------------------------------------------------------------------

class GhostCursorPreviewRequest(BaseModel):
    action_label: str = Field(min_length=1, max_length=160)
    target_x: int = Field(ge=0)
    target_y: int = Field(ge=0)
    steps: List[str] = Field(default_factory=list)


class GhostCursorPreview(BaseModel):
    id: str
    action_label: str
    target_x: int
    target_y: int
    steps: List[str]
    auto_dismiss: Literal[False] = False
    status: Literal["pending_approval", "confirmed", "cancelled"] = "pending_approval"


_ghost_previews: Dict[str, GhostCursorPreview] = {}


def create_ghost_cursor_preview(req: GhostCursorPreviewRequest) -> GhostCursorPreview:
    preview = GhostCursorPreview(
        id=str(uuid.uuid4()),
        action_label=req.action_label.strip(),
        target_x=req.target_x,
        target_y=req.target_y,
        steps=req.steps[:10],
        auto_dismiss=False,
        status="pending_approval",
    )
    _ghost_previews[preview.id] = preview
    return preview


def resolve_ghost_cursor_preview(preview_id: str, approve: bool) -> GhostCursorPreview:
    if preview_id not in _ghost_previews:
        raise KeyError("Ghost cursor preview not found")
    preview = _ghost_previews[preview_id]
    preview.status = "confirmed" if approve else "cancelled"
    return preview


# ---------------------------------------------------------------------------
# 27. Multi-Monitor Awareness
# ---------------------------------------------------------------------------

class DisplayTarget(BaseModel):
    id: str
    name: str
    primary: bool
    width: int
    height: int


def get_display_targets() -> List[DisplayTarget]:
    return [
        DisplayTarget(id="display-1", name="Primary Command Display", primary=True, width=1920, height=1080),
    ]


# ---------------------------------------------------------------------------
# 28. Room-Aware Audio Output Switching
# ---------------------------------------------------------------------------

class AudioProfileState(BaseModel):
    room: Literal["desk", "headset", "living_room", "quiet_night"] = "desk"
    output_device: str = "Default Speakers"
    updated_at: str


_audio_state = AudioProfileState(
    room="desk",
    output_device="Default Speakers",
    updated_at=datetime.now(timezone.utc).isoformat(),
)


def set_audio_profile(room: Literal["desk", "headset", "living_room", "quiet_night"], output_device: str) -> AudioProfileState:
    global _audio_state
    _audio_state = AudioProfileState(
        room=room,
        output_device=output_device.strip() or "Default Speakers",
        updated_at=datetime.now(timezone.utc).isoformat(),
    )
    return _audio_state


def get_audio_profile() -> AudioProfileState:
    return _audio_state


# ---------------------------------------------------------------------------
# 29. AR-Style On-Screen Annotations
# ---------------------------------------------------------------------------

class ARAnnotationRequest(BaseModel):
    label: str = Field(min_length=1, max_length=120)
    x: int = Field(ge=0)
    y: int = Field(ge=0)
    w: int = Field(ge=1, default=120)
    h: int = Field(ge=1, default=40)


class ARAnnotation(ARAnnotationRequest):
    id: str


def create_ar_annotation(req: ARAnnotationRequest) -> ARAnnotation:
    return ARAnnotation(id=str(uuid.uuid4()), **req.model_dump())


# ---------------------------------------------------------------------------
# 30 & 31. Biometric-Free Focus Detection & Dynamic UI Density
# ---------------------------------------------------------------------------

class FocusSignalInput(BaseModel):
    typing_cpm: float = Field(ge=0.0, le=1000.0)
    app_switches_per_min: float = Field(ge=0.0, le=120.0)


class FocusDensityRecommendation(BaseModel):
    focus_state: Literal["deep_focus", "balanced", "fragmented"]
    recommended_density: Literal["compact", "balanced", "comfortable"]
    biometrics_used: Literal[False] = False
    rationale: str


def infer_focus_and_density(sig: FocusSignalInput) -> FocusDensityRecommendation:
    if sig.typing_cpm >= 180 and sig.app_switches_per_min <= 2.0:
        return FocusDensityRecommendation(
            focus_state="deep_focus",
            recommended_density="compact",
            rationale="High sustained typing cadence with minimal context switching.",
        )
    if sig.app_switches_per_min >= 8.0:
        return FocusDensityRecommendation(
            focus_state="fragmented",
            recommended_density="comfortable",
            rationale="Frequent app switching detected; widening UI breathing room.",
        )
    return FocusDensityRecommendation(
        focus_state="balanced",
        recommended_density="balanced",
        rationale="Steady nominal cadence.",
    )


# ---------------------------------------------------------------------------
# 32. Holographic Data Globe Telemetry (Consolidated)
# ---------------------------------------------------------------------------

class GlobeRegionPulse(BaseModel):
    region: str
    lat: float
    lon: float
    summary: str


def get_globe_telemetry() -> List[GlobeRegionPulse]:
    return [
        GlobeRegionPulse(region="IN-BLR", lat=12.97, lon=77.59, summary="Local Sovereign Node • Nominal"),
        GlobeRegionPulse(region="US-SJC", lat=37.34, lon=-121.89, summary="NVIDIA Cloud Endpoint • Standby"),
    ]


# ---------------------------------------------------------------------------
# 33. Voice-to-Visual Live Sketching
# ---------------------------------------------------------------------------

class VoiceSketchResponse(BaseModel):
    prompt: str
    mermaid: str
    node_count: int


def generate_voice_sketch(prompt: str) -> VoiceSketchResponse:
    parts = [p.strip() for p in re.split(r"\b(?:then|to|->|and)\b|,", prompt or "", flags=re.IGNORECASE) if p.strip()]
    if not parts:
        parts = ["Input", "Process", "Output"]
    parts = parts[:6]
    lines = ["flowchart LR"]
    for idx in range(len(parts) - 1):
        a = re.sub(r"[^a-zA-Z0-9 ]", "", parts[idx])[:28] or f"Step{idx+1}"
        b = re.sub(r"[^a-zA-Z0-9 ]", "", parts[idx + 1])[:28] or f"Step{idx+2}"
        lines.append(f'  N{idx}["{a}"] --> N{idx+1}["{b}"]')
    if len(parts) == 1:
        a = re.sub(r"[^a-zA-Z0-9 ]", "", parts[0])[:28] or "Idea"
        lines.append(f'  N0["{a}"]')
    return VoiceSketchResponse(prompt=prompt, mermaid="\n".join(lines), node_count=len(parts))
