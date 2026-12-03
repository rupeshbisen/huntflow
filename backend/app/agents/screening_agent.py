import re
import datetime
from typing import Dict, Any, List, Optional
from backend.app.core.llm_gateway import llm_gateway
from backend.app.core.utils import extract_skill_names

class CandidateScreeningAgent:
    """
    Intelligent AI Agent for resolving arbitrary job application screening questions.
    Cross-references candidate Master Profile, verified milestones, directives,
    and job requisition context using the Universal LLM Gateway (OpenAI, Claude, Gemini,
    Custom Self-Hosted LLMs), with a domain context inference fallback.
    """

    async def answer_question(
        self,
        question: str,
        field_type: str = "text",
        options: Optional[List[str]] = None,
        job_context: Optional[Dict[str, Any]] = None,
        profile: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        profile = profile or {}
        job_context = job_context or {}
        q_lower = question.lower().strip()
        options = options or []

        # 1. Attempt Universal LLM Gateway reasoning if configured
        llm_result = await self._call_llm_reasoning(question, field_type, options, job_context, profile)
        if llm_result:
            return llm_result

        # 2. Context-Aware Semantic Inference Engine (Built-in Offline Engine)
        return self._infer_from_candidate_context(question, q_lower, field_type, options, job_context, profile)

    async def _call_llm_reasoning(
        self,
        question: str,
        field_type: str,
        options: List[str],
        job_context: Dict[str, Any],
        profile: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        system_prompt = (
            "You are an expert AI agent acting on behalf of a job applicant in an automated application form. "
            "You answer strictly and accurately using the applicant's verified profile data and directives. "
            "Return only the exact, concise response that belongs in the form input field."
        )

        user_prompt = (
            f"--- Candidate Profile ---\n"
            f"Name: {profile.get('full_name') or ''}\n"
            f"Email: {profile.get('email') or ''}\n"
            f"Phone: {profile.get('phone')}\n"
            f"Location: {profile.get('location')}\n"
            f"Skills: {profile.get('skills')}\n"
            f"Work Experience: {profile.get('experience')}\n"
            f"Authorized to work: {profile.get('authorized_to_work', True)}\n"
            f"Requires Sponsorship: {profile.get('requires_sponsorship', False)}\n"
            f"Notice Period: {profile.get('notice_period', '2 weeks')}\n"
            f"Target Salary: {profile.get('target_salary', 150000)} {profile.get('salary_currency', 'USD')}\n\n"
            f"--- Target Requisition ---\n"
            f"Role: {job_context.get('title')}\n"
            f"Company: {job_context.get('company')}\n\n"
            f"--- Portal Form Question ---\n"
            f"Question: \"{question}\"\n"
            f"Input Type: {field_type}\n"
            f"Allowed Options: {options if options else 'Any text'}\n\n"
            f"Respond with the exact value to put into this field:"
        )

        answer_text = await llm_gateway.generate_completion(
            prompt=user_prompt,
            system_prompt=system_prompt,
            temperature=0.2,
            max_tokens=256
        )

        if answer_text:
            cleaned_answer = answer_text.strip().strip('"').strip("'")
            if options:
                cleaned_answer = self._match_option(cleaned_answer, options, field_type)

            provider = llm_gateway.get_active_provider()
            return {
                "question": question,
                "category": f"LLM_SYNTHESIZED_{provider.upper()}",
                "answer": cleaned_answer,
                "confidence": 0.98,
                "reasoning": f"Synthesized via {provider.upper()} ({llm_gateway._get_active_model(provider)}) using candidate ground truth."
            }

        return None

    def _infer_from_candidate_context(
        self,
        question: str,
        q_lower: str,
        field_type: str,
        options: List[str],
        job_context: Dict[str, Any],
        profile: Dict[str, Any]
    ) -> Dict[str, Any]:
        reasoning = []
        answer = ""
        category = "GENERAL"
        confidence = 0.95

        skills = profile.get("skills", [])
        experiences = profile.get("experience", [])

        # 1. WORK AUTHORIZATION
        if any(k in q_lower for k in ["authorized", "right to work", "legally", "work authorization"]):
            category = "LEGAL_AUTHORIZATION"
            auth = profile.get("authorized_to_work", True)
            answer = self._match_option("Yes" if auth else "No", options, field_type)
            reasoning.append(f"Derived from master profile: authorized_to_work = {auth}.")

        # 2. VISA SPONSORSHIP
        elif any(k in q_lower for k in ["sponsor", "visa", "h-1b", "immigration", "require sponsorship"]):
            category = "VISA_SPONSORSHIP"
            req = profile.get("requires_sponsorship", False)
            answer = self._match_option("Yes" if req else "No", options, field_type)
            reasoning.append(f"Derived from master profile: requires_sponsorship = {req}.")

        # 3. COMPENSATION & SALARY
        elif any(k in q_lower for k in ["salary", "compensation", "desired pay", "rate", "annual pay", "expected compensation", "ctc", "pay expectation"]):
            category = "COMPENSATION"
            min_sal = int(profile.get("min_salary") or 0)
            target_sal = int(profile.get("target_salary") or min_sal or 0)
            currency = (profile.get("salary_currency") or "USD").upper()
            if target_sal <= 0:
                answer = ""
            elif field_type == "number" or (options and any(opt.replace('$', '').replace(',', '').strip().isdigit() for opt in options)):
                answer = str(target_sal)
            elif "current" in q_lower and min_sal > 0:
                answer = f"{min_sal:,} {currency}"
            else:
                answer = f"{target_sal:,} {currency}" if min_sal <= 0 else f"{min_sal:,} - {target_sal:,} {currency}"
            reasoning.append(f"Derived compensation from candidate profile ({answer or 'not specified'}).")

        # 4. NOTICE PERIOD & START DATE
        elif any(k in q_lower for k in ["notice period", "start date", "how soon", "available to start", "earliest start", "joining"]):
            category = "AVAILABILITY"
            notice = (profile.get("notice_period") or "2 weeks").strip()
            if "date" in q_lower or field_type == "date":
                start_dt = datetime.date.today() + datetime.timedelta(days=14)
                answer = start_dt.strftime("%Y-%m-%d")
            else:
                answer = self._match_option(notice, options, field_type)
            reasoning.append(f"Candidate availability: {notice}.")

        # 5. YEARS OF EXPERIENCE IN A TECH/TOOL OR OVERALL
        elif any(k in q_lower for k in ["how many years", "years of experience", "years have you", "total experience", "work experience"]):
            category = "TECH_TENURE"
            matched_skill = None
            for s in skills:
                skill_name = s.get("name", "") if isinstance(s, dict) else str(s)
                if skill_name and skill_name.lower() in q_lower:
                    matched_skill = s
                    break

            skill_years = [int(s.get("years", 0)) for s in skills if isinstance(s, dict) and s.get("years")]
            years = max(skill_years) if skill_years else max(len(experiences) * 2, 2)
            if matched_skill and isinstance(matched_skill, dict) and matched_skill.get("years"):
                years = int(matched_skill["years"])

            if field_type == "number" or not options:
                answer = str(years)
            else:
                answer = self._match_numeric_range(years, options)
            reasoning.append(f"Calculated {years} years from profile skills/experience.")

        # 5b. CURRENT COMPANY / CURRENT ROLE / EDUCATION
        elif any(k in q_lower for k in ["current company", "employer", "most recent company", "organization"]):
            category = "EXPERIENCE"
            latest_exp = experiences[0] if experiences and isinstance(experiences[0], dict) else {}
            answer = str(latest_exp.get("company") or "")
            reasoning.append("Derived latest company from Master Profile experience.")
        elif any(k in q_lower for k in ["current title", "current role", "job title", "most recent title"]):
            category = "EXPERIENCE"
            latest_exp = experiences[0] if experiences and isinstance(experiences[0], dict) else {}
            answer = str(latest_exp.get("role") or (profile.get("headline") or "").split("|")[0].strip())
            reasoning.append("Derived current/latest role from Master Profile.")
        elif any(k in q_lower for k in ["university", "college", "school", "institution"]):
            category = "EDUCATION"
            edu_list = profile.get("education") or []
            latest_edu = edu_list[0] if edu_list and isinstance(edu_list[0], dict) else {}
            answer = str(latest_edu.get("school") or "")
            reasoning.append("Derived school from Master Profile education.")
        elif any(k in q_lower for k in ["degree", "qualification", "education level", "highest education"]):
            category = "EDUCATION"
            edu_list = profile.get("education") or []
            latest_edu = edu_list[0] if edu_list and isinstance(edu_list[0], dict) else {}
            deg = str(latest_edu.get("degree") or "Bachelor's")
            answer = self._match_option(deg, options, field_type)
            reasoning.append("Derived degree from Master Profile education.")

        # 6. MOTIVATION / "WHY OUR COMPANY?" / COVER LETTER / ADDITIONAL INFO
        elif any(k in q_lower for k in ["why do you want", "why are you interested", "why this company", "what excites you", "cover letter", "tell us about yourself", "additional information"]):
            category = "MOTIVATION"
            company = job_context.get("company") or "your organization"
            role = job_context.get("title") or "this position"
            top_skills = extract_skill_names(skills, limit=4)
            skills_phrase = ", ".join(top_skills) if top_skills else "modern software engineering"
            answer = (
                f"I am excited to apply for {role} at {company}. With hands-on experience in "
                f"{skills_phrase}, I build reliable, scalable products and look forward to contributing to {company}."
            )
            reasoning.append(f"Generated tailored alignment response referencing {skills_phrase}.")

        # 7. EEO / DEMOGRAPHICS
        elif any(k in q_lower for k in ["gender", "race", "ethnicity", "veteran", "disability"]):
            category = "EEO"
            answer = self._match_option("I do not wish to answer", options, field_type) or "Decline to specify"
            reasoning.append("Selected voluntary disclosure / decline to specify.")

        # 8. LOCATION / COUNTRY / CITY
        elif any(k in q_lower for k in ["country", "nation"]):
            category = "LOCATION"
            loc = str(profile.get("location") or "")
            phone = str(profile.get("phone") or "")
            inferred_country = "India" if ("india" in loc.lower() or phone.startswith("+91") or "nagpur" in loc.lower() or "bangalore" in loc.lower() or "mumbai" in loc.lower() or "delhi" in loc.lower()) else "United States"
            answer = self._match_option(inferred_country, options, field_type)
            reasoning.append(f"Derived country from profile location/phone: {answer}.")

        elif any(k in q_lower for k in ["city", "location", "where are you based", "current address"]):
            category = "LOCATION"
            loc = str(profile.get("location") or "Remote").split(",")[0].strip()
            answer = self._match_option(loc or "Remote", options, field_type)
            reasoning.append(f"Derived city/location from profile: {answer}.")

        # 9. LINKS (LinkedIn / GitHub / Portfolio / Website)
        elif "linkedin" in q_lower:
            category = "LINKS"
            answer = str(profile.get("linkedin_url") or "")
            reasoning.append("Derived LinkedIn URL from profile.")
        elif "github" in q_lower:
            category = "LINKS"
            answer = str(profile.get("github_url") or "")
            reasoning.append("Derived GitHub URL from profile.")
        elif any(k in q_lower for k in ["website", "portfolio", "personal site", "blog"]):
            category = "LINKS"
            answer = str(profile.get("portfolio_url") or profile.get("github_url") or profile.get("linkedin_url") or "")
            reasoning.append("Derived portfolio/website URL from profile.")

        # 10. RELOCATION / REMOTE / HYBRID / REFERRAL / YES-NO SELECTS
        elif any(k in q_lower for k in ["previously worked", "former employee", "worked for", "relative", "family member", "government", "non-compete", "conflict of interest"]):
            category = "COMPLIANCE"
            answer = self._match_option("No", options, field_type)
            reasoning.append("Confirmed standard non-conflict response (No).")
        elif any(k in q_lower for k in ["relocate", "commute", "in-office", "hybrid", "onsite", "18 years", "background check", "agree", "acknowledge", "consent"]):
            category = "LOGISTICS"
            answer = self._match_option("Yes", options, field_type)
            reasoning.append("Confirmed standard eligibility/flexibility.")
        elif "how did you hear" in q_lower or "referral" in q_lower or "source" in q_lower:
            category = "SOURCE"
            answer = self._match_option("Job Board", options, field_type) or "Company Career Page"
            reasoning.append("Provided application source.")

        # DEFAULT GENERAL RESPONSE (never paste long summary into unknown short fields)
        else:
            category = "GENERAL"
            if options:
                answer = self._match_option("Yes", options, field_type)
            elif field_type == "textarea":
                summary = (profile.get("summary") or profile.get("headline") or "").strip()
                answer = summary[:350] if summary else ""
            else:
                answer = ""
            reasoning.append("Skipped pasting bio into unmapped short input to avoid inaccurate fill.")

        return {
            "question": question,
            "category": category,
            "answer": answer,
            "confidence": confidence,
            "reasoning": " ".join(reasoning)
        }

    def _match_option(self, target: str, options: List[str], field_type: str) -> str:
        if not options:
            return target
        valid_opts = [
            o for o in options
            if o.strip() and not any(ph in o.lower() for ph in ("select...", "select an option", "please select", "choose", "--"))
        ]
        pool = valid_opts or options
        target_l = target.lower()
        for opt in pool:
            if target_l in opt.lower() or opt.lower() in target_l:
                return opt
        return pool[0]

    def _match_numeric_range(self, years: int, options: List[str]) -> str:
        for opt in options:
            nums = [int(n) for n in re.findall(r'\d+', opt)]
            if len(nums) == 1 and (f"{nums[0]}+" in opt or ">" in opt) and years >= nums[0]:
                return opt
            if len(nums) >= 2 and nums[0] <= years <= nums[1]:
                return opt
        return options[0] if options else str(years)

screening_agent = CandidateScreeningAgent()
