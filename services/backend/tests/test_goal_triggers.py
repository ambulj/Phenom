"""
Verification Suite for Phase 60-04: Telegram & Voice Remote Triggers
Tests:
- Telegram /goal do, /goal status, /goal cancel command handling
- Single-user authorization enforcement for goal commands
- Source-based filtering of sub-goal progress updates (Telegram only, suppressed for desktop/voice)
- Voice goal trigger with confidence & ambiguity gating (< 0.60 threshold)
- Dual-channel unified notification dispatcher (Voice TTS + Telegram)
- Instantaneous Guardian E-Stop blocking (< 25ms SLA)
"""

import time
import pytest
from typing import List

from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log
from services.backend.schemas.telegram import (
    TelegramChat,
    TelegramMessage,
    TelegramUpdate,
    TelegramUser,
)
from services.backend.schemas.goal_schemas import GoalResult, GoalStatus
from services.backend.telegram.bot_controller import TelegramBotController
from services.backend.telegram.goal_handler import TelegramGoalHandler
from services.backend.telegram.goal_notifier import TelegramGoalNotifier
from services.backend.voice.goal_voice_trigger import VoiceGoalTrigger
from services.backend.goals.notifier import GoalUnifiedNotifier
from services.backend.goals.goal_ws_router import get_active_goals, cancel_goal_by_id

TEST_USER_ID = 777888999


class MockTTS:
    def __init__(self):
        self.spoken: List[str] = []

    def speak(self, text: str) -> None:
        self.spoken.append(text)


@pytest.fixture(autouse=True)
def clean_state():
    """Ensures clean Guardian state before and after each test."""
    guardian.resume()
    yield
    guardian.resume()


def create_test_update(sender_id: int, text: str) -> TelegramUpdate:
    return TelegramUpdate(
        update_id=1001,
        message=TelegramMessage(
            message_id=2001,
            from_user=TelegramUser(id=sender_id, first_name="Owner"),
            chat=TelegramChat(id=sender_id, type="private"),
            date=int(time.time()),
            text=text,
        )
    )


def test_telegram_goal_do_command():
    """Verifies that authorized /goal do triggers immediate acknowledgement and assigns a goal ID."""
    bot = TelegramBotController(authorized_user_id=TEST_USER_ID, dry_run=True)
    update = create_test_update(TEST_USER_ID, "/goal do Clean temp directory and compile report")
    res = bot.handle_update(update)

    assert res.success is True
    assert res.command == "/goal"
    assert "Starting goal:" in res.response_text
    assert "Clean temp directory and compile report" in res.response_text
    assert "goal-tg-" in res.response_text
    assert len(bot.outbound_messages) == 1
    assert "goal-tg-" in bot.outbound_messages[0].text


def test_telegram_goal_status_and_cancel():
    """Verifies that /goal status and /goal cancel inspect and manipulate active goals."""
    bot = TelegramBotController(authorized_user_id=TEST_USER_ID, dry_run=True)

    # 1. Start goal
    start_upd = create_test_update(TEST_USER_ID, "/goal do Prepare invoice documents")
    bot.handle_update(start_upd)
    active = get_active_goals()
    assert len(active) >= 1
    created_id = list(active.keys())[-1]

    # 2. Check status
    status_upd = create_test_update(TEST_USER_ID, "/goal status")
    stat_res = bot.handle_update(status_upd)
    assert stat_res.success is True
    assert created_id in stat_res.response_text

    # 3. Cancel goal
    cancel_upd = create_test_update(TEST_USER_ID, f"/goal cancel {created_id}")
    cancel_res = bot.handle_update(cancel_upd)
    assert cancel_res.success is True
    assert f"Goal `{created_id}` cancelled successfully" in cancel_res.response_text


def test_telegram_unauthorized_goal_dropped():
    """Ensures unauthorized senders are dropped silently without queuing outbound messages."""
    bot = TelegramBotController(authorized_user_id=TEST_USER_ID, dry_run=True)
    unauthorized_id = 111222333
    update = create_test_update(unauthorized_id, "/goal do Malicious goal")
    res = bot.handle_update(update)

    assert res.authorized is False
    assert res.success is False
    assert res.command == "UNAUTHORIZED_DROP"
    assert len(bot.outbound_messages) == 0


def test_telegram_subgoal_progress_source_filtering():
    """
    Verifies that sub-goal progress updates are queued to Telegram ONLY when source == 'telegram'.
    Desktop and voice executions suppress sub-goal progress to prevent phone notification spam.
    """
    bot = TelegramBotController(authorized_user_id=TEST_USER_ID, dry_run=True)
    notifier = TelegramGoalNotifier(controller=bot)

    # Remote Telegram execution -> notified
    sent_tg = notifier.notify_subgoal_progress(
        goal_id="goal-101",
        subgoal_name="fetch_stats",
        duration_ms=250.0,
        source="telegram"
    )
    assert sent_tg is True
    assert len(bot.outbound_messages) == 1
    assert "fetch_stats" in bot.outbound_messages[0].text
    assert "250ms" in bot.outbound_messages[0].text

    # Desktop execution -> suppressed
    sent_desktop = notifier.notify_subgoal_progress(
        goal_id="goal-102",
        subgoal_name="render_hud",
        duration_ms=120.0,
        source="desktop"
    )
    assert sent_desktop is False
    assert len(bot.outbound_messages) == 1  # Still 1, not queued

    # Voice execution -> suppressed
    sent_voice = notifier.notify_subgoal_progress(
        goal_id="goal-103",
        subgoal_name="query_db",
        duration_ms=90.0,
        source="voice"
    )
    assert sent_voice is False
    assert len(bot.outbound_messages) == 1  # Still 1, not queued


def test_voice_goal_trigger_confident():
    """Verifies that clear, high-confidence voice goals are accepted and confirmed verbally."""
    mock_tts = MockTTS()
    trigger = VoiceGoalTrigger(tts=mock_tts)

    res = trigger.handle_voice_prompt("Archive project logs and clean disk", confidence=0.92)

    assert res.accepted is True
    assert res.is_ambiguous is False
    assert res.goal_id is not None
    assert res.goal_id.startswith("goal-voice-")
    assert len(mock_tts.spoken) == 1
    assert "Starting goal: Archive project logs and clean disk" in mock_tts.spoken[0]


def test_voice_goal_trigger_ambiguity_gating():
    """Verifies that low confidence (<0.60) or vague prompts trigger a clarification question."""
    mock_tts = MockTTS()
    trigger = VoiceGoalTrigger(tts=mock_tts)

    # 1. Low confidence score
    res_low_conf = trigger.handle_voice_prompt("Organize downloads", confidence=0.48)
    assert res_low_conf.accepted is False
    assert res_low_conf.is_ambiguous is True
    assert "clarify" in res_low_conf.clarification_prompt.lower()
    assert len(mock_tts.spoken) == 1

    # 2. Vague text with high confidence
    res_vague = trigger.handle_voice_prompt("do that", confidence=0.98)
    assert res_vague.accepted is False
    assert res_vague.is_ambiguous is True
    assert len(mock_tts.spoken) == 2


def test_unified_notifier_completed():
    """Verifies that completed goals send verbal TTS confirmation AND a detailed Telegram summary."""
    mock_tts = MockTTS()
    bot = TelegramBotController(authorized_user_id=TEST_USER_ID, dry_run=True)
    notifier = GoalUnifiedNotifier(tts=mock_tts, telegram_controller=bot)

    res = GoalResult(
        goal_id="goal-done-01",
        goal_text="Consolidate financial statements",
        status=GoalStatus.COMPLETED,
        total_steps=4,
        duration_ms=1840.5,
        result_summary="All 4 financial statements compiled into Excel."
    )

    notifier.notify_completion(res, source="desktop")

    # Spoken aloud
    assert len(mock_tts.spoken) == 1
    assert "Goal complete: All 4 financial statements compiled into Excel." in mock_tts.spoken[0]

    # Sent to Telegram
    assert len(bot.outbound_messages) == 1
    tg_body = bot.outbound_messages[0].text
    assert "Goal Completed Successfully" in tg_body
    assert "Consolidate financial statements" in tg_body
    assert "1840ms" in tg_body
    assert "desktop" in tg_body


def test_unified_notifier_failed_and_cancelled():
    """Verifies dual voice + Telegram notifications for FAILED and CANCELLED terminal states."""
    mock_tts = MockTTS()
    bot = TelegramBotController(authorized_user_id=TEST_USER_ID, dry_run=True)
    notifier = GoalUnifiedNotifier(tts=mock_tts, telegram_controller=bot)

    # Failure
    res_fail = GoalResult(
        goal_id="goal-fail-01",
        goal_text="Synchronize cloud drive",
        status=GoalStatus.FAILED,
        total_steps=2,
        duration_ms=530.0,
        error_message="Network connection refused."
    )
    notifier.notify_completion(res_fail, source="telegram")
    assert "Goal failed: Network connection refused." in mock_tts.spoken[-1]
    assert "Goal Execution FAILED" in bot.outbound_messages[-1].text

    # Cancellation
    res_cancel = GoalResult(
        goal_id="goal-cancel-01",
        goal_text="Render 3D scene",
        status=GoalStatus.CANCELLED,
        total_steps=3,
        duration_ms=1200.0,
        error_message="User requested abort."
    )
    notifier.notify_completion(res_cancel, source="voice")
    assert "Goal cancelled at step 3" in mock_tts.spoken[-1]
    assert "Goal Cancelled" in bot.outbound_messages[-1].text


def test_guardian_halt_blocks_remote_and_voice_triggers():
    """Verifies that Guardian halt immediately rejects both Telegram and Voice goal triggers (< 25ms SLA)."""
    bot = TelegramBotController(authorized_user_id=TEST_USER_ID, dry_run=True)
    mock_tts = MockTTS()
    trigger = VoiceGoalTrigger(tts=mock_tts)

    # Trigger E-Stop
    t0 = time.perf_counter()
    guardian.trigger("Emergency user intervention")
    halt_duration_ms = (time.perf_counter() - t0) * 1000.0
    assert halt_duration_ms < 25.0
    assert guardian.is_halted is True

    # Telegram /goal do blocked
    update = create_test_update(TEST_USER_ID, "/goal do Run system diagnosis")
    tg_res = bot.handle_update(update)
    assert tg_res.success is False
    assert "Guardian Kill Switch is active" in tg_res.response_text

    # Voice prompt blocked
    voice_res = trigger.handle_voice_prompt("Run system diagnosis", confidence=0.99)
    assert voice_res.accepted is False
    assert "Guardian kill switch is active" in voice_res.error
