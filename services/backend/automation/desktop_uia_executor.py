"""
Phenom Desktop UIA Action Dispatcher
Synthesizes low-level keyboard, mouse, and control patterns on Windows
with simulated testing modes for deterministic CI/CD environments.
"""

from __future__ import annotations

import sys
import time
import asyncio
import logging
from typing import Optional, Tuple, Dict, Any, List

from services.backend.schemas.macro_schemas import SemanticActionType

logger = logging.getLogger(__name__)

# Test mock mode flag
_mock_dispatch_mode: bool = False
_dispatched_actions: List[Dict[str, Any]] = []


def set_mock_dispatch_mode(enabled: bool) -> None:
    """Toggles mock dispatch mode for headless testing."""
    global _mock_dispatch_mode, _dispatched_actions
    _mock_dispatch_mode = enabled
    _dispatched_actions.clear()


def get_dispatched_actions() -> List[Dict[str, Any]]:
    """Returns recorded actions during mock dispatch mode."""
    return list(_dispatched_actions)


class DesktopUIAExecutor:
    """Executes atomic GUI inputs against Windows UI controls or screen coordinates."""

    def __init__(self):
        self._live_available = sys.platform == "win32"

    async def click(self, x: int, y: int, button: str = "left", double: bool = False) -> bool:
        """Dispatches a mouse click at screen coordinates (x, y)."""
        if _mock_dispatch_mode or not self._live_available:
            _dispatched_actions.append({"action": "click", "x": x, "y": y, "button": button, "double": double})
            await asyncio.sleep(0.01)
            return True

        try:
            from services.backend.automation.desktop_controller import desktop_controller
            action_name = "double_click" if double else ("right_click" if button == "right" else "click")
            await desktop_controller.execute_step_plan([{"action": action_name, "coords": (x, y)}])
            return True
        except Exception as ex:
            logger.debug(f"Native click failed: {ex}")
            return False

    async def type_text(self, text: str) -> bool:
        """Types unicode string into the currently focused control."""
        if _mock_dispatch_mode or not self._live_available:
            _dispatched_actions.append({"action": "type_text", "text": text})
            await asyncio.sleep(0.01)
            return True

        try:
            from services.backend.automation.desktop_controller import desktop_controller
            await desktop_controller.execute_step_plan([{"action": "type", "text": text}])
            return True
        except Exception as ex:
            logger.debug(f"Native type text failed: {ex}")
            return False

    async def press_key_combo(self, combo: str) -> bool:
        """Sends key combination (e.g. 'ctrl+s', 'enter')."""
        if _mock_dispatch_mode or not self._live_available:
            _dispatched_actions.append({"action": "key_combo", "combo": combo})
            await asyncio.sleep(0.01)
            return True

        try:
            from services.backend.automation.desktop_controller import desktop_controller
            await desktop_controller.execute_step_plan([{"action": "hotkey", "keys": combo.split("+")}])
            return True
        except Exception as ex:
            logger.debug(f"Native key combo failed: {ex}")
            return False

    async def scroll(self, x: int, y: int, direction: str = "down", amount: int = 3) -> bool:
        """Dispatches mouse wheel scrolling."""
        if _mock_dispatch_mode or not self._live_available:
            _dispatched_actions.append({"action": "scroll", "x": x, "y": y, "direction": direction, "amount": amount})
            await asyncio.sleep(0.01)
            return True

        try:
            from services.backend.automation.desktop_controller import desktop_controller
            await desktop_controller.execute_step_plan([{"action": "scroll", "coords": (x, y), "amount": amount if direction == "up" else -amount}])
            return True
        except Exception as ex:
            logger.debug(f"Native scroll failed: {ex}")
            return False


desktop_executor = DesktopUIAExecutor()
