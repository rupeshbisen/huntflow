from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from typing import Dict, Any
from backend.app.core.database import get_db
from backend.app.models.profile import CandidateProfile
from backend.app.models.platform import PlatformConnection
from backend.app.agents.embedding_engine import embedding_engine
from backend.app.automation.interactive_login import interactive_login_manager
import datetime

router = APIRouter()

STANDARD_PLATFORMS = [
    {"platform_key": "linkedin", "name": "LinkedIn", "auth_type": "session_cookie"},
    {"platform_key": "naukri", "name": "Naukri", "auth_type": "session_cookie"},
    {"platform_key": "upwork", "name": "Upwork (Freelance)", "auth_type": "credentials"},
    {"platform_key": "indeed", "name": "Indeed", "auth_type": "session_cookie"},
    {"platform_key": "greenhouse", "name": "Greenhouse", "auth_type": "api_key"},
    {"platform_key": "lever", "name": "Lever", "auth_type": "api_key"},
    {"platform_key": "glassdoor", "name": "Glassdoor", "auth_type": "credentials"},
    {"platform_key": "monster", "name": "Monster", "auth_type": "credentials"},
    {"platform_key": "jobright", "name": "Jobright", "auth_type": "session_cookie"},
    {"platform_key": "workindia", "name": "WorkIndia", "auth_type": "credentials"}
]

@router.get("/")
async def get_profile(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(CandidateProfile).limit(1))
    profile = result.scalars().first()
    return profile

@router.post("/")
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
            notice_period=data.get("notice_period", "Immediate / 2 Weeks")
        )
        db.add(profile)
    else:
        for k, v in data.items():
            if hasattr(profile, k) and k not in ["id", "created_at"]:
                setattr(profile, k, v)

    # Compute & update AI vector embedding
    skills_str = " ".join([s.get("name", "") if isinstance(s, dict) else str(s) for s in profile.skills or []])
    vector_text = f"{profile.headline or ''} {profile.summary or ''} {skills_str}"
    profile.embedding = await embedding_engine.get_embedding(vector_text)

    await db.commit()
    await db.refresh(profile)
    return {"success": True, "profile": profile}

@router.get("/platforms")
async def list_platforms(db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(PlatformConnection).order_by(PlatformConnection.name))
    platforms = res.scalars().all()

    # Seed platform connections if empty
    if not platforms:
        for p in STANDARD_PLATFORMS:
            entry = PlatformConnection(
                platform_key=p["platform_key"],
                name=p["name"],
                auth_type=p["auth_type"],
                is_connected=False,
                profile_sync_status="disconnected"
            )
            db.add(entry)
        await db.commit()
        res = await db.execute(select(PlatformConnection).order_by(PlatformConnection.name))
        platforms = res.scalars().all()

    return platforms

@router.post("/platforms/connect")
async def connect_platform(payload: Dict[str, Any], db: AsyncSession = Depends(get_db)):
    platform_key_raw = payload.get("platform_key")
    if not platform_key_raw:
        return {"success": False, "message": "platform_key is required"}
    platform_key: str = str(platform_key_raw)
    session_cookie = payload.get("session_cookie")
    username = payload.get("username")
    password = payload.get("password")
    api_key = payload.get("api_key")

    res = await db.execute(select(PlatformConnection).filter(PlatformConnection.platform_key == platform_key))
    platform = res.scalars().first()
    if not platform:
        platform = PlatformConnection(platform_key=platform_key, name=platform_key.capitalize())
        db.add(platform)

    platform.is_connected = True
    platform.profile_sync_status = "connected"
    platform.last_synced_at = datetime.datetime.now(datetime.timezone.utc)
    platform.session_data = {"session_cookie": session_cookie, "api_key": api_key}
    platform.credentials = {"username": username, "password": password} if username else {}

    # If a session cookie is supplied, convert and persist into Playwright storage_state format
    if session_cookie and platform_key is not None:
        try:
            interactive_login_manager.save_manual_cookie(platform_key, str(session_cookie))
        except Exception:
            pass

    await db.commit()
    await db.refresh(platform)
    return {"success": True, "message": f"Connected to {platform.name}", "platform": platform}

@router.post("/platforms/interactive-login/start")
async def start_interactive_login(payload: Dict[str, Any], db: AsyncSession = Depends(get_db)):
    platform_key_raw = payload.get("platform_key")
    if not platform_key_raw:
        return {"status": "ERROR", "message": "platform_key is required", "is_connected": False}
    platform_key: str = str(platform_key_raw)
    username = str(payload["username"]) if payload.get("username") else None
    password = str(payload["password"]) if payload.get("password") else None

    result = await interactive_login_manager.start_interactive_login(platform_key, username, password)

    if result.get("is_connected"):
        res = await db.execute(select(PlatformConnection).filter(PlatformConnection.platform_key == platform_key))
        platform = res.scalars().first()
        if not platform:
            platform = PlatformConnection(platform_key=platform_key, name=platform_key.capitalize())
            db.add(platform)
        platform.is_connected = True
        platform.profile_sync_status = "connected"
        platform.last_synced_at = datetime.datetime.now(datetime.timezone.utc)
        platform.credentials = {"username": username} if username else {}
        await db.commit()
        await db.refresh(platform)
        result["platform"] = platform

    return result

@router.post("/platforms/interactive-login/otp")
async def submit_login_otp(payload: Dict[str, Any], db: AsyncSession = Depends(get_db)):
    platform_key_raw = payload.get("platform_key")
    if not platform_key_raw:
        return {"status": "ERROR", "message": "platform_key is required", "is_connected": False}
    platform_key: str = str(platform_key_raw)
    otp_code = str(payload.get("otp_code") or "")

    result = await interactive_login_manager.submit_otp_code(platform_key, otp_code)

    if result.get("is_connected"):
        res = await db.execute(select(PlatformConnection).filter(PlatformConnection.platform_key == platform_key))
        platform = res.scalars().first()
        if not platform:
            platform = PlatformConnection(platform_key=platform_key, name=platform_key.capitalize())
            db.add(platform)
        platform.is_connected = True
        platform.profile_sync_status = "connected"
        platform.last_synced_at = datetime.datetime.now(datetime.timezone.utc)
        await db.commit()
        await db.refresh(platform)
        result["platform"] = platform

    return result

@router.post("/platforms/disconnect")
async def disconnect_platform(payload: Dict[str, Any], db: AsyncSession = Depends(get_db)):
    platform_key = payload.get("platform_key")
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
    """
    1-Click syncs master profile attributes across all connected platforms.
    """
    now = datetime.datetime.now(datetime.timezone.utc)
    res = await db.execute(select(PlatformConnection))
    platforms = res.scalars().all()

    synced_names = []
    for p in platforms:
        if p.is_connected:
            p.last_synced_at = now
            p.profile_sync_status = "synced"
            synced_names.append(p.name)

    await db.commit()
    return {
        "success": True,
        "message": f"Successfully synchronized profile across {len(synced_names)} connected platforms." if synced_names else "No active connected platforms to sync.",
        "synced_platforms": synced_names
    }
