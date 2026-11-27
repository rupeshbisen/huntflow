import uuid
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.sql import func
from backend.app.core.database import Base


class SubscriptionPlan(Base):
    __tablename__ = "subscription_plans"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    plan_key = Column(String(40), unique=True, nullable=False, index=True)  # free, pro, enterprise
    name = Column(String(80), nullable=False)
    tier_level = Column(Integer, nullable=False, default=1)
    max_connected_portals = Column(Integer, nullable=False, default=2)
    max_daily_applications = Column(Integer, nullable=False, default=5)
    daemon_interval_hours = Column(Integer, nullable=False, default=12)
    auto_apply_enabled = Column(Boolean, nullable=False, default=False)
    portal_sync_enabled = Column(Boolean, nullable=False, default=False)
    monthly_price_cents = Column(Integer, nullable=False, default=0)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String(150), unique=True, nullable=False, index=True)
    password_hash = Column(Text, nullable=True)
    auth_provider = Column(String(30), nullable=False, default="local")
    oauth_subject_id = Column(String(255), nullable=True)
    role = Column(String(20), nullable=False, default="user")  # user | admin
    plan_id = Column(String(36), ForeignKey("subscription_plans.id"), nullable=False, index=True)
    extension_token = Column(String(128), unique=True, nullable=True, index=True)
    email_verified = Column(Boolean, nullable=False, default=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())


class OtpVerification(Base):
    __tablename__ = "otp_verifications"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    email = Column(String(150), nullable=False, index=True)
    purpose = Column(String(30), nullable=False, default="register")
    otp_hash = Column(String(128), nullable=False)
    attempts = Column(Integer, nullable=False, default=0)
    max_attempts = Column(Integer, nullable=False, default=5)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    consumed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class PortalCatalog(Base):
    __tablename__ = "portal_catalog"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    platform_key = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    auth_type = Column(String(40), nullable=False, default="session_cookie")  # public_ats, session_cookie, api_key
    domains = Column(JSON, default=list)
    auth_cookie_names = Column(JSON, default=list)
    login_url = Column(Text, nullable=True)
    api_base_url = Column(Text, nullable=True)
    min_tier_level = Column(Integer, nullable=False, default=1)
    feature_flag_key = Column(String(80), nullable=True)
    supports_scraping = Column(Boolean, nullable=False, default=True)
    supports_auto_apply = Column(Boolean, nullable=False, default=False)
    supports_profile_sync = Column(Boolean, nullable=False, default=False)
    is_enabled = Column(Boolean, nullable=False, default=True)
    sort_order = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())


class PlanPortalAccess(Base):
    __tablename__ = "plan_portal_access"
    __table_args__ = (UniqueConstraint("plan_id", "portal_id", name="uq_plan_portal_access"),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    plan_id = Column(String(36), ForeignKey("subscription_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    portal_id = Column(String(36), ForeignKey("portal_catalog.id", ondelete="CASCADE"), nullable=False, index=True)
    can_scrape = Column(Boolean, nullable=False, default=True)
    can_auto_apply = Column(Boolean, nullable=False, default=False)
    can_sync_profile = Column(Boolean, nullable=False, default=False)


class FeatureFlag(Base):
    __tablename__ = "feature_flags"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    flag_key = Column(String(80), unique=True, nullable=False, index=True)
    description = Column(Text, nullable=True)
    default_enabled = Column(Boolean, nullable=False, default=False)
    min_tier_level = Column(Integer, nullable=False, default=1)
    rollout_percentage = Column(Integer, nullable=False, default=100)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())


class UserFeatureOverride(Base):
    __tablename__ = "user_feature_overrides"
    __table_args__ = (UniqueConstraint("user_id", "flag_key", name="uq_user_feature_override"),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    flag_key = Column(String(80), ForeignKey("feature_flags.flag_key", ondelete="CASCADE"), nullable=False, index=True)
    is_enabled = Column(Boolean, nullable=False)
    reason = Column(String(255), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class UserPlatformConnection(Base):
    __tablename__ = "user_platform_connections"
    __table_args__ = (UniqueConstraint("user_id", "portal_id", name="uq_user_portal_conn"),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    portal_id = Column(String(36), ForeignKey("portal_catalog.id", ondelete="CASCADE"), nullable=False, index=True)
    is_connected = Column(Boolean, nullable=False, default=False)
    session_state_path = Column(String(255), nullable=True)
    encrypted_credentials = Column(Text, nullable=True)
    session_metadata = Column(JSON, default=dict)
    profile_sync_status = Column(String(50), default="pending")
    last_profile_synced_at = Column(DateTime(timezone=True), nullable=True)
    last_verified_at = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())


class PortalSyncLog(Base):
    __tablename__ = "portal_sync_logs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    portal_id = Column(String(36), ForeignKey("portal_catalog.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(30), nullable=False)  # SUCCESS, PARTIAL, AUTH_REQUIRED, BLOCKED, FAILED
    fields_synced = Column(JSON, default=list)
    fields_skipped = Column(JSON, default=list)
    message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class UserJobMatch(Base):
    __tablename__ = "user_job_matches"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_user_job_match"),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id = Column(String(36), ForeignKey("job_listings.id", ondelete="CASCADE"), nullable=False, index=True)
    match_score = Column(Float, nullable=False, default=0.0)
    match_reason = Column(Text, nullable=True)
    status = Column(String(40), nullable=False, default="DISCOVERED", index=True)
    discovered_via = Column(String(40), nullable=False, default="daemon")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())


class ScrapeRun(Base):
    __tablename__ = "scrape_runs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    trigger_source = Column(String(40), nullable=False)
    keywords_used = Column(JSON, default=list)
    portals_queried = Column(JSON, default=list)
    fetched_count = Column(Integer, nullable=False, default=0)
    matched_count = Column(Integer, nullable=False, default=0)
    applied_count = Column(Integer, nullable=False, default=0)
    status = Column(String(30), nullable=False, default="COMPLETED")
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), server_default=func.now())
    finished_at = Column(DateTime(timezone=True), nullable=True)
