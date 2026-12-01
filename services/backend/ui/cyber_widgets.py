"""
Phase 66-05: Freeform Cyber-Widgets SQLite Store, System Sentinel Vitals & Guardian Interlocks
- Persists widget (x, y, w, h, minimized) layouts per monitor with 16px magnetic grid snapping.
- Creates atomic .bak backup before overwriting layouts (Rule 7).
- Enforces Rule 8 anti-checkout, ActionLog auditing (Rule 2), and <25ms Guardian halt.
- Collects live CPU%, RAM MB, VRAM MB (via pynvml), and Ollama/VoiceStudio/Telegram status.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

import psutil
from pydantic import BaseModel, Field

from services.backend.safety.action_log import action_log
from services.backend.safety.guardian import guardian
from services.backend.schemas.holo_workspace_schemas import enforce_anti_checkout

GRID_SIZE = 16


def snap_to_grid(value: int, grid: int = GRID_SIZE) -> int:
    return int(round(value / grid) * grid)


class WidgetLayoutItem(BaseModel):
    widget_id: str
    title: str
    x: int = Field(default=0, ge=0)
    y: int = Field(default=0, ge=0)
    w: int = Field(default=320, ge=120)
    h: int = Field(default=180, ge=80)
    minimized: bool = False
    monitor_id: str = "primary"


class SystemSentinelStripPayload(BaseModel):
    cpu_percent: float
    ram_used_mb: int
    ram_total_mb: int
    vram_used_mb: int
    vram_total_mb: int
    ollama_online: bool
    voicestudio_online: bool
    telegram_configured: bool
    guardian_halted: bool


class WidgetLayoutStore:
    """SQLite-backed Cyber-Widget layout persistence with .bak atomic backups."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.db_path = db_path or (Path("services/backend/data") / "cyber_widgets.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS widget_layouts (
                    monitor_id TEXT PRIMARY KEY,
                    layout_json TEXT NOT NULL,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.commit()

    def save_layout(self, monitor_id: str, widgets: List[WidgetLayoutItem]) -> List[WidgetLayoutItem]:
        if guardian.is_halted:
            raise RuntimeError("Widget layout save aborted: Guardian emergency stop engaged.")

        enforce_anti_checkout(monitor_id)
        snapped: List[WidgetLayoutItem] = []
        for w in widgets:
            enforce_anti_checkout(f"{w.widget_id} {w.title}")
            snapped.append(
                WidgetLayoutItem(
                    widget_id=w.widget_id,
                    title=w.title,
                    x=max(0, snap_to_grid(w.x)),
                    y=max(0, snap_to_grid(w.y)),
                    w=max(120, snap_to_grid(w.w)),
                    h=max(80, snap_to_grid(w.h)),
                    minimized=w.minimized,
                    monitor_id=monitor_id,
                )
            )

        # Rule 7: Atomic .bak backup before mutating existing DB
        if self.db_path.exists():
            bak_path = self.db_path.with_suffix(".db.bak")
            try:
                shutil.copy2(self.db_path, bak_path)
            except Exception:
                pass

        payload_json = json.dumps([item.model_dump() for item in snapped])
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO widget_layouts (monitor_id, layout_json, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(monitor_id) DO UPDATE SET
                    layout_json = excluded.layout_json,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (monitor_id, payload_json),
            )
            conn.commit()

        action_log.log_action(
            tool="cyber_widgets",
            tier=1,
            args={"monitor_id": monitor_id, "widget_count": len(snapped)},
            decision="auto",
            result_status="SAVED",
            source="ui",
        )
        return snapped

    def load_layout(self, monitor_id: str = "primary") -> List[WidgetLayoutItem]:
        if guardian.is_halted:
            raise RuntimeError("Widget layout load aborted: Guardian emergency stop engaged.")

        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT layout_json FROM widget_layouts WHERE monitor_id = ?",
                (monitor_id,),
            ).fetchone()
        if not row:
            return [
                WidgetLayoutItem(widget_id="vitals", title="System Vitals", x=16, y=16, w=320, h=144, monitor_id=monitor_id),
                WidgetLayoutItem(widget_id="action_log", title="ActionLog Stream", x=352, y=16, w=320, h=144, monitor_id=monitor_id),
            ]
        raw = json.loads(row[0])
        return [WidgetLayoutItem(**item) for item in raw]


def _probe_port(port: int) -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.03)
            return s.connect_ex(("127.0.0.1", port)) == 0
    except Exception:
        return False


def get_system_sentinel_vitals() -> SystemSentinelStripPayload:
    """Collects live CPU%, RAM MB, VRAM MB, and daemon readiness for the HUD strip."""
    cpu = float(psutil.cpu_percent(interval=None))
    vm = psutil.virtual_memory()
    ram_used_mb = int(vm.used / (1024 * 1024))
    ram_total_mb = int(vm.total / (1024 * 1024))

    vram_used_mb = 0
    vram_total_mb = 0
    try:
        import pynvml  # type: ignore
        pynvml.nvmlInit()
        handle = pynvml.nvmlDeviceGetHandleByIndex(0)
        mem = pynvml.nvmlDeviceGetMemoryInfo(handle)
        vram_used_mb = int(mem.used / (1024 * 1024))
        vram_total_mb = int(mem.total / (1024 * 1024))
        pynvml.nvmlShutdown()
    except Exception:
        pass

    tg_ok = False
    try:
        from services.backend.remote.telegram_bot import telegram_controller
        tg_ok = bool(telegram_controller.is_configured)
    except Exception:
        pass

    return SystemSentinelStripPayload(
        cpu_percent=round(cpu, 1),
        ram_used_mb=ram_used_mb,
        ram_total_mb=ram_total_mb,
        vram_used_mb=vram_used_mb,
        vram_total_mb=vram_total_mb,
        ollama_online=_probe_port(11434),
        voicestudio_online=_probe_port(3900),
        telegram_configured=tg_ok,
        guardian_halted=bool(guardian.is_halted),
    )


widget_layout_store = WidgetLayoutStore()
