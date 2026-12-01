"""Tests for Phase 66-02 GoalDAGStreamer & Telegram live progress streaming."""

from datetime import datetime
import time
import pytest

from services.backend.orchestrator.goal_dag_streamer import GoalDAGStreamer, is_quiet_hours
from services.backend.schemas.mission_dag import DAGNode, DAGNodeStatus, MissionDAG
from services.backend.safety.guardian import guardian


def _sample_dag() -> MissionDAG:
    return MissionDAG(
        mission_id="m-6602-test",
        goal="Analyze repository and run tests",
        nodes=[
            DAGNode(node_id="n1", title="Scan files", tool_name="list_dir", tier=0),
            DAGNode(node_id="n2", title="Run pytest", tool_name="run_tests", tier=1, depends_on=["n1"]),
        ],
    )


def test_build_event_serializes_nodes_and_edges():
    guardian.resume()
    streamer = GoalDAGStreamer()
    ev = streamer.build_event(_sample_dag())
    assert ev.mission_id == "m-6602-test"
    assert ev.total_count == 2
    assert ev.completed_count == 0
    assert ev.progress_pct == 0.0
    assert len(ev.edges) == 1
    assert ev.edges[0].source == "n1"
    assert ev.edges[0].target == "n2"


@pytest.mark.asyncio
async def test_update_node_status_broadcasts_ws_and_completes():
    guardian.resume()
    streamer = GoalDAGStreamer()
    broadcasted = []

    async def fake_ws(payload):
        broadcasted.append(payload)

    streamer.set_broadcaster(fake_ws)
    dag = _sample_dag()

    ev1 = await streamer.update_node_status(dag, "n1", DAGNodeStatus.completed, result="ok", notify_telegram=False)
    assert ev1.completed_count == 1
    assert ev1.progress_pct == 50.0
    assert len(broadcasted) == 1
    assert broadcasted[0]["type"] == "holo_workspace.node_event"

    ev2 = await streamer.update_node_status(dag, "n2", DAGNodeStatus.completed, result="all passed", notify_telegram=False)
    assert ev2.completed_count == 2
    assert ev2.progress_pct == 100.0


def test_guardian_halt_aborts_dag_streamer_under_sla():
    streamer = GoalDAGStreamer()
    guardian.trigger("Test halt")
    try:
        t0 = time.perf_counter()
        with pytest.raises(RuntimeError, match="Guardian"):
            streamer.build_event(_sample_dag())
        elapsed_ms = (time.perf_counter() - t0) * 1000
        assert elapsed_ms < 25.0
    finally:
        guardian.resume()


def test_quiet_hours_helper():
    assert is_quiet_hours(datetime(2026, 12, 1, 23, 30)) is True
    assert is_quiet_hours(datetime(2026, 12, 1, 3, 15)) is True
    assert is_quiet_hours(datetime(2026, 12, 1, 14, 0)) is False


@pytest.mark.asyncio
async def test_telegram_streaming_respects_quiet_hours_and_sends_during_day(monkeypatch):
    guardian.resume()
    streamer = GoalDAGStreamer()
    dag = _sample_dag()
    sent = []

    class FakeClient:
        async def send_message(self, chat_id, text):
            sent.append((chat_id, text))

    import services.backend.remote.telegram_bot as tb
    tb.telegram_controller.set_credentials("fake-tok", 12345)
    monkeypatch.setattr(tb.telegram_controller, "client", FakeClient())

    # Quiet hours (23:30) -> non-urgent progress suppressed
    await streamer.update_node_status(
        dag, "n1", DAGNodeStatus.running, notify_telegram=True, now=datetime(2026, 12, 1, 23, 30)
    )
    assert len(sent) == 0

    # Daytime (14:00) -> completion streamed to @Phenom_menalbot
    await streamer.update_node_status(
        dag, "n1", DAGNodeStatus.completed, notify_telegram=False
    )
    await streamer.update_node_status(
        dag, "n2", DAGNodeStatus.completed, notify_telegram=True, now=datetime(2026, 12, 1, 14, 0)
    )
    assert len(sent) == 1
    assert "Goal DAG Complete" in sent[0][1]
    assert sent[0][0] == 12345


@pytest.mark.asyncio
async def test_missing_node_raises_key_error():
    guardian.resume()
    streamer = GoalDAGStreamer()
    with pytest.raises(KeyError):
        await streamer.update_node_status(_sample_dag(), "does-not-exist", DAGNodeStatus.running, notify_telegram=False)
