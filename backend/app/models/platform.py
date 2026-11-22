from sqlalchemy import Column, String, Boolean, JSON, DateTime, Text
from sqlalchemy.sql import func
from backend.app.core.database import Base
import uuid

class PlatformConnection(Base):
    __tablename__ = "platform_connections"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    platform_key = Column(String(50), unique=True, nullable=False, index=True) # linkedin, naukri, workindia, greenhouse, lever, indeed
    name = Column(String(100), nullable=False)
    is_connected = Column(Boolean, default=False)
    auth_type = Column(String(50), default="session_cookie") # session_cookie, credentials, api_key
    
    # Encrypted session / credentials store
    session_data = Column(JSON, default=dict) # Cookies, storage state, bearer tokens
    credentials = Column(JSON, default=dict)  # Optional encrypted username/password
    
    # Sync status
    profile_sync_status = Column(String(50), default="pending") # pending, synced, error
    last_synced_at = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(Text, nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())
