"""
Phase 69-02: Autonomous Goal DAG Chaining, DreamEngine Consolidation & 5-Min Repo Watcher
- Multi-step Goal DAG execution with automatic .bak rollback on mid-chain failure
- Idle + quiet-hours DreamEngine SQLCipher consolidation with .db.bak backup first
- 5-minute quiet-hours-aware Git/CI watcher streaming alerts to CyberHUD + @Phenom_menalbot
"""

from __future__ import annotations

import logging
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Optional

from pydantic import BaseModel, Field

from services.backend.ergonomics.daily_driver import IDLE_CPU_THRESHOLD_PCT, QuietHoursPolicy
from services.backend.orchestrator.goal_dag_streamer import GoalDAGStreamer, WsBroadcaster
from services.backend.safety.action_log import action_log
from services.backend.safety.guardian import guardian
from services.backend.schemas.mission_dag import DAGNodeStatus, MissionDAG

logger = logging.getLogger("phenom.orchestrator.autonomous_workflows")

DEFAULT_POLL_INTERVAL_SEC = 300


class ChainedExecutionResult(BaseModel):
    mission_id: str
    completed: bool
    rolled_back: bool
    executed_nodes: List[str] = Field(default_factory=list)
    failed_node: Optional[str] = None
    halted: bool = False


class DreamConsolidationResult(BaseModel):
    consolidated: bool
    backup_path: Optional[str] = None
    pruned_records: int = 0
    skipped_reason: Optional[str] = None
    halted: bool = False


class RepoPollResult(BaseModel):
    checked: bool
    dirty_or_failing: bool = False
    summary: str = ""
    telegram_sent: bool = False
    ws_broadcast: bool = False
    halted: bool = False


class GoalDAGChainedExecutor:
    """Executes MissionDAG nodes in order and auto-rolls back reversible files on failure."""

    def __init__(self, streamer: Optional[GoalDAGStreamer] = None) -> None:
        self._streamer = streamer or GoalDAGStreamer()

    async def execute_chain(
        self,
        dag: MissionDAG,
        tool_registry: Dict[str, Callable[[Dict[str, Any]], Any]],
        reversible_files: Optional[List[Path]] = None,
        ws_broadcaster: Optional[WsBroadcaster] = None,
    ) -> ChainedExecutionResult:
        if guardian.is_halted:
            return ChainedExecutionResult(
                mission_id=dag.mission_id,
                completed=False,
                rolled_back=False,
                halted=True,
            )

        backups: Dict[Path, Path] = {}
        for fpath in reversible_files or []:
            if fpath.exists():
                bak = fpath.with_suffix(fpath.suffix + ".dag.bak")
                shutil.copy2(fpath, bak)
                backups[fpath] = bak

        executed: List[str] = []
        for node in dag.nodes:
            if guardian.is_halted:
                self._restore_backups(backups)
                return ChainedExecutionResult(
                    mission_id=dag.mission_id,
                    completed=False,
                    rolled_back=bool(backups),
                    executed_nodes=executed,
                    halted=True,
                )
            try:
                fn = tool_registry.get(node.tool_name)
                if fn is None:
                    raise KeyError(f"Tool not registered: {node.tool_name}")
                result = fn(node.arguments)
                await self._streamer.update_node_status(
                    dag,
                    node.node_id,
                    DAGNodeStatus.COMPLETED,
                    result=str(result)[:160],
                )
                executed.append(node.node_id)
            except Exception as exc:
                await self._streamer.update_node_status(
                    dag,
                    node.node_id,
                    DAGNodeStatus.FAILED,
                    error=str(exc),
                )
                rolled_back = self._restore_backups(backups)
                action_log.log_action(
                    tool="orchestrator.dag_rollback",
                    tier=1,
                    args={"mission_id": dag.mission_id, "failed_node": node.node_id},
                    decision="auto",
                    result_status="reverted" if rolled_back else "failed",
                )
                return ChainedExecutionResult(
                    mission_id=dag.mission_id,
                    completed=False,
                    rolled_back=rolled_back,
                    executed_nodes=executed,
                    failed_node=node.node_id,
                )

        return ChainedExecutionResult(
            mission_id=dag.mission_id,
            completed=True,
            rolled_back=False,
            executed_nodes=executed,
        )

    @staticmethod
    def _restore_backups(backups: Dict[Path, Path]) -> bool:
        restored = False
        for orig, bak in backups.items():
            if bak.exists():
                shutil.copy2(bak, orig)
                restored = True
        return restored


class IdleDreamConsolidator:
    """Runs DreamEngine SQLCipher consolidation only when idle + quiet hours (or forced)."""

    @staticmethod
    def run_consolidation(
        db_path: str | Path,
        cpu_pct: float = 10.0,
        now: Optional[datetime] = None,
        active_process: Optional[str] = None,
        force: bool = False,
        prune_fn: Optional[Callable[[], int]] = None,
    ) -> DreamConsolidationResult:
        if guardian.is_halted:
            return DreamConsolidationResult(consolidated=False, halted=True)

        quiet = QuietHoursPolicy().evaluate(now=now, active_process=active_process)
        if not force:
            if quiet.reason == "gaming_mode":
                return DreamConsolidationResult(consolidated=False, skipped_reason="gaming_mode")
            if not quiet.quiet:
                return DreamConsolidationResult(consolidated=False, skipped_reason="not_quiet_hours")
            if cpu_pct >= IDLE_CPU_THRESHOLD_PCT:
                return DreamConsolidationResult(consolidated=False, skipped_reason="cpu_busy")

        db = Path(db_path)
        backup_path: Optional[str] = None
        if db.exists():
            bak = db.with_suffix(db.suffix + ".bak")
            shutil.copy2(db, bak)
            backup_path = str(bak)

        pruned = int(prune_fn()) if prune_fn else 0
        action_log.log_action(
            tool="memory.dream_consolidate",
            tier=1,
            args={"db_path": str(db), "pruned": pruned},
            decision="auto",
            result_status="success",
        )
        return DreamConsolidationResult(
            consolidated=True,
            backup_path=backup_path,
            pruned_records=pruned,
        )


class RepoCIWatcher:
    """Polls Git/CI status every 5 minutes (quiet-hours aware) and alerts CyberHUD + Telegram."""

    def __init__(self, poll_interval_sec: int = DEFAULT_POLL_INTERVAL_SEC) -> None:
        self.poll_interval_sec = poll_interval_sec

    async def poll_once(
        self,
        repo_path: str | Path,
        check_fn: Optional[Callable[[], str]] = None,
        ws_broadcaster: Optional[WsBroadcaster] = None,
        telegram_sender: Optional[Callable[[str], Awaitable[None]]] = None,
        now: Optional[datetime] = None,
        active_process: Optional[str] = None,
    ) -> RepoPollResult:
        if guardian.is_halted:
            return RepoPollResult(checked=False, halted=True)

        if check_fn is not None:
            status_text = check_fn()
        else:
            proc = subprocess.run(
                ["git", "status", "-sb"],
                cwd=str(repo_path),
                capture_output=True,
                text=True,
                timeout=5.0,
                shell=False,
            )
            status_text = proc.stdout.strip()

        dirty = any(
            marker in status_text.lower()
            for marker in ("failed", "error", "behind", "modified", "untracked", " M ", "?? ")
        ) or len(status_text.splitlines()) > 1

        ws_sent = False
        tg_sent = False
        if dirty:
            if ws_broadcaster is not None:
                await ws_broadcaster({
                    "type": "repo.ci_alert",
                    "summary": status_text[:300],
                })
                ws_sent = True

            quiet = QuietHoursPolicy().evaluate(now=now, active_process=active_process)
            if not quiet.quiet and telegram_sender is not None:
                await telegram_sender(f"[Phenom Repo Watcher] {status_text[:300]}")
                tg_sent = True

        return RepoPollResult(
            checked=True,
            dirty_or_failing=dirty,
            summary=status_text[:300],
            telegram_sent=tg_sent,
            ws_broadcast=ws_sent,
        )
