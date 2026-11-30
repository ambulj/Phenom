"""
Phenom Spatial Screen Grounder (Milestone 56.0 - Phase 2).
Performs in-memory visual window/screen capture and multi-modal local OCR grounding
using EasyOCR and Windows UI Automation.

Guarantees:
- Rule 4: 100% offline local processing; zero screen pixels or user text sent to cloud.
- Volatile RAM: Zero screenshot persistence to disk; ephemeral bitmaps cleaned after inference.
- Precise pixel grounding: Maps target text/controls to (center_x, center_y) click coordinates.
"""

import time
import ctypes
import numpy as np
from typing import Optional, List, Tuple
from PIL import Image, ImageGrab
import win32gui
import win32ui
import win32con

from services.backend.schemas.desktop_vision import (
    UIABoundingBox,
    OCRToken,
    ScreenPerceptionResult,
    GroundingMatch,
    ControlSearchQuery,
)
from services.backend.vision.windows_uia_resolver import WindowsUIAResolver


class SpatialScreenGrounder:
    """In-memory screen perception and spatial target grounder."""

    _reader = None

    @classmethod
    def get_ocr_reader(cls):
        """Lazy-initialize EasyOCR reader with cached models (100% offline)."""
        if cls._reader is None:
            import easyocr
            # Lazy load reader on CPU to conserve VRAM for LLM (Rule 2 / compute constraints)
            cls._reader = easyocr.Reader(["en"], gpu=False, verbose=False)
        return cls._reader

    @classmethod
    def capture_window_bitmap(cls, hwnd: int) -> Optional[Image.Image]:
        """Capture window content in volatile RAM using Win32 PrintWindow. Zero disk writes."""
        if not hwnd or not win32gui.IsWindow(hwnd):
            return None

        try:
            target_hwnd = win32gui.GetAncestor(hwnd, win32con.GA_ROOT) or hwnd
            rect = win32gui.GetWindowRect(target_hwnd)
            width = max(1, rect[2] - rect[0])
            height = max(1, rect[3] - rect[1])

            hwnd_dc = win32gui.GetWindowDC(target_hwnd)
            if not hwnd_dc:
                return None

            mfc_dc = win32ui.CreateDCFromHandle(hwnd_dc)
            save_dc = mfc_dc.CreateCompatibleDC()
            save_bitmap = win32ui.CreateBitmap()
            save_bitmap.CreateCompatibleBitmap(mfc_dc, width, height)
            save_dc.SelectObject(save_bitmap)

            # PW_RENDERFULLCONTENT = 2
            rendered = ctypes.windll.user32.PrintWindow(target_hwnd, save_dc.GetSafeHdc(), 2)
            if not rendered:
                # Fallback to standard PrintWindow = 0
                rendered = ctypes.windll.user32.PrintWindow(target_hwnd, save_dc.GetSafeHdc(), 0)

            bmpinfo = save_bitmap.GetInfo()
            bmpstr = save_bitmap.GetBitmapBits(True)

            im = Image.frombuffer(
                "RGB",
                (bmpinfo["bmWidth"], bmpinfo["bmHeight"]),
                bmpstr,
                "raw",
                "BGRX",
                0,
                1,
            )

            # Cleanup GDI handles immediately
            win32gui.DeleteObject(save_bitmap.GetHandle())
            save_dc.DeleteDC()
            mfc_dc.DeleteDC()
            win32gui.ReleaseDC(target_hwnd, hwnd_dc)

            return im
        except Exception:
            return None

    @classmethod
    def capture_desktop_bitmap(cls) -> Optional[Image.Image]:
        """Capture active desktop screen in volatile RAM. Fallback to desktop window DC."""
        try:
            return ImageGrab.grab()
        except Exception:
            desktop_hwnd = win32gui.GetDesktopWindow()
            return cls.capture_window_bitmap(desktop_hwnd)

    @classmethod
    def extract_tokens_from_image(
        cls,
        image: Image.Image,
        offset_x: int = 0,
        offset_y: int = 0,
    ) -> List[OCRToken]:
        """Extract OCR tokens and bounding boxes from an in-memory PIL image."""
        if image is None:
            return []

        reader = cls.get_ocr_reader()
        img_np = np.array(image)
        raw_results = reader.readtext(img_np)

        tokens: List[OCRToken] = []
        for poly, text, conf in raw_results:
            text_str = str(text).strip()
            if not text_str:
                continue

            # poly is [[x1, y1], [x2, y1], [x2, y2], [x1, y2]]
            try:
                xs = [int(p[0]) for p in poly]
                ys = [int(p[1]) for p in poly]
                left = min(xs) + offset_x
                right = max(xs) + offset_x
                top = min(ys) + offset_y
                bottom = max(ys) + offset_y
                width = max(0, right - left)
                height = max(0, bottom - top)
                center_x = left + width // 2
                center_y = top + height // 2

                bbox = UIABoundingBox(
                    left=left,
                    top=top,
                    right=right,
                    bottom=bottom,
                    width=width,
                    height=height,
                    center_x=center_x,
                    center_y=center_y,
                )
                tokens.append(
                    OCRToken(
                        text=text_str,
                        confidence=float(conf),
                        bounding_box=bbox,
                    )
                )
            except Exception:
                continue

        return tokens

    @classmethod
    def perceive_window(cls, hwnd: Optional[int] = None) -> ScreenPerceptionResult:
        """Capture window or active screen and extract all visible text tokens."""
        t0 = time.perf_counter()

        target_hwnd = hwnd
        if target_hwnd:
            try:
                target_hwnd = win32gui.GetAncestor(target_hwnd, win32con.GA_ROOT) or target_hwnd
            except Exception:
                pass
        else:
            active_win = WindowsUIAResolver.get_active_window()
            if active_win:
                target_hwnd = active_win.hwnd

        offset_x, offset_y = 0, 0
        image = None
        if target_hwnd and win32gui.IsWindow(target_hwnd):
            image = cls.capture_window_bitmap(target_hwnd)
            rect = win32gui.GetWindowRect(target_hwnd)
            offset_x, offset_y = rect[0], rect[1]

        if image is None:
            image = cls.capture_desktop_bitmap()
            offset_x, offset_y = 0, 0

        if image is None:
            duration_ms = (time.perf_counter() - t0) * 1000.0
            return ScreenPerceptionResult(
                hwnd=target_hwnd,
                width=0,
                height=0,
                token_count=0,
                tokens=[],
                scan_duration_ms=round(duration_ms, 2),
            )

        tokens = cls.extract_tokens_from_image(image, offset_x=offset_x, offset_y=offset_y)
        duration_ms = (time.perf_counter() - t0) * 1000.0

        return ScreenPerceptionResult(
            hwnd=target_hwnd,
            width=image.width,
            height=image.height,
            token_count=len(tokens),
            tokens=tokens,
            scan_duration_ms=round(duration_ms, 2),
        )

    @classmethod
    def ground_target(
        cls,
        query: str,
        hwnd: Optional[int] = None,
        fuzzy: bool = True,
    ) -> List[GroundingMatch]:
        """
        Ground natural language query or button text to pixel coordinates.
        Dual-pipeline:
        1. Query Windows UIA controls (exact native coordinates, accessibility metadata).
        2. Query visual OCR spatial perception (renders text inside canvases, images, non-standard controls).
        """
        clean_query = query.strip().lower()
        if not clean_query:
            return []

        matches: List[GroundingMatch] = []

        # 1. Check UIA controls first (fastest, authoritative OS accessibility)
        try:
            uia_query = ControlSearchQuery(name=query, fuzzy=fuzzy, max_results=5)
            uia_controls = WindowsUIAResolver.find_control(uia_query, hwnd=hwnd)
            for ctrl in uia_controls:
                # Calculate match confidence
                c_name = ctrl.name.lower()
                conf = 1.0 if clean_query == c_name else (0.9 if clean_query in c_name else 0.8)
                matches.append(
                    GroundingMatch(
                        query=query,
                        matched_text=ctrl.name,
                        confidence=conf,
                        bounding_box=ctrl.bounding_box,
                        center_x=ctrl.bounding_box.center_x,
                        center_y=ctrl.bounding_box.center_y,
                        source="UIA",
                    )
                )
        except Exception:
            pass

        # If UIA found exact matches, return early or complement with OCR
        if matches and any(m.confidence >= 0.95 for m in matches):
            return matches

        # 2. Visual OCR spatial perception
        try:
            perception = cls.perceive_window(hwnd=hwnd)
            for token in perception.tokens:
                t_lower = token.text.lower()
                is_match = (clean_query in t_lower) if fuzzy else (clean_query == t_lower)
                if is_match:
                    match_conf = token.confidence if clean_query == t_lower else (token.confidence * 0.85)
                    matches.append(
                        GroundingMatch(
                            query=query,
                            matched_text=token.text,
                            confidence=round(float(match_conf), 2),
                            bounding_box=token.bounding_box,
                            center_x=token.bounding_box.center_x,
                            center_y=token.bounding_box.center_y,
                            source="OCR",
                        )
                    )
        except Exception:
            pass

        # Sort matches by confidence descending
        matches.sort(key=lambda m: m.confidence, reverse=True)
        return matches
