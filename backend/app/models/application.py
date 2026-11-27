from sqlalchemy import Column, String, Text, JSON, DateTime, ForeignKey
from sqlalchemy.sql import func
from backend.app.core.database import Base
import uuid

class ApplicationRecord(Base):
    __tablename__ = "application_records"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    job_id = Column(String(36), ForeignKey("job_listings.id"), nullable=False, index=True)
    user_job_match_id = Column(String(36), ForeignKey("user_job_matches.id", ondelete="SET NULL"), nullable=True, index=True)
    platform = Column(String(50), nullable=False)
    
    # State tracking: DISCOVERED -> TAILORED -> APPLIED -> SCREENING -> INTERVIEW -> OFFER -> REJECTED
    status = Column(String(50), default="APPLIED", index=True)
    
    confirmation_token = Column(String(150), nullable=True)
    applied_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Generated Materials snapshot
    custom_resume_path = Column(String(255), nullable=True)
    custom_cover_letter = Column(Text, nullable=True)
    screening_answers = Column(JSON, default=dict) # Questions & answers submitted
    
    # Audit trail & timeline
    timeline = Column(JSON, default=list) # [{"timestamp": "...", "stage": "APPLIED", "notes": "..."}]
    execution_logs = Column(JSON, default=list) # Telemetry log records
    screenshot_url = Column(String(255), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())
