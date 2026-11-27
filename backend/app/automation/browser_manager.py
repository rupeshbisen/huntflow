import os
from typing import Optional
from playwright.async_api import async_playwright, Browser, BrowserContext, Playwright
from backend.app.core.config import settings
from backend.app.automation.session_store import session_store


class BrowserManager:
    """
    Manages Playwright browser instances with anti-detection stealth configurations
    and per-user persistent session storage directories.
    """

    def __init__(self):
        self.playwright: Optional[Playwright] = None
        self.browser: Optional[Browser] = None
        self.sessions_dir = session_store.sessions_dir

    async def initialize(self):
        if not self.playwright:
            self.playwright = await async_playwright().start()

    async def get_context(
        self,
        platform_key: str = "generic",
        user_id: Optional[str] = None,
    ) -> BrowserContext:
        await self.initialize()
        assert self.playwright is not None
        if not self.browser or not self.browser.is_connected():
            self.browser = await self.playwright.chromium.launch(
                headless=settings.PLAYWRIGHT_HEADLESS,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-infobars",
                    "--window-size=1280,800",
                ],
            )
        assert self.browser is not None

        storage_file = session_store.get_state_path(platform_key, user_id=user_id)
        storage_state = storage_file if os.path.exists(storage_file) else None

        context = await self.browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            viewport={"width": 1280, "height": 800},
            storage_state=storage_state,
            accept_downloads=True,
        )

        await context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            window.chrome = { runtime: {} };
            Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
        """)

        return context

    async def save_session(
        self,
        context: BrowserContext,
        platform_key: str,
        user_id: Optional[str] = None,
    ):
        storage_file = session_store.get_state_path(platform_key, user_id=user_id)
        await context.storage_state(path=storage_file)

    async def close(self):
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()


browser_manager = BrowserManager()
