"""
Phase 69-02: Autonomous Goal DAG Chaining, DreamEngine & 5-Min Repo Watcher Tests
Covers REQ-6902-1, REQ-6902-2, and REQ-6902-3.
"""

from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path

import pytest

from services.backend.orchestrator.autonomous_workflows import (
    GoalDAGChainedExecutor,
    IdleDreamConsolidator,
    RepoCIWatcher,
)
from services.backend.safety.guardian import guardian
from services.backend.schemas.mission_dag import DAGNode, MissionDAG


@pytest.mark.asyncio
async def test_goal_dag_chaining_and_auto_rollback_on_failure(tmp_path: Path):
    guardian.resume()
    target = tmp_path / "app.py"
    target.write_text("ORIGINAL_CODE", encoding="utf-8")

    dag = MissionDAG(
        mission_id="m-chain-1",
        goal="Edit file then verify",
        nodes=[
            DAGNode(node_id="n1", title="Modify file", tool_name="edit_step", tier=1),
            DAGNode(node_id="n2", title="Verify tests", tool_name="fail_step", tier=1, depends_on=["n1"]),
        ],
    )

    def _edit(_args):
        target.write_text("BROKEN_CODE", encoding="utf-8")
        return "edited"

    def _fail(_args):
        raise RuntimeError("Unit test failed")

    executor = GoalDAGChainedExecutor()
    res = await executor.execute_chain(
        dag,
        {"edit_step": _edit, "fail_step": _fail},
        reversible_files=[target],
    )
    assert res.completed is False
    assert res.rolled_back is True
    assert res.failed_node == "n2"
    assert target.read_text(encoding="utf-8") == "ORIGINAL_CODE"


def test_dream_consolidator_idle_quiet_hours_and_bak_backup(tmp_path: Path):
    guardian.resume()
    db_file = tmp_path / "memory.db"
    db_file.write_bytes(b"sqlite-data")

    # Skips during daytime non-quiet hours
    day_res = IdleDreamConsolidator.run_consolidation(
        db_file, cpu_pct=5.0, now=datetime(2026, 12, 1, 14, 0)
    )
    assert day_res.consolidated is False
    assert day_res.skipped_reason == "not_quiet_hours"

    # Runs during 23:30 quiet hours + idle CPU and creates .db.bak
    night_res = IdleDreamConsolidator.run_consolidation(
        db_file,
        cpu_pct=10.0,
        now=datetime(2026, 12, 1, 23, 30),
        prune_fn=lambda: 4,
    )
    assert night_res.consolidated is True
    assert night_res.pruned_records == 4
    assert night_res.backup_path is not None
    assert Path(night_res.backup_path).exists()


@pytest.mark.asyncio
async def test_repo_watcher_5min_quiet_hours_and_50_cycle_guardian_sla(tmp_path: Path):
    guardian.resume()
    watcher = RepoCIWatcher()
    assert watcher.poll_interval_sec == 300

    ws_events = []
    tg_msgs = []

    async def _ws(ev):
        ws_events.append(ev)

    async def _tg(msg):
        tg_msgs.append(msg)

    # Night quiet hours -> WS alert sent, Telegram suppressed
    res_night = await watcher.poll_once(
        tmp_path,
        check_fn=lambda: "CI build failed on Windows",
        ws_broadcaster=_ws,
        telegram_sender=_tg,
        now=datetime(2026, 12, 1, 23, 30),
    )
    assert res_night.dirty_or_failing is True
    assert res_night.ws_broadcast is True
    assert res_night.telegram_sent is False

    # Daytime -> both WS and Telegram sent
    res_day = await watcher.poll_once(
        tmp_path,
        check_fn=lambda: "CI build failed on Windows",
        ws_broadcaster=_ws,
        telegram_sender=_tg,
        now=datetime(2026, 12, 1, 14, 0),
    )
    assert res_day.telegram_sent is True
    assert len(tg_msgs) == 1

    for _ in range(50):
        t0 = time.perf_counter()
        guardian.trigger("phase69_02_sla")
        r = await watcher.poll_once(tmp_path, check_fn=lambda: "clean")
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        guardian.resume()
        assert r.halted is True
        assert elapsed_ms < 25.0
