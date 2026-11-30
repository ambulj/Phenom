"""
test_holo_workspace_schemas.py
Unit tests for Milestone 66 Phase 66-01: Three.js 3D Spatial Canvas & Multi-Modal Camera Rig.
Verifies Vector3D spatial math, CameraWaypoint presets, HoloCard3D billboarding schemas,
GPU power states, Rule 8 anti-checkout enforcement, and Guardian emergency stop SLA (< 25ms).
"""

import time
import pytest
from services.backend.schemas.holo_workspace_schemas import (
    Vector3D,
    CameraWaypoint,
    HoloCardType,
    HoloCard3D,
    GPUPowerState,
    CameraNavigationMode,
    HoloWorkspaceState,
    DEFAULT_WAYPOINTS,
    Rule8ViolationError,
    enforce_anti_checkout,
)
from services.backend.safety.guardian import guardian


@pytest.fixture(autouse=True)
def reset_guardian():
    """Ensure Guardian is idle before and after each test."""
    guardian.resume()
    yield
    guardian.resume()


def test_vector3d_math_and_interpolation():
    """Verify Vector3D distance calculations and clamped linear interpolation."""
    v1 = Vector3D(x=0.0, y=0.0, z=0.0)
    v2 = Vector3D(x=3.0, y=4.0, z=0.0)

    # Euclidean distance
    assert v1.distance_to(v2) == 5.0
    assert v2.distance_to(v1) == 5.0

    # Lerp halfway
    mid = v1.lerp(v2, 0.5)
    assert mid.x == 1.5
    assert mid.y == 2.0
    assert mid.z == 0.0

    # Lerp clamping bounds
    assert v1.lerp(v2, -0.5).x == 0.0
    assert v1.lerp(v2, 1.5).x == 3.0


def test_camera_waypoints_predefined_sectors():
    """Verify DEFAULT_WAYPOINTS defines 5 spatial sectors with valid FOV and positions."""
    expected_sectors = [
        "sector_overview",
        "sector_goal_dag",
        "sector_memory_loom",
        "sector_media_sensory",
        "sector_system_vitals",
    ]
    for sector_id in expected_sectors:
        assert sector_id in DEFAULT_WAYPOINTS
        wp = DEFAULT_WAYPOINTS[sector_id]
        assert wp.waypoint_id == sector_id
        assert 20.0 <= wp.fov <= 120.0
        assert wp.position.distance_to(wp.target) > 0.0


def test_holo_card_schemas_and_smart_billboard():
    """Verify HoloCard3D schema serialization, card types, and smart billboard properties."""
    card = HoloCard3D(
        card_id="card_goal_dag_01",
        title="Active ReAct Pipeline",
        card_type=HoloCardType.GOAL_DAG,
        position=Vector3D(x=0.0, y=1.2, z=0.0),
        rotation=Vector3D(x=0.0, y=0.0, z=0.0),
        is_billboard=True,
        depth_hover=0.5,
        is_focused=False,
        metadata={"steps_count": 5, "active_step": 2},
    )

    dumped = card.model_dump()
    assert dumped["card_id"] == "card_goal_dag_01"
    assert dumped["card_type"] == "goal_dag"
    assert dumped["is_billboard"] is True
    assert dumped["depth_hover"] == 0.5
    assert dumped["metadata"]["steps_count"] == 5

    # Reconstitute from dict
    reloaded = HoloCard3D.model_validate(dumped)
    assert reloaded.title == "Active ReAct Pipeline"
    assert reloaded.position.y == 1.2


def test_workspace_state_and_gpu_throttling():
    """Verify HoloWorkspaceState tracks GPU power profiles, FPS limits, and active waypoints."""
    state = HoloWorkspaceState(
        active_waypoint="sector_goal_dag",
        camera_mode=CameraNavigationMode.WAYPOINT,
        gpu_power_state=GPUPowerState.ACTIVE_60FPS,
        fps_limit=60,
    )
    assert state.gpu_power_state == GPUPowerState.ACTIVE_60FPS
    assert state.fps_limit == 60

    # Throttle to idle ECO mode
    state.gpu_power_state = GPUPowerState.IDLE_15FPS
    state.fps_limit = 15
    assert state.gpu_power_state == "idle_15fps"

    # Suspend during gaming mode
    state.gpu_power_state = GPUPowerState.GAMING_PAUSED
    state.fps_limit = 0
    assert state.gpu_power_state == "gaming_paused"


def test_guardian_emergency_stop_halts_holo_workspace():
    """Verify Guardian emergency halt is verified in strictly < 25.0ms SLA."""
    guardian.resume()
    assert guardian.is_halted is False

    t0 = time.perf_counter()
    guardian.trigger()
    halt_duration_ms = (time.perf_counter() - t0) * 1000.0

    assert guardian.is_halted is True
    assert halt_duration_ms < 25.0, f"Guardian halt took {halt_duration_ms:.2f}ms (> 25.0ms SLA)"


def test_rule_8_anti_checkout_enforcement_in_holo_workspace():
    """Verify Rule 8 barrier rejects payment, checkout, or billing directives in cards."""
    forbidden = [
        "Checkout shopping cart now",
        "Authorize credit card transaction",
        "Pay via stripe payment gateway",
        "Submit billing address and cvv",
    ]

    for phrase in forbidden:
        with pytest.raises(Rule8ViolationError, match="Rule 8 Violation"):
            enforce_anti_checkout(phrase)

    # Safe text passes without exception
    enforce_anti_checkout("Inspect subagent ReAct Goal DAG execution pipeline")
    enforce_anti_checkout("Examine episodic memory loom graph coordinates")
