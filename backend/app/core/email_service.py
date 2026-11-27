import html
from typing import Any, Dict
import httpx
from fastapi import HTTPException, status

from backend.app.core.config import settings


async def send_otp_email(email: str, otp_code: str, full_name: str = "") -> Dict[str, Any]:
    """
    Deliver a 6-digit verification OTP via the Resend API (`https://api.resend.com/emails`).
    When RESEND_API_KEY is unset in APP_ENV=development, logs to backend console cleanly
    without exposing the OTP in HTTP responses.
    """
    api_key = (settings.RESEND_API_KEY or "").strip()
    recipient_name = html.escape(full_name.strip() or "there")
    ttl_min = settings.OTP_EXPIRE_MINUTES

    if not api_key:
        if settings.APP_ENV.lower() == "development":
            print(f"[DEV OTP] Email={email} Code={otp_code} (expires in {ttl_min}m; set RESEND_API_KEY to email via Resend)")
            return {"delivered": False, "channel": "dev_console"}
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Email OTP delivery is not configured (RESEND_API_KEY missing).",
        )

    html_body = f"""
    <div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background:#090a0f; color:#f4f4f7; padding:32px; border-radius:16px; max-width:520px; margin:auto;">
      <h2 style="margin:0 0 12px; color:#f2b48d;">HuntFlow Verification Code</h2>
      <p style="margin:0 0 18px; color:#b8bccd; line-height:1.6;">
        Hi {recipient_name}, enter the 6-digit verification code below to activate your HuntFlow workspace:
      </p>
      <div style="background:#141722; border:1px solid #292e40; border-radius:12px; padding:18px; text-align:center; letter-spacing:8px; font-size:28px; font-weight:700; color:#ffffff; font-family:monospace;">
        {otp_code}
      </div>
      <p style="margin:18px 0 0; font-size:12px; color:#8a8fa6;">
        This code expires in {ttl_min} minutes and allows at most 5 verification attempts. If you didn&apos;t request this, ignore this email.
      </p>
    </div>
    """

    payload = {
        "from": settings.RESEND_FROM_EMAIL,
        "to": [email],
        "subject": f"Your HuntFlow verification code: {otp_code}",
        "text": f"Hi {full_name or 'there'}, your HuntFlow verification code is {otp_code}. It expires in {ttl_min} minutes.",
        "html": html_body,
    }

    async with httpx.AsyncClient(timeout=10.0) as client:
        res = await client.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
        )

    if res.status_code >= 400:
        detail = "Resend email delivery failed."
        try:
            err_json = res.json()
            detail = err_json.get("message") or detail
        except Exception:
            pass
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=detail)

    data = res.json()
    return {"delivered": True, "channel": "resend", "message_id": data.get("id")}
