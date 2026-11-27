from typing import Any, Dict
from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.sql import func

from backend.app.agents.screening_agent import screening_agent
from backend.app.api.v1.endpoints.apply import (
    broadcast_log,
    list_application_records,
    start_auto_apply,
    telemetry_stream,
)
from backend.app.core.auth import get_current_user
from backend.app.core.database import get_db
from backend.app.core.entitlements import resolve_user_entitlements
from backend.app.core.llm_gateway import llm_gateway
from backend.app.models.application import ApplicationRecord
from backend.app.models.profile import CandidateProfile
from backend.app.models.saas import User, UserJobMatch

compat_router = APIRouter()


@compat_router.get("/stats")
async def get_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    job_count = (
        await db.execute(select(func.count(UserJobMatch.id)).filter(UserJobMatch.user_id == current_user.id))
    ).scalar() or 0
    app_count = (
        await db.execute(select(func.count(ApplicationRecord.id)).filter(ApplicationRecord.user_id == current_user.id))
    ).scalar() or 0
    interviews = (
        await db.execute(
            select(func.count(ApplicationRecord.id)).filter(
                ApplicationRecord.user_id == current_user.id,
                ApplicationRecord.status.in_(["INTERVIEW", "SCREENING", "OFFER"]),
            )
        )
    ).scalar() or 0

    entitlements = await resolve_user_entitlements(db, current_user)
    active_plat_count = sum(1 for p in entitlements["portals"] if p.get("is_connected"))
    success_rate = f"{round((interviews / app_count) * 100, 1)}%" if app_count > 0 else "0%"

    return {
        "stats": {
            "totalJobs": job_count,
            "appliedCount": app_count,
            "interviewCount": interviews,
            "successRate": success_rate,
            "activePlatforms": active_plat_count,
        }
    }


@compat_router.post("/ai-agent/ask")
async def ask_ai_agent(
    payload: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    question = payload.get("question", "")
    field_type = payload.get("fieldType", "text")
    options = payload.get("options", [])
    job_context = payload.get("job", {})

    profile = (
        await db.execute(select(CandidateProfile).filter(CandidateProfile.user_id == current_user.id))
    ).scalars().first()
    profile_dict = {k: v for k, v in profile.__dict__.items() if not k.startswith("_")} if profile else {}

    return await screening_agent.answer_question(
        question=question,
        field_type=field_type,
        options=options,
        job_context=job_context,
        profile=profile_dict,
    )


@compat_router.get("/ai-agent/config")
@compat_router.get("/llm/config")
async def get_ai_agent_config():
    info = llm_gateway.get_info()
    return {
        "provider": info["active_provider"],
        "hasApiKey": info["gemini_configured"] or info["openai_configured"] or info["claude_configured"] or info["custom_llm_configured"],
        "model": info["active_model"],
        "details": info,
    }


@compat_router.post("/ai-agent/config")
@compat_router.post("/llm/config")
async def update_ai_agent_config(
    payload: Dict[str, Any],
    _: User = Depends(get_current_user),
):
    llm_gateway.set_runtime_config(payload)
    return {
        "success": True,
        "message": "Updated active LLM configuration.",
        "config": llm_gateway.get_info(),
    }


@compat_router.get("/applications")
async def list_applications(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await list_application_records(current_user=current_user, db=db)


@compat_router.post("/run/start")
async def run_start(
    payload: Dict[str, Any],
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await start_auto_apply(payload, background_tasks, current_user, db)


@compat_router.get("/run/events")
async def run_events(current_user: User = Depends(get_current_user)):
    return await telemetry_stream(current_user=current_user)


@compat_router.post("/run/pause")
async def run_pause(current_user: User = Depends(get_current_user)):
    broadcast_log("WARN", "Runner paused by user.", user_id=current_user.id)
    return {"success": True, "paused": True}
