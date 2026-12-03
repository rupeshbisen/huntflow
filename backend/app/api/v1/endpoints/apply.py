import asyncio
import datetime
from typing import Any, Dict, List
from fastapi import APIRouter, BackgroundTasks, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
import json
import time

from backend.app.automation.auto_apply_orchestrator import auto_apply_orchestrator
from backend.app.core.auth import get_current_user
from backend.app.core.database import AsyncSessionLocal, get_db
from backend.app.core.entitlements import resolve_user_entitlements, user_has_feature
from backend.app.models.application import ApplicationRecord
from backend.app.models.job import JobListing
from backend.app.models.profile import CandidateProfile
from backend.app.models.saas import User, UserJobMatch

router = APIRouter()

# Per-user SSE telemetry queues (user_id -> list of queues) and ring buffer for replay
telemetry_clients: Dict[str, List[asyncio.Queue]] = {}
recent_telemetry_logs: Dict[str, List[Dict[str, Any]]] = {}


def broadcast_log(level: str, message: str, details: Any = None, user_id: str | None = None):
    log_entry = {
        "timestamp": datetime.datetime.now().strftime("%I:%M:%S %p"),
        "ts_epoch": time.time(),
        "level": level,
        "message": message,
        "details": details,
    }
    if user_id:
        buf = recent_telemetry_logs.setdefault(user_id, [])
        buf.append(log_entry)
        if len(buf) > 80:
            del buf[:-80]

    target_buckets = (
        [telemetry_clients.get(user_id, [])]
        if user_id
        else list(telemetry_clients.values())
    )
    for clients in target_buckets:
        stale = []
        for q in clients:
            try:
                q.put_nowait(log_entry)
            except Exception:
                stale.append(q)
        for q in stale:
            if q in clients:
                clients.remove(q)


@router.get("/records")
async def list_application_records(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Returns persisted application records joined with JobListing & match details for current_user."""
    query = (
        select(ApplicationRecord, JobListing, UserJobMatch)
        .join(JobListing, ApplicationRecord.job_id == JobListing.id)
        .outerjoin(UserJobMatch, ApplicationRecord.user_job_match_id == UserJobMatch.id)
        .filter(ApplicationRecord.user_id == current_user.id)
        .order_by(ApplicationRecord.applied_at.desc())
        .limit(50)
    )
    res = await db.execute(query)
    rows = res.all()
    return [
        {
            "id": rec.id,
            "job_id": rec.job_id,
            "title": job.title,
            "company": job.company,
            "platform": rec.platform,
            "location": job.location,
            "workplace_type": job.workplace_type,
            "match_score": match.match_score if match else job.match_score,
            "apply_url": job.apply_url,
            "status": rec.status,
            "confirmation_token": rec.confirmation_token,
            "custom_cover_letter": rec.custom_cover_letter,
            "screening_answers": rec.screening_answers or {},
            "screenshot_url": rec.screenshot_url,
            "timeline": rec.timeline or [],
            "applied_at": rec.applied_at.isoformat() if rec.applied_at else None,
        }
        for rec, job, match in rows
    ]


@router.get("/stream")
async def telemetry_stream(current_user: User = Depends(get_current_user)):
    """Server-Sent Events (SSE) endpoint scoped to the authenticated user."""
    queue: asyncio.Queue = asyncio.Queue()
    user_queues = telemetry_clients.setdefault(current_user.id, [])
    user_queues.append(queue)

    async def event_generator():
        try:
            yield f"event: connected\ndata: {json.dumps({'status': 'connected', 'user': current_user.email})}\n\n"
            for past in list(recent_telemetry_logs.get(current_user.id, []))[-40:]:
                yield f"event: log\ndata: {json.dumps(past)}\n\n"
            while True:
                log_data = await queue.get()
                yield f"event: log\ndata: {json.dumps(log_data)}\n\n"
        except asyncio.CancelledError:
            if queue in user_queues:
                user_queues.remove(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/run")
async def start_auto_apply(
    payload: Dict[str, Any],
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Dispatches the autonomous auto-apply agent for current_user respecting plan/flags."""
    entitlements = await resolve_user_entitlements(db, current_user)
    if not user_has_feature(entitlements, "auto_apply", default=False) and not entitlements["plan"].get("auto_apply_enabled"):
        broadcast_log(
            "WARN",
            f"Auto-Apply is disabled on plan '{entitlements['plan']['name']}'. Upgrade or enable flag 'auto_apply'.",
            user_id=current_user.id,
        )
        return {
            "success": False,
            "message": f"Auto-Apply requires Pro/Enterprise or feature override ('auto_apply').",
        }

    prof_res = await db.execute(
        select(CandidateProfile).filter(CandidateProfile.user_id == current_user.id)
    )
    profile = prof_res.scalars().first()
    if not profile or not (profile.full_name or "").strip() or not (profile.email or "").strip():
        broadcast_log(
            "ERROR",
            "Cannot run auto-apply: Please save your Master Profile (Full Name & Email) first.",
            user_id=current_user.id,
        )
        return {
            "success": False,
            "message": "Master Profile with Full Name and Email is required before auto-applying.",
        }

    job_ids = payload.get("job_ids", [])
    review_mode = payload.get("review_mode", profile.auto_apply_review_mode)

    portal_map = {p["platform_key"]: p for p in entitlements.get("portals", [])}

    if job_ids:
        query = (
            select(JobListing, UserJobMatch)
            .outerjoin(
                UserJobMatch,
                (UserJobMatch.job_id == JobListing.id) & (UserJobMatch.user_id == current_user.id),
            )
            .filter(JobListing.id.in_(job_ids))
        )
        rows = (await db.execute(query)).all()
    else:
        attempted_job_ids = {
            r[0]
            for r in (
                await db.execute(
                    select(ApplicationRecord.job_id).filter(
                        ApplicationRecord.user_id == current_user.id,
                        ApplicationRecord.status.in_(["APPLIED", "CAPTCHA_BLOCKED", "AUTH_REQUIRED"]),
                    )
                )
            ).all()
        }
        cand_rows = (
            await db.execute(
                select(JobListing, UserJobMatch)
                .join(UserJobMatch, UserJobMatch.job_id == JobListing.id)
                .filter(UserJobMatch.user_id == current_user.id, UserJobMatch.status != "APPLIED")
                .order_by(UserJobMatch.match_score.desc())
            )
        ).all()
        # Round-robin across platforms so one portal (e.g. Greenhouse) never starves LinkedIn/Naukri/Lever
        by_platform: Dict[str, List[Any]] = {}
        for job, match in cand_rows:
            if job.id in attempted_job_ids:
                continue
            pkey = (job.platform or "other").lower()
            p_info = portal_map.get(pkey)
            if p_info and not p_info.get("can_auto_apply"):
                continue
            if p_info and p_info.get("auth_type") != "public_ats" and not p_info.get("is_connected"):
                continue
            by_platform.setdefault(pkey, []).append((job, match))

        max_batch = min(8, int(entitlements["plan"].get("max_daily_applications", 5)))
        rows = []
        ordered_keys = sorted(
            by_platform.keys(),
            key=lambda k: 0 if portal_map.get(k, {}).get("auth_type") != "public_ats" else 1,
        )
        while len(rows) < max_batch and any(by_platform.values()):
            for k in ordered_keys:
                if by_platform[k] and len(rows) < max_batch:
                    rows.append(by_platform[k].pop(0))

    eligible_targets = []
    for job, match in rows:
        p_info = portal_map.get((job.platform or "").lower())
        if p_info and not p_info.get("can_auto_apply"):
            broadcast_log(
                "WARN",
                f"Skipped {job.title} ({job.platform}): Auto-apply not enabled for your tier on {job.platform}.",
                user_id=current_user.id,
            )
            continue
        job_dict = {k: v for k, v in job.__dict__.items() if not k.startswith("_")}
        job_dict["user_job_match_id"] = match.id if match else None
        eligible_targets.append(job_dict)

    if not eligible_targets:
        broadcast_log("WARN", "No eligible jobs unlocked for auto-apply.", user_id=current_user.id)
        return {"success": False, "message": "No eligible unlocked jobs found."}

    profile_dict = {k: v for k, v in profile.__dict__.items() if not k.startswith("_")}

    background_tasks.add_task(
        _run_auto_apply_worker,
        current_user.id,
        eligible_targets,
        profile_dict,
        review_mode,
    )

    return {
        "success": True,
        "message": f"Autonomous apply agent launched for {len(eligible_targets)} jobs.",
        "review_mode": review_mode,
    }


async def _run_auto_apply_worker(
    user_id: str,
    jobs: List[Dict[str, Any]],
    profile: Dict[str, Any],
    review_mode: bool,
):
    broadcast_log(
        "INFO",
        f"Agent auto-apply runner started with {len(jobs)} targets (review_mode={review_mode}).",
        user_id=user_id,
    )

    for job in jobs:
        broadcast_log("INFO", f"Starting application: {job.get('title')} at {job.get('company')}", user_id=user_id)
        result = await auto_apply_orchestrator.execute_application(
            job=job,
            profile=profile,
            review_mode=review_mode,
            log_callback=lambda lvl, msg, det=None: broadcast_log(lvl, msg, det, user_id=user_id),
            user_id=user_id,
        )

        status = result.get("status", "FAILED")
        try:
            async with AsyncSessionLocal() as db:
                match_id = job.get("user_job_match_id")
                match = None
                if match_id:
                    match = (await db.execute(select(UserJobMatch).filter(UserJobMatch.id == match_id))).scalars().first()
                elif job.get("id"):
                    match = (
                        await db.execute(
                            select(UserJobMatch).filter(
                                UserJobMatch.user_id == user_id,
                                UserJobMatch.job_id == job["id"],
                            )
                        )
                    ).scalars().first()

                if status == "SUBMITTED":
                    app_status = "APPLIED"
                    if match:
                        match.status = "APPLIED"
                elif status in ("PREPARED_REVIEW", "SUBMIT_UNCONFIRMED"):
                    app_status = "TAILORED"
                    if match:
                        match.status = "SAVED"
                else:
                    app_status = status or "FAILED"

                record = ApplicationRecord(
                    user_id=user_id,
                    job_id=job.get("id"),
                    user_job_match_id=match.id if match else None,
                    platform=job.get("platform", "Unknown"),
                    status=app_status,
                    confirmation_token=result.get("confirmation_token"),
                    custom_resume_path=result.get("custom_resume_path"),
                    custom_cover_letter=result.get("custom_cover_letter"),
                    screening_answers=result.get("screening_answers") or {},
                    screenshot_url=result.get("screenshot_url"),
                    timeline=[{
                        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                        "stage": app_status,
                        "notes": result.get("message") or result.get("error") or f"Processed via {job.get('platform')}",
                    }],
                )
                db.add(record)
                await db.commit()
        except Exception as db_err:
            broadcast_log("WARN", f"Could not persist application record: {db_err}", user_id=user_id)

        level = "SUCCESS" if result.get("success") else "WARN"
        broadcast_log(level, f"Finished {job.get('company')}: {status} — {result.get('message', '')}".strip(" —"), user_id=user_id)
        await asyncio.sleep(2)

    broadcast_log("SUCCESS", "Batch auto-apply run finished.", user_id=user_id)
