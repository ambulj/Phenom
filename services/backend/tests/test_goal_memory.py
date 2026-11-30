"""
Verification Suite for Phase 60-05: Memory Integration & Cross-Goal Context Recall
Tests:
- SQLCipher / SQLite database schema creation (goals, goal_steps, indices)
- Atomic CRUD operations for goals and fine-grained steps
- Keyword-based context recall (top-5 ranking, stopwords filtering)
- Privacy Firewall enforcement (cloud blocking for private recalled histories)
- Orchestrator integration (automatic step persistence to SQLCipher)
- REST endpoint recovery from encrypted database
"""

import os
import time
import uuid
import pytest
from typing import Dict, Any

from services.backend.schemas.goal_schemas import (
    GoalStatus,
    GoalStepType,
    GoalStep,
    GoalMemoryEntry,
    GoalStepEntry
)
from services.backend.goals.goal_memory import GoalMemoryManager
from services.backend.goals.context_injector import CrossGoalContextInjector
from services.backend.goals.orchestrator import ReActGoalOrchestrator
from services.backend.goals.model_router import MODEL_LOCAL_8B, MODEL_CLOUD_NEMOTRON
from services.backend.safety.guardian import guardian
from services.backend.safety.engine import SafetyExecutionEngine
from services.backend.safety.registry import registry, ToolDefinition
from services.backend.goals.goal_ws_router import get_goal_step_history


@pytest.fixture
def temp_db(tmp_path):
    """Provides a fresh isolated database file per test."""
    db_file = str(tmp_path / "test_goal_memory.db")
    mgr = GoalMemoryManager(db_path=db_file, encryption_key="0123456789abcdef0123456789abcdef")
    yield mgr
    if os.path.exists(db_file):
        try:
            os.remove(db_file)
        except Exception:
            pass


@pytest.fixture(autouse=True)
def clean_guardian():
    guardian.resume()
    yield
    guardian.resume()


def test_goal_memory_tables_creation(temp_db):
    """Verifies that goals and goal_steps tables and indexes are created properly."""
    with temp_db.get_connection() as conn:
        cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = [row[0] for row in cursor.fetchall()]
        assert "goals" in tables
        assert "goal_steps" in tables

        cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='index';")
        indices = [row[0] for row in cursor.fetchall()]
        assert "idx_goal_steps_goal_id" in indices
        assert "idx_goals_started_at" in indices


def test_goal_memory_atomic_crud(temp_db):
    """Verifies atomic insert and status update for goal master records."""
    goal_id = "goal-mem-01"
    start_ts = time.time()

    entry = GoalMemoryEntry(
        id=goal_id,
        goal_text="Compile quarterly finance audit",
        status=GoalStatus.RUNNING,
        model_used=MODEL_LOCAL_8B,
        started_at=start_ts
    )
    temp_db.save_goal(entry)

    stored = temp_db.get_goal(goal_id)
    assert stored is not None
    assert stored["id"] == goal_id
    assert stored["goal_text"] == "Compile quarterly finance audit"
    assert stored["status"] == "running"
    assert stored["completed_at"] is None

    # Update to terminal state
    end_ts = time.time()
    temp_db.update_goal_status(
        goal_id=goal_id,
        status="completed",
        completed_at=end_ts,
        duration_ms=450.0
    )

    updated = temp_db.get_goal(goal_id)
    assert updated["status"] == "completed"
    assert updated["completed_at"] == end_ts
    assert updated["duration_ms"] == 450.0


def test_goal_steps_atomic_append_and_ordering(temp_db):
    """Verifies atomic append of thoughts, actions, and observations with proper chronological sequencing."""
    goal_id = "goal-mem-02"
    temp_db.save_goal(
        GoalMemoryEntry(
            id=goal_id,
            goal_text="Multi-step test goal",
            status=GoalStatus.RUNNING,
            started_at=time.time()
        )
    )

    t0 = time.time()
    # 1. Thought
    temp_db.append_step(
        GoalStepEntry(
            id="step-01",
            goal_id=goal_id,
            sub_goal_name="sub_1",
            step_type=GoalStepType.THOUGHT,
            result_json='{"thought": "Inspecting directory structure"}',
            timestamp=t0
        )
    )

    # 2. Action
    temp_db.append_step(
        GoalStepEntry(
            id="step-02",
            goal_id=goal_id,
            sub_goal_name="sub_1",
            step_type=GoalStepType.ACTION,
            tool_name="list_files",
            tool_args_json='{"path": "C:/Reports"}',
            timestamp=t0 + 0.05
        )
    )

    # 3. Observation
    temp_db.append_step(
        GoalStepEntry(
            id="step-03",
            goal_id=goal_id,
            sub_goal_name="sub_1",
            step_type=GoalStepType.OBSERVATION,
            tool_name="list_files",
            result_json='{"files": ["q1.xlsx", "q2.xlsx"]}',
            timestamp=t0 + 0.10
        )
    )

    steps = temp_db.get_goal_steps(goal_id)
    assert len(steps) == 3
    assert steps[0]["step_type"] == "thought"
    assert steps[1]["step_type"] == "action"
    assert steps[1]["tool_name"] == "list_files"
    assert steps[1]["tool_args"] == {"path": "C:/Reports"}
    assert steps[2]["step_type"] == "observation"
    assert steps[2]["result"] == {"files": ["q1.xlsx", "q2.xlsx"]}


def test_search_goals_by_keywords(temp_db):
    """Verifies keyword matching across past goal titles with relevance ranking."""
    g1 = GoalMemoryEntry(id="g-1", goal_text="Process invoice reports for tax filing", status=GoalStatus.COMPLETED, started_at=100.0)
    g2 = GoalMemoryEntry(id="g-2", goal_text="Backup photo gallery to external SSD", status=GoalStatus.COMPLETED, started_at=110.0)
    g3 = GoalMemoryEntry(id="g-3", goal_text="Analyze tax deductions and invoice summary", status=GoalStatus.COMPLETED, started_at=120.0)

    temp_db.save_goal(g1)
    temp_db.save_goal(g2)
    temp_db.save_goal(g3)

    # Searching for 'tax' and 'invoice' -> g3 and g1 match both or one, g2 matches zero
    results = temp_db.search_goals_by_keywords(["tax", "invoice"], limit=5)
    assert len(results) == 2
    matched_ids = [r["id"] for r in results]
    assert "g-3" in matched_ids
    assert "g-1" in matched_ids
    assert "g-2" not in matched_ids


def test_context_injector_recall_local_allowed(temp_db):
    """Verifies that non-private recalled goals construct a clean context prefix for local routing."""
    temp_db.save_goal(
        GoalMemoryEntry(
            id="g-prior-1",
            goal_text="Build web application bundle with Vite",
            status=GoalStatus.COMPLETED,
            started_at=time.time()
        )
    )

    injector = CrossGoalContextInjector(memory=temp_db)
    res = injector.recall_context(
        current_goal="Build production Vite bundle for release",
        target_model=MODEL_LOCAL_8B
    )

    assert res["cloud_blocked"] is False
    assert len(res["recalled_goals"]) == 1
    assert "[PRIOR RELEVANT GOAL EXECUTION CONTEXT]" in res["context_prefix"]
    assert "Build web application bundle with Vite" in res["context_prefix"]


def test_context_injector_privacy_firewall_blocks_cloud(temp_db):
    """Verifies that any recalled goal history containing private PII/credentials blocks cloud injection."""
    # Storing a goal with private details
    temp_db.save_goal(
        GoalMemoryEntry(
            id="g-private",
            goal_text="Extract user Aadhaar number 2345 6789 0123 and secret API key sk-live-secret-key-12345",
            status=GoalStatus.COMPLETED,
            started_at=time.time()
        )
    )

    injector = CrossGoalContextInjector(memory=temp_db)
    res = injector.recall_context(
        current_goal="Extract user Aadhaar records",
        target_model=MODEL_CLOUD_NEMOTRON
    )

    # Must be blocked from Cloud Nemotron
    assert res["is_private"] is True
    assert res["cloud_blocked"] is True
    assert res["context_prefix"] == ""
    assert "Privacy Firewall" in res["rationale"]


@pytest.mark.asyncio
async def test_orchestrator_integration_persists_to_sqlcipher(temp_db):
    """Verifies that ReActGoalOrchestrator automatically commits goal and step records to SQLCipher."""
    from pydantic import BaseModel, Field

    class MockInspectArgs(BaseModel):
        query: str = Field(default="test")

    def mock_inspect_preview(args):
        return f"Mock inspecting: {args.get('query')}"

    def mock_inspect_handler(query: str = "test"):
        return {"status": "ok", "items": [f"item_{query}_1", f"item_{query}_2"]}

    if "test_goal_inspect_mem" not in registry.list_all():
        registry.register_tool_def(
            ToolDefinition(
                name="test_goal_inspect_mem",
                tier=0,
                description="Mock inspection tool for goal testing",
                args_schema=MockInspectArgs,
                preview_fn=mock_inspect_preview,
                handler_fn=mock_inspect_handler
            )
        )

    custom_engine = SafetyExecutionEngine()
    injector = CrossGoalContextInjector(memory=temp_db)
    orch = ReActGoalOrchestrator(
        engine=custom_engine,
        memory_manager=temp_db,
        context_injector=injector
    )

    step_idx = 0

    async def custom_decider(state):
        nonlocal step_idx
        step_idx += 1
        if step_idx == 1:
            return {
                "thought": "Querying test records",
                "is_final": False,
                "tool_name": "test_goal_inspect_mem",
                "tool_args": {"query": "items"}
            }
        else:
            return {
                "thought": "Finished query task",
                "is_final": True,
                "result_summary": "Extracted 2 items."
            }

    goal_res = await orch.run_goal("Perform memory verification test", decider=custom_decider)

    assert goal_res.status == GoalStatus.COMPLETED

    # Check database persistence
    db_goal = temp_db.get_goal(goal_res.goal_id)
    assert db_goal is not None
    assert db_goal["status"] == "completed"
    assert db_goal["duration_ms"] > 0

    db_steps = temp_db.get_goal_steps(goal_res.goal_id)
    # Thought 1, Action 1, Obs 1, Thought 2
    assert len(db_steps) >= 3


def test_rest_endpoint_reads_from_goal_memory(temp_db, monkeypatch):
    """Verifies that step history correctly retrieves from GoalMemoryManager when in-memory cache is empty."""
    from services.backend.goals import goal_memory
    monkeypatch.setattr(goal_memory, "goal_memory_manager", temp_db)

    test_gid = "goal-rest-test-01"
    temp_db.save_goal(GoalMemoryEntry(id=test_gid, goal_text="REST test", status=GoalStatus.COMPLETED, started_at=time.time()))
    temp_db.append_step(
        GoalStepEntry(
            id="st-01",
            goal_id=test_gid,
            step_type=GoalStepType.THOUGHT,
            result_json='{"thought": "Evaluating REST query"}',
            timestamp=time.time()
        )
    )

    result_steps = get_goal_step_history(test_gid)
    assert len(result_steps) == 1
    assert result_steps[0]["id"] == "st-01"
    assert result_steps[0]["step_type"] == "thought"
