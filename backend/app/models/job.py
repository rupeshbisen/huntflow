from sqlalchemy import Column, String, Integer, Text, JSON, DateTime, Float, ForeignKey
from sqlalchemy.sql import func
from pgvector.sqlalchemy import Vector
from backend.app.core.database import Base
from backend.app.core.config import settings
import uuid

class JobListing(Base):
    __tablename__ = "job_listings"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    portal_id = Column(String(36), ForeignKey("portal_catalog.id", ondelete="SET NULL"), nullable=True, index=True)
    external_id = Column(String(255), nullable=True, index=True)
    platform = Column(String(50), nullable=False, index=True) # Greenhouse, Lever, LinkedIn, Indeed, Naukri, WorkIndia
    
    title = Column(String(200), nullable=False, index=True)
    company = Column(String(150), nullable=False, index=True)
    location = Column(String(150), nullable=True)
    workplace_type = Column(String(50), default="Remote") # Remote, Hybrid, Onsite
    
    apply_url = Column(Text, nullable=False)
    portal_url = Column(Text, nullable=True)
    
    description = Column(Text, nullable=True)
    requirements = Column(JSON, default=list)
    tags = Column(JSON, default=list)
    
    salary_min = Column(Integer, nullable=True)
    salary_max = Column(Integer, nullable=True)
    currency = Column(String(10), default="USD")
    
    # AI Scoring & Semantic Matching
    match_score = Column(Float, default=0.0) # 0.0 - 100.0%
    match_reason = Column(Text, nullable=True)
    embedding = Column(Vector(settings.EMBEDDING_DIM), nullable=True)
    
    # Status
    status = Column(String(50), default="DISCOVERED") # DISCOVERED, SAVED, QUEUED, APPLIED, ARCHIVED

    # Freshness: when the job was originally posted on the portal (None = unknown)
    posted_at = Column(DateTime(timezone=True), nullable=True, index=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())
