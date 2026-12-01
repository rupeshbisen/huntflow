import re
import numpy as np
from typing import Dict, Any, List
from backend.app.agents.embedding_engine import embedding_engine
from backend.app.core.utils import extract_skill_names

GENERIC_ROLE_WORDS = {"senior", "junior", "staff", "lead", "principal", "engineer", "developer", "manager", "specialist"}


def _tokenize(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9\+\#\.]+", (text or "").lower()) if len(t) > 1}


class JobRankingAgent:
    """
    Ranks jobs against the candidate's master profile using:
    1. Target role / headline alignment (prioritizing domain role tokens)
    2. Core skill overlap in title/description/tags
    3. Semantic vector similarity
    4. Workplace preference match
    """

    async def rank_job(self, job_data: Dict[str, Any], profile_data: Dict[str, Any]) -> Dict[str, Any]:
        title = str(job_data.get("title") or "")
        company = str(job_data.get("company") or "")
        description = str(job_data.get("description") or "")
        tags = [str(t) for t in (job_data.get("tags") or []) if t]
        tags_str = " ".join(tags)

        job_text = f"{title} {company} {description} {tags_str}"
        job_lower = job_text.lower()
        title_lower = title.lower()
        title_tokens = _tokenize(title)

        skill_names = extract_skill_names(profile_data.get("skills"))
        target_roles = [str(r) for r in (profile_data.get("target_roles") or []) if r]
        headline = str(profile_data.get("headline") or "")
        summary = str(profile_data.get("summary") or "")

        profile_text = f"{headline} {' '.join(target_roles)} {summary} {' '.join(skill_names)}"

        # 1. Vector Embeddings & Cosine Similarity
        job_emb = await embedding_engine.get_embedding(job_text[:2000])
        profile_emb = await embedding_engine.get_embedding(profile_text[:2000])
        cosine_sim = self._cosine_similarity(job_emb, profile_emb)
        semantic_score = min(cosine_sim * 2.0, 1.0)

        # 2. Skill Match Analysis
        matched_skills = [
            s for s in skill_names
            if re.search(rf"\b{re.escape(s.lower())}\b", job_lower) or s.lower() in job_lower
        ]
        title_skill_hits = [s for s in matched_skills if s.lower() in title_lower]
        missing_skills = [t for t in tags if t.lower() not in [m.lower() for m in skill_names]]

        if skill_names:
            hit_count = len(matched_skills) + (1 if title_skill_hits else 0)
            target_skill_count = min(max(len(skill_names), 1), 3)
            skill_score = min(hit_count / target_skill_count, 1.0)
        else:
            skill_score = 0.5

        # 3. Title / Target Role Overlap
        role_texts = target_roles + ([headline] if headline else [])
        role_score = 0.0
        matched_role_tokens: List[str] = []
        if role_texts and title_tokens:
            stop_words = {"and", "or", "the", "for", "with", "at", "in", "of", "to"}
            for rt in role_texts:
                rt_tokens = _tokenize(rt) - stop_words
                if not rt_tokens:
                    continue
                overlap = sorted(title_tokens & rt_tokens)
                if len(overlap) > len(matched_role_tokens):
                    matched_role_tokens = overlap
                specific_tokens = rt_tokens - GENERIC_ROLE_WORDS
                if specific_tokens:
                    spec_overlap = len(title_tokens & specific_tokens) / len(specific_tokens)
                    full_overlap = len(title_tokens & rt_tokens) / len(rt_tokens)
                    candidate_score = (spec_overlap * 0.75) + (full_overlap * 0.25)
                else:
                    candidate_score = len(title_tokens & rt_tokens) / len(rt_tokens)
                role_score = max(role_score, candidate_score)
            role_score = min(role_score, 1.0)
        else:
            role_score = 0.25

        # 4. Workplace Preference Alignment
        pref_wp = (profile_data.get("workplace_preference") or "Remote").lower()
        job_wp = (job_data.get("workplace_type") or "Remote").lower()
        wp_bonus = 0.08 if pref_wp == job_wp else 0.0

        # Calibrated weighting: role fit (42%) + skill overlap (38%) + semantic sim (12%) + workplace (8%)
        raw_score = (role_score * 0.42) + (skill_score * 0.38) + (semantic_score * 0.12) + wp_bonus
        percentage_score = round(max(min(raw_score * 100.0, 99.0), 25.0), 1)

        reasons: List[str] = []
        if matched_skills:
            reasons.append(f"Skills matched: {', '.join(matched_skills[:5])}.")
        if matched_role_tokens:
            reasons.append(f"Title keywords: {', '.join(matched_role_tokens[:4])}.")
        if pref_wp == job_wp:
            reasons.append(f"Workplace: {job_data.get('workplace_type', 'Remote')}.")
        if not skill_names and not role_texts:
            reasons.append("Fill Target Roles & Skills in Master Profile for personalized scoring.")
        elif not reasons:
            reasons.append(f"Low direct overlap with your skills/roles ({job_data.get('workplace_type', 'Remote')}).")

        return {
            "match_score": percentage_score,
            "matched_skills": matched_skills,
            "missing_skills": missing_skills[:5],
            "reasoning": " ".join(reasons),
        }

    def _cosine_similarity(self, vec_a: List[float], vec_b: List[float]) -> float:
        a = np.array(vec_a)
        b = np.array(vec_b)
        norm_a = np.linalg.norm(a)
        norm_b = np.linalg.norm(b)
        if norm_a == 0 or norm_b == 0:
            return 0.4
        dot = np.dot(a, b)
        return float(max(min(dot / (norm_a * norm_b), 1.0), 0.0))


ranking_agent = JobRankingAgent()
