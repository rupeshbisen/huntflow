import asyncio
import datetime
from typing import Dict, Any, List, Optional
import httpx
from sqlalchemy.future import select
from backend.app.core.config import settings
from backend.app.core.database import AsyncSessionLocal
from backend.app.models.job import JobListing
from backend.app.models.profile import CandidateProfile
from backend.app.models.application import ApplicationRecord
from backend.app.automation.auto_apply_orchestrator import auto_apply_orchestrator
from backend.app.automation.job_ingestor import job_ingestor
from backend.app.automation.session_store import session_store
from backend.app.api.v1.endpoints.apply import broadcast_log

ZERO_LOGIN_PLATFORMS = {"greenhouse", "lever", "remotive", "arbeitnow"}


class AutonomousCloudDaemon:
    """
    24/7 Cloud Background Daemon (Approach 1 + Approach 2 Hybrid).
    Runs completely headlessly on schedule or on-demand request:
    1. Reads Master Profile (target_roles, headline, skills, workplace_preference).
    2. Scrapes fresh matching jobs from zero-login public ATS & job feeds.
    3. Ranks jobs semantically against CandidateProfile.
    4. Auto-applies to top matches >= AUTONOMOUS_MIN_MATCH_SCORE.
    5. Streams live telemetry logs, saves ApplicationRecord entries, and sends webhook alerts.
    """

    def __init__(self):
        self.is_running = False
        self.task: Optional[asyncio.Task] = None
        self._cycle_lock = asyncio.Lock()
        self.last_run_time: Optional[datetime.datetime] = None
        self.next_run_time: Optional[datetime.datetime] = None
        self.last_discovered_jobs: List[Dict[str, Any]] = []
        self.last_processed_jobs: List[Dict[str, Any]] = []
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
            print(f"[Cloud Daemon] Started 24/7 autonomous hunting loop. Interval: {settings.AUTONOMOUS_INTERVAL_HOURS}h.")

    def stop(self):
        if self.is_running:
            self.is_running = False
            if self.task:
                self.task.cancel()
            print("[Cloud Daemon] Stopped autonomous hunting daemon.")

    def get_status(self) -> Dict[str, Any]:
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
            "last_discovered_jobs": self.last_discovered_jobs,
            "last_processed_jobs": self.last_processed_jobs,
        }

    async def trigger_cycle_now(self, review_mode: Optional[bool] = None) -> Dict[str, Any]:
        """Allows manual triggering of a cloud hunting cycle via API request."""
        if self._cycle_lock.locked():
            broadcast_log("WARN", "An autonomous hunting cycle is already running. Please wait for it to finish.")
            return {"status": "already_running", "applied_count": 0}
        return await self._run_hunting_cycle(trigger_source="on-demand request", review_mode=review_mode)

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

    def _is_platform_ready(self, platform_name: str) -> bool:
        key = (platform_name or "").lower()
        if key in ZERO_LOGIN_PLATFORMS:
            return True
        return session_store.has_session(key)

    async def _run_hunting_cycle(
        self, trigger_source: str = "schedule", review_mode: Optional[bool] = None
    ) -> Dict[str, Any]:
        effective_review = settings.AUTO_APPLY_REVIEW_MODE if review_mode is None else review_mode
        async with self._cycle_lock:
            self.last_run_time = datetime.datetime.now(datetime.timezone.utc)
            self.next_run_time = self.last_run_time + datetime.timedelta(hours=settings.AUTONOMOUS_INTERVAL_HOURS)
            applied_jobs: List[Dict[str, Any]] = []
            ingest_stats: Dict[str, Any] = {}

            broadcast_log("INFO", f"24/7 Autonomous Hunter started ({trigger_source}).")

            async with AsyncSessionLocal() as db:
                # 1. Fetch Candidate Master Profile (require real name & email before auto-applying)
                prof_res = await db.execute(select(CandidateProfile).limit(1))
                profile = prof_res.scalars().first()
                if not profile or not (profile.full_name or "").strip() or not (profile.email or "").strip():
                    msg = "No complete Master Profile (Full Name & Email) found in database. Skipping cycle."
                    print(f"[Cloud Daemon] {msg}")
                    broadcast_log("WARN", msg)
                    return {"status": "skipped", "reason": msg, "applied_count": 0}

                profile_dict = {k: v for k, v in profile.__dict__.items() if not k.startswith("_")}
                target_label = ", ".join((profile.target_roles or [])[:2]) or profile.headline or "General Tech"
                broadcast_log("INFO", f"Loaded Master Profile for {profile.full_name} — targeting: {target_label}")

                # 2. Scrape Fresh Live Jobs According to Master Profile
                try:
                    broadcast_log("BOT_ACTION", "Scraping live positions matching your Master Profile...")
                    ingest_stats = await job_ingestor.ingest_jobs(db=db, max_new_jobs=20)
                    new_count = ingest_stats.get("new_jobs_ingested", 0)
                    discovered = ingest_stats.get("ingested_jobs", [])
                    self.last_discovered_jobs = discovered
                    self.stats["jobs_scraped"] += new_count
                    msg = (
                        f"Scraped {ingest_stats.get('fetched_total', 0)} live postings; "
                        f"saved {new_count} new matched jobs ({', '.join(ingest_stats.get('platforms') or []) or 'no new unique roles'})."
                    )
                    print(f"[Cloud Daemon] {msg}")
                    broadcast_log("SUCCESS" if new_count > 0 else "INFO", msg)
                    for dj in discovered[:8]:
                        broadcast_log(
                            "INFO",
                            f"Found [{dj['match_score']}%] {dj['title']} @ {dj['company']} ({dj['platform']})",
                        )
                except Exception as ingest_err:
                    print(f"[Cloud Daemon Ingest Notice]: {ingest_err}")
                    broadcast_log("WARN", f"Job ingestion notice: {ingest_err}")

                # 3. Query Top Qualified Un-applied Jobs from Database
                query = (
                    select(JobListing)
                    .filter(JobListing.match_score >= settings.AUTONOMOUS_MIN_MATCH_SCORE)
                    .filter(JobListing.status != "APPLIED")
                    .order_by(JobListing.match_score.desc())
                    .limit(settings.AUTONOMOUS_MAX_APPLY_PER_CYCLE * 3)
                )
                res = await db.execute(query)
                candidate_jobs = res.scalars().all()

                target_jobs = [j for j in candidate_jobs if self._is_platform_ready(j.platform)][
                    :settings.AUTONOMOUS_MAX_APPLY_PER_CYCLE
                ]

                if not target_jobs:
                    msg = f"No eligible un-applied jobs met the {settings.AUTONOMOUS_MIN_MATCH_SCORE}% fit threshold."
                    print(f"[Cloud Daemon] {msg}")
                    broadcast_log("INFO", msg)
                    self.stats["total_cycles"] += 1
                    return {
                        "status": "completed",
                        "applied_count": 0,
                        "ingest_stats": ingest_stats,
                    }

                broadcast_log("INFO", f"Queued {len(target_jobs)} top-matched positions (>= {settings.AUTONOMOUS_MIN_MATCH_SCORE}% fit) for auto-apply.")

                # 4. Autonomous Execution per Qualified Job
                processed_jobs: List[Dict[str, Any]] = []
                for job in target_jobs:
                    job_dict = {k: v for k, v in job.__dict__.items() if not k.startswith("_")}
                    print(f"[Cloud Daemon] Auto-applying to {job.title} at {job.company} ({job.match_score}% match)...")

                    result = await auto_apply_orchestrator.execute_application(
                        job=job_dict,
                        profile=profile_dict,
                        review_mode=effective_review,
                        log_callback=broadcast_log,
                    )

                    app_status = result.get("status", "FAILED")
                    processed_jobs.append({
                        "id": job.id,
                        "title": job.title,
                        "company": job.company,
                        "platform": job.platform,
                        "match_score": job.match_score,
                        "status": app_status,
                        "message": result.get("message", ""),
                        "apply_url": job.apply_url,
                    })
                    if app_status in ("SUBMITTED", "PREPARED_REVIEW", "SUBMIT_UNCONFIRMED"):
                        job.status = "APPLIED" if app_status == "SUBMITTED" else "SAVED"
                        record_status = "APPLIED" if app_status == "SUBMITTED" else "TAILORED"
                        record = ApplicationRecord(
                            job_id=job.id,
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
                                "notes": result.get("message") or f"Autonomous Cloud Daemon processed via {job.platform}.",
                            }],
                        )
                        db.add(record)
                        if app_status == "SUBMITTED":
                            applied_jobs.append({
                                "title": job.title,
                                "company": job.company,
                                "score": job.match_score,
                                "platform": job.platform,
                            })
                            self.stats["applications_submitted"] += 1

                    await asyncio.sleep(settings.COOLDOWN_DELAY_SECONDS)

                self.last_processed_jobs = processed_jobs
                await db.commit()
                self.stats["total_cycles"] += 1

            # 5. Dispatch Webhook Notification Alert
            if applied_jobs and settings.NOTIFICATION_WEBHOOK_URL:
                await self._dispatch_webhook_alert(applied_jobs)

            broadcast_log("SUCCESS", f"24/7 cycle finished ({len(applied_jobs)} submitted).")
            return {
                "status": "success",
                "applied_count": len(applied_jobs),
                "applied_jobs": applied_jobs,
                "processed_jobs": processed_jobs,
                "ingest_stats": ingest_stats,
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
                    f"Applied to **{len(applied_jobs)}** new positions matching your profile:\n\n"
                    + "\n".join(summary_lines)
                )
            }
            async with httpx.AsyncClient(timeout=10.0) as client:
                await client.post(settings.NOTIFICATION_WEBHOOK_URL, json=payload)
        except Exception as e:
            print(f"[Cloud Daemon Notification Error]: {e}")


autonomous_daemon = AutonomousCloudDaemon()
