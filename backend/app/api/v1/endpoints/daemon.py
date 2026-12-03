from typing import Optional
from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from backend.app.core.auth import get_current_user
from backend.app.core.database import get_db
from backend.app.models.profile import CandidateProfile
from backend.app.models.saas import User
from backend.app.scheduler.autonomous_daemon import autonomous_daemon

router = APIRouter()


@router.get("/status")
async def get_daemon_status(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    status_data = autonomous_daemon.get_status(user_id=current_user.id)
    profile = (
        await db.execute(select(CandidateProfile).filter(CandidateProfile.user_id == current_user.id))
    ).scalars().first()
    status_data["user_daemon_enabled"] = bool(profile.daemon_enabled) if profile else False
    return status_data


@router.post("/trigger")
async def trigger_daemon_cycle(
    background_tasks: BackgroundTasks,
    review_mode: Optional[bool] = None,
    current_user: User = Depends(get_current_user),
):
    if autonomous_daemon._cycle_lock.locked():
        return {
            "success": True,
            "message": "An autonomous hunting cycle is already running. Watch Live Telemetry.",
            "result": {"status": "already_running", "applied_count": 0},
        }
    background_tasks.add_task(
        autonomous_daemon.trigger_cycle_now,
        target_user_id=current_user.id,
        review_mode=review_mode,
    )
    return {
        "success": True,
        "message": "Autonomous hunting cycle started in background. Watch Live Telemetry.",
        "result": {"status": "started", "applied_count": 0},
    }


@router.post("/toggle")
async def toggle_daemon(
    enable: bool,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    profile = (
        await db.execute(select(CandidateProfile).filter(CandidateProfile.user_id == current_user.id))
    ).scalars().first()
    if profile:
        profile.daemon_enabled = enable
        await db.commit()

    if current_user.role == "admin":
        if enable:
            autonomous_daemon.start()
        else:
            autonomous_daemon.stop()

    return {
        "success": True,
        "daemon_running": autonomous_daemon.is_running,
        "user_daemon_enabled": bool(profile.daemon_enabled) if profile else enable,
    }
