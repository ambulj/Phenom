"""
Phase 66-02: Interactive Visual Goal DAG Streamer & Telegram Progress Broadcaster
Streams real-time MissionDAG node states (`holo_workspace.node_event`) to the
CyberHUD 3D/2D GoalDAGVisualizer and sends concise progress/completion summaries
to @Phenom_menalbot (respecting Gaming Mode and 23:00-07:00 Quiet Hours).
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Awaitable, Callable, Dict, List, Optional

from pydantic import BaseModel, Field

from services.backend.schemas.mission_dag import DAGNodeStatus, MissionDAG
from services.backend.safety.action_log import action_log
from services.backend.safety.guardian import guardian

logger = logging.getLogger("phenom.orchestrator.goal_dag_streamer")

WsBroadcaster = Callable[[Dict[str, Any]], Awaitable[None]]


class GoalDAGEdge(BaseModel):
    source: str
    target: str


class GoalDAGNodeSnapshot(BaseModel):
    node_id: str
    title: str
    tool_name: str
    tier: int
    status: str
    depends_on: List[str] = Field(default_factory=list)
    arguments: Dict[str, Any] = Field(default_factory=dict)
    result_preview: Optional[str] = None
    error: Optional[str] = None


class GoalDAGStreamEvent(BaseModel):
    type: str = "holo_workspace.node_event"
    mission_id: str
    goal: str
    progress_pct: float
    completed_count: int
    total_count: int
    halted: bool = False
    nodes: List[GoalDAGNodeSnapshot] = Field(default_factory=list)
    edges: List[GoalDAGEdge] = Field(default_factory=list)


def is_quiet_hours(now: Optional[datetime] = None) -> bool:
    """Returns True during late-night quiet hours (23:00 - 07:00 local time)."""
    dt = now or datetime.now()
    return dt.hour >= 23 or dt.hour < 7


class GoalDAGStreamer:
    """Broadcasts MissionDAG execution telemetry to WebSocket HUD & Telegram."""

    def __init__(self) -> None:
        self._broadcaster: Optional[WsBroadcaster] = None
        self._active_dags: Dict[str, MissionDAG] = {}

    def set_broadcaster(self, broadcaster: Optional[WsBroadcaster]) -> None:
        self._broadcaster = broadcaster

    def build_event(self, dag: MissionDAG) -> GoalDAGStreamEvent:
        """Serializes a MissionDAG into a typed GoalDAGStreamEvent."""
        if guardian.is_halted:
            raise RuntimeError("GoalDAGStreamer aborted: Guardian emergency stop engaged.")

        nodes_snap: List[GoalDAGNodeSnapshot] = []
        edges: List[GoalDAGEdge] = []
        completed = 0

        for n in dag.nodes:
            status_str = n.status.value if hasattr(n.status, "value") else str(n.status)
            if status_str in ("completed", "skipped"):
                completed += 1
            res_preview = str(n.result)[:200] if n.result is not None else None
            nodes_snap.append(
                GoalDAGNodeSnapshot(
                    node_id=n.node_id,
                    title=n.title,
                    tool_name=n.tool_name,
                    tier=n.tier,
                    status=status_str,
                    depends_on=list(n.depends_on),
                    arguments=dict(n.arguments),
                    result_preview=res_preview,
                    error=n.error,
                )
            )
            for dep in n.depends_on:
                edges.append(GoalDAGEdge(source=dep, target=n.node_id))

        total = len(dag.nodes)
        pct = round((completed / total) * 100.0, 1) if total > 0 else 0.0
        return GoalDAGStreamEvent(
            mission_id=dag.mission_id,
            goal=dag.goal,
            progress_pct=pct,
            completed_count=completed,
            total_count=total,
            halted=False,
            nodes=nodes_snap,
            edges=edges,
        )

    async def emit_dag_snapshot(
        self,
        dag: MissionDAG,
        notify_telegram: bool = True,
        now: Optional[datetime] = None,
    ) -> GoalDAGStreamEvent:
        """Broadcasts DAG snapshot to HUD WebSocket and optionally streams to Telegram."""
        event = self.build_event(dag)
        self._active_dags[dag.mission_id] = dag

        action_log.log_action(
            tool="goal_dag_streamer",
            tier=0,
            args={
                "mission_id": dag.mission_id,
                "completed": event.completed_count,
                "total": event.total_count,
                "progress_pct": event.progress_pct,
            },
            decision="auto",
            result_status="EMITTED",
            source="system",
        )

        if self._broadcaster is not None:
            try:
                await self._broadcaster(event.model_dump())
            except Exception as exc:
                logger.warning("Failed to broadcast GoalDAG event: %s", exc)

        if notify_telegram:
            await self._maybe_notify_telegram(event, now=now)

        return event

    async def update_node_status(
        self,
        dag: MissionDAG,
        node_id: str,
        status: DAGNodeStatus,
        result: Any = None,
        error: Optional[str] = None,
        notify_telegram: bool = True,
        now: Optional[datetime] = None,
    ) -> GoalDAGStreamEvent:
        """Updates a node's execution status and emits a live DAG delta."""
        if guardian.is_halted:
            raise RuntimeError("GoalDAGStreamer update aborted: Guardian emergency stop engaged.")

        node = dag.get_node(node_id)
        if node is None:
            raise KeyError(f"DAGNode '{node_id}' not found in mission '{dag.mission_id}'")

        node.status = status
        if result is not None:
            node.result = result
        if error is not None:
            node.error = error

        return await self.emit_dag_snapshot(dag, notify_telegram=notify_telegram, now=now)

    async def _maybe_notify_telegram(
        self,
        event: GoalDAGStreamEvent,
        now: Optional[datetime] = None,
    ) -> bool:
        """Streams concise Goal DAG progress/completion to @Phenom_menalbot unless suppressed."""
        has_failure = any(n.status == "failed" for n in event.nodes)
        is_complete = event.total_count > 0 and event.completed_count == event.total_count

        # Suppress non-urgent progress updates during Gaming Mode or Quiet Hours (23:00-07:00)
        gaming_active = False
        try:
            from services.backend.resource.vram_manager import vram_manager
            gaming_active = bool(vram_manager.gaming_mode_active)
        except Exception:
            pass

        if not has_failure and (gaming_active or is_quiet_hours(now)):
            return False

        try:
            from services.backend.remote.telegram_bot import telegram_controller
            if (
                not telegram_controller.is_configured
                or telegram_controller.owner_id is None
                or telegram_controller.client is None
            ):
                return False

            if has_failure:
                failed_nodes = [n.title for n in event.nodes if n.status == "failed"]
                msg = (
                    f"⚠️ *Goal DAG Failed* ({event.completed_count}/{event.total_count})\n"
                    f"Goal: {event.goal[:80]}\n"
                    f"Failed: {', '.join(failed_nodes[:3])}"
                )
            elif is_complete:
                msg = (
                    f"✅ *Goal DAG Complete* ({event.completed_count}/{event.total_count}, 100%)\n"
                    f"Goal: {event.goal[:100]}"
                )
            else:
                running = [n.title for n in event.nodes if n.status == "running"]
                active_str = f" | Running: {running[0][:40]}" if running else ""
                msg = (
                    f"🛰️ *Goal DAG Progress*: {event.completed_count}/{event.total_count} "
                    f"({event.progress_pct}%){active_str}"
                )

            await telegram_controller.client.send_message(telegram_controller.owner_id, msg)
            return True
        except Exception as exc:
            logger.debug("Telegram GoalDAG notify skipped: %s", exc)
            return False


goal_dag_streamer = GoalDAGStreamer()
