"""
Phenom Unified Goal Notification Dispatcher
Routes terminal goal outcomes (COMPLETED, FAILED, STUCK, CANCELLED) to both:
1. Local Voice TTS (SAPI5 / Sarvam AI) for immediate spoken room feedback.
2. Remote Telegram uplink for persistent mobile record and status review.
Regardless of trigger source, both channels receive the final outcome.
"""

from __future__ import annotations

import logging
from typing import Optional, Any

from services.backend.schemas.goal_schemas import GoalResult, GoalStatus
from services.backend.voice.tts import tts_engine, TTSEngine
from services.backend.telegram.bot_controller import bot_controller, TelegramBotController

logger = logging.getLogger(__name__)


class GoalUnifiedNotifier:
    """Dispatches final goal outcomes to dual voice and Telegram channels."""

    def __init__(
        self,
        tts: Optional[TTSEngine] = None,
        telegram_controller: Optional[TelegramBotController] = None
    ):
        self.tts = tts or tts_engine
        self.bot_controller = telegram_controller or bot_controller

    def notify_completion(
        self,
        result: GoalResult,
        source: str = "desktop",
        chat_id: Optional[int] = None
    ) -> None:
        """
        Dispatches dual TTS and Telegram notifications for terminal goal states.
        Both channels are alerted regardless of trigger source.
        """
        target_chat_id = chat_id or self.bot_controller.authorized_user_id

        # 1. COMPLETED
        if result.status == GoalStatus.COMPLETED:
            summary_text = result.result_summary or result.goal_text
            # Voice notification
            tts_msg = f"Goal complete: {summary_text}."
            if self.tts:
                self.tts.speak(tts_msg)

            # Telegram notification
            tg_msg = (
                f"✅ *Goal Completed Successfully!*\n\n"
                f"• *Goal:* {result.goal_text}\n"
                f"• *ID:* `{result.goal_id}`\n"
                f"• *Steps:* {result.total_steps}\n"
                f"• *Duration:* {result.duration_ms:.0f}ms\n"
                f"• *Summary:* {summary_text}\n"
                f"• *Source:* `{source}`"
            )
            self.bot_controller._queue_outbound(target_chat_id, tg_msg)

        # 2. FAILED or STUCK
        elif result.status in (GoalStatus.FAILED, GoalStatus.STUCK):
            reason = result.error_message or "Execution failed due to an error."
            # Voice alert
            tts_msg = f"Goal failed: {reason}."
            if self.tts:
                self.tts.speak(tts_msg)

            # Telegram alert
            status_label = "STUCK" if result.status == GoalStatus.STUCK else "FAILED"
            tg_msg = (
                f"❌ *Goal Execution {status_label}*\n\n"
                f"• *Goal:* {result.goal_text}\n"
                f"• *ID:* `{result.goal_id}`\n"
                f"• *Steps Completed:* {result.total_steps}\n"
                f"• *Duration:* {result.duration_ms:.0f}ms\n"
                f"• *Reason:* {reason}\n"
                f"• *Source:* `{source}`"
            )
            self.bot_controller._queue_outbound(target_chat_id, tg_msg)

        # 3. CANCELLED
        elif result.status == GoalStatus.CANCELLED:
            # Voice alert
            tts_msg = f"Goal cancelled at step {result.total_steps}."
            if self.tts:
                self.tts.speak(tts_msg)

            # Telegram alert
            tg_msg = (
                f"🛑 *Goal Cancelled*\n\n"
                f"• *Goal:* {result.goal_text}\n"
                f"• *ID:* `{result.goal_id}`\n"
                f"• *Steps Halted:* {result.total_steps}\n"
                f"• *Source:* `{source}`"
            )
            self.bot_controller._queue_outbound(target_chat_id, tg_msg)

        # 4. OTHER STATES (e.g. TIMED_OUT)
        else:
            tts_msg = f"Goal ended with status: {result.status.value}."
            if self.tts:
                self.tts.speak(tts_msg)

            tg_msg = (
                f"ℹ️ *Goal Status Update*\n\n"
                f"• *Goal:* {result.goal_text}\n"
                f"• *Status:* {result.status.value}\n"
                f"• *ID:* `{result.goal_id}`"
            )
            self.bot_controller._queue_outbound(target_chat_id, tg_msg)


goal_unified_notifier = GoalUnifiedNotifier()
