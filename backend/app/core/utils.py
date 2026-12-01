from typing import Any, List, Optional


def extract_skill_names(skills: Any, limit: Optional[int] = None) -> List[str]:
    """Safely extract non-empty skill names as strict List[str] from profile skills data."""
    if not skills or not isinstance(skills, list):
        return []
    subset = skills[:limit] if limit is not None else skills
    names: List[str] = []
    for s in subset:
        if isinstance(s, dict):
            val = s.get("name")
            if val:
                names.append(str(val))
        elif s:
            names.append(str(s))
    return names


def is_master_profile_ready(profile: Any) -> bool:
    """Return True when required Master Profile fields (name, email, and role/headline/skills) are filled."""
    if not profile:
        return False
    full_name = str(getattr(profile, "full_name", "") or "").strip()
    email = str(getattr(profile, "email", "") or "").strip()
    if not full_name or not email:
        return False
    headline = str(getattr(profile, "headline", "") or "").strip()
    target_roles = [r for r in (getattr(profile, "target_roles", None) or []) if str(r or "").strip()]
    skills = extract_skill_names(getattr(profile, "skills", None))
    return bool(headline or target_roles or skills)
