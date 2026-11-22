from fastapi import APIRouter
from backend.app.api.v1.endpoints import profile, jobs, apply, interview, analytics, daemon

api_router = APIRouter()
api_router.include_router(profile.router, prefix="/profile", tags=["Profile & Sync"])
api_router.include_router(jobs.router, prefix="/jobs", tags=["Jobs & Ranking"])
api_router.include_router(apply.router, prefix="/apply", tags=["Autonomous Auto-Apply"])
api_router.include_router(interview.router, prefix="/interview", tags=["Interview Prep"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["Reporting & Analytics"])
api_router.include_router(daemon.router, prefix="/daemon", tags=["24/7 Cloud Autonomous Daemon"])
