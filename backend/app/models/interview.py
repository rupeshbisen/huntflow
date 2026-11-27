from sqlalchemy import Column, String, Text, JSON, DateTime, ForeignKey
from sqlalchemy.sql import func
from backend.app.core.database import Base
import uuid

class InterviewPrep(Base):
    __tablename__ = "interview_preps"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    job_id = Column(String(36), ForeignKey("job_listings.id", ondelete="SET NULL"), nullable=True, index=True)
    company = Column(String(150), nullable=False, index=True)
    role_title = Column(String(200), nullable=False)
    
    company_overview = Column(Text, nullable=True)
    star_stories = Column(JSON, default=list) # Behavioral questions mapped to candidate STAR stories
    technical_questions = Column(JSON, default=list) # Anticipated technical questions & talking points
    system_design_topics = Column(JSON, default=list)
    questions_to_ask_interviewer = Column(JSON, default=list)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())
