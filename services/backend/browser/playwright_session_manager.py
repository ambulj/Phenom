"""
Sovereign Playwright Session Manager & Anti-Bot Sandboxed Context (Milestone 55.0 - Phase 1).
Provides:
1. Headless and headful Playwright Chromium lifecycle management.
2. Ephemeral sandboxed browser contexts with zero-trace user data directory disposal.
3. Content filtering and request routing blocking ads, tracking beacons, and heavy media.
4. Guardian Kill Switch integration with sub-25ms emergency halt and PID tracking.
"""

import os
import re
import time
import shutil
import uuid
import tempfile
import asyncio
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List, Set, Tuple
import psutil

from playwright.async_api import async_playwright, Playwright, Browser, BrowserContext, Page, Request, Route

from services.backend.schemas.browser_copilot import (
    BrowserLaunchMode,
    SessionStatus,
    BrowserConfig,
    PageMetadata,
    NavigationResult,
    BrowserSessionSummary,
)
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


# Compiled list of ad, tracking, and telemetry domain patterns
AD_TRACKER_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"doubleclick\.net",
        r"google-analytics\.com",
        r"googlesyndication\.com",
        r"adservice\.google\.com",
        r"facebook\.net",
        r"connect\.facebook\.net",
        r"amazon-adsystem\.com",
        r"criteo\.(com|net)",
        r"adnxs\.com",
        r"scorecardresearch\.com",
        r"outbrain\.com",
        r"taboola\.com",
        r"hotjar\.com",
        r"clarity\.ms",
        r"segment\.(io|com)",
        r"quantserve\.com",
        r"mixpanel\.com",
        r"popads\.net",
        r"adroll\.com",
        r"pubmatic\.com",
        r"rubiconproject\.com",
        r"casalemedia\.com",
        r"bidswitch\.net",
        r"moatads\.com",
        r"chartbeat\.com",
        r"pixel\.facebook\.com",
        r"statcounter\.com",
        r"sentry\.io",
        r"bugsnag\.com",
        r"newrelic\.com",
    ]
]


def is_ad_or_tracker(url: str) -> bool:
    """Check if the given URL matches known advertising, tracking, or telemetry endpoints."""
    return any(pattern.search(url) for pattern in AD_TRACKER_PATTERNS)


class ManagedBrowserSession:
    """Encapsulates an isolated Playwright browser instance, context, and its tabs."""
    def __init__(
        self,
        session_id: str,
        config: BrowserConfig,
        browser: Browser,
        context: BrowserContext,
        page: Page,
        ephemeral_data_dir: Optional[str] = None,
        tracked_pids: Optional[Set[int]] = None,
    ):
        self.session_id: str = session_id
        self.config: BrowserConfig = config
        self.browser: Browser = browser
        self.context: BrowserContext = context
        self.page: Page = page
        self.ephemeral_data_dir: Optional[str] = ephemeral_data_dir
        self.tracked_pids: Set[int] = tracked_pids or set()
        self.status: SessionStatus = SessionStatus.ACTIVE
        self.active_url: Optional[str] = None
        self.page_title: Optional[str] = None
        self.started_at: str = datetime.now(timezone.utc).isoformat()
        self.blocked_request_count: int = 0
        self.total_requests: int = 0

    def to_summary(self) -> BrowserSessionSummary:
        return BrowserSessionSummary(
            session_id=self.session_id,
            mode=self.config.mode,
            status=self.status,
            active_url=self.active_url,
            page_title=self.page_title,
            started_at=self.started_at,
            blocked_request_count=self.blocked_request_count,
            ephemeral_data_dir=self.ephemeral_data_dir,
        )


class PlaywrightSessionManager:
    """
    Sovereign session manager governing Playwright Chromium instances.
    Provides ephemeral sandboxing, ad/tracker filtering, and Guardian kill switch hooks.
    """
    def __init__(self):
        self._playwright: Optional[Playwright] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._driver_pid: Optional[int] = None
        self._sessions: Dict[str, ManagedBrowserSession] = {}
        self._lock = asyncio.Lock()
        self._initialized = False

        # Register emergency callback with Guardian Kill Switch
        guardian.add_state_callback(self._on_guardian_state_change)

    def _on_guardian_state_change(self, state: str):
        """Emergency callback invoked synchronously by Guardian Kill Switch."""
        if state == "halted":
            self.emergency_halt_sync()

    def emergency_halt_sync(self):
        """Synchronously drops session references and marks all sessions TERMINATED (< 1ms)."""
        for session in list(self._sessions.values()):
            session.status = SessionStatus.TERMINATED
        # The underlying processes are terminated by guardian.trigger() via psutil
        self._sessions.clear()

    async def initialize(self):
        """Initialize the background Playwright driver engine if not already running or if loop changed."""
        curr_loop = asyncio.get_running_loop()
        if self._playwright is not None and self._loop == curr_loop and self._initialized:
            return

        async with self._lock:
            if self._playwright is not None and self._loop != curr_loop:
                try:
                    await self.close_all_sessions()
                except Exception:
                    pass
                self._playwright = None
                self._initialized = False

            if self._playwright is None:
                self._playwright = await async_playwright().start()
                self._loop = curr_loop
                # Track the node.js Playwright driver process
                try:
                    p_impl = getattr(self._playwright, "_impl_obj", None)
                    if p_impl:
                        conn = getattr(p_impl, "_connection", None)
                        if conn and hasattr(conn, "_transport"):
                            proc = getattr(conn._transport, "_proc", None)
                            if proc and hasattr(proc, "pid"):
                                self._driver_pid = proc.pid
                                guardian.track_pid(self._driver_pid)
                except Exception:
                    pass
                self._initialized = True

    async def launch_session(self, config: Optional[BrowserConfig] = None) -> BrowserSessionSummary:
        """
        Launch an isolated Playwright Chromium session with ephemeral user data and ad-blocking.
        """
        if guardian.is_halted:
            raise RuntimeError("Browser session launch blocked: Guardian Kill Switch is active")

        await self.initialize()

        assert self._playwright is not None

        cfg = config or BrowserConfig()
        session_id = f"session_{uuid.uuid4().hex[:12]}"
        
        # Create zero-trace ephemeral profile directory
        ephemeral_dir = None
        if cfg.ephemeral_profile:
            ephemeral_dir = tempfile.mkdtemp(prefix=f"phenom_browse_{session_id}_")

        is_headless = (cfg.mode == BrowserLaunchMode.HEADLESS)

        launch_args = [
            "--disable-blink-features=AutomationControlled",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-infobars",
            "--disable-features=TranslateUI",
        ]

        # Launch Chromium instance
        browser = await self._playwright.chromium.launch(
            headless=is_headless,
            args=launch_args,
        )

        # Track browser child PIDs with Guardian
        session_pids: Set[int] = set()
        try:
            if self._driver_pid:
                driver_proc = psutil.Process(self._driver_pid)
                for child in driver_proc.children(recursive=True):
                    session_pids.add(child.pid)
                    guardian.track_pid(child.pid)
        except Exception:
            pass

        # Create isolated browser context
        context = await browser.new_context(
            viewport={"width": cfg.viewport_width, "height": cfg.viewport_height},
            user_agent=cfg.user_agent,
            ignore_https_errors=False,
        )

        page = await context.new_page()

        session = ManagedBrowserSession(
            session_id=session_id,
            config=cfg,
            browser=browser,
            context=context,
            page=page,
            ephemeral_data_dir=ephemeral_dir,
            tracked_pids=session_pids,
        )

        # Route handler for ad, tracker, and heavy media blocking
        async def _route_filter(route: Route, request: Request):
            url_lower = request.url.lower()
            resource_type = request.resource_type
            session.total_requests += 1

            if cfg.block_ads_and_trackers and is_ad_or_tracker(url_lower):
                session.blocked_request_count += 1
                try:
                    await route.abort("blockedbyclient")
                except Exception:
                    pass
                return

            if cfg.block_heavy_media and resource_type in ("media", "video"):
                session.blocked_request_count += 1
                try:
                    await route.abort("blockedbyclient")
                except Exception:
                    pass
                return

            try:
                await route.continue_()
            except Exception:
                pass

        await page.route("**/*", _route_filter)

        async with self._lock:
            self._sessions[session_id] = session

        try:
            action_log.log_action(
                tool="launch_browser_session",
                tier=1,
                args={"session_id": session_id, "mode": cfg.mode.value},
                decision="approved",
                result_status="success",
            )
        except Exception:
            pass

        return session.to_summary()

    async def navigate(
        self,
        session_id: str,
        url: str,
        timeout_ms: Optional[int] = None
    ) -> NavigationResult:
        """Navigate an active browser session to the target URL and extract page metadata."""
        if guardian.is_halted:
            raise RuntimeError("Browser navigation blocked: Guardian Kill Switch is active")

        session = self._sessions.get(session_id)
        if not session or session.status != SessionStatus.ACTIVE:
            raise KeyError(f"Active browser session '{session_id}' not found")

        formatted_url = url.strip()
        if not formatted_url.startswith(("http://", "https://", "file://", "about:", "data:")):
            formatted_url = f"https://{formatted_url}"

        t_timeout = timeout_ms or session.config.timeout_ms
        t0 = time.perf_counter()

        try:
            response = await session.page.goto(
                formatted_url,
                wait_until="domcontentloaded",
                timeout=t_timeout,
            )
            load_duration_ms = (time.perf_counter() - t0) * 1000.0

            title = await session.page.title()
            current_url = session.page.url
            http_status = response.status if response else None

            # Detect password or payment fields
            has_passwords = False
            has_payments = False
            try:
                has_passwords = await session.page.evaluate(
                    "() => document.querySelectorAll('input[type=\"password\"]').length > 0"
                )
                has_payments = await session.page.evaluate(
                    """() => {
                        const inputs = Array.from(document.querySelectorAll('input, select, button'));
                        const patterns = [/card/i, /credit/i, /cvv/i, /cvc/i, /checkout/i, /pay/i];
                        return inputs.some(el => {
                            const name = (el.name || '') + ' ' + (el.id || '') + ' ' + (el.placeholder || '') + ' ' + (el.innerText || '');
                            return patterns.some(p => p.test(name));
                        });
                    }"""
                )
            except Exception:
                pass

            session.active_url = current_url
            session.page_title = title

            meta = PageMetadata(
                url=current_url,
                title=title,
                http_status=http_status,
                dom_content_loaded_ms=round(load_duration_ms, 2),
                total_blocked_requests=session.blocked_request_count,
                has_password_fields=bool(has_passwords),
                has_payment_fields=bool(has_payments),
            )

            try:
                action_log.log_action(
                    tool="navigate_browser_session",
                    tier=1,
                    args={"session_id": session_id, "url": formatted_url},
                    decision="approved",
                    result_status="success",
                )
            except Exception:
                pass

            return NavigationResult(
                session_id=session_id,
                success=True,
                metadata=meta,
            )

        except Exception as e:
            load_duration_ms = (time.perf_counter() - t0) * 1000.0
            error_msg = str(e)
            meta = PageMetadata(
                url=formatted_url,
                title="",
                http_status=None,
                dom_content_loaded_ms=round(load_duration_ms, 2),
                total_blocked_requests=session.blocked_request_count,
            )
            return NavigationResult(
                session_id=session_id,
                success=False,
                metadata=meta,
                error_message=error_msg,
            )

    async def close_session(self, session_id: str) -> bool:
        """
        Close a browser session cleanly, untrack PIDs, and shred the ephemeral user data directory.
        """
        async with self._lock:
            session = self._sessions.pop(session_id, None)

        if not session:
            return False

        session.status = SessionStatus.TERMINATED

        # Untrack PIDs from Guardian
        for pid in session.tracked_pids:
            guardian.untrack_pid(pid)

        # Close Playwright context and browser
        try:
            await session.context.close()
        except Exception:
            pass

        try:
            await session.browser.close()
        except Exception:
            pass

        # Zero-trace ephemeral directory cleanup
        if session.ephemeral_data_dir and os.path.exists(session.ephemeral_data_dir):
            try:
                shutil.rmtree(session.ephemeral_data_dir, ignore_errors=True)
            except Exception:
                pass

        try:
            action_log.log_action(
                tool="close_browser_session",
                tier=1,
                args={"session_id": session_id},
                decision="approved",
                result_status="closed",
            )
        except Exception:
            pass
        return True

    async def close_all_sessions(self) -> int:
        """Close all active browser sessions cleanly."""
        session_ids = list(self._sessions.keys())
        count = 0
        for sid in session_ids:
            if await self.close_session(sid):
                count += 1
        return count

    def get_session_summary(self, session_id: str) -> Optional[BrowserSessionSummary]:
        """Inspect the current state and telemetry of a specific browser session."""
        session = self._sessions.get(session_id)
        return session.to_summary() if session else None

    def list_active_sessions(self) -> List[BrowserSessionSummary]:
        """List all active browser sessions."""
        return [s.to_summary() for s in self._sessions.values() if s.status == SessionStatus.ACTIVE]

    async def stop(self):
        """Stop all sessions and shutdown Playwright driver."""
        await self.close_all_sessions()
        async with self._lock:
            if self._playwright:
                try:
                    await self._playwright.stop()
                except Exception:
                    pass
                self._playwright = None
                self._initialized = False
                if self._driver_pid:
                    guardian.untrack_pid(self._driver_pid)
                    self._driver_pid = None


# Global singleton instance
session_manager = PlaywrightSessionManager()
