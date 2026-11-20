"""
Native Windows UIA Tree Walker & Accessible Control Resolver (Milestone 56.0 - Phase 1).
Provides:
1. Deep Microsoft UI Automation (UIA) tree traversal and control resolution.
2. Active window and open desktop application discovery via win32gui and uiautomation.
3. Coordinate and bounding box extraction for Buttons, Edits, Menus, Documents, and Lists.
4. High-speed sub-100ms accessible control search by Name, AutomationId, or ControlType.
"""

import time
import psutil
from typing import Optional, List, Dict, Any, Tuple
import win32gui
import win32process
import win32con
import uiautomation as uia

from services.backend.schemas.desktop_vision import (
    UIAControlType,
    UIABoundingBox,
    AccessibleControl,
    WindowInfo,
    DesktopHierarchy,
    ControlSearchQuery,
)


UIA_TYPE_MAP: Dict[str, UIAControlType] = {
    "ButtonControl": UIAControlType.BUTTON,
    "EditControl": UIAControlType.EDIT,
    "DocumentControl": UIAControlType.DOCUMENT,
    "WindowControl": UIAControlType.WINDOW,
    "MenuItemControl": UIAControlType.MENU_ITEM,
    "ComboBoxControl": UIAControlType.COMBO_BOX,
    "TabItemControl": UIAControlType.TAB_ITEM,
    "ListItemControl": UIAControlType.LIST_ITEM,
    "CheckBoxControl": UIAControlType.CHECK_BOX,
    "RadioButtonControl": UIAControlType.RADIO_BUTTON,
    "TextControl": UIAControlType.TEXT,
    "PaneControl": UIAControlType.PANE,
    "TitleBarControl": UIAControlType.TITLE_BAR,
    "CustomControl": UIAControlType.CUSTOM,
}


def parse_bounding_box(rect: Any) -> UIABoundingBox:
    """Convert a UIA Rect or tuple into UIABoundingBox with calculated dimensions."""
    if rect is None:
        return UIABoundingBox()

    if hasattr(rect, "left"):
        left = int(rect.left)
        top = int(rect.top)
        right = int(rect.right)
        bottom = int(rect.bottom)
    elif isinstance(rect, (list, tuple)) and len(rect) >= 4:
        left, top, right, bottom = int(rect[0]), int(rect[1]), int(rect[2]), int(rect[3])
    else:
        return UIABoundingBox()

    width = max(0, right - left)
    height = max(0, bottom - top)
    center_x = left + width // 2
    center_y = top + height // 2

    return UIABoundingBox(
        left=left,
        top=top,
        right=right,
        bottom=bottom,
        width=width,
        height=height,
        center_x=center_x,
        center_y=center_y,
    )


class WindowsUIAResolver:
    """High-speed native Windows UI Automation walker and control resolver."""

    @staticmethod
    def get_process_name_from_pid(pid: int) -> str:
        """Resolve executable name from process ID."""
        if not pid:
            return "unknown"
        try:
            return psutil.Process(pid).name()
        except Exception:
            return "unknown"

    @classmethod
    def get_window_info(cls, hwnd: int) -> Optional[WindowInfo]:
        """Extract WindowInfo for a specific window handle (HWND)."""
        if not hwnd or not win32gui.IsWindow(hwnd):
            return None

        try:
            top_hwnd = win32gui.GetAncestor(hwnd, win32con.GA_ROOT) or hwnd
            title = win32gui.GetWindowText(top_hwnd) or win32gui.GetWindowText(hwnd) or ""
            class_name = win32gui.GetClassName(top_hwnd) or win32gui.GetClassName(hwnd) or ""
            is_visible = bool(win32gui.IsWindowVisible(top_hwnd))
            is_active = (top_hwnd == win32gui.GetForegroundWindow())
            rect = win32gui.GetWindowRect(top_hwnd)
            bbox = parse_bounding_box(rect)

            _, pid = win32process.GetWindowThreadProcessId(top_hwnd)
            proc_name = cls.get_process_name_from_pid(pid)

            return WindowInfo(
                hwnd=top_hwnd,
                title=title,
                class_name=class_name,
                process_id=pid,
                process_name=proc_name,
                is_visible=is_visible,
                is_active=is_active,
                bounding_box=bbox,
            )
        except Exception:
            return None

    @classmethod
    def get_active_window(cls) -> Optional[WindowInfo]:
        """Retrieve metadata for the current foreground active window."""
        hwnd = win32gui.GetForegroundWindow()
        if hwnd and win32gui.IsWindow(hwnd):
            return cls.get_window_info(hwnd)

        # Fallback to top-most visible desktop window
        open_wins = cls.list_open_windows(include_hidden=False)
        return open_wins[0] if open_wins else None

    @classmethod
    def list_open_windows(cls, include_hidden: bool = False) -> List[WindowInfo]:
        """List open top-level application windows across the desktop."""
        windows: List[WindowInfo] = []

        def _enum_proc(hwnd, _):
            if not win32gui.IsWindow(hwnd):
                return True

            is_visible = bool(win32gui.IsWindowVisible(hwnd))
            if not is_visible and not include_hidden:
                return True

            title = win32gui.GetWindowText(hwnd) or ""
            if not title and not include_hidden:
                return True

            # Skip tooltips, shadow windows, and zero-dimension windows
            rect = win32gui.GetWindowRect(hwnd)
            width = rect[2] - rect[0]
            height = rect[3] - rect[1]
            if width <= 0 or height <= 0:
                if not include_hidden:
                    return True

            winfo = cls.get_window_info(hwnd)
            if winfo:
                windows.append(winfo)
            return True

        try:
            win32gui.EnumWindows(_enum_proc, None)
        except Exception:
            pass

        # Sort so active or titled windows appear first
        return sorted(windows, key=lambda w: (w.is_active, bool(w.title)), reverse=True)

    @classmethod
    def walk_control_tree(
        cls,
        hwnd: Optional[int] = None,
        max_depth: int = 4,
        max_controls: int = 150
    ) -> DesktopHierarchy:
        """
        Traverse UIA hierarchy starting from given HWND, active window, or desktop root.
        Extracts accessible controls, bounding boxes, and AutomationIds within SLA (< 100ms).
        """
        t0 = time.perf_counter()
        active_win = cls.get_window_info(hwnd) if hwnd else cls.get_active_window()
        open_wins = cls.list_open_windows()

        root_control = None
        if active_win and active_win.hwnd:
            try:
                root_control = uia.ControlFromHandle(active_win.hwnd)
            except Exception:
                root_control = None

        if root_control is None:
            root_control = uia.GetRootControl()

        parsed_controls: List[AccessibleControl] = []

        def _traverse(ctrl, current_depth: int):
            if len(parsed_controls) >= max_controls:
                return
            if current_depth > max_depth or ctrl is None:
                return

            try:
                c_name = ctrl.Name or ""
                c_auto_id = ctrl.AutomationId or ""
                c_class = ctrl.ClassName or ""
                c_type_str = ctrl.ControlTypeName or ""
                c_type = UIA_TYPE_MAP.get(c_type_str, UIAControlType.UNKNOWN)
                c_bbox = parse_bounding_box(ctrl.BoundingRectangle)
                c_enabled = bool(getattr(ctrl, "IsEnabled", True))
                c_focusable = bool(getattr(ctrl, "IsKeyboardFocusable", False))
                c_focused = bool(getattr(ctrl, "HasKeyboardFocus", False))

                children = []
                try:
                    children = ctrl.GetChildren()
                except Exception:
                    children = []

                cid = f"ctrl_{len(parsed_controls)}_{c_type.value.lower()}_{c_auto_id or hex(abs(hash(c_name)))[:6]}"

                # Filter out pure invisible 0x0 panes unless they have named content
                if c_bbox.width > 0 or c_bbox.height > 0 or c_name:
                    parsed_controls.append(
                        AccessibleControl(
                            control_id=cid,
                            name=c_name,
                            automation_id=c_auto_id,
                            class_name=c_class,
                            control_type=c_type,
                            bounding_box=c_bbox,
                            is_enabled=c_enabled,
                            is_keyboard_focusable=c_focusable,
                            has_keyboard_focus=c_focused,
                            depth=current_depth,
                            child_count=len(children),
                        )
                    )

                for child in children:
                    if len(parsed_controls) >= max_controls:
                        break
                    _traverse(child, current_depth + 1)
            except Exception:
                pass

        if root_control:
            _traverse(root_control, current_depth=0)

        duration_ms = (time.perf_counter() - t0) * 1000.0

        return DesktopHierarchy(
            active_window=active_win,
            open_windows=open_wins[:15],
            total_controls=len(parsed_controls),
            controls=parsed_controls,
            scan_duration_ms=round(duration_ms, 2),
        )

    @classmethod
    def find_control(
        cls,
        query: ControlSearchQuery,
        hwnd: Optional[int] = None
    ) -> List[AccessibleControl]:
        """Search the UIA tree for controls matching Name, AutomationId, ClassName, or ControlType."""
        hierarchy = cls.walk_control_tree(hwnd=hwnd, max_depth=5, max_controls=200)

        q_name = query.name.strip().lower() if query.name else None
        q_auto_id = query.automation_id.strip().lower() if query.automation_id else None
        q_class = query.class_name.strip().lower() if query.class_name else None

        matches: List[AccessibleControl] = []

        for ctrl in hierarchy.controls:
            # Control type filter
            if query.control_type and ctrl.control_type != query.control_type:
                continue

            # ClassName filter
            if q_class:
                ctrl_cls = ctrl.class_name.lower()
                if (query.fuzzy and q_class not in ctrl_cls) or (not query.fuzzy and q_class != ctrl_cls):
                    continue

            # AutomationId filter
            if q_auto_id:
                ctrl_aid = ctrl.automation_id.lower()
                if (query.fuzzy and q_auto_id not in ctrl_aid) or (not query.fuzzy and q_auto_id != ctrl_aid):
                    continue

            # Name filter
            if q_name:
                ctrl_name = ctrl.name.lower()
                if (query.fuzzy and q_name not in ctrl_name) or (not query.fuzzy and q_name != ctrl_name):
                    continue

            matches.append(ctrl)
            if len(matches) >= query.max_results:
                break

        return matches


# Global resolver singleton
uia_resolver = WindowsUIAResolver()
