import asyncio
import json
from fastapi import APIRouter, Depends, BackgroundTasks
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from typing import Dict, Any, List
from backend.app.core.database import get_db
from backend.app.models.job import JobListing
from backend.app.models.profile import CandidateProfile
from backend.app.automation.auto_apply_orchestrator import auto_apply_orchestrator

router = APIRouter()

# Global in-memory telemetry queue for SSE streaming
telemetry_clients: List[asyncio.Queue] = []

def broadcast_log(level: str, message: str, details: Any = None):
    log_entry = {
        "timestamp": asyncio.get_event_loop().time(),
        "level": level,
        "message": message,
        "details": details
    }
    for q in telemetry_clients:
        q.put_nowait(log_entry)

@router.get("/stream")
async def telemetry_stream():
    """
    Server-Sent Events (SSE) endpoint providing live browser automation logs and stage telemetry.
    """
    queue = asyncio.Queue()
    telemetry_clients.append(queue)

    async def event_generator():
        try:
            # Initial heartbeat
            yield f"event: connected\ndata: {json.dumps({'status': 'connected'})}\n\n"
            while True:
                log_data = await queue.get()
                yield f"event: log\ndata: {json.dumps(log_data)}\n\n"
        except asyncio.CancelledError:
            telemetry_clients.remove(queue)

    return StreamingResponse(event_generator(), media_type="text/event-stream")

@router.post("/run")
async def start_auto_apply(
    payload: Dict[str, Any],
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """
    Dispatches the autonomous auto-apply agent for selected job IDs or top-matched queue.
    """
    job_ids = payload.get("job_ids", [])
    review_mode = payload.get("review_mode", True)

    # Fetch jobs
    if job_ids:
        query = select(JobListing).filter(JobListing.id.in_(job_ids))
    else:
        query = select(JobListing).order_by(JobListing.match_score.desc()).limit(5)

    res = await db.execute(query)
    jobs = res.scalars().all()

    # Fetch Profile
    prof_res = await db.execute(select(CandidateProfile).limit(1))
    profile = prof_res.scalars().first()
    profile_dict = profile.__dict__ if profile else {}

    jobs_data = [j.__dict__ for j in jobs]

    # Run in background worker
    background_tasks.add_task(
        _run_auto_apply_worker,
        jobs_data,
        profile_dict,
        review_mode
    )

    return {
        "success": True,
        "message": f"Autonomous apply agent launched for {len(jobs)} jobs.",
        "review_mode": review_mode
    }

async def _run_auto_apply_worker(jobs: List[Dict[str, Any]], profile: Dict[str, Any], review_mode: bool):
    broadcast_log("INFO", f"🚀 Agent auto-apply runner started with {len(jobs)} targets. Review mode = {review_mode}.")
    
    for job in jobs:
        broadcast_log("INFO", f"Starting job application: {job.get('title')} at {job.get('company')}")
        result = await auto_apply_orchestrator.execute_application(
            job=job,
            profile=profile,
            review_mode=review_mode,
            log_callback=broadcast_log
        )
        broadcast_log("SUCCESS", f"Finished {job.get('company')}: {result.get('status')}")
        await asyncio.sleep(2)

    broadcast_log("SUCCESS", "🎉 Batch auto-apply run completed!")
