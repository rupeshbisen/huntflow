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
