from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.sql import func
from backend.app.core.database import get_db
from backend.app.models.job import JobListing
from backend.app.models.application import ApplicationRecord
from backend.app.models.platform import PlatformConnection

router = APIRouter()

@router.get("/overview")
async def get_analytics_overview(db: AsyncSession = Depends(get_db)):
    # 1. Total Ingested Jobs
    job_count_res = await db.execute(select(func.count(JobListing.id)))
    total_jobs = job_count_res.scalar() or 0

    # 2. Total Applications Submitted
    app_count_res = await db.execute(select(func.count(ApplicationRecord.id)))
    total_applications = app_count_res.scalar() or 0

    # 3. Interviews / In-Review Bids
    interviews_res = await db.execute(
        select(func.count(ApplicationRecord.id)).filter(
            ApplicationRecord.status.in_(["INTERVIEW", "SCREENING", "OFFER"])
        )
    )
    interviews_count = interviews_res.scalar() or 0

    # 4. Average Semantic Fit Score
    avg_score_res = await db.execute(select(func.avg(JobListing.match_score)))
    avg_score_raw = avg_score_res.scalar()
    avg_match_score = f"{round(float(avg_score_raw), 1)}%" if avg_score_raw else "0%"

    # 5. Active Platforms Count
    active_plat_res = await db.execute(
        select(func.count(PlatformConnection.id)).filter(PlatformConnection.is_connected == True)
    )
    active_platforms = active_plat_res.scalar() or 0

    interview_rate = (
        f"{round((interviews_count / total_applications) * 100, 1)}%"
        if total_applications > 0
        else "0%"
    )

    # 6. Dynamic Pipeline Stages
    stages = [
        {"stage": "Discovered", "status": "DISCOVERED", "color": "#0284c7"},
        {"stage": "Tailored & Pre-filled", "status": "TAILORED", "color": "#8b5cf6"},
        {"stage": "Submitted", "status": "APPLIED", "color": "#10b981"},
        {"stage": "Screening Round", "status": "SCREENING", "color": "#f59e0b"},
        {"stage": "Technical Interview", "status": "INTERVIEW", "color": "#ec4899"},
        {"stage": "Offer", "status": "OFFER", "color": "#14b8a6"}
    ]

    pipeline_stages = []
    for s in stages:
        if s["status"] == "DISCOVERED":
            count = total_jobs
        else:
            cnt_res = await db.execute(
                select(func.count(ApplicationRecord.id)).filter(ApplicationRecord.status == s["status"])
            )
            count = cnt_res.scalar() or 0
        pipeline_stages.append({"stage": s["stage"], "count": count, "color": s["color"]})

    # 7. Real Platform Performance
    plat_perf_res = await db.execute(
        select(
            ApplicationRecord.platform,
            func.count(ApplicationRecord.id).label("applied_count")
        ).group_by(ApplicationRecord.platform)
    )
    platform_rows = plat_perf_res.all()

    platform_performance = []
    for row in platform_rows:
        plat_name = row[0]
        applied = row[1]
        intr_res = await db.execute(
            select(func.count(ApplicationRecord.id)).filter(
                ApplicationRecord.platform == plat_name,
                ApplicationRecord.status.in_(["INTERVIEW", "SCREENING", "OFFER"])
            )
        )
        interviews = intr_res.scalar() or 0
        rate = f"{round((interviews / applied) * 100, 1)}%" if applied > 0 else "0%"
        platform_performance.append({
            "platform": plat_name,
            "applied": applied,
            "interviews": interviews,
            "success_rate": rate
        })

    return {
        "metrics": {
            "total_jobs": total_jobs,
            "total_applications": total_applications,
            "interviews_count": interviews_count,
            "interview_rate": interview_rate,
            "avg_match_score": avg_match_score,
            "active_platforms": active_platforms
        },
        "pipeline_stages": pipeline_stages,
        "platform_performance": platform_performance
    }
