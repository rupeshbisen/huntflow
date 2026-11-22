import os
from typing import Dict, Any
from backend.app.automation.browser_manager import browser_manager
from backend.app.automation.autonomous_agent import autonomous_agent
from backend.app.agents.resume_agent import resume_agent

class AutoApplyOrchestrator:
    """
    Coordinates the autonomous application flow across all portals.
    Delegates navigation, form filling, and question solving to the unified AutonomousAgent.
    """

    async def execute_application(
        self,
        job: Dict[str, Any],
        profile: Dict[str, Any],
        review_mode: bool = True,
        log_callback = None
    ) -> Dict[str, Any]:
        def log(level, message, details=None):
            if log_callback:
                log_callback(level, message, details)

        platform = job.get("platform", "").lower()
        log("INFO", f"Starting autonomous pipeline for {job.get('title')} at {job.get('company')} ({job.get('platform')})")

        # 1. Generate Job-Specific ATS Resume PDF (skipped if freelance)
        upload_dir = os.path.join(os.getcwd(), "uploads")
        os.makedirs(upload_dir, exist_ok=True)
        job_slug = f"{job.get('company', 'comp')}_{job.get('id', '0')}".replace(" ", "_")
        resume_pdf_path = os.path.join(upload_dir, f"Resume_{job_slug}.pdf")

        if platform != "upwork":
            log("INFO", "Synthesizing job-specific ATS resume with targeted keywords...")
            resume_agent.generate_ats_resume_pdf(job, profile, resume_pdf_path)
            log("SUCCESS", f"Generated ATS resume: {os.path.basename(resume_pdf_path)}")

        # 2. Acquire Playwright Stealth Browser Context
        log("BOT_ACTION", f"Launching Playwright session for platform: {job.get('platform')}")
        context = await browser_manager.get_context(platform)
        page = await context.new_page()

        try:
            # 3. Execute via Unified Autonomous Agent
            result = await autonomous_agent.apply(
                page=page,
                job=job,
                profile=profile,
                resume_path=resume_pdf_path,
                review_mode=review_mode,
                log_callback=log
            )
            result["custom_resume_path"] = resume_pdf_path
            return result

        except Exception as e:
            log("ERROR", f"Auto-apply error on {job.get('company')}: {str(e)}")
            return {
                "success": False,
                "status": "FAILED",
                "error": str(e)
            }
        finally:
            await page.close()
            await context.close()

auto_apply_orchestrator = AutoApplyOrchestrator()
