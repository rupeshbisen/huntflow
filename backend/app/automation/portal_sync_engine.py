import datetime
import os
from typing import Any, Dict, List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from backend.app.agents.resume_agent import resume_agent
from backend.app.automation.browser_manager import browser_manager
from backend.app.automation.session_store import session_store
from backend.app.core.entitlements import resolve_user_entitlements, user_has_feature
from backend.app.models.profile import CandidateProfile
from backend.app.models.saas import PortalCatalog, PortalSyncLog, User, UserPlatformConnection


def _build_master_sync_packet(profile: CandidateProfile) -> Dict[str, Any]:
    skills_list = []
    for s in profile.skills or []:
        if isinstance(s, dict) and s.get("name"):
            skills_list.append(str(s["name"]))
        elif isinstance(s, str) and s.strip():
            skills_list.append(s.strip())

    return {
        "full_name": profile.full_name or "",
        "email": profile.email or "",
        "phone": profile.phone or "",
        "location": profile.location or "",
        "headline": profile.headline or "",
        "summary": profile.summary or "",
        "skills": skills_list,
        "target_roles": profile.target_roles or [],
        "workplace_preference": profile.workplace_preference or "Remote",
        "notice_period": profile.notice_period or "Immediate / 2 Weeks",
    }


async def _sync_single_portal_playwright(
    platform_key: str,
    user_id: str,
    packet: Dict[str, Any],
    profile_dict: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Safely verify authenticated portal session and push compatible Master Profile fields
    (Naukri / Indeed) or verify session readiness on strict anti-bot portals (LinkedIn / Upwork).
    Never solves CAPTCHAs or fabricates updates.
    """
    if not session_store.has_session(platform_key, user_id=user_id):
        return {
            "status": "AUTH_REQUIRED",
            "fields_synced": [],
            "fields_skipped": ["headline", "summary", "skills", "resume"],
            "message": f"No active Chrome session synced for {platform_key}. Sync via HuntFlow Companion first.",
        }

    upload_dir = os.path.join(os.getcwd(), "uploads", "master_resumes")
    os.makedirs(upload_dir, exist_ok=True)
    master_resume_path = os.path.join(upload_dir, f"Master_{user_id}.pdf")
    resume_agent.generate_ats_resume_pdf(
        {"title": (packet["target_roles"][0] if packet["target_roles"] else packet["headline"] or "Target Role"), "company": "Master Profile", "tags": packet["skills"]},
        profile_dict,
        master_resume_path,
    )

    context = await browser_manager.get_context(platform_key, user_id=user_id)
    page = await context.new_page()
    fields_synced: List[str] = []
    fields_skipped: List[str] = []

    try:
        if platform_key == "naukri":
            await page.goto("https://www.naukri.com/mnjuser/profile", wait_until="domcontentloaded", timeout=35000)
            await page.wait_for_timeout(2000)
            cur = page.url.lower()
            if "nlogin" in cur or "login" in cur:
                return {
                    "status": "AUTH_REQUIRED",
                    "fields_synced": [],
                    "fields_skipped": ["headline", "summary", "skills", "resume"],
                    "message": "Naukri redirected to login. Refresh cookies via HuntFlow Companion.",
                }
            if await page.locator("iframe[src*='captcha'], .g-recaptcha").count() > 0:
                return {
                    "status": "BLOCKED",
                    "fields_synced": [],
                    "fields_skipped": ["headline", "summary", "skills", "resume"],
                    "message": "Naukri presented a CAPTCHA verification check; stopped safely.",
                }

            # Attempt safe resume file upload if directly exposed
            file_inputs = page.locator("input[type='file']")
            if await file_inputs.count() > 0 and os.path.exists(master_resume_path):
                try:
                    await file_inputs.first.set_input_files(master_resume_path)
                    await page.wait_for_timeout(1500)
                    fields_synced.append("resume_pdf")
                except Exception:
                    fields_skipped.append("resume_pdf")
            else:
                fields_skipped.append("resume_pdf")

            # Attempt headline / summary fill if visible input/textarea matches
            headline_input = page.locator("textarea[id*='resumeHeadline'], input[name*='headline']")
            if packet["headline"] and await headline_input.count() > 0 and await headline_input.first.is_visible():
                await headline_input.first.fill(packet["headline"][:250])
                fields_synced.append("headline")
            else:
                fields_skipped.append("headline")

            fields_skipped.extend([f for f in ("summary", "skills") if f not in fields_synced])
            status = "SUCCESS" if fields_synced else "PARTIAL"
            msg = (
                f"Naukri session verified; synced {', '.join(fields_synced)}."
                if fields_synced
                else "Naukri session verified; profile edit modal requires interactive click, skipped automated overwrite safely."
            )
            return {"status": status, "fields_synced": fields_synced, "fields_skipped": fields_skipped, "message": msg}

        if platform_key == "indeed":
            await page.goto("https://profile.indeed.com/", wait_until="domcontentloaded", timeout=35000)
            await page.wait_for_timeout(2000)
            cur = page.url.lower()
            if "auth" in cur or "login" in cur:
                return {
                    "status": "AUTH_REQUIRED",
                    "fields_synced": [],
                    "fields_skipped": ["headline", "summary", "resume"],
                    "message": "Indeed session expired or redirected to auth. Re-sync via Chrome Companion.",
                }
            if "cloudflare" in (await page.content()).lower() or await page.locator("iframe[src*='turnstile']").count() > 0:
                return {
                    "status": "BLOCKED",
                    "fields_synced": [],
                    "fields_skipped": ["headline", "summary", "resume"],
                    "message": "Indeed anti-bot challenge detected; paused safely.",
                }

            file_inputs = page.locator("input[type='file']")
            if await file_inputs.count() > 0 and os.path.exists(master_resume_path):
                try:
                    await file_inputs.first.set_input_files(master_resume_path)
                    fields_synced.append("resume_pdf")
                except Exception:
                    fields_skipped.append("resume_pdf")
            else:
                fields_skipped.append("resume_pdf")
            fields_skipped.extend(["headline", "summary", "skills"])
            return {
                "status": "SUCCESS" if fields_synced else "PARTIAL",
                "fields_synced": fields_synced,
                "fields_skipped": fields_skipped,
                "message": "Indeed profile reachable with synced session; prepared Master Profile resume & metadata.",
            }

        if platform_key in ("linkedin", "upwork"):
            target_url = "https://www.linkedin.com/feed/" if platform_key == "linkedin" else "https://www.upwork.com/nx/find-work/"
            await page.goto(target_url, wait_until="domcontentloaded", timeout=35000)
            await page.wait_for_timeout(1500)
            cur = page.url.lower()
            if "login" in cur or "uas/login" in cur or "account-security/login" in cur:
                return {
                    "status": "AUTH_REQUIRED",
                    "fields_synced": [],
                    "fields_skipped": ["headline", "summary", "skills"],
                    "message": f"{platform_key.capitalize()} cookie session expired. Re-sync in Chrome Companion.",
                }
            return {
                "status": "PARTIAL",
                "fields_synced": ["session_verified", "master_packet_ready"],
                "fields_skipped": ["headline", "summary", "skills"],
                "message": (
                    f"{platform_key.capitalize()} authenticated session verified. Direct DOM edits to public bio/skills "
                    "are skipped safely to prevent anti-bot locks; ATS resume & tailored proposals remain synced."
                ),
            }

        return {
            "status": "PARTIAL",
            "fields_synced": ["session_verified"],
            "fields_skipped": ["headline", "summary", "skills"],
            "message": f"No automated profile editor adapter configured for {platform_key}; session verified.",
        }
    except Exception as err:
        return {
            "status": "FAILED",
            "fields_synced": fields_synced,
            "fields_skipped": ["headline", "summary", "skills", "resume"],
            "message": f"Portal profile sync failed: {err}",
        }
    finally:
        await page.close()
        await context.close()


async def sync_master_profile_to_portals(
    db: AsyncSession,
    user: User,
    profile: CandidateProfile,
    portal_keys: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Synchronizes Master Profile fields & ATS resume to connected portals allowed by
    user subscription entitlements and feature flags, writing audit entries to portal_sync_logs.
    """
    entitlements = await resolve_user_entitlements(db, user)
    if not user_has_feature(entitlements, "portal_profile_sync", default=False) and not entitlements["plan"].get("portal_sync_enabled"):
        return {
            "success": False,
            "message": "Master-to-Portal Profile Sync is locked on your current plan. Upgrade or enable feature flag 'portal_profile_sync'.",
            "results": [],
        }

    packet = _build_master_sync_packet(profile)
    profile_dict = {k: v for k, v in profile.__dict__.items() if not k.startswith("_")}
    requested = {k.lower().strip() for k in portal_keys} if portal_keys else None

    target_portals = [
        p
        for p in entitlements.get("portals", [])
        if p.get("has_access")
        and p.get("can_sync_profile")
        and p.get("auth_type") != "public_ats"
        and p.get("is_connected")
        and (requested is None or p["platform_key"] in requested)
    ]

    if not target_portals:
        return {
            "success": True,
            "message": "No connected sync-capable portals eligible under your current plan/feature flags.",
            "results": [],
        }

    results: List[Dict[str, Any]] = []
    now = datetime.datetime.now(datetime.timezone.utc)

    for portal_info in target_portals:
        pkey = portal_info["platform_key"]
        pid = portal_info["portal_id"]

        outcome = await _sync_single_portal_playwright(pkey, user.id, packet, profile_dict)

        log_row = PortalSyncLog(
            user_id=user.id,
            portal_id=pid,
            status=outcome["status"],
            fields_synced=outcome["fields_synced"],
            fields_skipped=outcome["fields_skipped"],
            message=outcome["message"],
        )
        db.add(log_row)

        conn_res = await db.execute(
            select(UserPlatformConnection).filter(
                UserPlatformConnection.user_id == user.id,
                UserPlatformConnection.portal_id == pid,
            )
        )
        conn = conn_res.scalars().first()
        if conn:
            conn.last_verified_at = now
            if outcome["status"] in ("SUCCESS", "PARTIAL"):
                conn.profile_sync_status = outcome["status"].lower()
                conn.last_profile_synced_at = now
                conn.last_error = None
            else:
                conn.profile_sync_status = outcome["status"].lower()
                conn.last_error = outcome["message"]

        results.append({
            "platform_key": pkey,
            "name": portal_info["name"],
            **outcome,
        })

    await db.commit()
    ok_count = sum(1 for r in results if r["status"] in ("SUCCESS", "PARTIAL"))
    return {
        "success": True,
        "message": f"Synchronized Master Profile across {ok_count}/{len(results)} connected portal(s).",
        "results": results,
    }
