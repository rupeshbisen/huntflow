import asyncio
import datetime
import json
import time
from fastapi import APIRouter, Depends, BackgroundTasks
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from typing import Dict, Any, List
from backend.app.core.database import get_db, AsyncSessionLocal
from backend.app.models.job import JobListing
from backend.app.models.profile import CandidateProfile
from backend.app.models.application import ApplicationRecord
from backend.app.automation.auto_apply_orchestrator import auto_apply_orchestrator

router = APIRouter()

# Global in-memory telemetry queue for SSE streaming
telemetry_clients: List[asyncio.Queue] = []


def broadcast_log(level: str, message: str, details: Any = None):
    log_entry = {
        "timestamp": time.time(),
        "level": level,
        "message": message,
        "details": details,
    }
    stale = []
    for q in telemetry_clients:
        try:
            q.put_nowait(log_entry)
        except Exception:
            stale.append(q)
    for q in stale:
        if q in telemetry_clients:
            telemetry_clients.remove(q)


@router.get("/records")
async def list_application_records(db: AsyncSession = Depends(get_db)):
    """Returns persisted application records joined with JobListing details for the UI."""
    query = (
        select(ApplicationRecord, JobListing)
        .join(JobListing, ApplicationRecord.job_id == JobListing.id)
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
            "match_score": job.match_score,
            "apply_url": job.apply_url,
            "status": rec.status,
            "confirmation_token": rec.confirmation_token,
            "custom_cover_letter": rec.custom_cover_letter,
            "screening_answers": rec.screening_answers or {},
            "screenshot_url": rec.screenshot_url,
            "timeline": rec.timeline or [],
            "applied_at": rec.applied_at.isoformat() if rec.applied_at else None,
        }
        for rec, job in rows
    ]


@router.get("/stream")
async def telemetry_stream():
    """
    Server-Sent Events (SSE) endpoint providing live browser automation logs and stage telemetry.
    """
    queue = asyncio.Queue()
    telemetry_clients.append(queue)

    async def event_generator():
        try:
            yield f"event: connected\ndata: {json.dumps({'status': 'connected'})}\n\n"
            while True:
                log_data = await queue.get()
                yield f"event: log\ndata: {json.dumps(log_data)}\n\n"
        except asyncio.CancelledError:
            if queue in telemetry_clients:
                telemetry_clients.remove(queue)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/run")
async def start_auto_apply(
    payload: Dict[str, Any],
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Dispatches the autonomous auto-apply agent for selected job IDs or top-matched queue.
    Requires a saved CandidateProfile with real name & email.
    """
    prof_res = await db.execute(select(CandidateProfile).limit(1))
    profile = prof_res.scalars().first()
    if not profile or not (profile.full_name or "").strip() or not (profile.email or "").strip():
        broadcast_log("ERROR", "Cannot run auto-apply: Please save your Master Profile (Full Name & Email) first.")
        return {
            "success": False,
            "message": "Master Profile with Full Name and Email is required before auto-applying.",
        }

    job_ids = payload.get("job_ids", [])
    review_mode = payload.get("review_mode", True)

    if job_ids:
        query = select(JobListing).filter(JobListing.id.in_(job_ids))
    else:
        query = (
            select(JobListing)
            .filter(JobListing.status != "APPLIED")
            .order_by(JobListing.match_score.desc())
            .limit(5)
        )

    res = await db.execute(query)
    jobs = res.scalars().all()
    if not jobs:
        broadcast_log("WARN", "No eligible un-applied jobs found to process.")
        return {"success": False, "message": "No eligible un-applied jobs found."}

    profile_dict = {
        k: v for k, v in profile.__dict__.items() if not k.startswith("_")
    }
    jobs_data = [
        {k: v for k, v in j.__dict__.items() if not k.startswith("_")}
        for j in jobs
    ]

    background_tasks.add_task(
        _run_auto_apply_worker,
        jobs_data,
        profile_dict,
        review_mode,
    )

    return {
        "success": True,
        "message": f"Autonomous apply agent launched for {len(jobs)} jobs.",
        "review_mode": review_mode,
    }


async def _run_auto_apply_worker(jobs: List[Dict[str, Any]], profile: Dict[str, Any], review_mode: bool):
    broadcast_log("INFO", f"Agent auto-apply runner started with {len(jobs)} targets (review_mode={review_mode}).")

    for job in jobs:
        broadcast_log("INFO", f"Starting application: {job.get('title')} at {job.get('company')}")
        result = await auto_apply_orchestrator.execute_application(
            job=job,
            profile=profile,
            review_mode=review_mode,
            log_callback=broadcast_log,
        )

        status = result.get("status", "FAILED")
        # Persist real outcome to PostgreSQL
        try:
            async with AsyncSessionLocal() as db:
                job_res = await db.execute(select(JobListing).filter(JobListing.id == job.get("id")))
                db_job = job_res.scalars().first()

                if status == "SUBMITTED":
                    if db_job:
                        db_job.status = "APPLIED"
                    app_status = "APPLIED"
                elif status in ("PREPARED_REVIEW", "SUBMIT_UNCONFIRMED"):
                    if db_job:
                        db_job.status = "SAVED"
                    app_status = "TAILORED"
                else:
                    app_status = None

                if app_status:
                    record = ApplicationRecord(
                        job_id=job.get("id"),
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
                            "notes": result.get("message") or f"Processed via {job.get('platform')}",
                        }],
                    )
                    db.add(record)
                await db.commit()
        except Exception as db_err:
            broadcast_log("WARN", f"Could not persist application record: {db_err}")

        level = "SUCCESS" if result.get("success") else "WARN"
        broadcast_log(level, f"Finished {job.get('company')}: {status} — {result.get('message', '')}".strip(" —"))
        await asyncio.sleep(2)

    broadcast_log("SUCCESS", "Batch auto-apply run finished.")
