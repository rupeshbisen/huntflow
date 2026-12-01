from sqlalchemy import Column, String, Integer, Text, Boolean, JSON, DateTime, Float, ForeignKey
from sqlalchemy.sql import func
from pgvector.sqlalchemy import Vector
from backend.app.core.database import Base
from backend.app.core.config import settings
import uuid


class CandidateProfile(Base):
    __tablename__ = "candidate_profiles"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=True, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(150), nullable=False, index=True)
    phone = Column(String(50), nullable=True)
    location = Column(String(100), nullable=True)
    headline = Column(String(200), nullable=True)
    summary = Column(Text, nullable=True)

    # Portfolio & Socials
    linkedin_url = Column(String(255), nullable=True)
    github_url = Column(String(255), nullable=True)
    portfolio_url = Column(String(255), nullable=True)

    # Structured Attributes stored as JSON
    skills = Column(JSON, default=list)
    experience = Column(JSON, default=list)
    education = Column(JSON, default=list)
    projects = Column(JSON, default=list)

    # Candidate Preferences & Directives
    target_roles = Column(JSON, default=list)
    preferred_locations = Column(JSON, default=list)
    excluded_companies = Column(JSON, default=list)
    min_salary = Column(Integer, default=120000)
    target_salary = Column(Integer, default=150000)
    salary_currency = Column(String(10), default="USD")
    workplace_preference = Column(String(50), default="Remote")
    authorized_to_work = Column(Boolean, default=True)
    requires_sponsorship = Column(Boolean, default=False)
    notice_period = Column(String(50), default="Immediate / 2 Weeks")

    # SaaS 24/7 Automation Preferences
    daemon_enabled = Column(Boolean, default=True)
    auto_apply_review_mode = Column(Boolean, default=False)
    min_match_score = Column(Float, default=75.0)
    resume_master_path = Column(String(255), nullable=True)
    # Freshness filter applied at scrape time: "24h" | "3d" | "7d" | "any"
    freshness_preference = Column(String(10), default="3d")

    # AI Vector Representation
    embedding = Column(Vector(settings.EMBEDDING_DIM), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())
