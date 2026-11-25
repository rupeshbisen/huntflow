import numpy as np
from typing import Dict, Any, List
from backend.app.agents.embedding_engine import embedding_engine
from backend.app.core.utils import extract_skill_names

class JobRankingAgent:
    """
    Ranks jobs against the candidate's master profile using semantic vector similarity
    and ATS requirement keyword scoring.
    """

    async def rank_job(self, job_data: Dict[str, Any], profile_data: Dict[str, Any]) -> Dict[str, Any]:
        # 1. Text representations
        tags_str = " ".join(str(t) for t in (job_data.get("tags") or []) if t)
        job_text = f"{job_data.get('title', '')} {job_data.get('company', '')} {job_data.get('description', '')} {tags_str}"
        
        skill_names = extract_skill_names(profile_data.get("skills"))
        profile_text = f"{profile_data.get('headline', '')} {profile_data.get('summary', '')} {' '.join(skill_names)}"

        # 2. Vector Embeddings
        job_emb = await embedding_engine.get_embedding(job_text)
        profile_emb = await embedding_engine.get_embedding(profile_text)

        # 3. Cosine Similarity
        cosine_sim = self._cosine_similarity(job_emb, profile_emb)

        # 4. Keyword Match Analysis
        job_desc_lower = job_text.lower()
        matched_skills = [s for s in skill_names if s.lower() in job_desc_lower]
        missing_skills = [s for s in job_data.get("tags", []) if s.lower() not in [m.lower() for m in skill_names]]

        keyword_ratio = (len(matched_skills) / max(len(job_data.get("tags", [])), 1))
        
        # Combined weighted score (60% semantic similarity + 40% keyword match)
        raw_score = (cosine_sim * 0.6) + (min(keyword_ratio, 1.0) * 0.4)
        percentage_score = round(max(min(raw_score * 100.0, 99.0), 30.0), 1)

        # Build reasoning explanation
        reasons = []
        if matched_skills:
            reasons.append(f"Strong overlap in core competencies: {', '.join(matched_skills[:4])}.")
        if cosine_sim > 0.7:
            reasons.append("High semantic alignment with your stated career trajectory and technical background.")
        if profile_data.get("workplace_preference", "Remote") == job_data.get("workplace_type", "Remote"):
            reasons.append("Location preference matches (Remote).")

        return {
            "match_score": percentage_score,
            "matched_skills": matched_skills,
            "missing_skills": missing_skills[:5],
            "reasoning": " ".join(reasons) or "Moderate technical skill overlap."
        }

    def _cosine_similarity(self, vec_a: List[float], vec_b: List[float]) -> float:
        a = np.array(vec_a)
        b = np.array(vec_b)
        norm_a = np.linalg.norm(a)
        norm_b = np.linalg.norm(b)
        if norm_a == 0 or norm_b == 0:
            return 0.5
        dot = np.dot(a, b)
        return float(max(min(dot / (norm_a * norm_b), 1.0), 0.0))

ranking_agent = JobRankingAgent()
