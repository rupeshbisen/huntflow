import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from backend.app.core.config import settings
from backend.app.core.database import engine
from backend.app.core.migrations import run_saas_migrations_and_seed
from backend.app.models import Base
from backend.app.api.v1.api import api_router
from backend.app.api.compat import compat_router
from backend.app.scheduler.autonomous_daemon import autonomous_daemon

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Ensure database extensions, schema tables, SaaS migrations, and seed data exist
    try:
        async with engine.begin() as conn:
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
            await conn.execute(text('CREATE EXTENSION IF NOT EXISTS "uuid-ossp";'))
            await conn.run_sync(Base.metadata.create_all)
        await run_saas_migrations_and_seed()
        print("[Database Startup]: All SaaS tables, migrations, plans, portals & feature flags verified.")
    except Exception as e:
        print(f"[Database Startup Notice]: {e}")

    # Launch 24/7 autonomous cloud hunting daemon
    if settings.CLOUD_AUTONOMOUS_MODE:
        autonomous_daemon.start()

    yield

    # Shutdown: Graceful cleanup
    autonomous_daemon.stop()

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Enterprise Autonomous Job Hunter & Multi-Platform Auto-Apply Engine",
    lifespan=lifespan
)

# CORS setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API Router and Legacy compatibility routes
app.include_router(compat_router, prefix="/api")
app.include_router(api_router, prefix=settings.API_V1_STR)
app.include_router(api_router, prefix="/api")

# Ensure upload directory exists
os.makedirs("uploads", exist_ok=True)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "database": "postgresql+pgvector"
    }
