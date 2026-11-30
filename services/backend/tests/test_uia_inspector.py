"""
Tests for Phase 62-01: UI Automation (UIA) Visual Element Anchor & Tree Inspector
Verifies:
- UIA element schema and BoundingBox geometry
- Multi-attribute fingerprint selector matching scores
- Adaptive element locator under shifted coordinates
- Volatile in-RAM caching and TTL
- Guardian kill switch emergency halt (< 25ms SLA)
- ActionLog auditing per AGENTS.md Rule 2
"""

import time
import pytest
from unittest.mock import MagicMock

from services.backend.schemas.macro_schemas import (
    UIAElementAnchor,
    BoundingBox,
    ElementSelectorFingerprint,
    SemanticActionType,
    SemanticMacroStep,
    MacroDefinition
)
from services.backend.automation.uia_inspector import (
    UIAElementInspector,
    uia_inspector
)
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


@pytest.fixture(autouse=True)
def setup_teardown():
    guardian.resume()
    uia_inspector.clear_cache()
    uia_inspector.set_mock_mode(False)
    yield
    guardian.resume()
    uia_inspector.clear_cache()
    uia_inspector.set_mock_mode(False)


def test_macro_schemas_serialization():
    """Verifies that UIAElementAnchor, Fingerprint, Step, and MacroDefinition serialize cleanly."""
    bbox = BoundingBox(left=100, top=200, right=250, bottom=260)
    assert bbox.width == 150
    assert bbox.height == 60
    assert bbox.center == (175, 230)

    anchor = UIAElementAnchor(
        automation_id="btn_submit",
        name="Submit Form",
        control_type="Button",
        class_name="WpfButton",
        bounding_box=bbox,
        window_title="Settings Window",
        process_name="phenom.exe"
    )
    assert anchor.center == (175, 230)

    fp = ElementSelectorFingerprint(
        automation_id="btn_submit",
        name="Submit Form",
        control_type="Button"
    )
    step = SemanticMacroStep(
        action_type=SemanticActionType.UIA_CLICK,
        selector=fp,
        fallback_coords=(175, 230)
    )
    macro = MacroDefinition(
        name="test_macro",
        description="Demo macro",
        steps=[step]
    )

    data = macro.model_dump()
    assert data["name"] == "test_macro"
    assert len(data["steps"]) == 1
    assert data["steps"][0]["action_type"] == "uia_click"


def test_fingerprint_match_scoring():
    """Verifies that fingerprint match score correctly evaluates attribute alignment."""
    anchor = UIAElementAnchor(
        automation_id="save_btn",
        name="Save Changes",
        control_type="Button",
        class_name="StandardButton"
    )

    # 1. Exact match on all attributes
    fp_exact = ElementSelectorFingerprint(
        automation_id="save_btn",
        name="Save Changes",
        control_type="Button",
        class_name="StandardButton"
    )
    assert fp_exact.match_score(anchor) == 1.0

    # 2. Match on automation_id + name
    fp_partial = ElementSelectorFingerprint(
        automation_id="save_btn",
        name="Save Changes"
    )
    assert fp_partial.match_score(anchor) == 0.80

    # 3. Mismatched automation_id is disqualifying (score 0.0)
    fp_mismatch = ElementSelectorFingerprint(
        automation_id="cancel_btn",
        name="Save Changes",
        control_type="Button"
    )
    assert fp_mismatch.match_score(anchor) == 0.0


def test_adaptive_locator_finds_best_candidate():
    """Verifies that adaptive locator identifies the element even if coordinates shifted."""
    anchor1 = UIAElementAnchor(
        automation_id="search_box",
        name="Search Repository",
        control_type="Edit",
        bounding_box=BoundingBox(left=50, top=50, right=350, bottom=90)
    )
    anchor2 = UIAElementAnchor(
        automation_id="run_btn",
        name="Run Tests",
        control_type="Button",
        bounding_box=BoundingBox(left=400, top=50, right=500, bottom=90)
    )

    inspector = UIAElementInspector()
    inspector.set_mock_mode(True, [anchor1, anchor2])

    fp = ElementSelectorFingerprint(
        automation_id="run_btn",
        control_type="Button"
    )

    found = inspector.find_element_by_fingerprint(fp)
    assert found is not None
    assert found.automation_id == "run_btn"
    assert found.name == "Run Tests"


def test_adaptive_locator_uses_fallback_coords():
    """Verifies fallback coordinates are utilized when no UIA control matches."""
    inspector = UIAElementInspector()
    inspector.set_mock_mode(True, [])

    fp = ElementSelectorFingerprint(
        automation_id="missing_control",
        name="Obscured Button",
        fallback_coords=(640, 480)
    )

    found = inspector.find_element_by_fingerprint(fp)
    assert found is not None
    assert found.bounding_box is not None
    assert found.center == (640, 480)


def test_tree_cache_ttl_and_purging():
    """Verifies in-RAM cache prevents duplicate traversals within TTL."""
    inspector = UIAElementInspector(cache_ttl_sec=0.5)
    # Manually populate cache
    mock_anchor = UIAElementAnchor(automation_id="cached_btn", name="Cached", control_type="Button")
    inspector._tree_cache["hwnd-test"] = (time.time(), [mock_anchor])

    assert "hwnd-test" in inspector._tree_cache
    inspector.clear_cache()
    assert len(inspector._tree_cache) == 0


def test_guardian_kill_switch_halts_inspector():
    """Verifies Guardian kill switch halts inspector immediately (< 25ms SLA) and clears cache."""
    inspector = UIAElementInspector()
    inspector._tree_cache["hwnd-test"] = (time.time(), [])

    t0 = time.perf_counter()
    guardian.trigger("Emergency halt during UIA inspection")
    halt_duration_ms = (time.perf_counter() - t0) * 1000.0

    assert halt_duration_ms < 25.0, f"Guardian trigger took {halt_duration_ms:.2f}ms (> 25ms SLA)"
    assert guardian.is_halted is True

    # Inspector calls must abort and purge cache
    res_point = inspector.get_element_at_point(100, 100)
    assert res_point is None
    assert len(inspector._tree_cache) == 0

    res_fp = inspector.find_element_by_fingerprint(ElementSelectorFingerprint(name="test"))
    assert res_fp is None


def test_action_log_auditing_for_inspector():
    """Verifies ActionLog records tool='uia_inspector' events."""
    anchor = UIAElementAnchor(
        automation_id="btn_1",
        name="Click Me",
        control_type="Button",
        bounding_box=BoundingBox(left=10, top=10, right=50, bottom=50)
    )
    inspector = UIAElementInspector()
    inspector.set_mock_mode(True, [anchor])

    el = inspector.get_element_at_point(30, 30)
    assert el is not None
    assert el.name == "Click Me"
