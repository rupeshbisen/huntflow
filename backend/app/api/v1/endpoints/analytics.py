from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.sql import func

from backend.app.core.auth import get_current_user
from backend.app.core.database import get_db
from backend.app.core.entitlements import resolve_user_entitlements
from backend.app.models.application import ApplicationRecord
from backend.app.models.saas import User, UserJobMatch

router = APIRouter()


@router.get("/overview")
async def get_analytics_overview(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    total_jobs = (
        await db.execute(
            select(func.count(UserJobMatch.id)).filter(UserJobMatch.user_id == current_user.id)
        )
    ).scalar() or 0

    total_applications = (
        await db.execute(
            select(func.count(ApplicationRecord.id)).filter(ApplicationRecord.user_id == current_user.id)
        )
    ).scalar() or 0

    interviews_count = (
        await db.execute(
            select(func.count(ApplicationRecord.id)).filter(
                ApplicationRecord.user_id == current_user.id,
                ApplicationRecord.status.in_(["INTERVIEW", "SCREENING", "OFFER"]),
            )
        )
    ).scalar() or 0

    avg_score_raw = (
        await db.execute(
            select(func.avg(UserJobMatch.match_score)).filter(UserJobMatch.user_id == current_user.id)
        )
    ).scalar()
    avg_match_score = f"{round(float(avg_score_raw), 1)}%" if avg_score_raw else "0%"

    entitlements = await resolve_user_entitlements(db, current_user)
    active_platforms = sum(1 for p in entitlements["portals"] if p.get("is_connected"))

    interview_rate = (
        f"{round((interviews_count / total_applications) * 100, 1)}%"
        if total_applications > 0
        else "0%"
    )

    stages = [
        {"stage": "Discovered", "status": "DISCOVERED", "color": "#38bdf8"},
        {"stage": "Tailored & Pre-filled", "status": "TAILORED", "color": "#f2b48d"},
        {"stage": "Submitted", "status": "APPLIED", "color": "#34d399"},
        {"stage": "Screening Round", "status": "SCREENING", "color": "#f59e0b"},
        {"stage": "Technical Interview", "status": "INTERVIEW", "color": "#a78bfa"},
        {"stage": "Offer", "status": "OFFER", "color": "#14b8a6"},
    ]

    pipeline_stages = []
    for s in stages:
        if s["status"] == "DISCOVERED":
            count = total_jobs
        else:
            count = (
                await db.execute(
                    select(func.count(ApplicationRecord.id)).filter(
                        ApplicationRecord.user_id == current_user.id,
                        ApplicationRecord.status == s["status"],
                    )
                )
            ).scalar() or 0
        pipeline_stages.append({"stage": s["stage"], "count": count, "color": s["color"]})

    plat_perf_rows = (
        await db.execute(
            select(
                ApplicationRecord.platform,
                func.count(ApplicationRecord.id).label("applied_count"),
            )
            .filter(ApplicationRecord.user_id == current_user.id)
            .group_by(ApplicationRecord.platform)
        )
    ).all()

    platform_performance = []
    for plat_name, applied in plat_perf_rows:
        interviews = (
            await db.execute(
                select(func.count(ApplicationRecord.id)).filter(
                    ApplicationRecord.user_id == current_user.id,
                    ApplicationRecord.platform == plat_name,
                    ApplicationRecord.status.in_(["INTERVIEW", "SCREENING", "OFFER"]),
                )
            )
        ).scalar() or 0
        rate = f"{round((interviews / applied) * 100, 1)}%" if applied > 0 else "0%"
        platform_performance.append({
            "platform": plat_name,
            "applied": applied,
            "interviews": interviews,
            "success_rate": rate,
        })

    return {
        "metrics": {
            "total_jobs": total_jobs,
            "total_applications": total_applications,
            "interviews_count": interviews_count,
            "interview_rate": interview_rate,
            "avg_match_score": avg_match_score,
            "active_platforms": active_platforms,
        },
        "pipeline_stages": pipeline_stages,
        "platform_performance": platform_performance,
    }
