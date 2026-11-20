"""
Spatial 3D Audio Positioning & Soundstage Engine
Milestone 52: Sovereign Embedded Local Speech & Zero-Latency Neural Audio Engine
Requirements: AUDIO-04.1, AUDIO-04.2, AUDIO-04.3

Guarantees:
- Real-time mapping of foreground window bounding boxes to 3D audio vectors (x, y, z).
- Multi-monitor dual-screen spanning with smooth HRTF azimuth and elevation interpolation.
- Fallback to centered stereo soundstage when window context is unanchored or backgrounded.
- Guardian emergency kill switch (<25ms SLA) compliance with instant center reset.
"""

from __future__ import annotations

import logging
import math
import threading
from typing import Any, Dict, Optional, Tuple, Union

from services.backend.safety.guardian import guardian
from services.backend.schemas.neural_audio import (
    MultiMonitorLayout,
    SpatialCoordinates3D,
    SpatialSoundstageConfig,
    SpatialSoundstageOrientation,
    SpatialSoundstageStatus,
)

logger = logging.getLogger("phenom.voice.spatial_audio_soundstage")


class SpatialAudioSoundstage:
    """
    Computes 3D spatial coordinates, azimuth, elevation, and stereo panning
    matching active application windows across multi-monitor setups.
    """

    def __init__(self, config: Optional[SpatialSoundstageConfig] = None):
        self.config = config or SpatialSoundstageConfig()
        self._lock = threading.Lock()

        # Cached smoothed orientation
        self._current_orientation = SpatialSoundstageOrientation(is_centered_fallback=True)
        self._active_window_title: Optional[str] = None
        self._total_repositions: int = 0
        self._is_active: bool = True

    def update_config(self, new_config: SpatialSoundstageConfig) -> None:
        """Update soundstage configuration parameters."""
        with self._lock:
            self.config = new_config

    def resolve_soundstage_position(
        self,
        bounding_box: Optional[Union[Dict[str, Any], Tuple[int, int, int, int]]] = None,
        window_title: Optional[str] = None,
        force_center: bool = False,
    ) -> SpatialSoundstageOrientation:
        """
        Calculates 3D spatial audio coordinates (x, y, z), azimuth, elevation, and stereo pan.
        If bounding_box is None, minimized, or force_center=True, smoothly centers to (0, 0, 1.0).
        """
        # Rule 3: Guardian Kill Switch check (<25ms SLA)
        if guardian.is_halted:
            return self._reset_to_center(fallback=True)

        if force_center or bounding_box is None:
            return self._smooth_to_center(fallback=True)

        # Parse bounding box
        left, top, right, bottom = self._parse_bounding_box(bounding_box)
        width = right - left
        height = bottom - top

        # If window has non-positive geometry (minimized/hidden), fall back to center
        if width <= 0 or height <= 0:
            return self._smooth_to_center(fallback=True)

        # Calculate window center
        center_x = (left + right) / 2.0
        center_y = (top + bottom) / 2.0

        # Calculate total desktop width based on monitor topology
        total_desktop_width = self.config.primary_width
        if self.config.layout == MultiMonitorLayout.DUAL_HORIZONTAL:
            total_desktop_width = self.config.primary_width + self.config.secondary_width
        elif self.config.layout == MultiMonitorLayout.TRIPLE_HORIZONTAL:
            total_desktop_width = self.config.primary_width + (2 * self.config.secondary_width)

        # Detect monitor index
        monitor_id = 0
        if center_x >= self.config.primary_width:
            monitor_id = 1

        # Normalize X to [-1.0, 1.0] across desktop width (left = -1.0, center = 0.0, right = 1.0)
        norm_x = ((center_x / total_desktop_width) * 2.0) - 1.0
        norm_x = max(-1.0, min(1.0, norm_x))

        # Normalize Y to [-1.0, 1.0] (top = +1.0, center = 0.0, bottom = -1.0)
        norm_y = 1.0 - ((center_y / max(self.config.primary_height, 1)) * 2.0)
        norm_y = max(-1.0, min(1.0, norm_y))

        # Z is distance in front of listener
        target_z = self.config.listener_distance_meters

        # Apply exponential moving average (smoothing) to prevent sudden acoustic jarring
        alpha = self.config.smoothing_alpha
        with self._lock:
            prev_coords = self._current_orientation.coordinates
            smooth_x = prev_coords.x + alpha * (norm_x - prev_coords.x)
            smooth_y = prev_coords.y + alpha * (norm_y - prev_coords.y)
            smooth_z = prev_coords.z + alpha * (target_z - prev_coords.z)

            # Compute spherical orientation angles
            # Azimuth: angle in horizontal plane (-90 left, +90 right)
            azimuth_rad = math.atan2(smooth_x, smooth_z)
            azimuth_deg = round(math.degrees(azimuth_rad), 2)

            # Elevation: angle in vertical plane (-45 down, +45 up)
            horiz_dist = math.sqrt(smooth_x**2 + smooth_z**2)
            elevation_rad = math.atan2(smooth_y, max(horiz_dist, 0.001))
            elevation_deg = round(math.degrees(elevation_rad), 2)

            euclidean_dist = round(math.sqrt(smooth_x**2 + smooth_y**2 + smooth_z**2), 3)
            stereo_pan = round(max(-1.0, min(1.0, smooth_x)), 3)

            orientation = SpatialSoundstageOrientation(
                coordinates=SpatialCoordinates3D(
                    x=round(smooth_x, 3),
                    y=round(smooth_y, 3),
                    z=round(smooth_z, 3),
                ),
                azimuth_deg=azimuth_deg,
                elevation_deg=elevation_deg,
                distance=euclidean_dist,
                pan_stereo=stereo_pan,
                hrtf_filtering_enabled=self.config.enable_hrtf,
                monitor_id=monitor_id,
                is_centered_fallback=False,
            )

            self._current_orientation = orientation
            self._active_window_title = window_title
            self._total_repositions += 1

        return orientation

    def _parse_bounding_box(self, bbox: Any) -> Tuple[int, int, int, int]:
        """Normalize bounding box to (left, top, right, bottom)."""
        if isinstance(bbox, dict):
            left = int(bbox.get("left", 0))
            top = int(bbox.get("top", 0))
            right = int(bbox.get("right", bbox.get("left", 0) + bbox.get("width", 0)))
            bottom = int(bbox.get("bottom", bbox.get("top", 0) + bbox.get("height", 0)))
            return left, top, right, bottom
        elif hasattr(bbox, "left") and hasattr(bbox, "top") and hasattr(bbox, "right") and hasattr(bbox, "bottom"):
            return int(bbox.left), int(bbox.top), int(bbox.right), int(bbox.bottom)
        elif isinstance(bbox, (list, tuple)) and len(bbox) >= 4:
            return int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3])
        return 0, 0, 0, 0

    def _smooth_to_center(self, fallback: bool = True) -> SpatialSoundstageOrientation:
        """Smoothly lerps coordinates toward neutral center (0, 0, 1.0)."""
        alpha = self.config.smoothing_alpha
        with self._lock:
            prev = self._current_orientation.coordinates
            smooth_x = prev.x + alpha * (0.0 - prev.x)
            smooth_y = prev.y + alpha * (0.0 - prev.y)
            smooth_z = prev.z + alpha * (self.config.listener_distance_meters - prev.z)

            # If very close to center, snap
            if abs(smooth_x) < 0.01:
                smooth_x = 0.0
            if abs(smooth_y) < 0.01:
                smooth_y = 0.0

            orientation = SpatialSoundstageOrientation(
                coordinates=SpatialCoordinates3D(
                    x=round(smooth_x, 3),
                    y=round(smooth_y, 3),
                    z=round(smooth_z, 3),
                ),
                azimuth_deg=0.0 if smooth_x == 0.0 else round(math.degrees(math.atan2(smooth_x, smooth_z)), 2),
                elevation_deg=0.0 if smooth_y == 0.0 else round(math.degrees(math.atan2(smooth_y, smooth_z)), 2),
                distance=round(smooth_z, 3),
                pan_stereo=round(smooth_x, 3),
                hrtf_filtering_enabled=self.config.enable_hrtf,
                monitor_id=0,
                is_centered_fallback=fallback,
            )
            self._current_orientation = orientation
            self._active_window_title = None

        return orientation

    def _reset_to_center(self, fallback: bool = True) -> SpatialSoundstageOrientation:
        """Instant hard reset to center (used by Guardian emergency stop)."""
        with self._lock:
            orientation = SpatialSoundstageOrientation(
                coordinates=SpatialCoordinates3D(x=0.0, y=0.0, z=self.config.listener_distance_meters),
                azimuth_deg=0.0,
                elevation_deg=0.0,
                distance=self.config.listener_distance_meters,
                pan_stereo=0.0,
                hrtf_filtering_enabled=self.config.enable_hrtf,
                monitor_id=0,
                is_centered_fallback=fallback,
            )
            self._current_orientation = orientation
            self._active_window_title = None
        return orientation

    def get_status(self) -> SpatialSoundstageStatus:
        """Return operational telemetry for the soundstage engine."""
        with self._lock:
            return SpatialSoundstageStatus(
                is_active=self._is_active,
                current_orientation=self._current_orientation,
                is_fallback_active=self._current_orientation.is_centered_fallback,
                active_window_title=self._active_window_title,
                target_monitor_id=self._current_orientation.monitor_id,
                total_repositions=self._total_repositions,
            )


# Global singleton instance
spatial_audio_soundstage = SpatialAudioSoundstage()
