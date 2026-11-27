from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from backend.app.agents.interview_agent import interview_agent
from backend.app.core.auth import get_current_user
from backend.app.core.database import get_db
from backend.app.core.entitlements import resolve_user_entitlements, user_has_feature
from backend.app.models.interview import InterviewPrep
from backend.app.models.job import JobListing
from backend.app.models.profile import CandidateProfile
from backend.app.models.saas import User

router = APIRouter()


@router.get("/{job_id}")
async def get_interview_prep(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    entitlements = await resolve_user_entitlements(db, current_user)
    if not user_has_feature(entitlements, "ai_interview_prep", default=True):
        raise HTTPException(status_code=403, detail="AI Interview Prep is disabled for your account.")

    job = (await db.execute(select(JobListing).filter(JobListing.id == job_id))).scalars().first()
    profile = (
        await db.execute(select(CandidateProfile).filter(CandidateProfile.user_id == current_user.id))
    ).scalars().first()

    job_dict = {k: v for k, v in job.__dict__.items() if not k.startswith("_")} if job else {"title": "Target Role", "company": "Company"}
    profile_dict = {k: v for k, v in profile.__dict__.items() if not k.startswith("_")} if profile else {}

    prep_data = await interview_agent.prepare_interview_dossier(job_dict, profile_dict)

    if job:
        db.add(
            InterviewPrep(
                user_id=current_user.id,
                job_id=job.id,
                company=job.company,
                role_title=job.title,
                company_overview=prep_data.get("company_overview"),
                star_stories=prep_data.get("star_stories") or [],
                technical_questions=prep_data.get("technical_questions") or [],
                system_design_topics=prep_data.get("system_design_topics") or [],
                questions_to_ask_interviewer=prep_data.get("questions_to_ask_interviewer") or [],
            )
        )
        await db.commit()

    return prep_data
