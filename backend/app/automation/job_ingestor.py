import asyncio
from datetime import datetime, timedelta, timezone
import html
import json
import os
import re
from itertools import zip_longest
from typing import Any, Dict, List, Optional
from urllib.parse import quote_plus, urljoin
import httpx
from sqlalchemy.future import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.job import JobListing
from backend.app.models.profile import CandidateProfile
from backend.app.models.saas import PortalCatalog, UserJobMatch
from backend.app.agents.ranking_agent import ranking_agent
from backend.app.agents.embedding_engine import embedding_engine
from backend.app.automation.browser_manager import browser_manager
from backend.app.automation.session_store import session_store
from backend.app.core.utils import extract_skill_names


DEFAULT_GREENHOUSE_BOARDS = [
    "anthropic",
    "stripe",
    "vercel",
    "figma",
    "discord",
    "gitlab",
    "databricks",
    "airtable",
]

DEFAULT_LEVER_BOARDS = [
    "plaid",
    "palantir",
    "zoox",
]


def _clean_html(raw_html: str) -> str:
    """Strip HTML tags and unescape entities into readable plain text."""
    if not raw_html:
        return ""
    unescaped = html.unescape(raw_html)
    text = re.sub(r"<[^>]+>", " ", unescaped)
    return re.sub(r"\s+", " ", text).strip()


def _infer_workplace_type(location: str, is_remote: bool = False) -> str:
    loc_lower = (location or "").lower()
    if is_remote or "remote" in loc_lower or "anywhere" in loc_lower or "distributed" in loc_lower:
        return "Remote"
    if "hybrid" in loc_lower:
        return "Hybrid"
    return "On-site"


def _parse_posted_at(raw_val: Any) -> Optional[datetime]:
    """Parse ISO dates, epoch timestamps (s/ms), or relative strings ('2 days ago', 'Just posted') into UTC datetime."""
    if raw_val is None or raw_val == "":
        return None
    now = datetime.now(timezone.utc)
    if isinstance(raw_val, datetime):
        return raw_val if raw_val.tzinfo else raw_val.replace(tzinfo=timezone.utc)
    if isinstance(raw_val, (int, float)):
        try:
            ts = float(raw_val)
            if ts > 1e12:
                ts /= 1000.0
            if ts > 946684800:  # > year 2000
                return datetime.fromtimestamp(ts, tz=timezone.utc)
        except Exception:
            return None
        return None

    s = str(raw_val).strip()
    if not s:
        return None
    if s.isdigit():
        return _parse_posted_at(int(s))

    # Try ISO-8601 first
    try:
        iso_candidate = s.replace("Z", "+00:00")
        dt = datetime.fromisoformat(iso_candidate)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        pass

    low = s.lower()
    if any(tok in low for tok in ("just now", "just posted", "today", "active today", "few hours", "0 day")):
        if "few hour" in low:
            return now - timedelta(hours=3)
        return now
    if "yesterday" in low:
        return now - timedelta(days=1)

    m = re.search(r"(\d+)\s*\+?\s*(min|minute|hr|hour|day|wk|week|mo|month)s?", low)
    if m:
        val = int(m.group(1))
        unit = m.group(2)
        if unit.startswith("min"):
            return now - timedelta(minutes=val)
        if unit in ("hr", "hour"):
            return now - timedelta(hours=val)
        if unit == "day":
            return now - timedelta(days=val)
        if unit in ("wk", "week"):
            return now - timedelta(weeks=val)
        if unit in ("mo", "month"):
            return now - timedelta(days=val * 30)

    m_short = re.search(r"\b(\d+)\s*(m|h|d|w)\b", low)
    if m_short:
        val = int(m_short.group(1))
        u = m_short.group(2)
        if u == "m":
            return now - timedelta(minutes=val)
        if u == "h":
            return now - timedelta(hours=val)
        if u == "d":
            return now - timedelta(days=val)
        if u == "w":
            return now - timedelta(weeks=val)

    return None


def _freshness_cutoff(freshness: Optional[str]) -> Optional[datetime]:
    """Convert freshness key ('24h', '3d', '7d', '14d', '30d', 'any') to UTC cutoff datetime."""
    if not freshness:
        return None
    f = freshness.strip().lower()
    now = datetime.now(timezone.utc)
    mapping = {
        "24h": timedelta(hours=24),
        "1d": timedelta(days=1),
        "3d": timedelta(days=3),
        "7d": timedelta(days=7),
        "14d": timedelta(days=14),
        "30d": timedelta(days=30),
    }
    delta = mapping.get(f)
    return (now - delta) if delta else None


def _freshness_days(freshness: Optional[str]) -> Optional[int]:
    if not freshness:
        return None
    return {"24h": 1, "1d": 1, "3d": 3, "7d": 7, "14d": 14, "30d": 30}.get(freshness.strip().lower())


def _profile_relevance_score(
    job: Dict[str, Any],
    role_keywords: List[str],
    skill_names: List[str],
    workplace_pref: str,
) -> int:
    """Quick deterministic pre-filter score against Master Profile before ranking/embedding."""
    title_lower = (job.get("title") or "").lower()
    body_lower = f"{title_lower} {job.get('description', '')} {' '.join(job.get('tags', []))}".lower()

    score = 0
    for kw in role_keywords:
        tokens = [t.strip().lower() for t in re.split(r"[\s,/&]+", kw) if len(t.strip()) > 2]
        for tok in tokens:
            if tok in title_lower:
                score += 4
            elif tok in body_lower:
                score += 1

    for sk in skill_names:
        if sk.lower() in body_lower:
            score += 2

    if workplace_pref and (job.get("workplace_type") or "").lower() == workplace_pref.lower():
        score += 2

    return score


def _load_user_session_info(platform_key: str, user_id: Optional[str]) -> Dict[str, Any]:
    """Load saved cookies and domain hints from a user's persisted Playwright storage_state."""
    path = session_store.get_state_path(platform_key, user_id=user_id)
    if not os.path.exists(path):
        return {"cookies": [], "domains": set()}
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        cookies = raw.get("cookies", []) if isinstance(raw, dict) else []
        domains = {str(c.get("domain", "")).lstrip(".").lower() for c in cookies if c.get("domain")}
        return {"cookies": cookies, "domains": domains}
    except Exception:
        return {"cookies": [], "domains": set()}


def _build_cookie_header(cookies: List[Dict[str, Any]], host_suffix: str) -> str:
    pairs = []
    for c in cookies:
        dom = str(c.get("domain", "")).lstrip(".").lower()
        name = str(c.get("name", "")).strip()
        val = str(c.get("value", ""))
        if name and (not host_suffix or dom.endswith(host_suffix) or host_suffix.endswith(dom)):
            pairs.append(f"{name}={val}")
    return "; ".join(pairs)


def _detect_wall(url: str, html_text: str) -> Optional[str]:
    """Detect login redirects or anti-bot/CAPTCHA gates cleanly without bypassing."""
    u = (url or "").lower()
    body = (html_text or "")[:15000].lower()
    if any(tok in u for tok in ("/nlogin", "/uas/login", "/account-security/login", "accounts.google.com")) or (
        ("login" in u or "signin" in u) and "jobs" not in u and "search" not in u
    ):
        return "AUTH_REQUIRED"
    if any(
        tok in body
        for tok in (
            "cf-turnstile",
            "g-recaptcha",
            "hcaptcha",
            "verify you are human",
            "just a moment...",
            "challenge-platform",
        )
    ):
        return "CAPTCHA_BLOCKED"
    return None


def _extract_jobs_from_json_blob(
    blob: Any,
    portal_name: str,
    base_url: str,
    portal_key: str,
) -> List[Dict[str, Any]]:
    """Walk JSON payloads (JobPosting / XHR API arrays) to extract structured real jobs."""
    extracted: List[Dict[str, Any]] = []
    seen_urls: set[str] = set()

    def _walk(node: Any) -> None:
        if len(extracted) >= 25:
            return
        if isinstance(node, list):
            for item in node:
                _walk(item)
            return
        if not isinstance(node, dict):
            return

        title = (
            node.get("title")
            or node.get("jobTitle")
            or node.get("positionTitle")
            or node.get("name")
            or ""
        )
        raw_url = (
            node.get("jdURL")
            or node.get("applyUrl")
            or node.get("jobUrl")
            or node.get("absolute_url")
            or node.get("hostedUrl")
            or node.get("url")
            or ""
        )
        cipher = node.get("ciphertext") or node.get("cipherText")
        if not raw_url and cipher and portal_key == "upwork":
            raw_url = f"https://www.upwork.com/jobs/~{str(cipher).lstrip('~')}"

        if isinstance(title, str) and title.strip() and isinstance(raw_url, str) and raw_url.strip():
            abs_url = urljoin(base_url, raw_url.strip())
            if abs_url.startswith("http") and abs_url not in seen_urls:
                company_raw = (
                    node.get("companyName")
                    or (node.get("hiringOrganization", {}) or {}).get("name")
                    or node.get("company")
                    or node.get("clientName")
                    or portal_name
                )
                if isinstance(company_raw, dict):
                    company_raw = company_raw.get("name") or portal_name
                loc_raw = node.get("location") or node.get("formattedLocation") or "Remote"
                if isinstance(loc_raw, dict):
                    addr = loc_raw.get("address") or {}
                    loc_raw = addr.get("addressLocality") or addr.get("addressCountry") or "Remote"
                placeholders = node.get("placeholders") or []
                if isinstance(placeholders, list):
                    for ph in placeholders:
                        if isinstance(ph, dict) and ph.get("type") == "location" and ph.get("label"):
                            loc_raw = ph["label"]
                            break
                desc = _clean_html(str(node.get("jobDescription") or node.get("description") or ""))
                tags_raw = node.get("tagsAndSkills") or node.get("skills") or node.get("tags") or []
                if isinstance(tags_raw, str):
                    tags = [t.strip() for t in tags_raw.split(",") if t.strip()]
                elif isinstance(tags_raw, list):
                    tags = [
                        str(t.get("name") or t.get("prefLabel") or t) if isinstance(t, dict) else str(t)
                        for t in tags_raw
                    ]
                else:
                    tags = []
                raw_posted = (
                    node.get("datePosted")
                    or node.get("postedAt")
                    or node.get("createdDate")
                    or node.get("publishedAt")
                    or node.get("createdOn")
                    or node.get("created_at")
                    or node.get("listedAt")
                    or node.get("footerPlaceholderLabel")
                )
                seen_urls.add(abs_url)
                extracted.append({
                    "external_id": f"{portal_key}_{str(node.get('jobId') or node.get('id') or len(seen_urls))}",
                    "platform": portal_name,
                    "title": title.strip()[:200],
                    "company": str(company_raw or portal_name).strip()[:150],
                    "location": str(loc_raw or "Remote").strip()[:150],
                    "workplace_type": _infer_workplace_type(str(loc_raw)),
                    "apply_url": abs_url,
                    "portal_url": base_url,
                    "description": desc[:4000] or f"{title.strip()} at {company_raw}",
                    "tags": [t for t in tags if t][:6],
                    "posted_at": _parse_posted_at(raw_posted),
                })

        for v in node.values():
            if isinstance(v, (dict, list)):
                _walk(v)

    _walk(blob)
    return extracted


class JobIngestor:
    """
    24/7 Cloud + Connected-Session Job Ingestor.
    Fetches live job postings from public ATS JSON APIs (Greenhouse, Lever, Remotive, Arbeitnow)
    AND authenticated/connected portal sessions (LinkedIn, Naukri, Indeed, Glassdoor, Upwork, etc.)
    strictly tailored to the Candidate Master Profile.
    """

    async def _fetch_greenhouse_board(
        self, client: httpx.AsyncClient, board_token: str
    ) -> List[Dict[str, Any]]:
        url = f"https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true"
        try:
            res = await client.get(url)
            if res.status_code != 200:
                return []
            data = res.json()
            jobs = []
            for item in data.get("jobs", []):
                loc = (item.get("location") or {}).get("name", "Remote")
                desc = _clean_html(item.get("content", ""))
                depts = [d.get("name", "") for d in item.get("departments", []) if d.get("name")]
                jobs.append({
                    "external_id": f"gh_{board_token}_{item.get('id')}",
                    "platform": "Greenhouse",
                    "title": (item.get("title") or "")[:200],
                    "company": board_token.capitalize()[:150],
                    "location": loc[:150],
                    "workplace_type": _infer_workplace_type(loc),
                    "apply_url": item.get("absolute_url", ""),
                    "portal_url": f"https://boards.greenhouse.io/{board_token}",
                    "description": desc[:4000],
                    "tags": depts[:6] or ["Engineering"],
                    "posted_at": _parse_posted_at(item.get("updated_at") or item.get("first_published")),
                })
            return jobs
        except Exception:
            return []

    async def _fetch_lever_board(
        self, client: httpx.AsyncClient, company_slug: str
    ) -> List[Dict[str, Any]]:
        url = f"https://api.lever.co/v0/postings/{company_slug}?mode=json"
        try:
            res = await client.get(url)
            if res.status_code != 200:
                return []
            items = res.json()
            if not isinstance(items, list):
                return []
            jobs = []
            for item in items:
                cats = item.get("categories") or {}
                loc = cats.get("location", "Remote")
                workplace = item.get("workplaceType", "") or _infer_workplace_type(loc)
                tags = [v for v in [cats.get("team"), cats.get("department"), cats.get("commitment")] if v]
                jobs.append({
                    "external_id": f"lever_{company_slug}_{item.get('id')}",
                    "platform": "Lever",
                    "title": (item.get("text") or "")[:200],
                    "company": company_slug.capitalize()[:150],
                    "location": loc[:150],
                    "workplace_type": _infer_workplace_type(f"{loc} {workplace}"),
                    "apply_url": item.get("applyUrl") or item.get("hostedUrl", ""),
                    "portal_url": item.get("hostedUrl", ""),
                    "description": (item.get("descriptionPlain") or "")[:4000],
                    "tags": tags[:6] or ["Tech"],
                    "posted_at": _parse_posted_at(item.get("createdAt")),
                })
            return jobs
        except Exception:
            return []

    async def _fetch_remotive(
        self, client: httpx.AsyncClient, keyword: str
    ) -> List[Dict[str, Any]]:
        url = "https://remotive.com/api/remote-jobs"
        params: Dict[str, Any] = {"limit": 20}
        if keyword:
            params["search"] = keyword
        try:
            res = await client.get(url, params=params)
            if res.status_code != 200:
                return []
            data = res.json()
            jobs = []
            for item in data.get("jobs", []):
                desc = _clean_html(item.get("description", ""))
                tags = item.get("tags") or ([item.get("category")] if item.get("category") else [])
                jobs.append({
                    "external_id": f"remotive_{item.get('id')}",
                    "platform": "Remotive",
                    "title": (item.get("title") or "")[:200],
                    "company": (item.get("company_name") or "Remote Co")[:150],
                    "location": (item.get("candidate_required_location") or "Remote")[:150],
                    "workplace_type": "Remote",
                    "apply_url": item.get("url", ""),
                    "portal_url": item.get("url", ""),
                    "description": desc[:4000],
                    "tags": [str(t) for t in tags[:6]],
                    "posted_at": _parse_posted_at(item.get("publication_date")),
                })
            return jobs
        except Exception:
            return []

    async def _fetch_arbeitnow(
        self, client: httpx.AsyncClient
    ) -> List[Dict[str, Any]]:
        url = "https://www.arbeitnow.com/api/job-board-api"
        try:
            res = await client.get(url)
            if res.status_code != 200:
                return []
            data = res.json()
            jobs = []
            for item in data.get("data", [])[:30]:
                desc = _clean_html(item.get("description", ""))
                loc = item.get("location", "Remote")
                is_remote = bool(item.get("remote"))
                jobs.append({
                    "external_id": f"arbeitnow_{item.get('slug')}",
                    "platform": "Arbeitnow",
                    "title": (item.get("title") or "")[:200],
                    "company": (item.get("company_name") or "Tech Co")[:150],
                    "location": loc[:150],
                    "workplace_type": _infer_workplace_type(loc, is_remote=is_remote),
                    "apply_url": item.get("url", ""),
                    "portal_url": item.get("url", ""),
                    "description": desc[:4000],
                    "tags": [str(t) for t in (item.get("tags") or [])[:6]],
                    "posted_at": _parse_posted_at(item.get("created_at")),
                })
            return jobs
        except Exception:
            return []

    async def _fetch_linkedin(
        self,
        client: httpx.AsyncClient,
        keyword: str,
        location: str,
        user_id: Optional[str],
        portal_name: str,
        portal_statuses: Dict[str, str],
        freshness: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Fetch real LinkedIn jobs via public guest search API, with authenticated Playwright fallback."""
        jobs: List[Dict[str, Any]] = []
        seen_urls: set[str] = set()
        guest_url = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
        params = {"keywords": keyword, "start": "0"}
        if location:
            params["location"] = location
        days = _freshness_days(freshness)
        if days:
            params["f_TPR"] = f"r{days * 86400}"

        try:
            res = await client.get(
                guest_url,
                params=params,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
                    "Accept": "text/html,application/xhtml+xml",
                },
            )
            if res.status_code == 200 and "base-card" in res.text:
                card_blocks = re.findall(r"<li[^>]*>.*?</li>", res.text, flags=re.DOTALL)
                for block in card_blocks[:20]:
                    link_m = re.search(r'<a[^>]*class="[^"]*base-card__full-link[^"]*"[^>]*href="([^"]+)"', block)
                    title_m = re.search(r'<h3[^>]*class="[^"]*base-search-card__title[^"]*"[^>]*>(.*?)</h3>', block, flags=re.DOTALL)
                    comp_m = re.search(r'<h4[^>]*class="[^"]*base-search-card__subtitle[^"]*"[^>]*>(.*?)</h4>', block, flags=re.DOTALL)
                    loc_m = re.search(r'<span[^>]*class="[^"]*job-search-card__location[^"]*"[^>]*>(.*?)</span>', block, flags=re.DOTALL)
                    time_m = re.search(r'<time[^>]*datetime="([^"]+)"[^>]*>(.*?)</time>', block, flags=re.DOTALL)
                    if not link_m or not title_m:
                        continue
                    apply_url = html.unescape(link_m.group(1)).split("?")[0].strip()
                    if not apply_url or apply_url in seen_urls:
                        continue
                    seen_urls.add(apply_url)
                    title = _clean_html(title_m.group(1))
                    company = _clean_html(comp_m.group(1)) if comp_m else "Company on LinkedIn"
                    loc_str = _clean_html(loc_m.group(1)) if loc_m else (location or "Remote")
                    posted_raw = time_m.group(1) if time_m else None
                    posted_at = _parse_posted_at(posted_raw) or (_parse_posted_at(_clean_html(time_m.group(2))) if time_m else None)
                    id_m = re.search(r"-(\d+)(?:/)?$", apply_url)
                    ext_id = f"linkedin_{id_m.group(1)}" if id_m else f"linkedin_{len(seen_urls)}"
                    jobs.append({
                        "external_id": ext_id,
                        "platform": portal_name,
                        "title": title[:200],
                        "company": company[:150] or "LinkedIn Employer",
                        "location": loc_str[:150],
                        "workplace_type": _infer_workplace_type(f"{title} {loc_str}"),
                        "apply_url": apply_url,
                        "portal_url": "https://www.linkedin.com/jobs/",
                        "description": f"{title} at {company} ({loc_str}) sourced via LinkedIn.",
                        "tags": ["LinkedIn"],
                        "posted_at": posted_at,
                    })
        except Exception:
            pass

        if len(jobs) < 5 and session_store.has_session("linkedin", user_id=user_id):
            pw_url = f"https://www.linkedin.com/jobs/search/?keywords={quote_plus(keyword)}&location={quote_plus(location or '')}"
            if days:
                pw_url += f"&f_TPR=r{days * 86400}"
            pw_jobs = await self._fetch_playwright_portal(
                platform_key="linkedin",
                portal_name=portal_name,
                target_url=pw_url,
                user_id=user_id,
                portal_statuses=portal_statuses,
            )
            for item in pw_jobs:
                if item["apply_url"] not in seen_urls:
                    seen_urls.add(item["apply_url"])
                    jobs.append(item)

        if jobs:
            portal_statuses["linkedin"] = "matched"
        elif "linkedin" not in portal_statuses:
            portal_statuses["linkedin"] = "empty"
        return jobs

    async def _fetch_naukri(
        self,
        client: httpx.AsyncClient,
        keyword: str,
        location: str,
        user_id: Optional[str],
        portal_name: str,
        portal_statuses: Dict[str, str],
        freshness: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Fetch real Naukri jobs via Naukri search API and/or authenticated Playwright session."""
        session_info = _load_user_session_info("naukri", user_id)
        slug = re.sub(r"[^a-z0-9]+", "-", keyword.lower()).strip("-") or "software-engineer"
        api_url = "https://www.naukri.com/jobapi/v3/search"
        days = _freshness_days(freshness)
        params: Dict[str, Any] = {
            "noOfResults": 20,
            "urlType": "search_by_keyword",
            "searchType": "adv",
            "keyword": keyword,
            "pageNo": 1,
            "seoKey": f"{slug}-jobs",
        }
        if location:
            params["location"] = location
        if days:
            params["jobAge"] = days

        headers = {
            "appid": "109",
            "systemid": "Naukri",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Referer": f"https://www.naukri.com/{slug}-jobs",
        }
        cookie_hdr = _build_cookie_header(session_info["cookies"], "naukri.com")
        if cookie_hdr:
            headers["Cookie"] = cookie_hdr

        jobs: List[Dict[str, Any]] = []
        try:
            res = await client.get(api_url, params=params, headers=headers)
            if res.status_code == 200 and "application/json" in (res.headers.get("content-type") or ""):
                jobs = _extract_jobs_from_json_blob(
                    res.json(),
                    portal_name=portal_name,
                    base_url="https://www.naukri.com/",
                    portal_key="naukri",
                )
        except Exception:
            pass

        if not jobs and session_store.has_session("naukri", user_id=user_id):
            target_url = f"https://www.naukri.com/{slug}-jobs?k={quote_plus(keyword)}"
            if location:
                target_url += f"&l={quote_plus(location)}"
            if days:
                target_url += f"&jobAge={days}"
            jobs = await self._fetch_playwright_portal(
                platform_key="naukri",
                portal_name=portal_name,
                target_url=target_url,
                user_id=user_id,
                portal_statuses=portal_statuses,
            )

        if jobs:
            portal_statuses["naukri"] = "matched"
        elif "naukri" not in portal_statuses:
            portal_statuses["naukri"] = "empty"
        return jobs

    async def _fetch_playwright_portal(
        self,
        platform_key: str,
        portal_name: str,
        target_url: str,
        user_id: Optional[str],
        portal_statuses: Dict[str, str],
    ) -> List[Dict[str, Any]]:
        """
        Navigate a connected portal with the user's persisted Playwright session storage
        and extract real job cards via JSON-LD, intercepted API responses, or DOM selectors.
        Stops cleanly on auth walls or CAPTCHAs without attempting bypasses.
        """
        if not session_store.has_session(platform_key, user_id=user_id):
            portal_statuses[platform_key] = "auth_required"
            return []

        context = None
        page = None
        captured_json_jobs: List[Dict[str, Any]] = []
        try:
            context = await browser_manager.get_context(platform_key, user_id=user_id)
            page = await context.new_page()

            async def _on_response(response):
                try:
                    ct = (response.headers.get("content-type") or "").lower()
                    if "json" not in ct or response.status >= 400:
                        return
                    url_lower = response.url.lower()
                    if any(k in url_lower for k in ("job", "search", "recommend", "vacanc", "posting")):
                        data = await response.json()
                        items = _extract_jobs_from_json_blob(
                            data,
                            portal_name=portal_name,
                            base_url=target_url,
                            portal_key=platform_key,
                        )
                        if items:
                            captured_json_jobs.extend(items)
                except Exception:
                    pass

            page.on("response", _on_response)
            await page.goto(target_url, wait_until="domcontentloaded", timeout=25000)
            await page.wait_for_timeout(2500)

            page_html = await page.content()
            wall = _detect_wall(page.url, page_html)
            if wall:
                portal_statuses[platform_key] = wall.lower()
                return []

            # 1. Extract structured JSON-LD JobPostings if present
            ld_scripts = await page.locator("script[type='application/ld+json']").all_text_contents()
            ld_jobs: List[Dict[str, Any]] = []
            for raw_ld in ld_scripts:
                try:
                    parsed = json.loads(raw_ld)
                    ld_jobs.extend(
                        _extract_jobs_from_json_blob(
                            parsed,
                            portal_name=portal_name,
                            base_url=page.url,
                            portal_key=platform_key,
                        )
                    )
                except Exception:
                    pass

            # 2. Extract semantic DOM job cards
            dom_cards = await page.evaluate(
                """() => {
                    const out = [];
                    const seen = new Set();
                    const cardSelectors = [
                        '[data-jk]',
                        '[data-job-id]',
                        '[data-occludable-job-id]',
                        '[data-test="JobTile"]',
                        '.srp-jobtuple-wrapper',
                        'article.jobTuple',
                        '.jobs-search__results-list li',
                        '.job-card-container',
                        '[class*="jobTuple"]',
                        '[class*="job-tile"]',
                        '[class*="JobCard"]',
                        '[class*="jobCard"]',
                        '[class*="job_seen_beacon"]',
                        'article'
                    ].join(',');

                    for (const card of document.querySelectorAll(cardSelectors)) {
                        if (out.length >= 25) break;
                        const link = card.querySelector('a[href*="/job"], a[href*="/jobs/"], a[href*="viewjob"], a[href*="/rc/clk"], a.title, h2 a, h3 a') || card.querySelector('a[href^="http"]');
                        if (!link || !link.href) continue;
                        const url = link.href.split('#')[0];
                        if (seen.has(url) || /login|signin|signup/i.test(url)) continue;

                        const titleEl = card.querySelector('h2, h3, .title, a.title, [class*="jobTitle"], [class*="title"]');
                        const title = ((titleEl ? titleEl.innerText : '') || link.innerText || '').trim().split('\\n')[0];
                        if (!title || title.length < 3 || title.length > 180) continue;

                        const compEl = card.querySelector('[class*="comp-name"], [class*="company"], [data-testid="company-name"], h4');
                        const locEl = card.querySelector('[class*="loc"], [data-testid="text-location"], [class*="location"]');
                        const snippetEl = card.querySelector('[class*="job-desc"], [class*="snippet"], p');
                        const dateEl = card.querySelector('time, [datetime], [class*="date"], [class*="posted"], [class*="age"], [data-testid*="date"]');
                        const postedRaw = dateEl ? (dateEl.getAttribute('datetime') || dateEl.innerText || '').trim() : '';

                        seen.add(url);
                        out.push({
                            title,
                            company: (compEl ? compEl.innerText : '').trim().split('\\n')[0],
                            location: (locEl ? locEl.innerText : '').trim().split('\\n')[0],
                            description: (snippetEl ? snippetEl.innerText : card.innerText || '').trim().slice(0, 1200),
                            apply_url: url,
                            posted_raw: postedRaw,
                        });
                    }
                    return out;
                }"""
            )

            combined: List[Dict[str, Any]] = []
            seen_urls: set[str] = set()
            for item in captured_json_jobs + ld_jobs:
                u = item.get("apply_url")
                if u and u not in seen_urls:
                    seen_urls.add(u)
                    combined.append(item)

            for card in dom_cards or []:
                u = str(card.get("apply_url") or "").strip()
                if not u or u in seen_urls:
                    continue
                seen_urls.add(u)
                loc = str(card.get("location") or "Remote").strip() or "Remote"
                combined.append({
                    "external_id": f"{platform_key}_{len(seen_urls)}",
                    "platform": portal_name,
                    "title": str(card.get("title") or "")[:200],
                    "company": (str(card.get("company") or portal_name)[:150] or portal_name),
                    "location": loc[:150],
                    "workplace_type": _infer_workplace_type(f"{card.get('title', '')} {loc}"),
                    "apply_url": u,
                    "portal_url": target_url,
                    "description": str(card.get("description") or "")[:4000] or f"{card.get('title')} ({portal_name})",
                    "tags": [portal_name],
                    "posted_at": _parse_posted_at(card.get("posted_raw")),
                })

            if combined:
                portal_statuses[platform_key] = "matched"
            elif platform_key not in portal_statuses:
                portal_statuses[platform_key] = "empty"
            return combined
        except Exception:
            if platform_key not in portal_statuses:
                portal_statuses[platform_key] = "empty"
            return []
        finally:
            if page is not None:
                try:
                    await page.close()
                except Exception:
                    pass
            if context is not None:
                try:
                    await context.close()
                except Exception:
                    pass

    def _build_portal_search_url(
        self,
        platform_key: str,
        keyword: str,
        location: str,
        user_id: Optional[str],
        portal_obj: Optional[PortalCatalog],
        freshness: Optional[str] = None,
    ) -> Optional[str]:
        session_info = _load_user_session_info(platform_key, user_id)
        domains = session_info["domains"]
        q_enc = quote_plus(keyword)
        loc_enc = quote_plus(location or "")
        days = _freshness_days(freshness)

        if platform_key == "indeed":
            host = "in.indeed.com" if any("indeed.co.in" in d for d in domains) else "www.indeed.com"
            url = f"https://{host}/jobs?q={q_enc}&l={loc_enc}"
            if days:
                url += f"&fromage={days}"
            return url
        if platform_key == "glassdoor":
            host = "www.glassdoor.co.in" if any("glassdoor.co.in" in d for d in domains) else "www.glassdoor.com"
            url = f"https://{host}/Job/jobs.htm?sc.keyword={q_enc}"
            if days:
                url += f"&fromAge={days}"
            return url
        if platform_key == "upwork":
            return f"https://www.upwork.com/nx/search/jobs/?q={q_enc}&sort=recency"
        if platform_key == "monster":
            if any("foundit.in" in d for d in domains):
                url = f"https://www.foundit.in/srp/results?query={q_enc}"
                if days:
                    url += f"&jobAge={days}"
                return url
            url = f"https://www.monster.com/jobs/search?q={q_enc}"
            if days:
                url += f"&posted={days}"
            return url
        if platform_key == "jobright":
            return "https://jobright.ai/jobs/recommend"
        if platform_key == "workindia":
            return f"https://www.workindia.in/jobs-in-{re.sub(r'[^a-z0-9]+', '-', (location or 'india').lower()).strip('-') or 'india'}/"
        if portal_obj and portal_obj.login_url:
            base = portal_obj.login_url.split("/login")[0].split("/nlogin")[0].rstrip("/")
            if base.startswith("http"):
                return base
        return None

    async def save_candidate_jobs(
        self,
        db: AsyncSession,
        jobs_list: List[Dict[str, Any]],
        user_id: Optional[str],
        profile_dict: Dict[str, Any],
        portal_id_by_key: Dict[str, str],
        role_keywords: List[str],
        skill_names: List[str],
        workplace_pref: str,
        preferred_locations: List[str],
        excluded_companies: set[str],
        max_new_jobs: int = 25,
        discovered_via: str = "daemon",
        skip_relevance_filter: bool = False,
        freshness: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Filter, rank against Master Profile, deduplicate, and persist JobListing + UserJobMatch."""
        cutoff_dt = _freshness_cutoff(freshness)
        has_profile_criteria = bool(role_keywords or skill_names) and not skip_relevance_filter
        scored_candidates: List[tuple[int, Dict[str, Any]]] = []
        for job in jobs_list:
            if not job.get("apply_url") or not job.get("title"):
                continue
            posted_dt = job.get("posted_at")
            if cutoff_dt and isinstance(posted_dt, datetime) and posted_dt < cutoff_dt:
                continue
            comp_lower = (job.get("company") or "").strip().lower()
            if comp_lower and comp_lower in excluded_companies:
                continue
            rel = _profile_relevance_score(job, role_keywords, skill_names, workplace_pref)
            loc_lower = (job.get("location") or "").lower()
            if preferred_locations and any(pl in loc_lower for pl in preferred_locations):
                rel += 3
            scored_candidates.append((rel, job))

        if has_profile_criteria:
            matched = [(rel, j) for rel, j in scored_candidates if rel > 0]
            matched.sort(key=lambda pair: pair[0], reverse=True)
            ordered_candidates = [j for _, j in matched] if matched else [j for _, j in scored_candidates]
        else:
            scored_candidates.sort(key=lambda pair: pair[0], reverse=True)
            ordered_candidates = [j for _, j in scored_candidates]

        existing_jobs_res = await db.execute(select(JobListing))
        existing_by_url = {j.apply_url: j for j in existing_jobs_res.scalars().all() if j.apply_url}

        existing_user_job_ids: set[str] = set()
        if user_id:
            um_res = await db.execute(select(UserJobMatch.job_id).filter(UserJobMatch.user_id == user_id))
            existing_user_job_ids = {row[0] for row in um_res.all()}

        new_jobs_saved = 0
        platforms_hit = set()
        ingested_jobs: List[Dict[str, Any]] = []

        for job_data in ordered_candidates:
            if new_jobs_saved >= max_new_jobs:
                break
            apply_url = job_data["apply_url"]
            job_obj = existing_by_url.get(apply_url)

            if user_id and job_obj and job_obj.id in existing_user_job_ids:
                continue
            if not user_id and job_obj is not None:
                continue

            score_data = await ranking_agent.rank_job(job_data, profile_dict)

            try:
                async with db.begin_nested():
                    if job_obj is None:
                        embedding = await embedding_engine.get_embedding(
                            f"{job_data['title']} {job_data.get('description', '')[:1200]}"
                        )
                        plat_label = str(job_data.get("platform") or "Portal")[:50]
                        portal_id = job_data.get("portal_id") or portal_id_by_key.get(plat_label.lower())
                        ext_id_raw = job_data.get("external_id")
                        job_obj = JobListing(
                            portal_id=portal_id,
                            external_id=str(ext_id_raw)[:250] if ext_id_raw else None,
                            platform=plat_label,
                            title=str(job_data["title"])[:200],
                            company=(str(job_data.get("company") or plat_label))[:150],
                            location=(str(job_data.get("location") or "Remote"))[:150],
                            workplace_type=(str(job_data.get("workplace_type") or "Remote"))[:50],
                            apply_url=apply_url,
                            portal_url=job_data.get("portal_url"),
                            description=job_data.get("description"),
                            tags=job_data.get("tags", []),
                            match_score=score_data["match_score"],
                            match_reason=score_data["reasoning"],
                            embedding=embedding,
                            status="DISCOVERED",
                            posted_at=job_data.get("posted_at"),
                        )
                        db.add(job_obj)
                        await db.flush()
                        existing_by_url[apply_url] = job_obj

                    if user_id:
                        match_obj = UserJobMatch(
                            user_id=user_id,
                            job_id=job_obj.id,
                            match_score=score_data["match_score"],
                            match_reason=score_data["reasoning"],
                            status="DISCOVERED",
                            discovered_via=discovered_via,
                        )
                        db.add(match_obj)
                        await db.flush()
                        existing_user_job_ids.add(job_obj.id)
            except Exception:
                continue

            new_jobs_saved += 1
            platforms_hit.add(job_data["platform"])
            ingested_jobs.append({
                "id": job_obj.id,
                "title": job_obj.title,
                "company": job_obj.company,
                "platform": job_obj.platform,
                "location": job_obj.location,
                "workplace_type": job_obj.workplace_type,
                "match_score": score_data["match_score"],
                "apply_url": job_obj.apply_url,
                "status": "DISCOVERED",
                "posted_at": job_obj.posted_at.isoformat() if job_obj.posted_at else None,
            })

        if new_jobs_saved > 0:
            await db.commit()

        ingested_jobs.sort(key=lambda x: x["match_score"] or 0.0, reverse=True)
        return {
            "new_jobs_ingested": new_jobs_saved,
            "platforms": sorted(platforms_hit),
            "ingested_jobs": ingested_jobs,
        }

    async def ingest_external_tab_jobs(
        self,
        db: AsyncSession,
        user_id: str,
        platform_key: str,
        portal_name: str,
        portal_id: Optional[str],
        discovered_jobs: List[Dict[str, Any]],
        discovered_via: str = "extension_tab",
    ) -> Dict[str, Any]:
        """Rank and store real job postings captured from the user's active Chrome tab."""
        prof_res = await db.execute(select(CandidateProfile).filter(CandidateProfile.user_id == user_id))
        profile = prof_res.scalars().first()
        profile_dict = {k: v for k, v in profile.__dict__.items() if not k.startswith("_")} if profile else {}

        skill_names = extract_skill_names(profile_dict.get("skills"), limit=8)
        target_roles = [str(r).strip() for r in (profile_dict.get("target_roles") or []) if r and str(r).strip()]
        preferred_locations = [str(l).strip().lower() for l in (profile_dict.get("preferred_locations") or []) if l and str(l).strip()]
        excluded_companies = {str(c).strip().lower() for c in (profile_dict.get("excluded_companies") or []) if c and str(c).strip()}
        headline = str(profile_dict.get("headline") or "").strip()
        workplace_pref = str(profile_dict.get("workplace_preference") or "").strip()
        role_keywords = target_roles[:3] + ([headline] if headline else [])

        cleaned: List[Dict[str, Any]] = []
        for idx, raw in enumerate(discovered_jobs[:20]):
            if not isinstance(raw, dict):
                continue
            title = str(raw.get("title") or "").strip()
            apply_url = str(raw.get("apply_url") or "").strip()
            if not title or not apply_url.startswith("http"):
                continue
            loc = str(raw.get("location") or "Remote").strip() or "Remote"
            cleaned.append({
                "external_id": f"{platform_key}_tab_{idx}",
                "portal_id": portal_id,
                "platform": portal_name,
                "title": title[:200],
                "company": (str(raw.get("company") or portal_name).strip()[:150] or portal_name),
                "location": loc[:150],
                "workplace_type": _infer_workplace_type(f"{title} {loc}"),
                "apply_url": apply_url,
                "portal_url": apply_url,
                "description": _clean_html(str(raw.get("description") or ""))[:4000] or f"{title} via {portal_name}",
                "tags": [str(t) for t in (raw.get("tags") or [])[:6]] or [portal_name],
                "posted_at": _parse_posted_at(raw.get("posted_at") or raw.get("posted_raw")),
            })

        return await self.save_candidate_jobs(
            db=db,
            jobs_list=cleaned,
            user_id=user_id,
            profile_dict=profile_dict,
            portal_id_by_key={platform_key: portal_id} if portal_id else {},
            role_keywords=role_keywords,
            skill_names=skill_names,
            workplace_pref=workplace_pref,
            preferred_locations=preferred_locations,
            excluded_companies=excluded_companies,
            max_new_jobs=20,
            discovered_via=discovered_via,
            skip_relevance_filter=True,
        )

    async def ingest_jobs(
        self,
        db: AsyncSession,
        user_id: Optional[str] = None,
        keyword: Optional[str] = None,
        platforms: Optional[List[str]] = None,
        max_new_jobs: int = 25,
        discovered_via: str = "daemon",
        freshness: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Fetches live jobs from public ATS feeds AND connected portal sessions tailored to a user's
        Master Profile, upserts canonical JobListing rows, and computes per-user UserJobMatch rankings.
        """
        if user_id:
            prof_res = await db.execute(select(CandidateProfile).filter(CandidateProfile.user_id == user_id))
        else:
            prof_res = await db.execute(select(CandidateProfile).limit(1))
        profile = prof_res.scalars().first()
        profile_dict = (
            {k: v for k, v in profile.__dict__.items() if not k.startswith("_")}
            if profile
            else {}
        )
        effective_freshness = (freshness or profile_dict.get("freshness_preference") or "3d").strip().lower()

        skill_names = extract_skill_names(profile_dict.get("skills"), limit=8)
        target_roles = [str(r).strip() for r in (profile_dict.get("target_roles") or []) if r and str(r).strip()]
        preferred_locations = [str(l).strip().lower() for l in (profile_dict.get("preferred_locations") or []) if l and str(l).strip()]
        excluded_companies = {str(c).strip().lower() for c in (profile_dict.get("excluded_companies") or []) if c and str(c).strip()}
        headline = str(profile_dict.get("headline") or "").strip()
        workplace_pref = str(profile_dict.get("workplace_preference") or "").strip()

        role_keywords: List[str] = []
        if keyword and keyword.strip():
            role_keywords.append(keyword.strip())
        role_keywords.extend(target_roles[:3])
        if headline and headline not in role_keywords:
            role_keywords.append(headline)

        if keyword and keyword.strip():
            primary_query = keyword.strip()
            remotive_queries = [primary_query]
        elif target_roles:
            primary_query = target_roles[0]
            remotive_queries = target_roles[:2]
        elif headline:
            primary_query = headline
            remotive_queries = [headline]
        elif skill_names:
            primary_query = " ".join(skill_names[:2])
            remotive_queries = [primary_query]
        else:
            primary_query = "Software Engineer"
            remotive_queries = [primary_query]

        location_pref = (
            str(profile_dict.get("preferred_locations", [""])[0] if profile_dict.get("preferred_locations") else "")
            or str(profile_dict.get("location") or "")
        ).strip()

        portals_res = await db.execute(select(PortalCatalog))
        portal_rows = portals_res.scalars().all()
        portal_by_key = {p.platform_key.lower(): p for p in portal_rows}
        portal_id_by_key: Dict[str, str] = {}
        for p in portal_rows:
            portal_id_by_key[p.platform_key.lower()] = p.id
            portal_id_by_key[p.name.lower()] = p.id

        target_platforms = {p.lower() for p in platforms} if platforms else {
            "greenhouse", "lever", "remotive", "arbeitnow"
        }

        portal_statuses: Dict[str, str] = {}
        tasks = []
        async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as client:
            if "greenhouse" in target_platforms:
                boards_env = os.getenv("GREENHOUSE_BOARDS", "")
                gh_boards = [b.strip() for b in boards_env.split(",") if b.strip()] or DEFAULT_GREENHOUSE_BOARDS
                for board in gh_boards:
                    tasks.append(self._fetch_greenhouse_board(client, board))

            if "lever" in target_platforms:
                lever_env = os.getenv("LEVER_BOARDS", "")
                lv_boards = [b.strip() for b in lever_env.split(",") if b.strip()] or DEFAULT_LEVER_BOARDS
                for board in lv_boards:
                    tasks.append(self._fetch_lever_board(client, board))

            if "remotive" in target_platforms:
                for rq in remotive_queries:
                    tasks.append(self._fetch_remotive(client, rq))

            if "arbeitnow" in target_platforms:
                tasks.append(self._fetch_arbeitnow(client))

            if "linkedin" in target_platforms:
                pname = portal_by_key["linkedin"].name if "linkedin" in portal_by_key else "LinkedIn"
                tasks.append(self._fetch_linkedin(client, primary_query, location_pref, user_id, pname, portal_statuses, freshness=effective_freshness))

            if "naukri" in target_platforms:
                pname = portal_by_key["naukri"].name if "naukri" in portal_by_key else "Naukri"
                tasks.append(self._fetch_naukri(client, primary_query, location_pref, user_id, pname, portal_statuses, freshness=effective_freshness))

            for pkey in sorted(target_platforms - {"greenhouse", "lever", "remotive", "arbeitnow", "linkedin", "naukri"}):
                portal_obj = portal_by_key.get(pkey)
                pname = portal_obj.name if portal_obj else pkey.capitalize()
                search_url = self._build_portal_search_url(pkey, primary_query, location_pref, user_id, portal_obj, freshness=effective_freshness)
                if search_url:
                    tasks.append(
                        self._fetch_playwright_portal(
                            platform_key=pkey,
                            portal_name=pname,
                            target_url=search_url,
                            user_id=user_id,
                            portal_statuses=portal_statuses,
                        )
                    )

            results = await asyncio.gather(*tasks, return_exceptions=True) if tasks else []

        valid_lists = [res for res in results if isinstance(res, list) and res]
        candidates: List[Dict[str, Any]] = [
            item for group in zip_longest(*valid_lists) for item in group if item is not None
        ]

        saved_stats = await self.save_candidate_jobs(
            db=db,
            jobs_list=candidates,
            user_id=user_id,
            profile_dict=profile_dict,
            portal_id_by_key=portal_id_by_key,
            role_keywords=role_keywords,
            skill_names=skill_names,
            workplace_pref=workplace_pref,
            preferred_locations=preferred_locations,
            excluded_companies=excluded_companies,
            max_new_jobs=max_new_jobs,
            discovered_via=discovered_via,
            freshness=effective_freshness,
        )

        return {
            "fetched_total": len(candidates),
            "new_jobs_ingested": saved_stats["new_jobs_ingested"],
            "platforms": saved_stats["platforms"],
            "keyword_used": ", ".join(role_keywords[:2]) or remotive_queries[0],
            "freshness_used": effective_freshness,
            "ingested_jobs": saved_stats["ingested_jobs"],
            "portal_statuses": portal_statuses,
        }

    async def match_existing_catalog_for_user(
        self,
        db: AsyncSession,
        user_id: str,
        allowed_platforms: Optional[List[str]] = None,
        max_jobs: int = 25,
    ) -> int:
        """Scores existing canonical JobListings against a new SaaS user's Master Profile."""
        prof_res = await db.execute(select(CandidateProfile).filter(CandidateProfile.user_id == user_id))
        profile = prof_res.scalars().first()
        profile_dict = {k: v for k, v in profile.__dict__.items() if not k.startswith("_")} if profile else {}

        um_res = await db.execute(select(UserJobMatch.job_id).filter(UserJobMatch.user_id == user_id))
        existing_ids = {row[0] for row in um_res.all()}

        query = select(JobListing).order_by(JobListing.created_at.desc()).limit(max_jobs * 2)
        jobs = (await db.execute(query)).scalars().all()

        allowed_lower = {p.lower() for p in allowed_platforms} if allowed_platforms else None
        added = 0
        for job in jobs:
            if added >= max_jobs:
                break
            if job.id in existing_ids:
                continue
            if allowed_lower is not None and (job.platform or "").lower() not in allowed_lower:
                continue

            score_data = await ranking_agent.rank_job(
                {
                    "title": job.title,
                    "company": job.company,
                    "description": job.description,
                    "tags": job.tags or [],
                    "workplace_type": job.workplace_type,
                },
                profile_dict,
            )
            db.add(
                UserJobMatch(
                    user_id=user_id,
                    job_id=job.id,
                    match_score=score_data["match_score"],
                    match_reason=score_data["reasoning"],
                    status="DISCOVERED",
                    discovered_via="catalog_match",
                )
            )
            added += 1

        if added > 0:
            await db.commit()
        return added


job_ingestor = JobIngestor()
