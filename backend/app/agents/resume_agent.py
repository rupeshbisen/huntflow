import os
from typing import Dict, Any, List
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from backend.app.core.utils import extract_skill_names


class ResumeAgent:
    """
    Generates ATS-compliant resumes (PDF) and cover letters
    from the candidate's real saved CandidateProfile without dummy personal data.
    """

    def generate_tailored_cover_letter(self, job: Dict[str, Any], profile: Dict[str, Any]) -> str:
        name = (profile.get("full_name") or "").strip()
        email = (profile.get("email") or "").strip()
        phone = (profile.get("phone") or "").strip()
        company = job.get("company") or "Hiring Team"
        title = job.get("title") or "Role"
        skills = profile.get("skills") or []
        top_skills = extract_skill_names(skills, limit=4)
        skills_phrase = f" and expertise in {', '.join(top_skills)}" if top_skills else ""

        contact_footer = " | ".join([p for p in [email, phone] if p])

        return (
            f"Dear Hiring Team at {company},\n\n"
            f"I am writing to apply for the {title} position. With my background in software engineering"
            f"{skills_phrase}, I am excited about the opportunity to contribute to {company}.\n\n"
            f"{(profile.get('summary') or '').strip()}\n\n"
            f"Sincerely,\n{name}\n{contact_footer}\n"
        )

    def generate_ats_resume_pdf(self, job: Dict[str, Any], profile: Dict[str, Any], output_path: str) -> str:
        """
        Compiles an ATS-friendly PDF resume strictly from the candidate's real profile data.
        """
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        doc = SimpleDocTemplate(
            output_path,
            pagesize=letter,
            rightMargin=36,
            leftMargin=36,
            topMargin=36,
            bottomMargin=36,
        )

        styles = getSampleStyleSheet()

        name_style = ParagraphStyle(
            "ATS_Name",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=20,
            leading=24,
            textColor=colors.HexColor("#0F172A"),
            alignment=1,
        )
        contact_style = ParagraphStyle(
            "ATS_Contact",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#475569"),
            alignment=1,
        )
        section_heading = ParagraphStyle(
            "ATS_SectionHeading",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=14,
            textColor=colors.HexColor("#0284C7"),
            spaceBefore=10,
            spaceAfter=4,
        )
        body_style = ParagraphStyle(
            "ATS_Body",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13,
            textColor=colors.HexColor("#1E293B"),
        )
        job_title_style = ParagraphStyle(
            "ATS_JobTitle",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=13,
            textColor=colors.HexColor("#0F172A"),
        )

        story: List[Any] = []

        # 1. Real Header (Name & Contact Links)
        full_name = (profile.get("full_name") or "Candidate").strip()
        contact_parts = [
            p.strip()
            for p in [
                profile.get("email") or "",
                profile.get("phone") or "",
                profile.get("location") or "",
                profile.get("linkedin_url") or "",
                profile.get("github_url") or "",
                profile.get("portfolio_url") or "",
            ]
            if p and p.strip()
        ]
        story.append(Paragraph(full_name, name_style))
        if contact_parts:
            story.append(Spacer(1, 4))
            story.append(Paragraph(" | ".join(contact_parts), contact_style))
        story.append(Spacer(1, 6))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CBD5E1"), spaceAfter=8))

        # 2. Professional Summary
        summary = (profile.get("summary") or profile.get("headline") or "").strip()
        if summary:
            story.append(Paragraph("PROFESSIONAL SUMMARY", section_heading))
            story.append(Paragraph(summary, body_style))
            story.append(Spacer(1, 8))

        # 3. Technical Skills (prioritizing overlap with job tags)
        skills = profile.get("skills") or []
        skill_names = extract_skill_names(skills)
        if skill_names:
            job_text = f"{job.get('title', '')} {job.get('description', '')} {' '.join(str(t) for t in (job.get('tags') or []) if t)}".lower()
            prioritized = sorted(skill_names, key=lambda s: (0 if s.lower() in job_text else 1))
            story.append(Paragraph("TECHNICAL SKILLS", section_heading))
            story.append(Paragraph(f"<b>Core Technologies:</b> {', '.join(prioritized)}", body_style))
            story.append(Spacer(1, 8))

        # 4. Real Work Experience
        experiences = profile.get("experience") or []
        if experiences:
            story.append(Paragraph("PROFESSIONAL EXPERIENCE", section_heading))
            for exp in experiences:
                company = exp.get("company", "")
                role = exp.get("role", "")
                dates = exp.get("dates", "")
                header_text = f"<b>{role}</b>" + (f" — {company}" if company else "") + (f" <i>({dates})</i>" if dates else "")
                story.append(Paragraph(header_text, job_title_style))
                for bullet in exp.get("bullets") or []:
                    story.append(Paragraph(f"• {bullet}", body_style))
                story.append(Spacer(1, 6))

        # 5. Real Education
        education = profile.get("education") or []
        if education:
            story.append(Paragraph("EDUCATION", section_heading))
            for edu in education:
                school = edu.get("school", "")
                degree = edu.get("degree", "")
                year = edu.get("year", "")
                line = f"<b>{degree}</b>" + (f", {school}" if school else "") + (f" ({year})" if year else "")
                story.append(Paragraph(line, body_style))

        doc.build(story)
        return output_path


resume_agent = ResumeAgent()
