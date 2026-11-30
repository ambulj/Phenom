"""
Phenom Soft-Warning Destructive Action Interceptor
Intercepts high-risk destructive operations inside autonomous goal loops, emitting a 3-second
visual and auditory countdown tick to give the user time to abort via voice ('stop'/'cancel')
or UI 'Cancel Goal' action.
"""

import time
import asyncio
from typing import Dict, Any, Optional, Callable, Awaitable
from services.backend.goals.goal_ws_router import emit_message

DESTRUCTIVE_TOOLS = {
    "delete_file",
    "terminate_process",
    "kill_process",
    "empty_recycle_bin",
    "overwrite_file",
    "terminate_desktop_process"
}


class SoftWarningCancelledError(PermissionError):
    """Raised when an action is cancelled during the 3-second soft-warning countdown."""
    pass


class SoftWarningInterceptor:
    def __init__(self, countdown_seconds: int = 3):
        self.countdown_seconds = countdown_seconds

    def is_destructive(self, tool_name: str, tool_args: Dict[str, Any]) -> bool:
        """Determines if the tool call performs irreversible or high-risk state changes."""
        if tool_name in DESTRUCTIVE_TOOLS:
            return True
        for key in tool_args.keys():
            if any(term in key.lower() for term in ("delete", "kill", "wipe", "overwrite")):
                return True
        return False

    async def broadcast_warning_tick(
        self,
        goal_id: str,
        tool_name: str,
        seconds_remaining: int,
        tool_args: Dict[str, Any]
    ) -> None:
        """Emits a WebSocket tick event for the frontend HUD and audio cues."""
        msg = {
            "id": f"gwarn-{goal_id}-{seconds_remaining}",
            "type": "goal.soft_warning",
            "ts": str(time.time()),
            "payload": {
                "goal_id": goal_id,
                "tool_name": tool_name,
                "tool_args": tool_args,
                "seconds_remaining": seconds_remaining,
                "message": f"Destructive action '{tool_name}' in {seconds_remaining}s. Say 'stop' or click Cancel to abort."
            }
        }
        await emit_message(msg)

    async def execute_guarded(
        self,
        goal_id: str,
        tool_name: str,
        tool_args: Dict[str, Any],
        execute_fn: Callable[[], Awaitable[Any]],
        cancel_event: Optional[asyncio.Event] = None
    ) -> Any:
        """
        Executes a tool call. If destructive, performs a 3-second countdown before proceeding.
        Raises SoftWarningCancelledError if cancel_event is signaled during countdown.
        """
        if self.is_destructive(tool_name, tool_args):
            for sec in range(self.countdown_seconds, 0, -1):
                if cancel_event and cancel_event.is_set():
                    raise SoftWarningCancelledError(
                        f"Action '{tool_name}' cancelled by user during soft-warning window."
                    )

                await self.broadcast_warning_tick(goal_id, tool_name, sec, tool_args)

                # Wait 1 second while monitoring cancel_event
                try:
                    if cancel_event:
                        await asyncio.wait_for(cancel_event.wait(), timeout=1.0)
                        if cancel_event.is_set():
                            raise SoftWarningCancelledError(
                                f"Action '{tool_name}' cancelled by user during soft-warning window."
                            )
                    else:
                        await asyncio.sleep(1.0)
                except asyncio.TimeoutError:
                    pass  # Normal 1 second tick elapsed

            # Final check before firing
            if cancel_event and cancel_event.is_set():
                raise SoftWarningCancelledError(
                    f"Action '{tool_name}' cancelled by user during soft-warning window."
                )

        return await execute_fn()


soft_warning_interceptor = SoftWarningInterceptor()
