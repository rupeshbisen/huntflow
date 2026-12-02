import io
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from typing import Any, Dict, List, Optional

from backend.app.core.llm_gateway import llm_gateway

COMMON_SKILLS = [
    "Python", "TypeScript", "JavaScript", "Java", "Go", "Rust", "C++", "C#", "Ruby", "PHP", "SQL",
    "React", "Next.js", "Vue", "Angular", "Node.js", "FastAPI", "Django", "Flask", "Spring Boot",
    "Express", "NestJS", "GraphQL", "REST API", "PostgreSQL", "MySQL", "MongoDB", "Redis",
    "Docker", "Kubernetes", "AWS", "GCP", "Azure", "Terraform", "CI/CD", "GitHub Actions",
    "Linux", "Git", "Playwright", "Selenium", "PyTorch", "TensorFlow", "LangChain", "OpenAI",
    "Tailwind CSS", "HTML", "CSS", "Microservices", "Kafka", "RabbitMQ", "Elasticsearch",
    "Figma", "Product Management", "Agile", "Scrum", "Data Analysis", "Pandas", "Spark",
]

SECTION_HEADERS = {
    "summary": re.compile(r"^(summary|professional summary|about|profile|objective)\b[:\s]*$", re.I),
    "skills": re.compile(r"^(skills|technical skills|core competencies|tech stack|technologies)\b[:\s]*$", re.I),
    "experience": re.compile(r"^(experience|work experience|employment|professional experience|career history)\b[:\s]*$", re.I),
    "education": re.compile(r"^(education|academic background|qualifications)\b[:\s]*$", re.I),
    "projects": re.compile(r"^(projects|key projects|selected projects)\b[:\s]*$", re.I),
}

DATE_RANGE_RE = re.compile(
    r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|\b\d{4})\s*[-–—to]+\s*"
    r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|\b\d{4}|Present|Current|Now)",
    re.I,
)


def extract_text_from_resume(filename: str, content: bytes) -> str:
    """Extract plain text from PDF, DOCX, or TXT/MD resume bytes."""
    ext = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in (filename or "") else ""

    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(content))
        pages = []
        for page in reader.pages:
            txt = page.extract_text() or ""
            if txt.strip():
                pages.append(txt)
        return "\n".join(pages).strip()

    if ext == ".docx":
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
        paragraphs: List[str] = []
        for p in root.iter():
            if p.tag.endswith("}p"):
                runs = [node.text for node in p.iter() if node.tag.endswith("}t") and node.text]
                line = "".join(runs).strip()
                if line:
                    paragraphs.append(line)
        return "\n".join(paragraphs).strip()

    return content.decode("utf-8", errors="ignore").strip()


def _heuristic_parse(text: str) -> Dict[str, Any]:
    """Deterministic regex & section-based resume parser used when no LLM is active."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    email_m = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)
    email = email_m.group(0) if email_m else ""

    phone_m = re.search(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3,5}\)?[\s.-]?)?\d{3,5}[\s.-]?\d{4}", text)
    phone = phone_m.group(0).strip() if phone_m else ""

    linkedin_m = re.search(r"https?://(?:www\.)?linkedin\.com/in/[A-Za-z0-9_.-]+/?", text, re.I)
    linkedin_url = linkedin_m.group(0) if linkedin_m else ""

    github_m = re.search(r"https?://(?:www\.)?github\.com/[A-Za-z0-9_.-]+/?", text, re.I)
    github_url = github_m.group(0) if github_m else ""

    portfolio_url = ""
    for url_m in re.finditer(r"https?://[^\s,)>]+", text, re.I):
        u = url_m.group(0).rstrip(".")
        low = u.lower()
        if "linkedin.com" not in low and "github.com" not in low:
            portfolio_url = u
            break

    full_name = ""
    headline = ""
    location = ""
    for ln in lines[:5]:
        if email and email in ln:
            continue
        if "http" in ln.lower() or re.search(r"\d{4}", ln):
            continue
        if not full_name and 2 <= len(ln.split()) <= 5 and len(ln) <= 60:
            full_name = ln
            continue
        if full_name and not headline and len(ln) <= 120:
            headline = ln
            break

    # Split into sections
    sections: Dict[str, List[str]] = {"top": [], "summary": [], "skills": [], "experience": [], "education": [], "projects": []}
    current_sec = "top"
    for ln in lines:
        matched_sec: Optional[str] = None
        for sec_name, pat in SECTION_HEADERS.items():
            if pat.match(ln):
                matched_sec = sec_name
                break
        if matched_sec:
            current_sec = matched_sec
            continue
        sections[current_sec].append(ln)

    summary = " ".join(sections["summary"][:6])[:1200]

    # Skills: from Skills section tokens + common skills detected anywhere in resume
    found_skills: List[Dict[str, Any]] = []
    seen_skills: set[str] = set()
    skills_block = " ".join(sections["skills"])
    for raw_tok in re.split(r"[,|•·/;\n]+", skills_block):
        tok = raw_tok.strip(" :-•\t")
        if 1 < len(tok) <= 35 and tok.lower() not in seen_skills and not tok.lower().startswith(("skills", "languages", "tools")):
            seen_skills.add(tok.lower())
            found_skills.append({"name": tok, "category": "Resume", "years": 2})

    text_low = text.lower()
    for sk in COMMON_SKILLS:
        if sk.lower() in seen_skills:
            continue
        if re.search(rf"(?<![a-z0-9]){re.escape(sk.lower())}(?![a-z0-9])", text_low):
            seen_skills.add(sk.lower())
            found_skills.append({"name": sk, "category": "Technical", "years": 2})

    # Experience entries
    experience: List[Dict[str, Any]] = []
    current_exp: Optional[Dict[str, Any]] = None
    for ln in sections["experience"]:
        date_m = DATE_RANGE_RE.search(ln)
        if date_m:
            if current_exp:
                experience.append(current_exp)
            dates = f"{date_m.group(1)} - {date_m.group(2)}"
            header = DATE_RANGE_RE.sub("", ln).strip(" |-–—,")
            parts = [p.strip() for p in re.split(r"\s+at\s+|\s*[|@–—-]\s*", header) if p.strip()]
            role = parts[0] if parts else (headline or "Role")
            company = parts[1] if len(parts) > 1 else ""
            current_exp = {"role": role[:120], "company": company[:120], "dates": dates, "bullets": []}
        elif current_exp is not None:
            clean_b = ln.lstrip("•-*▪◦ ").strip()
            if clean_b and len(current_exp["bullets"]) < 5:
                current_exp["bullets"].append(clean_b[:300])
    if current_exp:
        experience.append(current_exp)

    # Education entries
    education: List[Dict[str, Any]] = []
    for ln in sections["education"][:6]:
        yr_m = re.search(r"\b(19\d{2}|20\d{2})\b", ln)
        year = yr_m.group(1) if yr_m else ""
        if any(k in ln.lower() for k in ("university", "college", "institute", "school", "b.tech", "b.e", "b.s", "m.s", "m.tech", "bachelor", "master", "phd", "degree")):
            education.append({"school": ln[:120], "degree": ln[:120], "year": year})

    target_roles: List[str] = []
    if headline:
        for part in re.split(r"[|,/•]+", headline):
            p = part.strip()
            if 3 <= len(p) <= 60 and p not in target_roles:
                target_roles.append(p)
    if not target_roles and experience:
        for exp in experience[:2]:
            if exp.get("role") and exp["role"] not in target_roles:
                target_roles.append(exp["role"])

    return {
        "full_name": full_name,
        "email": email,
        "phone": phone,
        "location": location,
        "headline": headline,
        "summary": summary,
        "linkedin_url": linkedin_url,
        "github_url": github_url,
        "portfolio_url": portfolio_url,
        "skills": found_skills[:20],
        "target_roles": target_roles[:5],
        "experience": experience[:6],
        "education": education[:4],
    }


async def parse_resume_text(text: str) -> Dict[str, Any]:
    """Parse resume text into structured Master Profile fields using LLM if configured, else heuristic parser."""
    heuristic = _heuristic_parse(text)
    if llm_gateway.get_active_provider() == "offline":
        return heuristic

    prompt = (
        "Extract structured candidate profile JSON from the resume text below. "
        "Return ONLY valid JSON with these keys: "
        '{"full_name":"","email":"","phone":"","location":"","headline":"","summary":"",'
        '"linkedin_url":"","github_url":"","portfolio_url":"",'
        '"target_roles":[""],'
        '"skills":[{"name":"","category":"Technical","years":2}],'
        '"experience":[{"company":"","role":"","dates":"","bullets":[""]}],'
        '"education":[{"school":"","degree":"","year":""}]}.\n\n'
        f"RESUME TEXT:\n{text[:8000]}"
    )
    raw = await llm_gateway.generate_completion(
        prompt=prompt,
        system_prompt="You are a precise resume parser. Output strictly valid JSON with no markdown fences.",
        temperature=0.1,
        max_tokens=1800,
    )
    if not raw:
        return heuristic

    try:
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.I)
        parsed = json.loads(cleaned)
        if not isinstance(parsed, dict):
            return heuristic
        for k, v in heuristic.items():
            if not parsed.get(k) and v:
                parsed[k] = v
        return parsed
    except Exception:
        return heuristic
