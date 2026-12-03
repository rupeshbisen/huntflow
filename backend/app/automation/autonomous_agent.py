import os
from typing import Dict, Any, Optional
from playwright.async_api import Page
from backend.app.agents.screening_agent import screening_agent
from backend.app.core.llm_gateway import llm_gateway
from backend.app.core.utils import extract_skill_names
from backend.app.automation.session_store import session_store

LOGIN_REQUIRED_PLATFORMS = {"linkedin", "naukri", "indeed", "glassdoor", "upwork", "monster", "jobright", "workindia"}


class PlatformStrategy:
    """Configurable traits for platforms requiring special handling."""
    def __init__(
        self,
        name: str,
        is_freelance: bool = False,
        salary_format: str = "standard",
        cookie_name: Optional[str] = None,
        modal_selector: Optional[str] = None,
    ):
        self.name = name
        self.is_freelance = is_freelance
        self.salary_format = salary_format
        self.cookie_name = cookie_name
        self.modal_selector = modal_selector


class AutonomousAgent:
    """
    Unified Autonomous AI Web Application Agent.
    Operates on real ATS & portal pages via Playwright without fabricating outcomes.
    """

    def __init__(self):
        self.strategies: Dict[str, PlatformStrategy] = {
            "linkedin": PlatformStrategy("LinkedIn", cookie_name="li_at", modal_selector=".jobs-easy-apply-modal"),
            "naukri": PlatformStrategy("Naukri", cookie_name="nauk_acc", salary_format="lpa", modal_selector=".chatbot, .apply-message"),
            "upwork": PlatformStrategy("Upwork", is_freelance=True, cookie_name="oauth2_global_js_token"),
            "indeed": PlatformStrategy("Indeed", cookie_name="SHARED_SESSION"),
            "glassdoor": PlatformStrategy("Glassdoor", cookie_name="gdId"),
            "default": PlatformStrategy("Universal"),
        }

    def _get_strategy(self, platform_key: str) -> PlatformStrategy:
        return self.strategies.get(platform_key.lower(), self.strategies["default"])

    async def apply(
        self,
        page: Page,
        job: Dict[str, Any],
        profile: Dict[str, Any],
        resume_path: str,
        review_mode: bool = True,
        log_callback=None,
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        def log(level, msg):
            if log_callback:
                log_callback(level, msg)

        if not (profile.get("full_name") or "").strip() or not (profile.get("email") or "").strip():
            log("ERROR", "Candidate Master Profile is missing full_name or email.")
            return {
                "success": False,
                "status": "PROFILE_REQUIRED",
                "message": "Complete your Master Profile (Full Name & Email) before applying.",
            }

        platform_key = (job.get("platform") or "").lower()
        strategy = self._get_strategy(platform_key)
        url = job.get("apply_url")

        # Freelance proposal preparation (drafted via LLM/context for user review)
        if strategy.is_freelance:
            return await self._execute_freelance_proposal(job, profile, log)

        if not url:
            return {"success": False, "status": "INVALID_URL", "message": "Job is missing an apply_url."}

        # Guard login-required portals when no Chrome Companion session has been synced
        if platform_key in LOGIN_REQUIRED_PLATFORMS and not session_store.has_session(platform_key, user_id=user_id):
            log("WARN", f"{strategy.name} requires an authenticated session. Sync via Chrome Companion Extension first.")
            return {
                "success": False,
                "status": "AUTH_REQUIRED",
                "message": f"No synced session found for {strategy.name}. Connect via Chrome Companion Extension.",
            }

        log("INFO", f"Navigating to {strategy.name} requisition: {url}")

        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=45000)
            await page.wait_for_timeout(2000)
        except Exception as e:
            log("ERROR", f"Navigation failed for {url}: {e}")
            return {
                "success": False,
                "status": "NAVIGATION_FAILED",
                "message": f"Could not reach application page: {str(e)}",
            }

        # Check for authentication redirect
        if platform_key in LOGIN_REQUIRED_PLATFORMS and any(tok in page.url.lower() for tok in ("/login", "/signin", "/auth")):
            log("WARN", f"{strategy.name} redirected to login. Synced session may have expired.")
            return {
                "success": False,
                "status": "AUTH_REQUIRED",
                "message": f"{strategy.name} session expired. Re-sync via Chrome Companion Extension.",
            }

        # Check for CAPTCHA / anti-bot gate
        captcha_count = await page.locator(
            "iframe[src*='recaptcha'], iframe[src*='hcaptcha'], iframe[src*='turnstile'], .g-recaptcha, .h-captcha, #cf-turnstile"
        ).count()
        if captcha_count > 0:
            log("WARN", f"Anti-bot CAPTCHA detected on {job.get('company')}. Pausing for manual completion.")
            return {
                "success": False,
                "status": "CAPTCHA_BLOCKED",
                "message": "Portal presented a CAPTCHA verification gate; manual submission required.",
            }

        # 1. Trigger initial Apply button unless an actual application form is already open
        has_app_form = (
            await page.locator(
                "form#application_form, form[action*='apply'], .jobs-easy-apply-modal, "
                "input[type='file'], input[name*='first_name'], input[name*='resume']"
            ).count()
            > 0
        )
        if not has_app_form:
            apply_buttons = page.locator(
                "button.jobs-apply-button, button.apply-button, button:has-text('Easy Apply'), "
                "button:has-text('Quick Apply'), button:has-text('Apply Now'), "
                "a:has-text('Apply for this job'), a:has-text('Apply now'), "
                "a[href*='boards.greenhouse.io'], a[href*='jobs.lever.co'], a[href*='#app']"
            )
            btn_count = await apply_buttons.count()
            for idx in range(min(btn_count, 5)):
                cand = apply_buttons.nth(idx)
                try:
                    if await cand.is_visible() and await cand.is_enabled():
                        log("BOT_ACTION", f"Engaged application CTA on {strategy.name}...")
                        await cand.click(timeout=8000)
                        try:
                            await page.wait_for_load_state("domcontentloaded", timeout=6000)
                        except Exception:
                            pass
                        await page.wait_for_timeout(3000)
                        break
                except Exception:
                    continue

        # 1b. If the ATS form is embedded inside a Greenhouse/Lever/Ashby iframe, open the frame URL directly
        try:
            ats_iframe = page.locator(
                "iframe#grnhse_iframe, iframe[src*='greenhouse.io'], iframe[src*='lever.co'], iframe[src*='ashbyhq.com']"
            ).first
            if await ats_iframe.count() > 0:
                iframe_src = await ats_iframe.get_attribute("src")
                if iframe_src and iframe_src.startswith("http"):
                    log("BOT_ACTION", f"Detected embedded ATS form iframe; opening {iframe_src}...")
                    await page.goto(iframe_src, wait_until="domcontentloaded", timeout=25000)
                    await page.wait_for_timeout(2000)
        except Exception:
            pass

        # 2. Multi-Step Form Traversal Loop
        max_steps = 5
        current_step = 1
        screening_qa: Dict[str, str] = {}
        submit_btn = None

        while current_step <= max_steps:
            log("BOT_ACTION", f"Analyzing live DOM inputs (Stage {current_step})...")

            await self._fill_standard_inputs(page, profile, log)

            if resume_path and os.path.exists(resume_path):
                file_inputs = page.locator("input[type='file']")
                if await file_inputs.count() > 0:
                    try:
                        await file_inputs.first.set_input_files(resume_path)
                        log("ATTACHMENT", f"Attached tailored resume: {os.path.basename(resume_path)}")
                    except Exception:
                        pass

            answered = await self._answer_form_questions(page, job, profile, strategy, screening_qa, log)
            if answered > 0:
                log("INFO", f"Filled {answered} form inputs using Candidate Screening Agent.")

            submit_btn = page.locator(
                "button[aria-label*='Submit application']:not([disabled]), "
                "button:has-text('Submit Application'):not([disabled]), "
                "button:has-text('Submit application'):not([disabled]), "
                "button#submit_app:not([disabled]), "
                "button[type='submit']:has-text('Submit'):not([disabled]):not([class*='newsletter']), "
                "button:has-text('Send Application'):not([disabled]), "
                "input[value='Submit Application']:not([disabled])"
            ).first

            if await submit_btn.count() > 0 and await submit_btn.is_visible() and await submit_btn.is_enabled():
                break

            next_btn = page.locator(
                "button[aria-label*='Continue']:not([disabled]), "
                "button:has-text('Next'):not([disabled]):not([class*='newsletter']), "
                "button:has-text('Continue'):not([disabled]):not([class*='newsletter']), "
                "button:has-text('Save & Continue'):not([disabled]), "
                "button:has-text('Review'):not([disabled]):not([class*='newsletter'])"
            ).first

            if await next_btn.count() > 0 and await next_btn.is_visible() and await next_btn.is_enabled():
                log("BOT_ACTION", "Advancing to next application stage...")
                await next_btn.click(timeout=6000)
                await page.wait_for_timeout(2500)
                current_step += 1
            else:
                break

        # Capture Viewport Screenshot
        upload_dir = os.path.join(os.getcwd(), "uploads")
        os.makedirs(upload_dir, exist_ok=True)
        screenshot_path = os.path.join(upload_dir, f"screen_{job.get('id', 'temp')}.png")
        try:
            await page.screenshot(path=screenshot_path)
        except Exception:
            screenshot_path = ""

        # Review Mode Handling
        if review_mode:
            log("REVIEW", f"Application for {job.get('company')} prepared and paused in Review Mode.")
            return {
                "success": True,
                "status": "PREPARED_REVIEW",
                "message": "Form fields populated and screenshot captured for review.",
                "screening_answers": screening_qa,
                "screenshot_url": screenshot_path,
            }

        # Verify submit button actually exists before claiming submission
        if submit_btn is None or await submit_btn.count() == 0 or not await submit_btn.is_visible():
            log("WARN", f"Submit button not found on {job.get('company')} page ({page.url}).")
            return {
                "success": False,
                "status": "FORM_NOT_FOUND",
                "message": "Application form or submit button was not detected on the target page.",
                "screening_answers": screening_qa,
                "screenshot_url": screenshot_path,
            }

        # Autonomous Submission & Post-Submit Verification
        before_url = page.url
        log("BOT_ACTION", f"Submitting application on {strategy.name}...")
        await submit_btn.click()
        await page.wait_for_timeout(3500)

        try:
            await page.screenshot(path=screenshot_path)
        except Exception:
            pass

        body_text = (await page.locator("body").inner_text()).lower()
        confirmation_markers = [
            "thank you for applying",
            "application has been received",
            "application received",
            "application submitted",
            "we have received your application",
            "thanks for applying",
        ]
        url_changed = page.url != before_url
        still_visible = await submit_btn.count() > 0 and await submit_btn.is_visible()
        confirmed = any(m in body_text for m in confirmation_markers) or (url_changed and not still_visible)

        if confirmed:
            log("SUCCESS", f"Application confirmed on {job.get('company')} ({page.url}).")
            return {
                "success": True,
                "status": "SUBMITTED",
                "confirmation_token": page.url,
                "message": "Application submitted and confirmation detected on portal.",
                "screening_answers": screening_qa,
                "screenshot_url": screenshot_path,
            }

        if any(tok in body_text for tok in ("verification code", "security code", "enter the code")):
            log("WARN", f"{job.get('company')} requested an email verification code after Submit.")
            return {
                "success": False,
                "status": "SUBMIT_UNCONFIRMED",
                "message": "Portal requested an email verification code to finalize submission.",
                "screening_answers": screening_qa,
                "screenshot_url": screenshot_path,
            }

        err_texts: list[str] = []
        try:
            err_loc = page.locator(".field-error, [class*='error-message'], [aria-invalid='true']")
            for ei in range(min(await err_loc.count(), 3)):
                t = (await err_loc.nth(ei).inner_text()).strip()
                if t:
                    err_texts.append(t[:80])
        except Exception:
            pass
        err_hint = f" Validation: {'; '.join(err_texts)}" if err_texts else ""

        log("WARN", f"Clicked submit on {job.get('company')}, awaiting confirmation.{err_hint}")
        return {
            "success": False,
            "status": "SUBMIT_UNCONFIRMED",
            "message": f"Submit clicked, but validation errors or CAPTCHA prevented confirmation.{err_hint}",
            "screening_answers": screening_qa,
            "screenshot_url": screenshot_path,
        }

    async def _fill_standard_inputs(self, page: Page, profile: Dict[str, Any], log):
        full_name = (profile.get("full_name") or "").strip()
        parts = full_name.split(" ", 1)
        first_name = parts[0]
        last_name = parts[1] if len(parts) > 1 else ""

        mappings = [
            (["first name", "firstname", "first_name", "given-name"], first_name),
            (["last name", "lastname", "last_name", "family-name"], last_name),
            (["full name", "fullname", "full_name", "candidate_name", "name"], full_name),
            (["email", "e-mail", "email address"], profile.get("email") or ""),
            (["phone", "phone number", "mobile", "telephone"], profile.get("phone") or ""),
            (["linkedin", "linkedin url", "linkedin profile"], profile.get("linkedin_url") or ""),
            (["github", "github url", "github profile"], profile.get("github_url") or ""),
            (["portfolio", "website", "personal website"], profile.get("portfolio_url") or ""),
            (["city", "location", "current city"], profile.get("location") or ""),
        ]

        inputs = page.locator("input[type='text'], input[type='email'], input[type='tel'], input:not([type])")
        count = await inputs.count()

        for i in range(count):
            inp = inputs.nth(i)
            if not await inp.is_visible() or await inp.input_value() != "":
                continue

            attrs = [
                await inp.get_attribute("name") or "",
                await inp.get_attribute("id") or "",
                await inp.get_attribute("placeholder") or "",
                await inp.get_attribute("aria-label") or "",
            ]
            descriptor = " ".join(attrs).lower()

            for keywords, value in mappings:
                if any(k in descriptor for k in keywords) and value:
                    await inp.fill(value)
                    log("FORM_FILL", f"Filled {keywords[0]}: {value[:25]}")
                    break

    async def _answer_form_questions(
        self, page: Page, job: Dict[str, Any], profile: Dict[str, Any], strategy: PlatformStrategy, screening_qa: Dict[str, str], log
    ) -> int:
        answered_count = 0
        containers = page.locator("div:has(label), fieldset, .form-group, .field, .fb-dash-form-element")
        count = min(await containers.count(), 25)

        for i in range(count):
            container = containers.nth(i)
            label = container.locator("label, legend, .label, .fb-dash-form-element__label").first
            if not await label.is_visible():
                continue

            q_text = (await label.inner_text()).strip()
            if not q_text or len(q_text) < 4:
                continue

            q_lower = q_text.lower()
            if any(k in q_lower for k in ["first name", "last name", "email", "phone", "resume", "cv", "select language", "language"]):
                continue

            # Format salary in LPA only when user currency is INR
            currency = (profile.get("salary_currency") or "USD").upper()
            if strategy.salary_format == "lpa" and currency == "INR" and any(k in q_lower for k in ["ctc", "salary"]):
                target_lpa = round((profile.get("target_salary") or 0) / 100000)
                answer_val = f"{target_lpa} LPA"
            else:
                ans_data = await screening_agent.answer_question(
                    question=q_text,
                    field_type="text",
                    job_context=job,
                    profile=profile,
                )
                answer_val = ans_data.get("answer", "")

            target_input = container.locator("input[type='text'], textarea, input[type='number']").first
            if await target_input.count() > 0 and await target_input.is_visible() and await target_input.input_value() == "":
                await target_input.fill(answer_val)
                # Handle React-Select / Greenhouse autocomplete dropdowns
                try:
                    role_attr = (await target_input.get_attribute("role") or "").lower()
                    aria_auto = (await target_input.get_attribute("aria-autocomplete") or "").lower()
                    if role_attr == "combobox" or aria_auto in ("list", "both"):
                        await page.wait_for_timeout(700)
                        opt = page.locator("[role='option'], .select__option").first
                        if await opt.count() > 0 and await opt.is_visible():
                            await opt.click(timeout=3000)
                except Exception:
                    pass
                screening_qa[q_text] = answer_val
                answered_count += 1
                log("SCREENING_QA", f"Answered '{q_text[:30]}...' -> {answer_val[:25]}")

            target_select = container.locator("select").first
            if await target_select.count() > 0 and await target_select.is_visible():
                options_list = await target_select.evaluate(
                    "el => Array.from(el.options).map(o => (o.textContent || '').trim()).filter(Boolean)"
                )
                if not options_list:
                    continue
                ans_data = await screening_agent.answer_question(
                    question=q_text,
                    field_type="select",
                    options=options_list,
                    job_context=job,
                    profile=profile,
                )
                chosen_opt = ans_data.get("answer", "")
                try:
                    await target_select.select_option(label=chosen_opt)
                    screening_qa[q_text] = chosen_opt
                    answered_count += 1
                    log("SCREENING_QA", f"Selected '{chosen_opt}' for '{q_text[:25]}'")
                except Exception:
                    pass

        return answered_count

    async def _execute_freelance_proposal(self, job: Dict[str, Any], profile: Dict[str, Any], log) -> Dict[str, Any]:
        log("INFO", f"Drafting tailored freelance proposal for '{job.get('title')}' (requires manual Upwork submission)")
        skills = extract_skill_names(profile.get("skills"), limit=5)
        name = profile.get("full_name", "")

        prompt = (
            f"Write a concise, high-converting 3-paragraph Upwork freelance proposal for:\n"
            f"Project: {job.get('title')}\n"
            f"Description: {job.get('description', '')[:800]}\n"
            f"Freelancer: {name}, Skills: {', '.join(skills)}\n"
        )

        proposal = await llm_gateway.generate_completion(prompt, temperature=0.3, max_tokens=350)
        proposal_text = proposal or (
            f"Hi,\n\nI noticed your posting for {job.get('title')} and have hands-on experience in "
            f"{', '.join(skills) or 'the required stack'}. {profile.get('summary', '')[:240]}\n\n"
            f"Happy to share relevant examples and outline an implementation plan.\n\nBest,\n{name}"
        )

        log("REVIEW", "Freelance proposal drafted and saved for manual review/submission on Upwork.")
        return {
            "success": True,
            "status": "PREPARED_REVIEW",
            "message": "Proposal drafted and saved to Application Records (submit directly on Upwork).",
            "custom_cover_letter": proposal_text,
        }


autonomous_agent = AutonomousAgent()
