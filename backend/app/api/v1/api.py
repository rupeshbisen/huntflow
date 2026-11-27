from fastapi import APIRouter
from backend.app.api.v1.endpoints import (
    admin,
    analytics,
    apply,
    auth,
    daemon,
    interview,
    jobs,
    profile,
)

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication & SaaS Account"])
api_router.include_router(admin.router, prefix="/admin", tags=["SaaS Admin & Feature Flags"])
api_router.include_router(profile.router, prefix="/profile", tags=["Profile & Sync"])
api_router.include_router(jobs.router, prefix="/jobs", tags=["Jobs & Ranking"])
api_router.include_router(apply.router, prefix="/apply", tags=["Autonomous Auto-Apply"])
api_router.include_router(interview.router, prefix="/interview", tags=["Interview Prep"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["Reporting & Analytics"])
api_router.include_router(daemon.router, prefix="/daemon", tags=["24/7 Cloud Autonomous Daemon"])
