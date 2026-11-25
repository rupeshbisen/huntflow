import os
import json
import base64
import asyncio
import datetime
from typing import Dict, Any, Optional
from playwright.async_api import async_playwright, Browser, BrowserContext, Page
from backend.app.core.config import settings

class InteractiveLoginManager:
    """
    Manages browser-assisted interactive authentication, 2FA challenge handling,
    and long-term storage_state session persistence.
    """
    def __init__(self):
        self.active_sessions: Dict[str, Dict[str, Any]] = {}
        self.sessions_dir = os.path.join(os.getcwd(), "data", "sessions")
        os.makedirs(self.sessions_dir, exist_ok=True)
        self.playwright = None
        self.browser: Optional[Browser] = None

    async def _ensure_browser(self):
        if not self.playwright:
            self.playwright = await async_playwright().start()
        if not self.browser or not self.browser.is_connected():
            self.browser = await self.playwright.chromium.launch(
                headless=True,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-infobars",
                    "--window-size=1280,800"
                ]
            )

    def get_login_config(self, platform_key: str) -> Dict[str, Any]:
        configs = {
            "linkedin": {
                "url": "https://www.linkedin.com/login",
                "cookie_name": "li_at",
                "domain": ".linkedin.com",
                "success_url_patterns": ["/feed", "/in/", "/checkpoint/lg/login-submit"],
                "email_selectors": ["input#username", "input[name='session_key']", "input[type='text']"],
                "password_selectors": ["input#password", "input[name='session_password']", "input[type='password']"],
                "submit_selectors": ["button[type='submit']", "button[aria-label*='Sign in']", ".btn__primary--large"]
            },
            "naukri": {
                "url": "https://www.naukri.com/nlogin/login",
                "cookie_name": "nauk_acc",
                "domain": ".naukri.com",
                "success_url_patterns": ["/mnjuser/homepage", "/mnjuser/profile", "/central-login"],
                "email_selectors": ["input[placeholder*='Username']", "input[placeholder*='Email']", "#usernameField"],
                "password_selectors": ["input[type='password']", "#passwordField"],
                "submit_selectors": ["button[type='submit']", "button:has-text('Login')", ".loginButton"]
            },
            "indeed": {
                "url": "https://secure.indeed.com/auth",
                "cookie_name": "SHARED_SESSION",
                "domain": ".indeed.com",
                "success_url_patterns": ["indeed.com/?", "indeed.com/promo"],
                "email_selectors": ["input[type='email']", "input[name='__email']", "#ifl-InputFormField-3"],
                "password_selectors": ["input[type='password']", "input[name='__password']"],
                "submit_selectors": ["button[type='submit']", "button:has-text('Sign in')", "button:has-text('Continue')"]
            },
            "glassdoor": {
                "url": "https://www.glassdoor.com/profile/login_input.htm",
                "cookie_name": "gdId",
                "domain": ".glassdoor.com",
                "success_url_patterns": ["glassdoor.com/member/home", "glassdoor.com/Job"],
                "email_selectors": ["input[type='email']", "input#inlineUserEmail"],
                "password_selectors": ["input[type='password']", "input#inlineUserPassword"],
                "submit_selectors": ["button[type='submit']", "button:has-text('Sign In')"]
            },
            "upwork": {
                "url": "https://www.upwork.com/ab/account-security/login",
                "cookie_name": "oauth2_global_js_token",
                "domain": ".upwork.com",
                "success_url_patterns": ["/nx/find-work", "/nx/search/jobs"],
                "email_selectors": ["input#login_username", "input[type='text']"],
                "password_selectors": ["input#login_password", "input[type='password']"],
                "submit_selectors": ["button#login_password_continue", "button[type='submit']"]
            }
        }
        return configs.get(platform_key.lower(), {
            "url": f"https://www.{platform_key}.com/login",
            "cookie_name": "session",
            "domain": f".{platform_key}.com",
            "success_url_patterns": ["/home", "/feed", "/dashboard"],
            "email_selectors": ["input[type='email']", "input[type='text']"],
            "password_selectors": ["input[type='password']"],
            "submit_selectors": ["button[type='submit']", "button:has-text('Log in')", "button:has-text('Sign in')"]
        })

    async def start_interactive_login(self, platform_key: str, username: Optional[str] = None, password: Optional[str] = None) -> Dict[str, Any]:
        """
        Starts automated assisted login. Fills credentials, triggers login,
        and either verifies success or prompts for 2FA / challenge.
        """
        await self._ensure_browser()
        config = self.get_login_config(platform_key)

        # Close any lingering session for this platform
        if platform_key in self.active_sessions:
            try:
                await self.active_sessions[platform_key]["context"].close()
            except Exception:
                pass
            del self.active_sessions[platform_key]

        context = await self.browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            viewport={"width": 1280, "height": 800}
        )

        # Inject stealth evasions
        await context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            window.chrome = { runtime: {} };
            Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
        """)

        page = await context.new_page()

        try:
            await page.goto(config["url"], wait_until="domcontentloaded", timeout=30000)
            await page.wait_for_timeout(2000)

            # Auto-fill credentials if supplied
            if username and password:
                # 1. Fill Email / Username
                for selector in config["email_selectors"]:
                    loc = page.locator(selector).first
                    if await loc.is_visible():
                        await loc.fill(username)
                        break

                # Some sites require clicking Next before showing password (e.g. Upwork, Indeed)
                pwd_filled = False
                for selector in config["password_selectors"]:
                    loc = page.locator(selector).first
                    if await loc.is_visible():
                        await loc.fill(password)
                        pwd_filled = True
                        break

                if not pwd_filled:
                    # Try submitting first step
                    for selector in config["submit_selectors"]:
                        btn = page.locator(selector).first
                        if await btn.is_visible():
                            await btn.click()
                            await page.wait_for_timeout(2000)
                            break
                    # Now try filling password
                    for selector in config["password_selectors"]:
                        loc = page.locator(selector).first
                        if await loc.is_visible():
                            await loc.fill(password)
                            break

                # 2. Click Submit / Sign In
                for selector in config["submit_selectors"]:
                    btn = page.locator(selector).first
                    if await btn.is_visible():
                        await btn.click()
                        break

                await page.wait_for_timeout(4000)

            # Check if login was immediately successful
            current_url = page.url.lower()
            cookies = await context.cookies()
            has_auth_cookie = any(c["name"] == config["cookie_name"] for c in cookies)
            has_success_url = any(p in current_url for p in config["success_url_patterns"])

            if has_auth_cookie or has_success_url:
                storage_file = os.path.join(self.sessions_dir, f"{platform_key}_state.json")
                await context.storage_state(path=storage_file)
                await context.close()
                return {
                    "status": "SUCCESS",
                    "message": f"Successfully authenticated with {platform_key.capitalize()}! Session saved for long-term autonomous use.",
                    "is_connected": True
                }

            # Check for 2FA / Verification Challenge
            is_challenge = any(k in current_url for k in ["challenge", "checkpoint", "two-step", "pin", "verification", "otp"]) or \
                           await page.locator("input[name*='pin'], input[name*='code'], input[placeholder*='code'], input[type='number']").count() > 0

            # Capture screenshot
            screenshot_bytes = await page.screenshot()
            screenshot_b64 = f"data:image/png;base64,{base64.b64encode(screenshot_bytes).decode('utf-8')}"

            if is_challenge:
                self.active_sessions[platform_key] = {
                    "context": context,
                    "page": page,
                    "config": config,
                    "created_at": datetime.datetime.now(datetime.timezone.utc)
                }
                return {
                    "status": "2FA_REQUIRED",
                    "message": "Two-factor verification detected. Please check your phone or email and enter the OTP code below.",
                    "screenshot": screenshot_b64,
                    "requires_otp": True
                }

            # Otherwise, paused at login / CAPTCHA page
            self.active_sessions[platform_key] = {
                "context": context,
                "page": page,
                "config": config,
                "created_at": datetime.datetime.now(datetime.timezone.utc)
            }
            return {
                "status": "INPUT_REQUIRED",
                "message": "Verification or additional action required on page. Review screenshot or input verification code.",
                "screenshot": screenshot_b64,
                "requires_otp": True
            }

        except Exception as e:
            try:
                await context.close()
            except Exception:
                pass
            return {
                "status": "ERROR",
                "message": f"Interactive login encountered an error: {str(e)}",
                "is_connected": False
            }

    async def submit_otp_code(self, platform_key: str, otp_code: str) -> Dict[str, Any]:
        """
        Submits the 2FA / OTP code into the pending session and verifies login completion.
        """
        session_info = self.active_sessions.get(platform_key)
        if not session_info:
            return {
                "status": "ERROR",
                "message": "No active authentication session found for this platform. Please restart login.",
                "is_connected": False
            }

        page: Page = session_info["page"]
        context: BrowserContext = session_info["context"]
        config = session_info["config"]

        try:
            # Locate OTP / Pin input
            otp_selectors = [
                "input[name*='pin']",
                "input[name*='code']",
                "input[name*='otp']",
                "input[placeholder*='code']",
                "input[placeholder*='PIN']",
                "input[type='number']",
                "input[type='text']"
            ]

            filled = False
            for selector in otp_selectors:
                loc = page.locator(selector).first
                if await loc.is_visible():
                    await loc.fill(otp_code.strip())
                    filled = True
                    break

            if not filled:
                return {
                    "status": "ERROR",
                    "message": "Could not locate OTP input field on verification page.",
                    "is_connected": False
                }

            # Click Submit / Verify / Next
            submit_selectors = [
                "button[type='submit']",
                "button:has-text('Verify')",
                "button:has-text('Submit')",
                "button:has-text('Continue')",
                "button:has-text('Next')"
            ]

            for selector in submit_selectors:
                btn = page.locator(selector).first
                if await btn.is_visible():
                    await btn.click()
                    break

            await page.wait_for_timeout(4000)

            # Check if login completed
            cookies = await context.cookies()
            has_auth_cookie = any(c["name"] == config["cookie_name"] for c in cookies)
            current_url = page.url.lower()
            has_success_url = any(p in current_url for p in config["success_url_patterns"])

            if has_auth_cookie or has_success_url or "checkpoint" not in current_url:
                storage_file = os.path.join(self.sessions_dir, f"{platform_key}_state.json")
                await context.storage_state(path=storage_file)
                await context.close()
                del self.active_sessions[platform_key]
                return {
                    "status": "SUCCESS",
                    "message": f"Successfully authenticated with {platform_key.capitalize()}! Session persisted for long-term use.",
                    "is_connected": True
                }

            # Still stuck? Return screenshot
            screenshot_bytes = await page.screenshot()
            screenshot_b64 = f"data:image/png;base64,{base64.b64encode(screenshot_bytes).decode('utf-8')}"
            return {
                "status": "2FA_REQUIRED",
                "message": "Verification code was submitted, but verification is still pending. Check the screenshot.",
                "screenshot": screenshot_b64,
                "requires_otp": True
            }

        except Exception as e:
            return {
                "status": "ERROR",
                "message": f"Failed while submitting OTP: {str(e)}",
                "is_connected": False
            }

    def save_manual_cookie(self, platform_key: str, cookie_value: str):
        """
        Formats a raw session cookie string into a valid Playwright storage_state.json
        so the autonomous engine can use it seamlessly.
        """
        config = self.get_login_config(platform_key)
        cookie_name = config.get("cookie_name", "session")
        domain = config.get("domain", f".{platform_key}.com")

        storage_data = {
            "cookies": [
                {
                    "name": cookie_name,
                    "value": cookie_value.strip(),
                    "domain": domain,
                    "path": "/",
                    "expires": -1,
                    "httpOnly": True,
                    "secure": True,
                    "sameSite": "None"
                }
            ],
            "origins": []
        }

        storage_file = os.path.join(self.sessions_dir, f"{platform_key}_state.json")
        with open(storage_file, "w", encoding="utf-8") as f:
            json.dump(storage_data, f, indent=2)

interactive_login_manager = InteractiveLoginManager()
