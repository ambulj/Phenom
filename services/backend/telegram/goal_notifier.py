"""
Phenom Telegram Goal Notifier
Dispatches sub-goal progress updates exclusively to Telegram when a goal is executed remotely.
Suppresses sub-goal updates when the source is "desktop" or "voice" to prevent notification spam on mobile.
"""

from typing import Optional
from services.backend.telegram.bot_controller import bot_controller, TelegramBotController


class TelegramGoalNotifier:
    """Manages Telegram-specific progress messages for remote goal execution."""

    def __init__(self, controller: Optional[TelegramBotController] = None):
        self.bot_controller = controller or bot_controller

    def notify_subgoal_progress(
        self,
        goal_id: str,
        subgoal_name: str,
        duration_ms: float,
        source: str = "desktop",
        chat_id: Optional[int] = None
    ) -> bool:
        """
        Sends progress update to Telegram only if source is 'telegram'.
        Suppressed for 'desktop' or 'voice' to avoid mobile spam while sitting at desktop.
        Returns True if sent/queued, False if suppressed.
        """
        if source.lower() != "telegram":
            return False

        target_chat_id = chat_id or self.bot_controller.authorized_user_id
        text = f"⚙️ *[{goal_id}]* Sub-goal *'{subgoal_name}'* complete ✓ ({duration_ms:.0f}ms)"
        self.bot_controller._queue_outbound(target_chat_id, text)
        return True


# Global singleton instance
telegram_goal_notifier = TelegramGoalNotifier()
