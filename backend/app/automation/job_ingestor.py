import os
import re
import html
import asyncio
from itertools import zip_longest
from typing import Dict, Any, List, Optional
import httpx
from sqlalchemy.future import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.job import JobListing
from backend.app.models.profile import CandidateProfile
from backend.app.models.saas import PortalCatalog, UserJobMatch
from backend.app.agents.ranking_agent import ranking_agent
from backend.app.agents.embedding_engine import embedding_engine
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


class JobIngestor:
    """
    Approach 1: Zero-Login 24/7 Cloud Job Ingestor.
    Fetches live job postings from public ATS JSON APIs (Greenhouse, Lever)
    and open public job feeds (Remotive, Arbeitnow) strictly tailored to the Candidate Master Profile.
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
                })
            return jobs
        except Exception:
            return []

    async def ingest_jobs(
        self,
        db: AsyncSession,
        user_id: Optional[str] = None,
        keyword: Optional[str] = None,
        platforms: Optional[List[str]] = None,
        max_new_jobs: int = 25,
        discovered_via: str = "daemon",
    ) -> Dict[str, Any]:
        """
        Fetches live jobs from zero-login public ATS & job feeds tailored to a user's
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
            remotive_queries = [keyword.strip()]
        elif target_roles:
            remotive_queries = target_roles[:2]
        elif headline:
            remotive_queries = [headline]
        elif skill_names:
            remotive_queries = [" ".join(skill_names[:2])]
        else:
            remotive_queries = ["Software Engineer"]

        target_platforms = {p.lower() for p in platforms} if platforms else {
            "greenhouse", "lever", "remotive", "arbeitnow"
        }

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

            results = await asyncio.gather(*tasks, return_exceptions=True) if tasks else []

        valid_lists = [res for res in results if isinstance(res, list) and res]
        candidates: List[Dict[str, Any]] = [
            item for group in zip_longest(*valid_lists) for item in group if item is not None
        ]

        # Filter & sort candidates by Master Profile relevance & preferences
        has_profile_criteria = bool(role_keywords or skill_names)
        scored_candidates: List[tuple[int, Dict[str, Any]]] = []
        for job in candidates:
            if not job.get("apply_url"):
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
            ordered_candidates = [j for _, j in scored_candidates]

        # Canonical Portal IDs & existing JobListings by apply_url
        portals_res = await db.execute(select(PortalCatalog))
        portal_id_by_key = {p.platform_key.lower(): p.id for p in portals_res.scalars().all()}

        existing_jobs_res = await db.execute(select(JobListing))
        existing_by_url = {j.apply_url: j for j in existing_jobs_res.scalars().all() if j.apply_url}

        existing_user_job_ids: set[str] = set()
        if user_id:
            um_res = await db.execute(
                select(UserJobMatch.job_id).filter(UserJobMatch.user_id == user_id)
            )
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

            if job_obj is None:
                embedding = await embedding_engine.get_embedding(
                    f"{job_data['title']} {job_data['description'][:1200]}"
                )
                job_obj = JobListing(
                    portal_id=portal_id_by_key.get(job_data["platform"].lower()),
                    external_id=job_data.get("external_id"),
                    platform=job_data["platform"],
                    title=job_data["title"],
                    company=job_data["company"],
                    location=job_data.get("location"),
                    workplace_type=job_data.get("workplace_type", "Remote"),
                    apply_url=apply_url,
                    portal_url=job_data.get("portal_url"),
                    description=job_data.get("description"),
                    tags=job_data.get("tags", []),
                    match_score=score_data["match_score"],
                    match_reason=score_data["reasoning"],
                    embedding=embedding,
                    status="DISCOVERED",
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
                existing_user_job_ids.add(job_obj.id)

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
            })

        if new_jobs_saved > 0:
            await db.commit()

        ingested_jobs.sort(key=lambda x: x["match_score"] or 0.0, reverse=True)

        return {
            "fetched_total": len(candidates),
            "new_jobs_ingested": new_jobs_saved,
            "platforms": sorted(platforms_hit),
            "keyword_used": ", ".join(role_keywords[:2]) or remotive_queries[0],
            "ingested_jobs": ingested_jobs,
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
