"""Tests for Phase 66-05 Cyber-Widgets SQLite persistence, .bak backup, System Sentinel, and 50-cycle Guardian SLA."""

from pathlib import Path
import time
import pytest

from services.backend.ui.cyber_widgets import (
    WidgetLayoutItem,
    WidgetLayoutStore,
    get_system_sentinel_vitals,
    snap_to_grid,
)
from services.backend.safety.guardian import guardian
from services.backend.schemas.holo_workspace_schemas import Rule8ViolationError


def test_widget_layout_snap_save_load_and_bak_backup(tmp_path: Path):
    guardian.resume()
    db_file = tmp_path / "widgets.db"
    store = WidgetLayoutStore(db_path=db_file)

    saved = store.save_layout(
        "primary",
        [WidgetLayoutItem(widget_id="vitals", title="System Vitals", x=19, y=31, w=325, h=149)],
    )
    assert saved[0].x == snap_to_grid(19)  # 16
    assert saved[0].y == snap_to_grid(31)  # 32
    assert db_file.with_suffix(".db.bak").exists()

    loaded = store.load_layout("primary")
    assert len(loaded) == 1
    assert loaded[0].x == 16
    assert loaded[0].y == 32


def test_widget_layout_rule8_anti_checkout(tmp_path: Path):
    guardian.resume()
    store = WidgetLayoutStore(db_path=tmp_path / "widgets_r8.db")
    with pytest.raises(Rule8ViolationError):
        store.save_layout(
            "primary",
            [WidgetLayoutItem(widget_id="checkout_box", title="Pay Now")],
        )


def test_system_sentinel_vitals_returns_valid_metrics():
    vitals = get_system_sentinel_vitals()
    assert vitals.ram_total_mb > 0
    assert vitals.cpu_percent >= 0.0
    assert isinstance(vitals.ollama_online, bool)
    assert isinstance(vitals.voicestudio_online, bool)


def test_50_cycle_guardian_halt_sla_for_widgets(tmp_path: Path):
    store = WidgetLayoutStore(db_path=tmp_path / "widgets_sla.db")
    latencies_ms = []
    for i in range(50):
        t0 = time.perf_counter()
        guardian.trigger(f"50-cycle halt #{i}")
        with pytest.raises(RuntimeError, match="Guardian"):
            store.load_layout("primary")
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)
        guardian.resume()

    avg_ms = sum(latencies_ms) / len(latencies_ms)
    assert avg_ms < 25.0
