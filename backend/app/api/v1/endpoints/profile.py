from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from typing import Dict, Any
from backend.app.core.database import get_db
from backend.app.models.profile import CandidateProfile
from backend.app.models.platform import PlatformConnection
from backend.app.models.job import JobListing
from backend.app.agents.embedding_engine import embedding_engine
from backend.app.agents.ranking_agent import ranking_agent
from backend.app.automation.session_store import session_store
from backend.app.core.utils import extract_skill_names
import datetime

router = APIRouter()

STANDARD_PLATFORMS = [
    {"platform_key": "greenhouse", "name": "Greenhouse", "auth_type": "public_ats", "is_connected": True},
    {"platform_key": "lever", "name": "Lever", "auth_type": "public_ats", "is_connected": True},
    {"platform_key": "linkedin", "name": "LinkedIn", "auth_type": "session_cookie", "is_connected": False},
    {"platform_key": "naukri", "name": "Naukri", "auth_type": "session_cookie", "is_connected": False},
    {"platform_key": "upwork", "name": "Upwork (Freelance)", "auth_type": "session_cookie", "is_connected": False},
    {"platform_key": "indeed", "name": "Indeed", "auth_type": "session_cookie", "is_connected": False},
    {"platform_key": "glassdoor", "name": "Glassdoor", "auth_type": "session_cookie", "is_connected": False},
    {"platform_key": "monster", "name": "Monster", "auth_type": "session_cookie", "is_connected": False},
    {"platform_key": "jobright", "name": "Jobright", "auth_type": "session_cookie", "is_connected": False},
    {"platform_key": "workindia", "name": "WorkIndia", "auth_type": "session_cookie", "is_connected": False},
]


@router.get("")
@router.get("/", include_in_schema=False)
async def get_profile(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(CandidateProfile).limit(1))
    return result.scalars().first()


@router.post("")
@router.post("/", include_in_schema=False)
async def update_profile(data: Dict[str, Any], db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(CandidateProfile).limit(1))
    profile = result.scalars().first()
    if not profile:
        profile = CandidateProfile(
            full_name=data.get("full_name", ""),
            email=data.get("email", ""),
            phone=data.get("phone", ""),
            location=data.get("location", ""),
            headline=data.get("headline", ""),
            summary=data.get("summary", ""),
            linkedin_url=data.get("linkedin_url", ""),
            github_url=data.get("github_url", ""),
            portfolio_url=data.get("portfolio_url", ""),
            skills=data.get("skills", []),
            experience=data.get("experience", []),
            education=data.get("education", []),
            projects=data.get("projects", []),
            target_roles=data.get("target_roles", []),
            min_salary=data.get("min_salary", 0),
            target_salary=data.get("target_salary", 0),
            salary_currency=data.get("salary_currency", "USD"),
            workplace_preference=data.get("workplace_preference", "Remote"),
            authorized_to_work=data.get("authorized_to_work", True),
            requires_sponsorship=data.get("requires_sponsorship", False),
            notice_period=data.get("notice_period", "Immediate / 2 Weeks"),
        )
        db.add(profile)
    else:
        for k, v in data.items():
            if hasattr(profile, k) and k not in ["id", "created_at"]:
                setattr(profile, k, v)

    skills_str = " ".join(extract_skill_names(profile.skills))
    vector_text = f"{profile.headline or ''} {profile.summary or ''} {skills_str}"
    profile.embedding = await embedding_engine.get_embedding(vector_text)

    await db.commit()
    await db.refresh(profile)

    # Re-score existing un-applied jobs against updated Master Profile
    profile_dict = {k: v for k, v in profile.__dict__.items() if not k.startswith("_")}
    jobs_res = await db.execute(select(JobListing).filter(JobListing.status != "APPLIED"))
    existing_jobs = jobs_res.scalars().all()
    for job in existing_jobs:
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
        job.match_score = score_data["match_score"]
        job.match_reason = score_data["reasoning"]
    if existing_jobs:
        await db.commit()

    return {"success": True, "profile": profile}


@router.get("/platforms")
async def list_platforms(db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(PlatformConnection).order_by(PlatformConnection.name))
    platforms = res.scalars().all()

    if not platforms:
        for p in STANDARD_PLATFORMS:
            entry = PlatformConnection(
                platform_key=p["platform_key"],
                name=p["name"],
                auth_type=p["auth_type"],
                is_connected=p["is_connected"],
                profile_sync_status="24/7 Cloud Ready" if p["auth_type"] == "public_ats" else "disconnected",
            )
            db.add(entry)
        await db.commit()
        res = await db.execute(select(PlatformConnection).order_by(PlatformConnection.name))
        platforms = res.scalars().all()
    else:
        # Ensure zero-login public ATS portals reflect their true auth_type on upgrades
        updated = False
        for plat in platforms:
            if plat.platform_key in ("greenhouse", "lever") and plat.auth_type != "public_ats":
                plat.auth_type = "public_ats"
                plat.is_connected = True
                plat.profile_sync_status = "24/7 Cloud Ready"
                updated = True
        if updated:
            await db.commit()

    return platforms


@router.post("/platforms/connect")
async def connect_platform(payload: Dict[str, Any], db: AsyncSession = Depends(get_db)):
    """
    Connects a portal using either:
    - Full Playwright `storage_state` exported by the Chrome Companion Extension (Approach 2), OR
    - A fallback single `session_cookie` / `api_key`.
    """
    platform_key_raw = payload.get("platform_key")
    if not platform_key_raw:
        return {"success": False, "message": "platform_key is required"}
    platform_key: str = str(platform_key_raw).lower().strip()

    storage_state = payload.get("storage_state")
    session_cookie = payload.get("session_cookie")
    username = payload.get("username")
    password = payload.get("password")
    api_key = payload.get("api_key")
    source = payload.get("source", "manual")

    res = await db.execute(select(PlatformConnection).filter(PlatformConnection.platform_key == platform_key))
    platform = res.scalars().first()
    if not platform:
        platform = PlatformConnection(platform_key=platform_key, name=platform_key.capitalize())
        db.add(platform)

    cookies_count = 0
    if isinstance(storage_state, dict) and storage_state.get("cookies"):
        session_store.save_storage_state(platform_key, storage_state)
        cookies_count = len(storage_state["cookies"])
    elif session_cookie:
        session_store.save_manual_cookie(platform_key, str(session_cookie))
        cookies_count = 1

    platform.is_connected = True
    platform.profile_sync_status = "extension_synced" if source == "extension" else "connected"
    platform.last_synced_at = datetime.datetime.now(datetime.timezone.utc)
    platform.session_data = {
        "source": source,
        "cookies_count": cookies_count,
        "has_storage_state": session_store.has_session(platform_key),
        "api_key": api_key,
    }
    platform.credentials = {"username": username, "password": password} if username else {}

    await db.commit()
    await db.refresh(platform)
    return {
        "success": True,
        "message": f"Connected to {platform.name} ({cookies_count} cookies persisted).",
        "platform": platform,
    }


@router.post("/platforms/disconnect")
async def disconnect_platform(payload: Dict[str, Any], db: AsyncSession = Depends(get_db)):
    platform_key_raw = payload.get("platform_key")
    if not platform_key_raw:
        return {"success": False, "message": "platform_key is required"}
    platform_key: str = str(platform_key_raw).lower().strip()

    session_store.delete_session(platform_key)

    res = await db.execute(select(PlatformConnection).filter(PlatformConnection.platform_key == platform_key))
    platform = res.scalars().first()
    if platform:
        platform.is_connected = False
        platform.profile_sync_status = "disconnected"
        platform.session_data = {}
        platform.credentials = {}
        await db.commit()
        await db.refresh(platform)

    return {"success": True, "message": f"Disconnected {platform_key}", "platform": platform}


@router.post("/sync")
async def sync_platforms(db: AsyncSession = Depends(get_db)):
    """Verifies real session state on disk and readiness across all connected platforms."""
    now = datetime.datetime.now(datetime.timezone.utc)
    res = await db.execute(select(PlatformConnection))
    platforms = res.scalars().all()

    synced_names = []
    stale_names = []
    for p in platforms:
        if p.auth_type == "public_ats":
            p.is_connected = True
            p.last_synced_at = now
            p.profile_sync_status = "24/7 Cloud Ready"
            synced_names.append(p.name)
        elif p.is_connected:
            if session_store.has_session(p.platform_key):
                p.last_synced_at = now
                p.profile_sync_status = "session_verified"
                synced_names.append(p.name)
            else:
                p.is_connected = False
                p.profile_sync_status = "session_missing"
                stale_names.append(p.name)

    await db.commit()
    msg_parts = []
    if synced_names:
        msg_parts.append(f"Verified {len(synced_names)} active platform(s): {', '.join(synced_names)}.")
    if stale_names:
        msg_parts.append(f"Missing session files for {', '.join(stale_names)} — re-sync via Chrome Companion Extension.")
    return {
        "success": True,
        "message": " ".join(msg_parts) or "No active connected platforms to verify.",
        "synced_platforms": synced_names,
    }
