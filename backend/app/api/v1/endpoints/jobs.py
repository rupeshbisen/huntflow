from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from typing import Optional, Dict, Any
from backend.app.core.database import get_db
from backend.app.models.job import JobListing
from backend.app.automation.job_ingestor import job_ingestor

router = APIRouter()

@router.get("")
@router.get("/", include_in_schema=False)
async def list_jobs(
    platform: Optional[str] = None,
    workplace_type: Optional[str] = None,
    min_score: float = Query(0.0, ge=0.0, le=100.0),
    db: AsyncSession = Depends(get_db)
):
    query = select(JobListing)
    if platform and platform != "All":
        query = query.filter(JobListing.platform.ilike(f"%{platform}%"))
    if workplace_type and workplace_type != "All":
        query = query.filter(JobListing.workplace_type == workplace_type)
    if min_score > 0:
        query = query.filter(JobListing.match_score >= min_score)

    query = query.order_by(JobListing.match_score.desc())
    result = await db.execute(query)
    jobs = result.scalars().all()

    # Ingest real live zero-login jobs if database is empty
    if not jobs:
        await job_ingestor.ingest_jobs(db=db, max_new_jobs=15)
        result = await db.execute(query)
        jobs = result.scalars().all()

    return jobs

@router.post("/scrape")
async def trigger_scraper(params: Dict[str, Any], db: AsyncSession = Depends(get_db)):
    """
    Triggers live job search ingestion across zero-login ATS boards (Greenhouse, Lever)
    and public job feeds (Remotive, Arbeitnow), ranking matches via pgvector.
    """
    keyword = params.get("keyword")
    platform = params.get("platform")
    platforms = params.get("platforms")
    if platform and not platforms:
        platforms = [platform]

    stats = await job_ingestor.ingest_jobs(
        db=db,
        keyword=keyword,
        platforms=platforms,
        max_new_jobs=25,
    )

    return {
        "success": True,
        "message": (
            f"Ingested {stats['new_jobs_ingested']} new jobs for '{stats['keyword_used']}' "
            f"(scanned {stats['fetched_total']} live postings)."
        ),
        "jobs_ingested": stats["new_jobs_ingested"],
        "details": stats,
    }
