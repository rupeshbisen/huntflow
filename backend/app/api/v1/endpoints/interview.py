from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from backend.app.core.database import get_db
from backend.app.models.job import JobListing
from backend.app.models.profile import CandidateProfile
from backend.app.agents.interview_agent import interview_agent

router = APIRouter()

@router.get("/{job_id}")
async def get_interview_prep(job_id: str, db: AsyncSession = Depends(get_db)):
    job_res = await db.execute(select(JobListing).filter(JobListing.id == job_id))
    job = job_res.scalars().first()
    
    prof_res = await db.execute(select(CandidateProfile).limit(1))
    profile = prof_res.scalars().first()

    job_dict = job.__dict__ if job else {"title": "Software Engineer", "company": "Target Company"}
    profile_dict = profile.__dict__ if profile else {}

    prep_data = await interview_agent.prepare_interview_dossier(job_dict, profile_dict)
    return prep_data
