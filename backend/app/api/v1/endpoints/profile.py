import datetime
import os
from typing import Any, Dict, List
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from backend.app.agents.embedding_engine import embedding_engine
from backend.app.agents.ranking_agent import ranking_agent
from backend.app.agents.resume_parser import extract_text_from_resume, parse_resume_text
from backend.app.agents.screening_agent import screening_agent
from backend.app.automation.job_ingestor import job_ingestor
from backend.app.automation.portal_sync_engine import sync_master_profile_to_portals
from backend.app.automation.session_store import session_store
from backend.app.core.auth import get_current_user
from backend.app.core.database import get_db
from backend.app.core.entitlements import get_allowed_scrape_portals, resolve_user_entitlements
from backend.app.core.security import encrypt_secret
from backend.app.core.utils import extract_skill_names, is_master_profile_ready
from backend.app.models.application import ApplicationRecord
from backend.app.models.job import JobListing
from backend.app.models.profile import CandidateProfile
from backend.app.models.saas import PortalCatalog, PortalSyncLog, User, UserJobMatch, UserPlatformConnection

router = APIRouter()


@router.get("")
@router.get("/", include_in_schema=False)
async def get_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(CandidateProfile).filter(CandidateProfile.user_id == current_user.id)
    )
    return result.scalars().first()


@router.post("")
@router.post("/", include_in_schema=False)
async def update_profile(
    data: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(CandidateProfile).filter(CandidateProfile.user_id == current_user.id)
    )
    profile = result.scalars().first()
    if not profile:
        profile = CandidateProfile(
            user_id=current_user.id,
            full_name=data.get("full_name", ""),
            email=data.get("email") or current_user.email,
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
            preferred_locations=data.get("preferred_locations", []),
            excluded_companies=data.get("excluded_companies", []),
            min_salary=data.get("min_salary", 0),
            target_salary=data.get("target_salary", 0),
            salary_currency=data.get("salary_currency", "USD"),
            workplace_preference=data.get("workplace_preference", "Remote"),
            authorized_to_work=data.get("authorized_to_work", True),
            requires_sponsorship=data.get("requires_sponsorship", False),
            notice_period=data.get("notice_period", "Immediate / 2 Weeks"),
            daemon_enabled=data.get("daemon_enabled", True),
            auto_apply_review_mode=data.get("auto_apply_review_mode", False),
            min_match_score=float(data.get("min_match_score", 75.0)),
            freshness_preference=data.get("freshness_preference", "3d"),
        )
        db.add(profile)
    else:
        for k, v in data.items():
            if hasattr(profile, k) and k not in ("id", "user_id", "created_at", "updated_at", "embedding"):
                setattr(profile, k, v)

    skills_str = " ".join(extract_skill_names(profile.skills))
    vector_text = f"{profile.headline or ''} {profile.summary or ''} {skills_str}"
    profile.embedding = await embedding_engine.get_embedding(vector_text)

    await db.commit()
    await db.refresh(profile)

    # Re-score this user's existing non-applied matches against updated Master Profile
    profile_dict = {k: v for k, v in profile.__dict__.items() if not k.startswith("_")}
    matches_res = await db.execute(
        select(UserJobMatch, JobListing)
        .join(JobListing, UserJobMatch.job_id == JobListing.id)
        .filter(UserJobMatch.user_id == current_user.id, UserJobMatch.status != "APPLIED")
        .limit(100)
    )
    rows = matches_res.all()
    for match, job in rows:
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
        match.match_score = score_data["match_score"]
        match.match_reason = score_data["reasoning"]

    if rows:
        await db.commit()

    scrape_triggered = False
    jobs_ingested = 0
    ingested_jobs: List[Dict[str, Any]] = []
    if is_master_profile_ready(profile):
        try:
            entitlements = await resolve_user_entitlements(db, current_user)
            allowed_scrape = get_allowed_scrape_portals(entitlements)
            if allowed_scrape:
                scrape_triggered = True
                stats = await job_ingestor.ingest_jobs(
                    db=db,
                    user_id=current_user.id,
                    platforms=allowed_scrape,
                    max_new_jobs=20,
                    discovered_via="profile_save",
                    freshness=profile.freshness_preference,
                )
                jobs_ingested = int(stats.get("new_jobs_ingested", 0))
                ingested_jobs = stats.get("ingested_jobs", [])
        except Exception:
            await db.rollback()

    return {
        "success": True,
        "profile": profile,
        "scrape_triggered": scrape_triggered,
        "jobs_ingested": jobs_ingested,
        "ingested_jobs": ingested_jobs,
    }


@router.post("/parse-resume")
async def parse_resume_upload(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Extract structured Master Profile fields from an uploaded PDF, DOCX, or TXT resume."""
    filename = file.filename or "resume.pdf"
    ext = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in filename else ""
    if ext not in (".pdf", ".docx", ".txt", ".md"):
        raise HTTPException(status_code=400, detail="Unsupported file type. Upload a PDF, DOCX, or TXT resume.")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded resume file is empty.")
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Resume file exceeds 10 MB limit.")

    try:
        text = extract_text_from_resume(filename, content)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not read resume file: {exc}")

    if len(text.strip()) < 20:
        raise HTTPException(status_code=400, detail="Could not extract readable text from this resume (if scanned image PDF, upload DOCX/TXT or searchable PDF).")

    parsed = await parse_resume_text(text)

    upload_dir = os.path.join(os.getcwd(), "uploads", current_user.id)
    os.makedirs(upload_dir, exist_ok=True)
    master_path = os.path.join(upload_dir, f"master_resume{ext}")
    with open(master_path, "wb") as f:
        f.write(content)

    prof_res = await db.execute(select(CandidateProfile).filter(CandidateProfile.user_id == current_user.id))
    profile = prof_res.scalars().first()
    if profile:
        profile.resume_master_path = master_path
        await db.commit()

    return {
        "success": True,
        "filename": filename,
        "chars_extracted": len(text),
        "resume_master_path": master_path,
        "parsed": parsed,
    }


@router.post("/autofill-payload")
async def get_browser_autofill_payload(
    payload: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return Master Profile fields + AI screening answers for 1-click Chrome extension form auto-fill."""
    prof_res = await db.execute(select(CandidateProfile).filter(CandidateProfile.user_id == current_user.id))
    profile = prof_res.scalars().first()
    if not profile:
        raise HTTPException(status_code=404, detail="Save your Master Profile in HuntFlow first.")

    profile_dict = {k: v for k, v in profile.__dict__.items() if not k.startswith("_")}
    full_name = (profile.full_name or "").strip()
    parts = full_name.split(" ", 1)
    loc = (profile.location or "").strip()
    phone = (profile.phone or "").strip()
    country = (
        "India"
        if ("india" in loc.lower() or phone.startswith("+91") or any(c in loc.lower() for c in ("nagpur", "bangalore", "mumbai", "delhi", "pune", "hyderabad")))
        else "United States"
    )

    questions = payload.get("questions") or []
    job_context = {
        "title": payload.get("title") or "",
        "company": payload.get("company") or "",
    }
    answers: Dict[str, str] = {}
    for q in questions[:25]:
        if not isinstance(q, dict):
            continue
        qid = str(q.get("id") or "")
        label = str(q.get("label") or "").strip()
        if not qid or not label:
            continue
        ans = await screening_agent.answer_question(
            question=label,
            field_type=str(q.get("field_type") or "text"),
            options=q.get("options") if isinstance(q.get("options"), list) else None,
            job_context=job_context,
            profile=profile_dict,
        )
        if ans.get("answer"):
            answers[qid] = str(ans["answer"])

    return {
        "success": True,
        "profile": {
            "full_name": full_name,
            "first_name": parts[0] if parts else "",
            "last_name": parts[1] if len(parts) > 1 else "",
            "email": profile.email or current_user.email,
            "phone": phone,
            "location": loc,
            "city": loc.split(",")[0].strip() if loc else "",
            "country": country,
            "linkedin_url": profile.linkedin_url or "",
            "github_url": profile.github_url or "",
            "portfolio_url": profile.portfolio_url or "",
            "headline": profile.headline or "",
            "summary": profile.summary or "",
        },
        "answers": answers,
    }


@router.post("/record-browser-apply")
async def record_browser_apply(
    payload: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Record a job as APPLIED after the user submits it in their Chrome browser."""
    apply_url = str(payload.get("apply_url") or "").strip()
    if not apply_url:
        raise HTTPException(status_code=400, detail="apply_url is required")

    base_url = apply_url.split("?")[0]
    job = (
        await db.execute(
            select(JobListing).filter(
                or_(JobListing.apply_url == apply_url, JobListing.apply_url.ilike(f"{base_url}%"))
            ).limit(1)
        )
    ).scalars().first()

    if not job:
        job = JobListing(
            platform=str(payload.get("platform") or "Browser")[:50],
            title=str(payload.get("title") or "Submitted Application")[:200],
            company=str(payload.get("company") or "External Portal")[:150],
            location="Remote",
            workplace_type="Remote",
            apply_url=apply_url,
            portal_url=apply_url,
            status="APPLIED",
        )
        db.add(job)
        await db.flush()

    match = (
        await db.execute(
            select(UserJobMatch).filter(
                UserJobMatch.user_id == current_user.id,
                UserJobMatch.job_id == job.id,
            )
        )
    ).scalars().first()
    if match:
        match.status = "APPLIED"
    else:
        match = UserJobMatch(
            user_id=current_user.id,
            job_id=job.id,
            match_score=85.0,
            match_reason="Submitted directly via HuntFlow Chrome Companion.",
            status="APPLIED",
            discovered_via="extension_tab",
        )
        db.add(match)
        await db.flush()

    db.add(
        ApplicationRecord(
            user_id=current_user.id,
            job_id=job.id,
            user_job_match_id=match.id,
            platform=job.platform,
            status="APPLIED",
            confirmation_token=apply_url[:150],
            timeline=[{
                "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "stage": "APPLIED",
                "notes": "Submitted in Chrome with HuntFlow Companion auto-fill.",
            }],
        )
    )
    await db.commit()
    return {"success": True, "message": f"Logged '{job.title}' as APPLIED."}


@router.get("/platforms")
async def list_platforms(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    entitlements = await resolve_user_entitlements(db, current_user)
    return entitlements["portals"]


@router.post("/platforms/connect")
async def connect_platform(
    payload: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    platform_key_raw = payload.get("platform_key")
    if not platform_key_raw:
        return {"success": False, "message": "platform_key is required"}
    platform_key: str = str(platform_key_raw).lower().strip()

    entitlements = await resolve_user_entitlements(db, current_user)
    portal_info = next((p for p in entitlements["portals"] if p["platform_key"] == platform_key), None)
    if not portal_info:
        raise HTTPException(status_code=404, detail=f"Portal '{platform_key}' is not registered in portal catalog.")
    if not portal_info["has_access"]:
        raise HTTPException(
            status_code=403,
            detail=f"Portal '{portal_info['name']}' is locked ({portal_info.get('locked_reason')}).",
        )

    portal_res = await db.execute(select(PortalCatalog).filter(PortalCatalog.platform_key == platform_key))
    portal = portal_res.scalars().first()
    if not portal:
        raise HTTPException(status_code=404, detail="Portal catalog entry not found.")

    conn_res = await db.execute(
        select(UserPlatformConnection).filter(
            UserPlatformConnection.user_id == current_user.id,
            UserPlatformConnection.portal_id == portal.id,
        )
    )
    conn = conn_res.scalars().first()

    # Enforce plan portal connection quota on new connections
    if not conn or not conn.is_connected:
        connected_res = await db.execute(
            select(UserPlatformConnection)
            .join(PortalCatalog, UserPlatformConnection.portal_id == PortalCatalog.id)
            .filter(
                UserPlatformConnection.user_id == current_user.id,
                UserPlatformConnection.is_connected == True,
                PortalCatalog.auth_type != "public_ats",
            )
        )
        active_manual_count = len(connected_res.scalars().all())
        max_portals = int(entitlements["plan"].get("max_connected_portals", 4))
        if portal.auth_type != "public_ats" and active_manual_count >= max_portals:
            raise HTTPException(
                status_code=403,
                detail=f"Connected portal limit ({max_portals}) reached on {entitlements['plan']['name']}.",
            )

    if not conn:
        conn = UserPlatformConnection(user_id=current_user.id, portal_id=portal.id)
        db.add(conn)

    storage_state = payload.get("storage_state")
    session_cookie = payload.get("session_cookie")
    username = payload.get("username")
    password = payload.get("password")
    api_key = payload.get("api_key")
    source = str(payload.get("source", "manual"))

    cookies_count = 0
    state_path = session_store.get_state_path(platform_key, user_id=current_user.id)
    if isinstance(storage_state, dict) and storage_state.get("cookies"):
        state_path = session_store.save_storage_state(platform_key, storage_state, user_id=current_user.id)
        cookies_count = len(storage_state["cookies"])
    elif session_cookie:
        cookie_names: List[str] = portal.auth_cookie_names or []
        domains: List[str] = portal.domains or []
        state_path = session_store.save_manual_cookie(
            platform_key,
            str(session_cookie),
            user_id=current_user.id,
            cookie_name=cookie_names[0] if cookie_names else None,
            domain=domains[0] if domains else None,
        )
        cookies_count = 1

    now = datetime.datetime.now(datetime.timezone.utc)
    conn.is_connected = True
    conn.session_state_path = state_path
    conn.profile_sync_status = "extension_synced" if source == "extension" else "connected"
    conn.last_verified_at = now
    conn.last_error = None
    conn.session_metadata = {
        "source": source,
        "cookies_count": cookies_count,
        "has_storage_state": session_store.has_session(platform_key, user_id=current_user.id),
        "has_api_key": bool(api_key),
    }
    if username or api_key:
        conn.encrypted_credentials = encrypt_secret(
            {"username": username, "password": password, "api_key": api_key}
        )

    await db.commit()

    # Immediately discover & rank jobs from the newly connected portal against Master Profile
    new_jobs_matched = 0
    discovery_status = "empty"
    discovery_message = ""
    skip_scrape = bool(payload.get("skip_scrape", False))
    discovered_tab_jobs = payload.get("discovered_jobs")

    if isinstance(discovered_tab_jobs, list) and discovered_tab_jobs:
        tab_stats = await job_ingestor.ingest_external_tab_jobs(
            db=db,
            user_id=current_user.id,
            platform_key=platform_key,
            portal_name=portal.name,
            portal_id=portal.id,
            discovered_jobs=discovered_tab_jobs,
            discovered_via="extension_tab",
        )
        new_jobs_matched += int(tab_stats.get("new_jobs_ingested", 0))

    if not skip_scrape and portal.supports_scraping and portal_info.get("can_scrape", True):
        try:
            catalog_matched = await job_ingestor.match_existing_catalog_for_user(
                db=db,
                user_id=current_user.id,
                allowed_platforms=[platform_key, portal.name],
                max_jobs=15,
            )
            new_jobs_matched += int(catalog_matched)

            scrape_stats = await job_ingestor.ingest_jobs(
                db=db,
                user_id=current_user.id,
                platforms=[platform_key],
                max_new_jobs=15,
                discovered_via="portal_connect",
            )
            new_jobs_matched += int(scrape_stats.get("new_jobs_ingested", 0))
            portal_status = (scrape_stats.get("portal_statuses") or {}).get(platform_key)
            if portal_status in ("captcha_blocked", "auth_required"):
                discovery_status = portal_status
        except Exception as disc_err:
            discovery_message = f"Live discovery notice: {disc_err}"

    # Load user's top matched jobs for this portal to return right after connecting
    matched_rows = (
        await db.execute(
            select(JobListing, UserJobMatch)
            .join(UserJobMatch, UserJobMatch.job_id == JobListing.id)
            .filter(
                UserJobMatch.user_id == current_user.id,
                or_(
                    JobListing.portal_id == portal.id,
                    JobListing.platform.ilike(f"%{portal.name}%"),
                    JobListing.platform.ilike(f"%{platform_key}%"),
                ),
            )
            .order_by(UserJobMatch.match_score.desc())
            .limit(12)
        )
    ).all()

    matched_jobs_payload = [
        {
            "id": job.id,
            "title": job.title,
            "company": job.company,
            "platform": job.platform,
            "location": job.location or "Remote",
            "workplace_type": job.workplace_type or "Remote",
            "match_score": match.match_score,
            "apply_url": job.apply_url,
            "status": match.status,
            "posted_at": job.posted_at.isoformat() if job.posted_at else None,
        }
        for job, match in matched_rows
    ]

    if matched_jobs_payload:
        discovery_status = "matched"
        discovery_message = (
            f"Showing {len(matched_jobs_payload)} Master Profile match"
            f"{'es' if len(matched_jobs_payload) != 1 else ''} from {portal.name}."
        )
    elif discovery_status == "captcha_blocked":
        discovery_message = (
            f"{portal.name} showed an anti-bot verification challenge to cloud browsing. "
            f"Open {portal.name} job search in Chrome and click 'Sync Active Tab' in the extension to capture matched jobs directly."
        )
    elif discovery_status == "auth_required":
        discovery_message = f"{portal.name} requested a fresh login session. Re-sync while logged in."
    elif not discovery_message:
        discovery_message = f"{portal.name} connected. Click 'Ingest Jobs' with a role keyword to fetch more matches."

    refreshed_entitlements = await resolve_user_entitlements(db, current_user)
    updated_portal = next((p for p in refreshed_entitlements["portals"] if p["platform_key"] == platform_key), None)
    total_matched = updated_portal.get("matched_jobs_count", len(matched_jobs_payload)) if updated_portal else len(matched_jobs_payload)

    return {
        "success": True,
        "message": f"Connected {portal.name} for {current_user.email} ({cookies_count} cookies saved). {discovery_message}",
        "platform": updated_portal,
        "jobs_matched_count": total_matched,
        "new_jobs_matched": new_jobs_matched,
        "matched_jobs": matched_jobs_payload,
        "discovery_status": discovery_status,
        "discovery_message": discovery_message,
    }


@router.post("/platforms/disconnect")
async def disconnect_platform(
    payload: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    platform_key_raw = payload.get("platform_key")
    if not platform_key_raw:
        return {"success": False, "message": "platform_key is required"}
    platform_key = str(platform_key_raw).lower().strip()

    session_store.delete_session(platform_key, user_id=current_user.id)

    portal_res = await db.execute(select(PortalCatalog).filter(PortalCatalog.platform_key == platform_key))
    portal = portal_res.scalars().first()
    if portal:
        conn_res = await db.execute(
            select(UserPlatformConnection).filter(
                UserPlatformConnection.user_id == current_user.id,
                UserPlatformConnection.portal_id == portal.id,
            )
        )
        conn = conn_res.scalars().first()
        if conn:
            conn.is_connected = False
            conn.profile_sync_status = "disconnected"
            conn.session_metadata = {}
            conn.encrypted_credentials = None
            conn.session_state_path = None
            await db.commit()

    entitlements = await resolve_user_entitlements(db, current_user)
    updated_portal = next((p for p in entitlements["portals"] if p["platform_key"] == platform_key), None)
    return {"success": True, "message": f"Disconnected {platform_key}", "platform": updated_portal}


@router.post("/sync")
async def sync_platforms(
    payload: Dict[str, Any] = {},
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Verifies session files on disk for this user, and if push_profile_fields is requested
    (or called via /sync-portals), synchronizes Master Profile fields onto connected portals.
    """
    now = datetime.datetime.now(datetime.timezone.utc)
    entitlements = await resolve_user_entitlements(db, current_user)

    synced_names: List[str] = []
    stale_names: List[str] = []

    for item in entitlements["portals"]:
        if not item["has_access"]:
            continue
        if item["auth_type"] == "public_ats":
            synced_names.append(item["name"])
            continue
        if item["is_connected"]:
            conn_res = await db.execute(
                select(UserPlatformConnection).filter(
                    UserPlatformConnection.user_id == current_user.id,
                    UserPlatformConnection.portal_id == item["portal_id"],
                )
            )
            conn = conn_res.scalars().first()
            if session_store.has_session(item["platform_key"], user_id=current_user.id):
                if conn:
                    conn.last_verified_at = now
                    conn.profile_sync_status = "session_verified"
                synced_names.append(item["name"])
            else:
                if conn:
                    conn.is_connected = False
                    conn.profile_sync_status = "session_missing"
                stale_names.append(item["name"])

    await db.commit()

    sync_results: List[Dict[str, Any]] = []
    if payload.get("sync_profile_fields"):
        prof_res = await db.execute(
            select(CandidateProfile).filter(CandidateProfile.user_id == current_user.id)
        )
        profile = prof_res.scalars().first()
        if profile:
            portal_sync_res = await sync_master_profile_to_portals(
                db=db,
                user=current_user,
                profile=profile,
                portal_keys=payload.get("portal_keys"),
            )
            sync_results = portal_sync_res.get("results", [])

    msg_parts: List[str] = []
    if synced_names:
        msg_parts.append(f"Verified {len(synced_names)} active portal(s): {', '.join(synced_names)}.")
    if stale_names:
        msg_parts.append(f"Missing sessions for {', '.join(stale_names)} — re-sync via Chrome Companion.")
    return {
        "success": True,
        "message": " ".join(msg_parts) or "No active connected portals to verify.",
        "synced_platforms": synced_names,
        "portal_sync_results": sync_results,
    }


@router.post("/sync-portals")
async def push_master_profile_to_portals(
    payload: Dict[str, Any] = {},
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Pushes Master Profile headline, summary, skills & ATS resume to connected portals."""
    prof_res = await db.execute(
        select(CandidateProfile).filter(CandidateProfile.user_id == current_user.id)
    )
    profile = prof_res.scalars().first()
    if not profile or not (profile.full_name or "").strip():
        raise HTTPException(status_code=400, detail="Save your Master Profile before syncing portals.")

    return await sync_master_profile_to_portals(
        db=db,
        user=current_user,
        profile=profile,
        portal_keys=payload.get("portal_keys"),
    )


@router.get("/sync-logs")
async def list_portal_sync_logs(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(PortalSyncLog, PortalCatalog)
            .join(PortalCatalog, PortalSyncLog.portal_id == PortalCatalog.id)
            .filter(PortalSyncLog.user_id == current_user.id)
            .order_by(PortalSyncLog.created_at.desc())
            .limit(30)
        )
    ).all()
    return [
        {
            "id": log.id,
            "platform_key": portal.platform_key,
            "portal_name": portal.name,
            "status": log.status,
            "fields_synced": log.fields_synced or [],
            "fields_skipped": log.fields_skipped or [],
            "message": log.message,
            "created_at": log.created_at.isoformat() if log.created_at else None,
        }
        for log, portal in rows
    ]
