import json
import os
import re
from typing import Any, Dict, List, Optional


PLATFORM_COOKIE_DEFAULTS: Dict[str, Dict[str, str]] = {
    "linkedin": {"cookie_name": "li_at", "domain": ".linkedin.com"},
    "naukri": {"cookie_name": "nauk_at", "domain": ".naukri.com"},
    "indeed": {"cookie_name": "SURF", "domain": ".indeed.com"},
    "glassdoor": {"cookie_name": "gdId", "domain": ".glassdoor.com"},
    "upwork": {"cookie_name": "oauth2_global_js_token", "domain": ".upwork.com"},
    "monster": {"cookie_name": "session", "domain": ".monster.com"},
    "jobright": {"cookie_name": "session", "domain": ".jobright.ai"},
    "workindia": {"cookie_name": "session", "domain": ".workindia.in"},
}


def _safe_segment(raw: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]", "_", raw.strip())


class SessionStore:
    """
    Manages persisted Playwright storage_state JSON files isolated per SaaS user_id.
    """

    def __init__(self):
        self.sessions_dir = os.path.join(os.getcwd(), "data", "sessions")
        os.makedirs(self.sessions_dir, exist_ok=True)

    def get_state_path(self, platform_key: str, user_id: Optional[str] = None) -> str:
        safe_key = _safe_segment(platform_key.lower())
        if user_id:
            user_dir = os.path.join(self.sessions_dir, _safe_segment(user_id))
            os.makedirs(user_dir, exist_ok=True)
            return os.path.join(user_dir, f"{safe_key}_state.json")
        return os.path.join(self.sessions_dir, f"{safe_key}_state.json")

    def has_session(self, platform_key: str, user_id: Optional[str] = None) -> bool:
        return os.path.exists(self.get_state_path(platform_key, user_id=user_id))

    def save_storage_state(
        self,
        platform_key: str,
        storage_state: Dict[str, Any],
        user_id: Optional[str] = None,
    ) -> str:
        cookies: List[Dict[str, Any]] = storage_state.get("cookies", [])
        origins: List[Dict[str, Any]] = storage_state.get("origins", [])
        payload = {"cookies": cookies, "origins": origins}
        path = self.get_state_path(platform_key, user_id=user_id)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        return path

    def save_manual_cookie(
        self,
        platform_key: str,
        cookie_value: str,
        user_id: Optional[str] = None,
        cookie_name: Optional[str] = None,
        domain: Optional[str] = None,
    ) -> str:
        defaults = PLATFORM_COOKIE_DEFAULTS.get(
            platform_key.lower(),
            {"cookie_name": "session", "domain": f".{platform_key.lower()}.com"},
        )
        effective_name = cookie_name or defaults["cookie_name"]
        effective_domain = domain or defaults["domain"]
        if not effective_domain.startswith("."):
            effective_domain = f".{effective_domain}"

        storage_data = {
            "cookies": [
                {
                    "name": effective_name,
                    "value": cookie_value.strip(),
                    "domain": effective_domain,
                    "path": "/",
                    "expires": -1,
                    "httpOnly": True,
                    "secure": True,
                    "sameSite": "None",
                }
            ],
            "origins": [],
        }
        return self.save_storage_state(platform_key, storage_data, user_id=user_id)

    def delete_session(self, platform_key: str, user_id: Optional[str] = None) -> None:
        path = self.get_state_path(platform_key, user_id=user_id)
        if os.path.exists(path):
            os.remove(path)


session_store = SessionStore()
