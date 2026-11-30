"""
Unit test suite for Spatial 3D Audio Positioning & Soundstage Engine (Milestone 52 Phase 4).
Requirements: AUDIO-04.1, AUDIO-04.2, AUDIO-04.3
"""

import pytest

from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry
from services.backend.schemas.neural_audio import (
    MultiMonitorLayout,
    SpatialCoordinates3D,
    SpatialSoundstageConfig,
    SpatialSoundstageOrientation,
    SpatialSoundstageStatus,
)
from services.backend.voice.spatial_audio_soundstage import (
    SpatialAudioSoundstage,
    spatial_audio_soundstage,
)
from services.backend.tools.spatial_audio_tools import (
    resolve_spatial_soundstage_position,
    inspect_spatial_soundstage_state,
    configure_spatial_soundstage,
)


@pytest.fixture(autouse=True)
def reset_engine_and_guardian():
    """Ensure engine and guardian state are cleanly reset for each test."""
    guardian.resume()
    spatial_audio_soundstage.update_config(SpatialSoundstageConfig(smoothing_alpha=1.0))  # 1.0 for instant test evaluation
    spatial_audio_soundstage._reset_to_center(fallback=True)
    yield
    guardian.resume()
    spatial_audio_soundstage.update_config(SpatialSoundstageConfig(smoothing_alpha=0.30))
    spatial_audio_soundstage._reset_to_center(fallback=True)


def test_spatial_audio_schemas_validation():
    """Validates schemas for 3D coordinates, orientation, configuration, and telemetry."""
    coords = SpatialCoordinates3D(x=-0.5, y=0.2, z=0.8)
    assert coords.x == -0.5
    assert coords.y == 0.2
    assert coords.z == 0.8

    orientation = SpatialSoundstageOrientation(
        coordinates=coords,
        azimuth_deg=-32.5,
        elevation_deg=14.0,
        distance=0.96,
        pan_stereo=-0.5,
        hrtf_filtering_enabled=True,
        monitor_id=0,
        is_centered_fallback=False,
    )
    assert orientation.azimuth_deg == -32.5
    assert orientation.pan_stereo == -0.5

    cfg = SpatialSoundstageConfig(
        layout=MultiMonitorLayout.DUAL_HORIZONTAL,
        primary_width=1920,
        primary_height=1080,
        secondary_width=1920,
        secondary_height=1080,
        listener_distance_meters=0.75,
        smoothing_alpha=0.30,
    )
    assert cfg.layout == MultiMonitorLayout.DUAL_HORIZONTAL

    status = SpatialSoundstageStatus(
        is_active=True,
        current_orientation=orientation,
        is_fallback_active=False,
        target_monitor_id=0,
        total_repositions=5,
    )
    assert status.total_repositions == 5


def test_active_window_bounding_box_mapping():
    """Verifies mapping of window bounds to 3D audio coordinates (AUDIO-04.1)."""
    # Alpha=1.0 for direct un-smoothed coordinate mapping verification
    engine = SpatialAudioSoundstage(SpatialSoundstageConfig(
        layout=MultiMonitorLayout.SINGLE,
        primary_width=1920,
        primary_height=1080,
        smoothing_alpha=1.0,
    ))

    # 1. Left window: [0, 0, 600, 600]
    left_orient = engine.resolve_soundstage_position(
        bounding_box={"left": 0, "top": 0, "right": 600, "bottom": 600},
        window_title="Terminal Left",
    )
    assert left_orient.coordinates.x < 0.0
    assert left_orient.azimuth_deg < 0.0
    assert left_orient.pan_stereo < 0.0
    assert left_orient.is_centered_fallback is False

    # 2. Right window: [1320, 0, 1920, 600]
    right_orient = engine.resolve_soundstage_position(
        bounding_box={"left": 1320, "top": 0, "right": 1920, "bottom": 600},
        window_title="Browser Right",
    )
    assert right_orient.coordinates.x > 0.0
    assert right_orient.azimuth_deg > 0.0
    assert right_orient.pan_stereo > 0.0

    # 3. Center window: [460, 240, 1460, 840] (center is exactly (960, 540))
    center_orient = engine.resolve_soundstage_position(
        bounding_box={"left": 460, "top": 240, "right": 1460, "bottom": 840},
        window_title="Editor Center",
    )
    assert abs(center_orient.coordinates.x) < 0.05
    assert abs(center_orient.azimuth_deg) < 2.0


def test_dual_monitor_spanning_and_hrtf_interpolation():
    """Verifies multi-monitor spanning and smooth HRTF interpolation (AUDIO-04.2)."""
    # Dual 1080p monitors: total desktop width = 3840
    # Monitor 0: [0, 1920], Monitor 1: [1920, 3840]
    engine = SpatialAudioSoundstage(SpatialSoundstageConfig(
        layout=MultiMonitorLayout.DUAL_HORIZONTAL,
        primary_width=1920,
        primary_height=1080,
        secondary_width=1920,
        secondary_height=1080,
        smoothing_alpha=0.40,  # Test smooth interpolation
    ))

    # Step 1: Window on Primary Monitor (e.g. center = 960)
    orient1 = engine.resolve_soundstage_position(
        bounding_box={"left": 460, "top": 100, "right": 1460, "bottom": 900},
        window_title="Primary Code Editor",
    )
    assert orient1.monitor_id == 0

    # Step 2: Window moved to Secondary Monitor (e.g. center = 2880)
    # Total width 3840. Center 2880 is 75% across desktop -> normalized X is +0.50
    orient2 = engine.resolve_soundstage_position(
        bounding_box={"left": 2380, "top": 100, "right": 3380, "bottom": 900},
        window_title="Secondary Documentation",
    )
    assert orient2.monitor_id == 1
    # Check that coordinate interpolated smoothly towards positive X
    assert orient2.coordinates.x > orient1.coordinates.x
    assert orient2.azimuth_deg > orient1.azimuth_deg
    assert orient2.pan_stereo > orient1.pan_stereo


def test_centered_stereo_fallback():
    """Verifies fallback to centered soundstage when window is unanchored or backgrounded (AUDIO-04.3)."""
    engine = SpatialAudioSoundstage(SpatialSoundstageConfig(smoothing_alpha=1.0))

    # 1. Calling with None
    fallback_none = engine.resolve_soundstage_position(bounding_box=None)
    assert fallback_none.is_centered_fallback is True
    assert fallback_none.coordinates.x == 0.0
    assert fallback_none.azimuth_deg == 0.0
    assert fallback_none.pan_stereo == 0.0

    # 2. Calling with force_center=True
    fallback_force = engine.resolve_soundstage_position(
        bounding_box={"left": 0, "top": 0, "right": 500, "bottom": 500},
        force_center=True,
    )
    assert fallback_force.is_centered_fallback is True
    assert fallback_force.pan_stereo == 0.0

    # 3. Calling with zero-width / minimized window
    fallback_minimized = engine.resolve_soundstage_position(
        bounding_box={"left": 100, "top": 100, "right": 100, "bottom": 100},
    )
    assert fallback_minimized.is_centered_fallback is True


def test_guardian_kill_switch_instant_center_reset():
    """Verifies that Guardian kill switch immediately resets position to center (Rule 3)."""
    engine = SpatialAudioSoundstage(SpatialSoundstageConfig(
        layout=MultiMonitorLayout.SINGLE,
        primary_width=1920,
        primary_height=1080,
        smoothing_alpha=1.0,
    ))

    # Position on far right of single monitor
    orient = engine.resolve_soundstage_position(
        bounding_box={"left": 1500, "top": 100, "right": 1900, "bottom": 900},
    )
    assert orient.coordinates.x > 0.5

    # Trigger emergency kill switch
    guardian.trigger("Emergency killswitch during audio positioning")

    # Resolve under halt
    halt_orient = engine.resolve_soundstage_position(
        bounding_box={"left": 1500, "top": 100, "right": 1900, "bottom": 900},
    )
    assert halt_orient.is_centered_fallback is True
    assert halt_orient.coordinates.x == 0.0
    assert halt_orient.azimuth_deg == 0.0
    assert halt_orient.pan_stereo == 0.0


def test_registered_spatial_audio_tools():
    """Verifies tool registration, tier classifications, and safety execution."""
    t_resolve = registry.get("resolve_spatial_soundstage_position")
    assert t_resolve is not None
    assert t_resolve.tier == 0

    t_inspect = registry.get("inspect_spatial_soundstage_state")
    assert t_inspect is not None
    assert t_inspect.tier == 0

    t_config = registry.get("configure_spatial_soundstage")
    assert t_config is not None
    assert t_config.tier == 1

    # Execute resolve tool
    res = resolve_spatial_soundstage_position(
        bounding_box={"left": 100, "top": 100, "right": 800, "bottom": 800},
        window_title="VSCode Main",
    )
    assert "coordinates" in res
    assert "azimuth_deg" in res
    assert "pan_stereo" in res
    assert res["is_centered_fallback"] is False

    # Execute inspect tool
    status_res = inspect_spatial_soundstage_state()
    assert "current_orientation" in status_res
    assert "config" in status_res

    # Execute configure tool
    cfg_res = configure_spatial_soundstage(smoothing_alpha=0.45, primary_width=2560)
    assert cfg_res["success"] is True
    assert cfg_res["updated_config"]["smoothing_alpha"] == 0.45
    assert cfg_res["updated_config"]["primary_width"] == 2560
