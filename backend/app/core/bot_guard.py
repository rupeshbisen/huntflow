import hashlib
import hmac
import math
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


def format_retry_duration(seconds: int) -> str:
    """Format a retry countdown into concise human-readable text (e.g. '2m 15s' or '45s')."""
    secs = max(1, int(seconds))
    if secs < 60:
        return f"{secs}s"
    if secs < 3600:
        mins, rem = divmod(secs, 60)
        return f"{mins}m" if rem == 0 else f"{mins}m {rem}s"
    hours, rem = divmod(secs, 3600)
    mins = rem // 60
    return f"{hours}h" if mins == 0 else f"{hours}h {mins}m"


class RateLimitExceeded(Exception):
    """Structured HTTP 429 exception carrying exact retry countdown metadata."""

    def __init__(self, retry_after: int, limit: int, window_seconds: int, scope: str = "rate_limit"):
        self.retry_after = max(1, int(retry_after))
        self.limit = limit
        self.window_seconds = window_seconds
        self.scope = scope
        self.detail = f"Too many attempts. Please try again in {format_retry_duration(self.retry_after)}."
        super().__init__(self.detail)


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip.strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def _prune_bucket(bucket_key: str, now: float, window_seconds: int) -> Optional[Deque[float]]:
    q = _rate_buckets.get(bucket_key)
    if not q:
        return None
    cutoff = now - window_seconds
    while q and q[0] <= cutoff:
        q.popleft()
    if not q:
        _rate_buckets.pop(bucket_key, None)
        return None
    return q


def ensure_rate_limit_available(
    bucket: str,
    key: str,
    limit: int,
    window_seconds: int,
    scope: str = "",
) -> None:
    """Verify bucket has capacity without recording an attempt yet."""
    now = time.time()
    bucket_key = f"{bucket}:{key}"
    q = _prune_bucket(bucket_key, now, window_seconds)
    if q and len(q) >= limit:
        retry_after = max(1, math.ceil(q[0] + window_seconds - now))
        raise RateLimitExceeded(
            retry_after=retry_after,
            limit=limit,
            window_seconds=window_seconds,
            scope=scope or bucket,
        )


def record_rate_limit_hit(bucket: str, key: str, window_seconds: int) -> None:
    """Record one attempt in the sliding-window rate-limit bucket."""
    now = time.time()
    bucket_key = f"{bucket}:{key}"
    _prune_bucket(bucket_key, now, window_seconds)
    _rate_buckets[bucket_key].append(now)


def reset_rate_limit(bucket: str, key: str) -> None:
    """Clear a rate-limit bucket after a successful verification or sign-in."""
    _rate_buckets.pop(f"{bucket}:{key}", None)


def check_rate_limit(
    bucket: str,
    key: str,
    limit: int,
    window_seconds: int,
    scope: str = "",
) -> None:
    """Enforce sliding-window rate limit per IP/email key and record attempt."""
    ensure_rate_limit_available(bucket, key, limit, window_seconds, scope=scope)
    record_rate_limit_hit(bucket, key, window_seconds)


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
