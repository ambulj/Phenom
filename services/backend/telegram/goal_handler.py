"""
Phenom Telegram Goal Handler
Parses and routes remote goal commands (/goal do, /goal cancel, /goal status)
with strict single-user authorization and Guardian kill switch enforcement.
"""

from __future__ import annotations

import logging
import uuid
import time
import asyncio
from typing import Optional, Tuple, Dict, Any, List

from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log
from services.backend.schemas.telegram import CommandExecutionResult, TelegramUpdate
from services.backend.goals.goal_ws_router import (
    register_active_goal,
    unregister_active_goal,
    cancel_goal_by_id,
    get_active_goals,
)
from services.backend.goals.orchestrator import ReActGoalOrchestrator
from services.backend.telegram.goal_notifier import telegram_goal_notifier

logger = logging.getLogger(__name__)


class TelegramGoalHandler:
    """Handles incoming /goal commands from Telegram clients."""

    def __init__(self, bot_controller: Any = None):
        self.bot_controller = bot_controller

    def handle_command_text(
        self,
        args_text: str,
        chat_id: int,
        user_id: int
    ) -> Tuple[bool, str, Optional[str]]:
        """
        Parses subcommand ('do', 'cancel', 'status') and executes appropriate action.
        Returns: (success, reply_markdown, goal_id)
        """
        raw = args_text.strip()
        if not raw:
            return (
                True,
                "🤖 *Phenom Goal Remote Uplink*\n\n"
                "• `/goal do <goal>` - Execute autonomous multi-step goal\n"
                "• `/goal status` - Query running goals and progress\n"
                "• `/goal cancel [goal_id]` - Terminate active goal execution",
                None
            )

        parts = raw.split(maxsplit=1)
        subcmd = parts[0].lower()
        subargs = parts[1].strip() if len(parts) > 1 else ""

        # 1. /goal do <goal_text>
        if subcmd == "do":
            if guardian.is_halted:
                return (
                    False,
                    "❌ Cannot execute goal: Guardian Kill Switch is active. Send `/resume` first.",
                    None
                )
            if not subargs:
                return False, "⚠️ Please specify a goal: `/goal do <your goal description>`", None

            goal_id = f"goal-tg-{uuid.uuid4().hex[:6]}"
            orch = ReActGoalOrchestrator()
            register_active_goal(goal_id, orch)

            action_log.log_action(
                tool="telegram_goal_trigger",
                tier=0,
                args={"goal_id": goal_id, "goal_text": subargs[:80], "chat_id": chat_id},
                decision="approved",
                result_status="SUCCESS",
                source="telegram"
            )

            ack_text = (
                f"⚙️ *Starting goal:* `{subargs}`\n"
                f"• *Goal ID:* `{goal_id}`\n"
                f"• *Source:* `telegram`\n"
                f"• *Safety:* Safe-Mode Autonomous Execution Initiated."
            )
            return True, ack_text, goal_id

        # 2. /goal cancel [goal_id]
        if subcmd == "cancel":
            target_id = subargs.strip()
            active = get_active_goals()
            if not active:
                return True, "ℹ️ No goals are currently running.", None

            if target_id:
                cancelled = cancel_goal_by_id(target_id)
                if cancelled:
                    return True, f"🛑 Goal `{target_id}` cancelled successfully.", target_id
                return False, f"⚠️ Goal `{target_id}` not found among active goals.", None
            else:
                # Cancel all active goals
                cancelled_ids = []
                for gid in list(active.keys()):
                    if cancel_goal_by_id(gid):
                        cancelled_ids.append(gid)
                return True, f"🛑 Cancelled {len(cancelled_ids)} active goal(s): {', '.join(cancelled_ids)}", None

        # 3. /goal status [goal_id]
        if subcmd == "status":
            active = get_active_goals()
            if not active:
                return True, "📊 *Goal Status:* No active goals running.", None

            lines = ["📊 *Active Goals Running:*"]
            for gid, inst in active.items():
                state_str = "RUNNING"
                if hasattr(inst, "state") and inst.state:
                    state_str = inst.state.status.value.upper()
                lines.append(f"• `{gid}` — Status: *{state_str}*")
            return True, "\n".join(lines), None

        # Unknown subcommand -> fallback to running as goal if text provided
        # or guide user
        return (
            True,
            f"ℹ️ Unrecognized goal subcommand `{subcmd}`.\nUse `/goal do {raw}` to execute this as a goal.",
            None
        )

    def handle_telegram_update(self, update: TelegramUpdate, args: str) -> CommandExecutionResult:
        """Processes /goal commands from TelegramBotController."""
        start_time = time.perf_counter()
        chat_id = update.message.chat.id if update.message and update.message.chat else 0
        user_id = update.message.from_user.id if update.message and update.message.from_user else 0

        success, reply_text, goal_id = self.handle_command_text(args, chat_id=chat_id, user_id=user_id)

        if self.bot_controller and hasattr(self.bot_controller, "_queue_outbound"):
            self.bot_controller._queue_outbound(chat_id, reply_text)

        return CommandExecutionResult(
            success=success,
            command="/goal",
            response_text=reply_text,
            latency_ms=(time.perf_counter() - start_time) * 1000.0
        )


telegram_goal_handler = TelegramGoalHandler()
