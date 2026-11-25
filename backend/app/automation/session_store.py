import os
import json
from typing import Dict, Any, List


PLATFORM_COOKIE_DEFAULTS: Dict[str, Dict[str, str]] = {
    "linkedin": {"cookie_name": "li_at", "domain": ".linkedin.com"},
    "naukri": {"cookie_name": "nauk_acc", "domain": ".naukri.com"},
    "indeed": {"cookie_name": "SHARED_SESSION", "domain": ".indeed.com"},
    "glassdoor": {"cookie_name": "gdId", "domain": ".glassdoor.com"},
    "upwork": {"cookie_name": "oauth2_global_js_token", "domain": ".upwork.com"},
    "monster": {"cookie_name": "session", "domain": ".monster.com"},
    "jobright": {"cookie_name": "session", "domain": ".jobright.ai"},
    "workindia": {"cookie_name": "session", "domain": ".workindia.in"},
}


class SessionStore:
    """
    Manages persisted Playwright storage_state JSON files for authenticated portals.
    Supports full storage_state exports from the Chrome Companion Extension
    or single fallback session cookies.
    """

    def __init__(self):
        self.sessions_dir = os.path.join(os.getcwd(), "data", "sessions")
        os.makedirs(self.sessions_dir, exist_ok=True)

    def _state_path(self, platform_key: str) -> str:
        safe_key = platform_key.lower().strip()
        return os.path.join(self.sessions_dir, f"{safe_key}_state.json")

    def has_session(self, platform_key: str) -> bool:
        return os.path.exists(self._state_path(platform_key))

    def save_storage_state(self, platform_key: str, storage_state: Dict[str, Any]) -> str:
        """Persist a full Playwright storage_state dict (cookies + origins)."""
        cookies: List[Dict[str, Any]] = storage_state.get("cookies", [])
        origins: List[Dict[str, Any]] = storage_state.get("origins", [])
        payload = {"cookies": cookies, "origins": origins}
        path = self._state_path(platform_key)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        return path

    def save_manual_cookie(self, platform_key: str, cookie_value: str) -> str:
        """Convert a raw session cookie string into a Playwright storage_state.json file."""
        defaults = PLATFORM_COOKIE_DEFAULTS.get(
            platform_key.lower(),
            {"cookie_name": "session", "domain": f".{platform_key.lower()}.com"},
        )
        storage_data = {
            "cookies": [
                {
                    "name": defaults["cookie_name"],
                    "value": cookie_value.strip(),
                    "domain": defaults["domain"],
                    "path": "/",
                    "expires": -1,
                    "httpOnly": True,
                    "secure": True,
                    "sameSite": "None",
                }
            ],
            "origins": [],
        }
        return self.save_storage_state(platform_key, storage_data)

    def delete_session(self, platform_key: str) -> None:
        path = self._state_path(platform_key)
        if os.path.exists(path):
            os.remove(path)


session_store = SessionStore()
