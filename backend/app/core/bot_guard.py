import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Optional

import httpx
from fastapi import HTTPException, Request, status

from backend.app.core.config import settings

# Common temporary / throwaway email domains used by automated signups
DISPOSABLE_EMAIL_DOMAINS = {
    "10minutemail.com",
    "10minutemail.net",
    "guerrillamail.com",
    "guerrillamail.info",
    "mailinator.com",
    "maildrop.cc",
    "tempmail.com",
    "temp-mail.org",
    "yopmail.com",
    "yopmail.fr",
    "throwawaymail.com",
    "trashmail.com",
    "getnada.com",
    "dispostable.com",
    "fakeinbox.com",
    "mohmal.com",
    "sharklasers.com",
}

_rate_buckets: Dict[str, Deque[float]] = defaultdict(deque)


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def check_rate_limit(bucket: str, key: str, limit: int, window_seconds: int) -> None:
    """Enforce sliding-window rate limit per IP/email key."""
    now = time.time()
    cutoff = now - window_seconds
    q = _rate_buckets[f"{bucket}:{key}"]
    while q and q[0] < cutoff:
        q.popleft()
    if len(q) >= limit:
        retry_after = max(1, int(q[0] + window_seconds - now))
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many attempts. Please try again in {retry_after}s.",
        )
    q.append(now)


def is_disposable_email(email: str) -> bool:
    if "@" not in email:
        return False
    domain = email.rsplit("@", 1)[1].strip().lower()
    return domain in DISPOSABLE_EMAIL_DOMAINS


def generate_otp_code(length: int = 6) -> str:
    upper = 10**length
    return f"{secrets.randbelow(upper):0{length}d}"


def hash_otp_code(email: str, otp_code: str) -> str:
    msg = f"{email.strip().lower()}:{otp_code.strip()}".encode("utf-8")
    return hmac.new(settings.SECRET_KEY.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def verify_otp_hash(email: str, otp_code: str, expected_hash: str) -> bool:
    candidate = hash_otp_code(email, otp_code)
    return hmac.compare_digest(candidate, expected_hash)


async def verify_turnstile_token(token: Optional[str], remote_ip: str) -> None:
    """
    Verify Cloudflare Turnstile challenge token if TURNSTILE_SECRET_KEY is configured.
    Passes transparently when Turnstile is not configured.
    """
    if not settings.TURNSTILE_SECRET_KEY:
        return
    if not token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Human verification (Turnstile) is required.",
        )

    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            res = await client.post(
                "https://challenges.cloudflare.com/turnstile/v0/siteverify",
                data={
                    "secret": settings.TURNSTILE_SECRET_KEY,
                    "response": token,
                    "remoteip": remote_ip,
                },
            )
            data = res.json()
            if not data.get("success"):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Human verification failed. Please retry the challenge.",
                )
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not verify anti-bot challenge right now.",
        )
