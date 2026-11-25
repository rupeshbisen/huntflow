from typing import Dict, Any, List
import json
from backend.app.core.llm_gateway import llm_gateway
from backend.app.core.utils import extract_skill_names


class InterviewAgent:
    """
    Generates tailored interview preparation materials from real job descriptions
    and the candidate's real CandidateProfile (LLM-synthesized when configured,
    or dynamically grounded in actual job tags and candidate experience offline).
    """

    async def prepare_interview_dossier(self, job: Dict[str, Any], profile: Dict[str, Any]) -> Dict[str, Any]:
        company = job.get("company") or "Target Company"
        title = job.get("title") or "Role"
        description = (job.get("description") or "")[:1500]
        tags: List[str] = [str(t) for t in (job.get("tags") or []) if t]
        skills = extract_skill_names(profile.get("skills"), limit=8)
        experiences = profile.get("experience") or []

        provider = llm_gateway.get_active_provider()
        if provider != "builtin":
            prompt = (
                f"Prepare an interview dossier for a candidate applying to {title} at {company}.\n"
                f"Job Description: {description}\n"
                f"Job Tags: {', '.join(tags)}\n"
                f"Candidate Skills: {', '.join(skills)}\n"
                f"Candidate Experience: {json.dumps(experiences[:3])}\n"
                f"Candidate Summary: {profile.get('summary') or ''}\n\n"
                "Return strictly valid JSON with keys:\n"
                "- company_overview (string summarizing role scope from job description)\n"
                "- star_stories (array of 2 objects with keys: question, situation, task, action, result grounded in candidate experience)\n"
                "- technical_questions (array of 2 objects with keys: topic, question, talking_points (array of strings))\n"
                "- questions_to_ask_interviewer (array of 3 strings tailored to this role & company)."
            )
            llm_text = await llm_gateway.generate_completion(prompt, temperature=0.3, max_tokens=1100)
            if llm_text:
                try:
                    cleaned = llm_text.strip().replace("```json", "").replace("```", "").strip()
                    parsed = json.loads(cleaned)
                    return {
                        "company": company,
                        "role_title": title,
                        "company_overview": parsed.get("company_overview") or self._build_overview(company, title, description),
                        "star_stories": parsed.get("star_stories") or self._build_star_stories(experiences, skills, title),
                        "technical_questions": parsed.get("technical_questions") or self._build_technical_questions(tags, skills, title),
                        "questions_to_ask_interviewer": parsed.get("questions_to_ask_interviewer") or self._build_reverse_questions(title, company, tags),
                    }
                except Exception:
                    pass

        return {
            "company": company,
            "role_title": title,
            "company_overview": self._build_overview(company, title, description),
            "star_stories": self._build_star_stories(experiences, skills, title),
            "technical_questions": self._build_technical_questions(tags, skills, title),
            "questions_to_ask_interviewer": self._build_reverse_questions(title, company, tags),
        }

    def _build_overview(self, company: str, title: str, description: str) -> str:
        if description:
            snippet = description[:260].rstrip()
            return f"{company} — {title}: {snippet}..."
        return f"{company} is hiring for {title}. Review the job requirements and align your core experience."

    def _build_star_stories(
        self, experiences: List[Dict[str, Any]], skills: List[str], title: str
    ) -> List[Dict[str, str]]:
        stories: List[Dict[str, str]] = []
        for exp in experiences[:2]:
            company = exp.get("company") or "your previous team"
            role = exp.get("role") or "engineer"
            bullets = exp.get("bullets") or []
            highlight = bullets[0] if bullets else f"Delivered key initiatives as {role} at {company}."
            stories.append({
                "question": f"Walk through an impactful project from your time as {role} at {company}.",
                "situation": f"While serving as {role} at {company} ({exp.get('dates', 'recent tenure')}).",
                "task": f"Needed to deliver reliable outcomes relevant to {title}.",
                "action": highlight,
                "result": "Explain the measurable impact (latency, revenue, reliability, or delivery speed) you achieved.",
            })

        if not stories:
            skill_label = ", ".join(skills[:3]) if skills else "your core stack"
            stories.append({
                "question": f"Describe a complex technical challenge you solved using {skill_label}.",
                "situation": "Add your Work Experience entries in Master Profile to auto-populate project-specific STAR stories.",
                "task": f"Align your real project context with the requirements of {title}.",
                "action": f"Detail the architectural trade-offs and implementation steps you took with {skill_label}.",
                "result": "Quantify the final outcome with real metrics from your work.",
            })
        return stories

    def _build_technical_questions(
        self, tags: List[str], skills: List[str], title: str
    ) -> List[Dict[str, Any]]:
        focus_areas = tags[:2] if tags else (skills[:2] if skills else ["System Architecture"])
        questions = []
        for topic in focus_areas:
            questions.append({
                "topic": topic,
                "question": f"How have you applied {topic} in production environments relevant to {title}?",
                "talking_points": [
                    f"Core design patterns and trade-offs in {topic}",
                    "Debugging, testing, and observability practices",
                    "Performance bottlenecks and scaling considerations",
                ],
            })
        return questions

    def _build_reverse_questions(self, title: str, company: str, tags: List[str]) -> List[str]:
        stack_note = f" (especially around {', '.join(tags[:2])})" if tags else ""
        return [
            f"What does success look like in the first 90 days for the {title} role at {company}?",
            f"What are the biggest technical challenges the team is currently tackling{stack_note}?",
            f"How does the {company} engineering team collaborate between product, infra, and deployment cycles?",
        ]


interview_agent = InterviewAgent()
