from sqlalchemy import Column, String, Integer, Text, Boolean, JSON, DateTime
from sqlalchemy.sql import func
from pgvector.sqlalchemy import Vector
from backend.app.core.database import Base
from backend.app.core.config import settings
import uuid

class CandidateProfile(Base):
    __tablename__ = "candidate_profiles"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    full_name = Column(String(120), nullable=False)
    email = Column(String(150), nullable=False, unique=True, index=True)
    phone = Column(String(50), nullable=True)
    location = Column(String(100), nullable=True)
    headline = Column(String(200), nullable=True)
    summary = Column(Text, nullable=True)
    
    # Portfolio & Socials
    linkedin_url = Column(String(255), nullable=True)
    github_url = Column(String(255), nullable=True)
    portfolio_url = Column(String(255), nullable=True)
    
    # Structured Attributes stored as JSON
    skills = Column(JSON, default=list) # List of {"name": "Python", "category": "Languages", "years": 5}
    experience = Column(JSON, default=list) # List of {"company": "...", "role": "...", "bullets": [...], "dates": "..."}
    education = Column(JSON, default=list) # List of {"school": "...", "degree": "...", "year": "..."}
    projects = Column(JSON, default=list) # Quantified project accomplishments
    
    # Candidate Preferences & Directives
    target_roles = Column(JSON, default=list) # ["Senior Full Stack Engineer", "Python Backend Lead"]
    min_salary = Column(Integer, default=120000)
    target_salary = Column(Integer, default=150000)
    salary_currency = Column(String(10), default="USD")
    workplace_preference = Column(String(50), default="Remote") # Remote, Hybrid, On-site
    authorized_to_work = Column(Boolean, default=True)
    requires_sponsorship = Column(Boolean, default=False)
    notice_period = Column(String(50), default="Immediate / 2 Weeks")
    
    # AI Vector Representation (for semantic similarity matching against job requisitions)
    embedding = Column(Vector(settings.EMBEDDING_DIM), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())
