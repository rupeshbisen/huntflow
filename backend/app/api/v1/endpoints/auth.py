import datetime
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.sql import func

from backend.app.core.auth import get_current_user
from backend.app.core.bot_guard import (
    check_rate_limit,
    ensure_rate_limit_available,
    generate_otp_code,
    get_client_ip,
    hash_otp_code,
    is_disposable_email,
    record_rate_limit_hit,
    reset_rate_limit,
    verify_otp_hash,
    verify_turnstile_token,
)
from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.core.email_service import send_otp_email
from backend.app.core.entitlements import resolve_user_entitlements
from backend.app.core.security import (
    create_access_token,
    generate_extension_token,
    hash_password,
    verify_password,
)
from backend.app.models.profile import CandidateProfile
from backend.app.models.saas import OtpVerification, SubscriptionPlan, User

router = APIRouter()


def _serialize_user(user: User, entitlements: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": user.id,
        "email": user.email,
        "role": user.role,
        "email_verified": bool(user.email_verified),
        "plan": entitlements.get("plan"),
        "flags": entitlements.get("flags"),
        "extension_token": user.extension_token,
        "is_active": user.is_active,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


async def _issue_and_send_otp(
    db: AsyncSession,
    user: User,
    purpose: str = "register",
    full_name: str = "",
) -> Dict[str, Any]:
    now = datetime.datetime.now(datetime.timezone.utc)
    # Invalidate prior unused OTPs for this user & purpose
    prior_res = await db.execute(
        select(OtpVerification).filter(
            OtpVerification.user_id == user.id,
            OtpVerification.purpose == purpose,
            OtpVerification.consumed_at.is_(None),
        )
    )
    for prior in prior_res.scalars().all():
        prior.consumed_at = now

    otp_code = generate_otp_code(6)
    otp_record = OtpVerification(
        user_id=user.id,
        email=user.email,
        purpose=purpose,
        otp_hash=hash_otp_code(user.email, otp_code),
        attempts=0,
        max_attempts=5,
        expires_at=now + datetime.timedelta(minutes=settings.OTP_EXPIRE_MINUTES),
    )
    db.add(otp_record)
    await db.commit()

    delivery = await send_otp_email(email=user.email, otp_code=otp_code, full_name=full_name, purpose=purpose)
    return delivery


@router.get("/config")
async def get_auth_config():
    """Public auth capability metadata for login/register UI."""
    return {
        "resend_configured": bool((settings.RESEND_API_KEY or "").strip()),
        "turnstile_site_key": settings.TURNSTILE_SITE_KEY or None,
        "otp_expire_minutes": settings.OTP_EXPIRE_MINUTES,
    }


@router.post("/register")
async def register(
    payload: Dict[str, Any],
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    client_ip = get_client_ip(request)
    email = str(payload.get("email") or "").strip().lower()
    password = str(payload.get("password") or "")
    full_name = str(payload.get("full_name") or "").strip()
    turnstile_token: Optional[str] = payload.get("turnstile_token")

    check_rate_limit("register_ip", client_ip, limit=15, window_seconds=180, scope="ip")
    if email:
        check_rate_limit("register_email", email, limit=5, window_seconds=180, scope="email")

    await verify_turnstile_token(turnstile_token, client_ip)

    if not email or "@" not in email or "." not in email.split("@", 1)[1]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Valid email address is required.")
    if is_disposable_email(email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Disposable or temporary email domains are not allowed. Use a real email address.",
        )
    if len(password) < 6:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password must be at least 6 characters.")

    existing = (await db.execute(select(User).filter(User.email == email))).scalars().first()
    if existing and existing.email_verified:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")

    if existing and not existing.email_verified:
        # Refresh unverified pending account safely
        existing.password_hash = hash_password(password)
        if not existing.extension_token:
            existing.extension_token = generate_extension_token()
        user = existing
        if full_name:
            prof = (
                await db.execute(select(CandidateProfile).filter(CandidateProfile.user_id == user.id))
            ).scalars().first()
            if prof:
                prof.full_name = full_name
            else:
                db.add(
                    CandidateProfile(
                        user_id=user.id,
                        full_name=full_name,
                        email=email,
                        target_roles=[],
                        skills=[],
                    )
                )
        await db.commit()
    else:
        verified_count = (
            await db.execute(select(func.count(User.id)).filter(User.email_verified == True))
        ).scalar() or 0
        total_count = (await db.execute(select(func.count(User.id)))).scalar() or 0
        is_bootstrap_admin = verified_count == 0 and total_count == 0

        target_plan_key = "enterprise" if is_bootstrap_admin else "free"
        plan = (
            await db.execute(select(SubscriptionPlan).filter(SubscriptionPlan.plan_key == target_plan_key))
        ).scalars().first()
        if not plan:
            plan = (await db.execute(select(SubscriptionPlan).limit(1))).scalars().first()
        if not plan:
            raise HTTPException(status_code=500, detail="Subscription plans not seeded.")

        user = User(
            email=email,
            password_hash=hash_password(password),
            auth_provider="local",
            role="admin" if is_bootstrap_admin else "user",
            plan_id=plan.id,
            extension_token=generate_extension_token(),
            email_verified=False,
            is_active=True,
        )
        db.add(user)
        await db.flush()

        if full_name:
            db.add(
                CandidateProfile(
                    user_id=user.id,
                    full_name=full_name,
                    email=email,
                    target_roles=[],
                    skills=[],
                )
            )
        await db.commit()
        await db.refresh(user)

    delivery = await _issue_and_send_otp(db, user, purpose="register", full_name=full_name)
    channel = delivery.get("channel", "resend")
    msg = (
        f"We sent a 6-digit verification code to {email} via Resend."
        if channel == "resend"
        else f"Dev mode (no RESEND_API_KEY configured): check backend logs for the 6-digit OTP for {email}."
    )
    return {
        "requires_verification": True,
        "email": user.email,
        "otp_channel": channel,
        "cooldown_seconds": 30,
        "message": msg,
    }


@router.post("/verify-otp")
async def verify_otp(
    payload: Dict[str, Any],
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    client_ip = get_client_ip(request)
    email = str(payload.get("email") or "").strip().lower()
    otp_code = str(payload.get("otp") or "").strip()

    ensure_rate_limit_available("verify_ip", client_ip, limit=25, window_seconds=180, scope="ip")
    if email:
        ensure_rate_limit_available("verify_email", email, limit=6, window_seconds=180, scope="email")

    def _penalize_verify_failure() -> None:
        record_rate_limit_hit("verify_ip", client_ip, window_seconds=180)
        if email:
            record_rate_limit_hit("verify_email", email, window_seconds=180)

    if not email or len(otp_code) != 6 or not otp_code.isdigit():
        _penalize_verify_failure()
        raise HTTPException(status_code=400, detail="Enter a valid email and 6-digit numeric OTP.")

    user = (await db.execute(select(User).filter(User.email == email))).scalars().first()
    if not user:
        _penalize_verify_failure()
        raise HTTPException(status_code=404, detail="Account not found.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled.")

    otp_row = (
        await db.execute(
            select(OtpVerification)
            .filter(
                OtpVerification.user_id == user.id,
                OtpVerification.purpose == "register",
                OtpVerification.consumed_at.is_(None),
            )
            .order_by(OtpVerification.created_at.desc())
            .limit(1)
        )
    ).scalars().first()

    if not otp_row:
        _penalize_verify_failure()
        raise HTTPException(status_code=400, detail="No active OTP found. Request a new code.")

    now = datetime.datetime.now(datetime.timezone.utc)
    if otp_row.expires_at < now:
        _penalize_verify_failure()
        raise HTTPException(status_code=400, detail="OTP has expired. Request a new code.")

    if otp_row.attempts >= otp_row.max_attempts:
        _penalize_verify_failure()
        raise HTTPException(status_code=429, detail="Maximum OTP attempts exceeded. Request a new code.")

    if not verify_otp_hash(email, otp_code, otp_row.otp_hash):
        otp_row.attempts += 1
        await db.commit()
        _penalize_verify_failure()
        remaining = max(0, otp_row.max_attempts - otp_row.attempts)
        raise HTTPException(
            status_code=400,
            detail=f"Invalid verification code. {remaining} attempt(s) remaining.",
        )

    otp_row.consumed_at = now
    user.email_verified = True
    if not user.extension_token:
        user.extension_token = generate_extension_token()
    await db.commit()
    await db.refresh(user)

    reset_rate_limit("verify_email", email)
    reset_rate_limit("register_email", email)
    reset_rate_limit("resend_email", email)

    entitlements = await resolve_user_entitlements(db, user)
    token = create_access_token(user_id=user.id, email=user.email, role=user.role)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _serialize_user(user, entitlements),
    }


@router.post("/resend-otp")
async def resend_otp(
    payload: Dict[str, Any],
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    client_ip = get_client_ip(request)
    email = str(payload.get("email") or "").strip().lower()
    turnstile_token: Optional[str] = payload.get("turnstile_token")

    check_rate_limit("resend_ip", client_ip, limit=10, window_seconds=120, scope="ip")
    if email:
        check_rate_limit("resend_email", email, limit=3, window_seconds=120, scope="email")

    await verify_turnstile_token(turnstile_token, client_ip)

    if not email:
        raise HTTPException(status_code=400, detail="Email is required.")

    user = (await db.execute(select(User).filter(User.email == email))).scalars().first()
    if not user:
        raise HTTPException(status_code=404, detail="No pending account found for this email.")
    if user.email_verified:
        return {"success": True, "already_verified": True, "message": "Email is already verified. You can sign in."}

    prof = (
        await db.execute(select(CandidateProfile).filter(CandidateProfile.user_id == user.id))
    ).scalars().first()
    delivery = await _issue_and_send_otp(
        db,
        user,
        purpose="register",
        full_name=prof.full_name if prof else "",
    )
    channel = delivery.get("channel", "resend")
    return {
        "success": True,
        "otp_channel": channel,
        "cooldown_seconds": 30,
        "message": (
            f"Sent a fresh 6-digit OTP to {email} via Resend."
            if channel == "resend"
            else f"Dev mode (no RESEND_API_KEY configured): check backend logs for fresh OTP for {email}."
        ),
    }


@router.post("/login")
async def login(
    payload: Dict[str, Any],
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    client_ip = get_client_ip(request)
    email = str(payload.get("email") or "").strip().lower()
    password = str(payload.get("password") or "")

    ensure_rate_limit_available("login_ip", client_ip, limit=30, window_seconds=180, scope="ip")
    if email:
        ensure_rate_limit_available("login_email", email, limit=6, window_seconds=180, scope="email")

    res = await db.execute(select(User).filter(User.email == email))
    user = res.scalars().first()
    if not user or not verify_password(password, user.password_hash):
        record_rate_limit_hit("login_ip", client_ip, window_seconds=180)
        if email:
            record_rate_limit_hit("login_email", email, window_seconds=180)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled.")

    if not user.email_verified:
        check_rate_limit("resend_email", email, limit=3, window_seconds=120, scope="email")
        prof = (
            await db.execute(select(CandidateProfile).filter(CandidateProfile.user_id == user.id))
        ).scalars().first()
        delivery = await _issue_and_send_otp(
            db,
            user,
            purpose="register",
            full_name=prof.full_name if prof else "",
        )
        channel = delivery.get("channel", "resend")
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={
                "detail": "Email not verified yet. Enter the 6-digit OTP sent to your email.",
                "requires_verification": True,
                "email": user.email,
                "otp_channel": channel,
                "cooldown_seconds": 30,
            },
        )

    reset_rate_limit("login_email", email)

    if not user.extension_token:
        user.extension_token = generate_extension_token()
        await db.commit()
        await db.refresh(user)

    entitlements = await resolve_user_entitlements(db, user)
    token = create_access_token(user_id=user.id, email=user.email, role=user.role)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _serialize_user(user, entitlements),
    }


@router.post("/forgot-password")
async def forgot_password(
    payload: Dict[str, Any],
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Send a 6-digit password-reset OTP to the user's email without leaking account existence."""
    client_ip = get_client_ip(request)
    email = str(payload.get("email") or "").strip().lower()
    turnstile_token: Optional[str] = payload.get("turnstile_token")

    check_rate_limit("forgot_ip", client_ip, limit=10, window_seconds=180, scope="ip")
    if email:
        check_rate_limit("forgot_email", email, limit=3, window_seconds=120, scope="email")

    await verify_turnstile_token(turnstile_token, client_ip)

    if not email or "@" not in email or "." not in email.split("@", 1)[1]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Valid email address is required.")

    user = (await db.execute(select(User).filter(User.email == email))).scalars().first()
    channel = "resend" if (settings.RESEND_API_KEY or "").strip() else "dev_console"
    if user and user.is_active:
        prof = (
            await db.execute(select(CandidateProfile).filter(CandidateProfile.user_id == user.id))
        ).scalars().first()
        delivery = await _issue_and_send_otp(
            db,
            user,
            purpose="password_reset",
            full_name=prof.full_name if prof else "",
        )
        channel = delivery.get("channel", channel)

    msg = (
        f"If an account exists for {email}, we sent a 6-digit password reset code via Resend."
        if channel == "resend"
        else f"If an account exists for {email}, check backend logs in dev mode (no RESEND_API_KEY configured) for the 6-digit reset OTP."
    )
    return {
        "success": True,
        "email": email,
        "otp_channel": channel,
        "cooldown_seconds": 30,
        "message": msg,
    }


@router.post("/reset-password")
async def reset_password(
    payload: Dict[str, Any],
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Verify the 6-digit reset OTP, set a new password, and issue a fresh JWT session."""
    client_ip = get_client_ip(request)
    email = str(payload.get("email") or "").strip().lower()
    otp_code = str(payload.get("otp") or "").strip()
    new_password = str(payload.get("new_password") or "")

    ensure_rate_limit_available("reset_ip", client_ip, limit=25, window_seconds=180, scope="ip")
    if email:
        ensure_rate_limit_available("reset_email", email, limit=6, window_seconds=180, scope="email")

    def _penalize_reset_failure() -> None:
        record_rate_limit_hit("reset_ip", client_ip, window_seconds=180)
        if email:
            record_rate_limit_hit("reset_email", email, window_seconds=180)

    if len(new_password) < 6:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="New password must be at least 6 characters.")

    if not email or len(otp_code) != 6 or not otp_code.isdigit():
        _penalize_reset_failure()
        raise HTTPException(status_code=400, detail="Enter a valid email and 6-digit numeric reset code.")

    user = (await db.execute(select(User).filter(User.email == email))).scalars().first()
    if not user or not user.is_active:
        _penalize_reset_failure()
        raise HTTPException(status_code=400, detail="Invalid or expired password reset code.")

    otp_row = (
        await db.execute(
            select(OtpVerification)
            .filter(
                OtpVerification.user_id == user.id,
                OtpVerification.purpose == "password_reset",
                OtpVerification.consumed_at.is_(None),
            )
            .order_by(OtpVerification.created_at.desc())
            .limit(1)
        )
    ).scalars().first()

    if not otp_row:
        _penalize_reset_failure()
        raise HTTPException(status_code=400, detail="No active password reset code found. Request a new code.")

    now = datetime.datetime.now(datetime.timezone.utc)
    if otp_row.expires_at < now:
        _penalize_reset_failure()
        raise HTTPException(status_code=400, detail="Reset code has expired. Request a new code.")

    if otp_row.attempts >= otp_row.max_attempts:
        _penalize_reset_failure()
        raise HTTPException(status_code=429, detail="Maximum reset attempts exceeded. Request a new code.")

    if not verify_otp_hash(email, otp_code, otp_row.otp_hash):
        otp_row.attempts += 1
        await db.commit()
        _penalize_reset_failure()
        remaining = max(0, otp_row.max_attempts - otp_row.attempts)
        raise HTTPException(
            status_code=400,
            detail=f"Invalid reset code. {remaining} attempt(s) remaining.",
        )

    otp_row.consumed_at = now
    user.password_hash = hash_password(new_password)
    user.email_verified = True
    if not user.extension_token:
        user.extension_token = generate_extension_token()
    await db.commit()
    await db.refresh(user)

    for bucket in ("reset_email", "forgot_email", "login_email", "verify_email", "register_email", "resend_email"):
        reset_rate_limit(bucket, email)

    entitlements = await resolve_user_entitlements(db, user)
    token = create_access_token(user_id=user.id, email=user.email, role=user.role)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _serialize_user(user, entitlements),
    }


@router.get("/me")
async def get_me(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    entitlements = await resolve_user_entitlements(db, current_user)
    return {
        "user": _serialize_user(current_user, entitlements),
        "portals": entitlements.get("portals", []),
    }


@router.post("/extension-token/rotate")
async def rotate_extension_token(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    current_user.extension_token = generate_extension_token()
    await db.commit()
    await db.refresh(current_user)
    return {"success": True, "extension_token": current_user.extension_token}
