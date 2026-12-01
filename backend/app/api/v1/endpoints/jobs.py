import datetime
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from backend.app.automation.job_ingestor import _freshness_cutoff, job_ingestor
from backend.app.core.auth import get_current_user
from backend.app.core.database import get_db
from backend.app.core.entitlements import get_allowed_scrape_portals, resolve_user_entitlements
from backend.app.core.utils import is_master_profile_ready
from backend.app.models.job import JobListing
from backend.app.models.profile import CandidateProfile
from backend.app.models.saas import ScrapeRun, User, UserJobMatch

router = APIRouter()


def _serialize_user_job(job: JobListing, match: UserJobMatch) -> Dict[str, Any]:
    return {
        "id": job.id,
        "external_id": job.external_id,
        "platform": job.platform,
        "title": job.title,
        "company": job.company,
        "location": job.location,
        "workplace_type": job.workplace_type,
        "apply_url": job.apply_url,
        "portal_url": job.portal_url,
        "description": job.description,
        "requirements": job.requirements or [],
        "tags": job.tags or [],
        "salary_min": job.salary_min,
        "salary_max": job.salary_max,
        "currency": job.currency,
        "match_score": match.match_score,
        "match_reason": match.match_reason,
        "status": match.status,
        "posted_at": job.posted_at.isoformat() if job.posted_at else None,
        "created_at": match.created_at.isoformat() if match.created_at else (job.created_at.isoformat() if job.created_at else None),
    }


@router.get("")
@router.get("/", include_in_schema=False)
async def list_jobs(
    platform: Optional[str] = None,
    workplace_type: Optional[str] = None,
    min_score: float = Query(0.0, ge=0.0, le=100.0),
    freshness: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    entitlements = await resolve_user_entitlements(db, current_user)
    allowed_platforms = get_allowed_scrape_portals(entitlements)

    base_query = (
        select(JobListing, UserJobMatch)
        .join(UserJobMatch, UserJobMatch.job_id == JobListing.id)
        .filter(UserJobMatch.user_id == current_user.id)
    )

    if platform and platform != "All":
        plat_norm = platform.strip().lower()
        portal_match = next(
            (
                p
                for p in entitlements.get("portals", [])
                if p["platform_key"].lower() == plat_norm or p["name"].lower() == plat_norm
            ),
            None,
        )
        if portal_match:
            base_query = base_query.filter(
                or_(
                    JobListing.portal_id == portal_match["portal_id"],
                    JobListing.platform.ilike(f"%{portal_match['name']}%"),
                    JobListing.platform.ilike(f"%{portal_match['platform_key']}%"),
                )
            )
        else:
            base_query = base_query.filter(JobListing.platform.ilike(f"%{platform}%"))
    if workplace_type and workplace_type != "All":
        base_query = base_query.filter(JobListing.workplace_type == workplace_type)
    if min_score > 0:
        base_query = base_query.filter(UserJobMatch.match_score >= min_score)
    cutoff_dt = _freshness_cutoff(freshness)
    if cutoff_dt is not None:
        base_query = base_query.filter(
            or_(
                JobListing.posted_at >= cutoff_dt,
                (JobListing.posted_at.is_(None)) & (JobListing.created_at >= cutoff_dt),
            )
        )

    ordered_query = base_query.order_by(UserJobMatch.match_score.desc())
    rows = (await db.execute(ordered_query)).all()

    # Bootstrap user's personalized queue on first visit only when Master Profile required fields are filled
    if not rows and (not platform or platform == "All") and min_score == 0.0:
        prof_obj = (
            await db.execute(select(CandidateProfile).filter(CandidateProfile.user_id == current_user.id))
        ).scalars().first()
        if is_master_profile_ready(prof_obj):
            matched_count = await job_ingestor.match_existing_catalog_for_user(
                db=db,
                user_id=current_user.id,
                allowed_platforms=allowed_platforms,
                max_jobs=20,
            )
            if matched_count == 0 and allowed_platforms:
                await job_ingestor.ingest_jobs(
                    db=db,
                    user_id=current_user.id,
                    platforms=allowed_platforms,
                    max_new_jobs=15,
                    discovered_via="initial_feed",
                    freshness=prof_obj.freshness_preference if prof_obj else None,
                )
            rows = (await db.execute(ordered_query)).all()

    return [_serialize_user_job(job, match) for job, match in rows]


@router.post("/scrape")
async def trigger_scraper(
    params: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Triggers live job search ingestion tailored to current_user's Master Profile
    across portals unlocked by their SaaS plan & feature flags.
    """
    entitlements = await resolve_user_entitlements(db, current_user)
    allowed_scrape = get_allowed_scrape_portals(entitlements)
    allowed_set = {p.lower() for p in allowed_scrape}
    name_or_key_to_portal = {}
    for p in entitlements.get("portals", []):
        name_or_key_to_portal[p["platform_key"].lower()] = p
        name_or_key_to_portal[p["name"].lower()] = p

    keyword = params.get("keyword")
    freshness = params.get("freshness")
    platform = params.get("platform")
    platforms = params.get("platforms")
    if platform and not platforms:
        platforms = [platform]

    if platforms:
        requested = []
        for raw_p in platforms:
            if not raw_p:
                continue
            token = str(raw_p).lower().strip()
            p_meta = name_or_key_to_portal.get(token)
            requested.append(p_meta["platform_key"].lower() if p_meta else token)

        disallowed = [p for p in requested if p not in allowed_set]
        if disallowed:
            disconnected = [
                p
                for p in disallowed
                if name_or_key_to_portal.get(p, {}).get("has_access")
                and name_or_key_to_portal.get(p, {}).get("auth_type") != "public_ats"
                and not name_or_key_to_portal.get(p, {}).get("is_connected")
            ]
            if disconnected:
                raise HTTPException(
                    status_code=400,
                    detail=f"Connect {', '.join(disconnected)} in Portals first to discover jobs from it.",
                )
            raise HTTPException(
                status_code=403,
                detail=f"Portal(s) {', '.join(disallowed)} are not unlocked for scraping on your current plan/flags.",
            )
        effective_platforms = requested
    else:
        effective_platforms = allowed_scrape

    if not effective_platforms:
        return {
            "success": False,
            "message": "No scrape-enabled portals unlocked on your account.",
            "jobs_ingested": 0,
            "details": {"fetched_total": 0, "new_jobs_ingested": 0, "ingested_jobs": []},
        }

    run = ScrapeRun(
        user_id=current_user.id,
        trigger_source="manual",
        keywords_used=[str(keyword)] if keyword else [],
        portals_queried=effective_platforms,
        started_at=datetime.datetime.now(datetime.timezone.utc),
    )
    db.add(run)
    await db.flush()

    stats = await job_ingestor.ingest_jobs(
        db=db,
        user_id=current_user.id,
        keyword=keyword,
        platforms=effective_platforms,
        max_new_jobs=25,
        discovered_via="manual_scrape",
        freshness=freshness,
    )

    run.fetched_count = int(stats.get("fetched_total", 0))
    run.matched_count = int(stats.get("new_jobs_ingested", 0))
    run.finished_at = datetime.datetime.now(datetime.timezone.utc)
    await db.commit()

    return {
        "success": True,
        "message": (
            f"Ingested {stats['new_jobs_ingested']} new matched jobs for '{stats['keyword_used']}' "
            f"(scanned {stats['fetched_total']} live postings)."
        ),
        "jobs_ingested": stats["new_jobs_ingested"],
        "details": stats,
    }
