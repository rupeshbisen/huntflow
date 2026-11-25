from fastapi import APIRouter, Depends, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.sql import func
from typing import Dict, Any
from backend.app.core.database import get_db
from backend.app.models.job import JobListing
from backend.app.models.application import ApplicationRecord
from backend.app.models.profile import CandidateProfile
from backend.app.models.platform import PlatformConnection
from backend.app.agents.screening_agent import screening_agent
from backend.app.api.v1.endpoints.apply import start_auto_apply, telemetry_stream, broadcast_log

from backend.app.core.llm_gateway import llm_gateway

compat_router = APIRouter()

@compat_router.get("/stats")
async def get_stats(db: AsyncSession = Depends(get_db)):
    job_count = (await db.execute(select(func.count(JobListing.id)))).scalar() or 0
    app_count = (await db.execute(select(func.count(ApplicationRecord.id)))).scalar() or 0
    interviews = (await db.execute(
        select(func.count(ApplicationRecord.id)).filter(
            ApplicationRecord.status.in_(["INTERVIEW", "SCREENING", "OFFER"])
        )
    )).scalar() or 0

    active_plat_count = (await db.execute(
        select(func.count(PlatformConnection.id)).filter(PlatformConnection.is_connected == True)
    )).scalar() or 0

    success_rate = f"{round((interviews / app_count) * 100, 1)}%" if app_count > 0 else "0%"

    return {
        "stats": {
            "totalJobs": job_count,
            "appliedCount": app_count,
            "interviewCount": interviews,
            "successRate": success_rate,
            "activePlatforms": active_plat_count
        }
    }

@compat_router.post("/ai-agent/ask")
async def ask_ai_agent(payload: Dict[str, Any], db: AsyncSession = Depends(get_db)):
    question = payload.get("question", "")
    field_type = payload.get("fieldType", "text")
    options = payload.get("options", [])
    job_context = payload.get("job", {})

    prof_res = await db.execute(select(CandidateProfile).limit(1))
    profile = prof_res.scalars().first()
    profile_dict = profile.__dict__ if profile else {}

    result = await screening_agent.answer_question(
        question=question,
        field_type=field_type,
        options=options,
        job_context=job_context,
        profile=profile_dict
    )
    return result

@compat_router.get("/ai-agent/config")
@compat_router.get("/llm/config")
async def get_ai_agent_config():
    info = llm_gateway.get_info()
    return {
        "provider": info["active_provider"],
        "hasApiKey": info["gemini_configured"] or info["openai_configured"] or info["claude_configured"] or info["custom_llm_configured"],
        "model": info["active_model"],
        "details": info
    }

@compat_router.post("/ai-agent/config")
@compat_router.post("/llm/config")
async def update_ai_agent_config(payload: Dict[str, Any]):
    llm_gateway.set_runtime_config(payload)
    return {
        "success": True,
        "message": f"Updated active LLM configuration.",
        "config": llm_gateway.get_info()
    }

@compat_router.get("/applications")
async def list_applications(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ApplicationRecord).order_by(ApplicationRecord.applied_at.desc()))
    apps = result.scalars().all()
    return apps

# Runner event and control compatibility
@compat_router.post("/run/start")
async def run_start(payload: Dict[str, Any], background_tasks: BackgroundTasks, db: AsyncSession = Depends(get_db)):
    return await start_auto_apply(payload, background_tasks, db)

@compat_router.get("/run/events")
async def run_events():
    return await telemetry_stream()

@compat_router.post("/run/pause")
async def run_pause():
    broadcast_log("WARN", "⏸️ Runner paused by user.")
    return {"success": True}

@compat_router.post("/run/resume")
async def run_resume():
    broadcast_log("INFO", "▶️ Runner resumed.")
    return {"success": True}

@compat_router.post("/run/stop")
async def run_stop():
    broadcast_log("WARN", "🛑 Runner stopped by user.")
    return {"success": True}
