import asyncio
import datetime
from typing import Any, Dict, List, Optional
import httpx
from sqlalchemy.future import select
from sqlalchemy.sql import func

from backend.app.api.v1.endpoints.apply import broadcast_log
from backend.app.automation.auto_apply_orchestrator import auto_apply_orchestrator
from backend.app.automation.job_ingestor import job_ingestor
from backend.app.automation.session_store import session_store
from backend.app.core.config import settings
from backend.app.core.database import AsyncSessionLocal
from backend.app.core.entitlements import get_allowed_scrape_portals, resolve_user_entitlements, user_has_feature
from backend.app.models.application import ApplicationRecord
from backend.app.models.job import JobListing
from backend.app.models.profile import CandidateProfile
from backend.app.models.saas import ScrapeRun, User, UserJobMatch


class AutonomousCloudDaemon:
    """
    Multi-tenant 24/7 Cloud Background Daemon.
    Iterates across active SaaS users with Master Profiles enabled, scrapes portals
    unlocked by each user's subscription tier & feature flags, ranks matches via pgvector,
    and executes gated auto-apply runs per user.
    """

    def __init__(self):
        self.is_running = False
        self.task: Optional[asyncio.Task] = None
        self._cycle_lock = asyncio.Lock()
        self.last_run_time: Optional[datetime.datetime] = None
        self.next_run_time: Optional[datetime.datetime] = None
        self.last_discovered_by_user: Dict[str, List[Dict[str, Any]]] = {}
        self.last_processed_by_user: Dict[str, List[Dict[str, Any]]] = {}
        self.stats: Dict[str, Any] = {
            "total_cycles": 0,
            "jobs_scraped": 0,
            "applications_submitted": 0,
            "last_error": None,
        }

    def start(self):
        if not self.is_running and settings.CLOUD_AUTONOMOUS_MODE:
            self.is_running = True
            self.task = asyncio.create_task(self._daemon_loop())
            print(f"[Cloud Daemon] Started multi-tenant 24/7 hunting loop. Interval: {settings.AUTONOMOUS_INTERVAL_HOURS}h.")

    def stop(self):
        if self.is_running:
            self.is_running = False
            if self.task:
                self.task.cancel()
            print("[Cloud Daemon] Stopped autonomous hunting daemon.")

    def get_status(self, user_id: Optional[str] = None) -> Dict[str, Any]:
        return {
            "enabled": settings.CLOUD_AUTONOMOUS_MODE,
            "is_running": self.is_running,
            "interval_hours": settings.AUTONOMOUS_INTERVAL_HOURS,
            "min_match_score": settings.AUTONOMOUS_MIN_MATCH_SCORE,
            "max_apply_per_cycle": settings.AUTONOMOUS_MAX_APPLY_PER_CYCLE,
            "webhook_configured": bool(settings.NOTIFICATION_WEBHOOK_URL),
            "last_run_time": self.last_run_time.isoformat() if self.last_run_time else None,
            "next_run_time": self.next_run_time.isoformat() if self.next_run_time else None,
            "stats": self.stats,
            "last_discovered_jobs": self.last_discovered_by_user.get(user_id, []) if user_id else [],
            "last_processed_jobs": self.last_processed_by_user.get(user_id, []) if user_id else [],
        }

    async def trigger_cycle_now(
        self,
        target_user_id: Optional[str] = None,
        review_mode: Optional[bool] = None,
    ) -> Dict[str, Any]:
        if self._cycle_lock.locked():
            broadcast_log("WARN", "An autonomous hunting cycle is already running. Please wait.", user_id=target_user_id)
            return {"status": "already_running", "applied_count": 0}
        return await self._run_hunting_cycle(
            trigger_source="on-demand request",
            target_user_id=target_user_id,
            review_mode=review_mode,
        )

    async def _daemon_loop(self):
        await asyncio.sleep(10)
        while self.is_running:
            try:
                await self._run_hunting_cycle(trigger_source="24/7 schedule")
            except asyncio.CancelledError:
                break
            except Exception as err:
                print(f"[Cloud Daemon Error]: {err}")
                self.stats["last_error"] = str(err)

            sleep_seconds = settings.AUTONOMOUS_INTERVAL_HOURS * 3600
            self.next_run_time = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=sleep_seconds)
            await asyncio.sleep(sleep_seconds)

    async def _run_hunting_cycle(
        self,
        trigger_source: str = "schedule",
        target_user_id: Optional[str] = None,
        review_mode: Optional[bool] = None,
    ) -> Dict[str, Any]:
        async with self._cycle_lock:
            self.last_run_time = datetime.datetime.now(datetime.timezone.utc)
            self.next_run_time = self.last_run_time + datetime.timedelta(hours=settings.AUTONOMOUS_INTERVAL_HOURS)

            total_applied = 0
            last_ingest_stats: Dict[str, Any] = {}
            last_processed_jobs: List[Dict[str, Any]] = []
            applied_jobs_summary: List[Dict[str, Any]] = []

            async with AsyncSessionLocal() as db:
                user_query = (
                    select(User, CandidateProfile)
                    .join(CandidateProfile, CandidateProfile.user_id == User.id)
                    .filter(User.is_active == True, User.email_verified == True)
                )
                if target_user_id:
                    user_query = user_query.filter(User.id == target_user_id)
                else:
                    user_query = user_query.filter(CandidateProfile.daemon_enabled == True)

                rows = (await db.execute(user_query)).all()
                if not rows:
                    msg = "No active SaaS user Master Profiles ready for autonomous cycle."
                    broadcast_log("WARN", msg, user_id=target_user_id)
                    return {"status": "skipped", "reason": msg, "applied_count": 0}

                for user, profile in rows:
                    if not (profile.full_name or "").strip() or not (profile.email or "").strip():
                        broadcast_log("WARN", "Skipped cycle: complete your Master Profile Full Name & Email first.", user_id=user.id)
                        continue

                    entitlements = await resolve_user_entitlements(db, user)
                    if not user_has_feature(entitlements, "daemon_24_7", default=True):
                        broadcast_log("INFO", "24/7 daemon paused by feature flag for this account.", user_id=user.id)
                        continue

                    broadcast_log("INFO", f"24/7 Autonomous Hunter started for {profile.full_name} ({trigger_source}).", user_id=user.id)

                    allowed_scrape = get_allowed_scrape_portals(entitlements)
                    run_row = ScrapeRun(
                        user_id=user.id,
                        trigger_source=trigger_source,
                        keywords_used=(profile.target_roles or [])[:3] or ([profile.headline] if profile.headline else []),
                        portals_queried=allowed_scrape,
                        started_at=datetime.datetime.now(datetime.timezone.utc),
                    )
                    db.add(run_row)
                    await db.flush()

                    # Scrape & rank jobs personalized to this user's Master Profile
                    ingest_stats: Dict[str, Any] = {}
                    try:
                        ingest_stats = await job_ingestor.ingest_jobs(
                            db=db,
                            user_id=user.id,
                            platforms=allowed_scrape,
                            max_new_jobs=20,
                            discovered_via="daemon",
                        )
                        new_count = ingest_stats.get("new_jobs_ingested", 0)
                        discovered = ingest_stats.get("ingested_jobs", [])
                        self.last_discovered_by_user[user.id] = discovered
                        self.stats["jobs_scraped"] += new_count
                        run_row.fetched_count = int(ingest_stats.get("fetched_total", 0))
                        run_row.matched_count = new_count
                        last_ingest_stats = ingest_stats

                        broadcast_log(
                            "SUCCESS" if new_count > 0 else "INFO",
                            f"Scraped {run_row.fetched_count} postings across {', '.join(allowed_scrape) or 'none'}; saved {new_count} personalized matches.",
                            user_id=user.id,
                        )
                        for dj in discovered[:6]:
                            broadcast_log(
                                "INFO",
                                f"Found [{dj['match_score']}%] {dj['title']} @ {dj['company']} ({dj['platform']})",
                                user_id=user.id,
                            )
                    except Exception as ingest_err:
                        await db.rollback()
                        run_row.error_message = str(ingest_err)
                        broadcast_log("WARN", f"Ingestion warning: {ingest_err}", user_id=user.id)

                    # Auto-apply gated by plan + feature flags + daily quota
                    can_auto_apply = user_has_feature(entitlements, "auto_apply", default=False) or entitlements["plan"].get("auto_apply_enabled")
                    portal_map = {p["platform_key"]: p for p in entitlements.get("portals", [])}
                    min_score = float(profile.min_match_score or settings.AUTONOMOUS_MIN_MATCH_SCORE)
                    max_daily = int(entitlements["plan"].get("max_daily_applications", settings.AUTONOMOUS_MAX_APPLY_PER_CYCLE))

                    today_start = datetime.datetime.now(datetime.timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
                    today_apps = (
                        await db.execute(
                            select(func.count(ApplicationRecord.id)).filter(
                                ApplicationRecord.user_id == user.id,
                                ApplicationRecord.applied_at >= today_start,
                            )
                        )
                    ).scalar() or 0
                    remaining_quota = max(0, max_daily - int(today_apps))

                    processed_jobs: List[Dict[str, Any]] = []
                    if can_auto_apply and remaining_quota > 0:
                        limit_apply = min(settings.AUTONOMOUS_MAX_APPLY_PER_CYCLE, remaining_quota)
                        attempted_ids = {
                            r[0]
                            for r in (
                                await db.execute(
                                    select(ApplicationRecord.job_id).filter(
                                        ApplicationRecord.user_id == user.id,
                                        ApplicationRecord.status.in_(["APPLIED", "CAPTCHA_BLOCKED", "AUTH_REQUIRED"]),
                                    )
                                )
                            ).all()
                        }
                        cand_rows = (
                            await db.execute(
                                select(UserJobMatch, JobListing)
                                .join(JobListing, UserJobMatch.job_id == JobListing.id)
                                .filter(
                                    UserJobMatch.user_id == user.id,
                                    UserJobMatch.match_score >= min_score,
                                    UserJobMatch.status != "APPLIED",
                                )
                                .order_by(UserJobMatch.match_score.desc())
                            )
                        ).all()

                        by_platform: Dict[str, List[Any]] = {}
                        for match, job in cand_rows:
                            if job.id in attempted_ids:
                                continue
                            pkey = (job.platform or "").lower()
                            p_info = portal_map.get(pkey)
                            if not p_info or not p_info.get("can_auto_apply"):
                                continue
                            if p_info.get("auth_type") != "public_ats" and not session_store.has_session(pkey, user_id=user.id):
                                continue
                            by_platform.setdefault(pkey, []).append((match, job))

                        targets = []
                        ordered_pkeys = sorted(
                            by_platform.keys(),
                            key=lambda k: 0 if portal_map.get(k, {}).get("auth_type") != "public_ats" else 1,
                        )
                        while len(targets) < limit_apply and any(by_platform.values()):
                            for k in ordered_pkeys:
                                if by_platform[k] and len(targets) < limit_apply:
                                    targets.append(by_platform[k].pop(0))

                        profile_dict = {k: v for k, v in profile.__dict__.items() if not k.startswith("_")}
                        effective_review = profile.auto_apply_review_mode if review_mode is None else review_mode
                        # Release DB row locks from scrape/ingest before long-running Playwright automation
                        await db.commit()

                        for match, job in targets:
                            job_dict = {k: v for k, v in job.__dict__.items() if not k.startswith("_")}
                            result = await auto_apply_orchestrator.execute_application(
                                job=job_dict,
                                profile=profile_dict,
                                review_mode=effective_review,
                                log_callback=lambda lvl, msg, det=None, uid=user.id: broadcast_log(lvl, msg, det, user_id=uid),
                                user_id=user.id,
                            )
                            app_status = result.get("status", "FAILED")
                            processed_entry = {
                                "id": job.id,
                                "title": job.title,
                                "company": job.company,
                                "platform": job.platform,
                                "match_score": match.match_score,
                                "status": app_status,
                                "message": result.get("message", ""),
                                "apply_url": job.apply_url,
                            }
                            processed_jobs.append(processed_entry)

                            record_status = (
                                "APPLIED"
                                if app_status == "SUBMITTED"
                                else ("TAILORED" if app_status in ("PREPARED_REVIEW", "SUBMIT_UNCONFIRMED") else (app_status or "FAILED"))
                            )
                            try:
                                async with AsyncSessionLocal() as app_db:
                                    m_row = (
                                        await app_db.execute(select(UserJobMatch).filter(UserJobMatch.id == match.id))
                                    ).scalars().first()
                                    if m_row and app_status in ("SUBMITTED", "PREPARED_REVIEW", "SUBMIT_UNCONFIRMED"):
                                        m_row.status = "APPLIED" if app_status == "SUBMITTED" else "SAVED"
                                    app_db.add(
                                        ApplicationRecord(
                                            user_id=user.id,
                                            job_id=job.id,
                                            user_job_match_id=match.id,
                                            platform=job.platform,
                                            status=record_status,
                                            confirmation_token=result.get("confirmation_token"),
                                            custom_resume_path=result.get("custom_resume_path"),
                                            custom_cover_letter=result.get("custom_cover_letter"),
                                            screening_answers=result.get("screening_answers") or {},
                                            screenshot_url=result.get("screenshot_url"),
                                            timeline=[{
                                                "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                                                "stage": record_status,
                                                "notes": result.get("message") or result.get("error") or f"Processed via {job.platform}",
                                            }],
                                        )
                                    )
                                    await app_db.commit()
                            except Exception as rec_err:
                                broadcast_log("WARN", f"Could not persist record: {rec_err}", user_id=user.id)

                            if app_status == "SUBMITTED":
                                total_applied += 1
                                run_row.applied_count += 1
                                self.stats["applications_submitted"] += 1
                                applied_jobs_summary.append({
                                    "title": job.title,
                                    "company": job.company,
                                    "score": match.match_score,
                                    "platform": job.platform,
                                })
                            await asyncio.sleep(settings.COOLDOWN_DELAY_SECONDS)

                    self.last_processed_by_user[user.id] = processed_jobs
                    last_processed_jobs = processed_jobs
                    run_row.status = "COMPLETED"
                    run_row.finished_at = datetime.datetime.now(datetime.timezone.utc)
                    await db.commit()
                    broadcast_log("SUCCESS", f"Cycle completed for {profile.full_name} ({run_row.applied_count} applied).", user_id=user.id)

                self.stats["total_cycles"] += 1

            if applied_jobs_summary and settings.NOTIFICATION_WEBHOOK_URL:
                await self._dispatch_webhook_alert(applied_jobs_summary)

            return {
                "status": "success",
                "applied_count": total_applied,
                "applied_jobs": applied_jobs_summary,
                "processed_jobs": last_processed_jobs,
                "ingest_stats": last_ingest_stats,
            }

    async def _dispatch_webhook_alert(self, applied_jobs: List[Dict[str, Any]]):
        try:
            summary_lines = [
                f"• **{j['title']}** at {j['company']} ({j['score']}% match on {j['platform']})"
                for j in applied_jobs
            ]
            payload = {
                "content": (
                    f"🚀 **HuntFlow — Autonomous Cloud Hunt Complete**\n"
                    f"Applied to **{len(applied_jobs)}** new positions:\n\n"
                    + "\n".join(summary_lines)
                )
            }
            async with httpx.AsyncClient(timeout=10.0) as client:
                await client.post(settings.NOTIFICATION_WEBHOOK_URL, json=payload)
        except Exception as e:
            print(f"[Cloud Daemon Notification Error]: {e}")


autonomous_daemon = AutonomousCloudDaemon()
