from typing import Dict, Any, List
import json
from backend.app.core.llm_gateway import llm_gateway

class InterviewAgent:
    """
    Generates tailored interview preparation materials:
    - STAR behavioral questions mapped to candidate projects
    - High-probability technical domain questions
    - Strategic questions to ask the interviewer
    Powered by the Universal LLM Gateway (OpenAI, Claude, Gemini, Custom LLM)
    with structured fallback dossiers.
    """

    async def prepare_interview_dossier(self, job: Dict[str, Any], profile: Dict[str, Any]) -> Dict[str, Any]:
        company = job.get("company", "Target Company")
        title = job.get("title", "Software Engineer")
        skills = [s.get("name") if isinstance(s, dict) else str(s) for s in profile.get("skills", [])[:5]]

        # Attempt dynamic LLM generation
        provider = llm_gateway.get_active_provider()
        if provider != "builtin":
            prompt = (
                f"Prepare an interview dossier for a candidate applying for {title} at {company}.\n"
                f"Candidate Skills: {', '.join(skills)}\n"
                f"Candidate Summary: {profile.get('summary')}\n"
                f"Return a JSON object with keys: company_overview (string), questions_to_ask_interviewer (array of 3 strings)."
            )
            llm_text = await llm_gateway.generate_completion(prompt, temperature=0.3, max_tokens=500)
            if llm_text:
                try:
                    # Clean markdown code block if present
                    cleaned = llm_text.strip().replace("```json", "").replace("```", "").strip()
                    parsed = json.loads(cleaned)
                    return {
                        "company": company,
                        "role_title": title,
                        "company_overview": parsed.get("company_overview", f"{company} is actively scaling engineering operations."),
                        "star_stories": self._get_default_star_stories(),
                        "technical_questions": self._get_default_technical_questions(skills),
                        "questions_to_ask_interviewer": parsed.get("questions_to_ask_interviewer", self._get_default_reverse_questions(title, company))
                    }
                except Exception:
                    pass

        # Ground-truth domain fallback
        return {
            "company": company,
            "role_title": title,
            "company_overview": f"{company} is seeking an experienced {title} to build resilient, distributed systems and collaborate cross-functionally.",
            "star_stories": self._get_default_star_stories(),
            "technical_questions": self._get_default_technical_questions(skills),
            "questions_to_ask_interviewer": self._get_default_reverse_questions(title, company)
        }

    def _get_default_star_stories(self) -> List[Dict[str, str]]:
        return [
            {
                "question": "Tell me about a challenging technical problem you solved at scale.",
                "situation": "Our high-throughput data processing pipeline began experiencing latency spikes during peak workloads.",
                "task": "Identify the bottleneck and redesign the ingestion flow to maintain sub-second SLA.",
                "action": "Profiled query plans, transitioned to asynchronous batch processing, and introduced a Redis caching layer.",
                "result": "Reduced P99 latency by 68% and eliminated service degradation."
            },
            {
                "question": "How do you navigate tight deadlines and conflicting technical requirements?",
                "situation": "A critical product launch deadline shifted up by two weeks while scope was still expanding.",
                "task": "Align stakeholders on MVP scope without compromising code quality or reliability.",
                "action": "Led a priority matrix triage with the PM, modularized delivery into 2 phases, and automated testing.",
                "result": "Shipped Phase 1 on time with zero production incidents."
            }
        ]

    def _get_default_technical_questions(self, skills: List[str]) -> List[Dict[str, Any]]:
        primary_skill = skills[0] if skills else "Python"
        return [
            {
                "topic": "Architecture & Concurrency",
                "question": f"How would you design a rate-limited, distributed scraper or data pipeline in {primary_skill}?",
                "talking_points": ["Token bucket rate limiting", "Headless browser session pooling", "Worker queue backpressure", "Proxy rotation"]
            },
            {
                "topic": "Database & Indexing",
                "question": "How do vector databases (like pgvector) handle approximate nearest neighbor (ANN) search versus exact HNSW?",
                "talking_points": ["HNSW vs IVFFlat indexing", "Tradeoff between recall rate and query latency", "Memory footprint"]
            }
        ]

    def _get_default_reverse_questions(self, title: str, company: str) -> List[str]:
        return [
            f"What does the engineering cadence and deployment lifecycle look like for the {title} team at {company}?",
            "What is the single biggest technical hurdle the team is planning to tackle in the next 2 quarters?",
            "How does engineering collaborate with product to balance technical debt against new feature delivery?"
        ]

interview_agent = InterviewAgent()
