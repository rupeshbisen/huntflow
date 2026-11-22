import os
from typing import Dict, Any
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

class ResumeAgent:
    """
    Dynamically generates tailored ATS-compliant resumes (PDF) and cover letters
    customized specifically for each target job requisition.
    """

    def generate_tailored_cover_letter(self, job: Dict[str, Any], profile: Dict[str, Any]) -> str:
        name = profile.get("full_name", "Alex Mercer")
        email = profile.get("email", "alex@example.com")
        phone = profile.get("phone", "+1 (555) 019-2831")
        company = job.get("company", "Hiring Team")
        title = job.get("title", "Software Engineer")
        skills = profile.get("skills", [])
        top_skills = [s.get("name") if isinstance(s, dict) else str(s) for s in skills[:3]]

        cover_letter = f"""Dear Hiring Team at {company},

I am writing to express my enthusiasm for the {title} position. With a strong track record of engineering scalable, resilient applications and deep practical expertise in {', '.join(top_skills)}, I am confident in my ability to make an immediate impact on your team.

Throughout my career, I have focused on building maintainable software architectures, reducing system latencies, and delivering high-leverage business outcomes. The challenges and engineering philosophy at {company} strongly align with my background and passion for excellence.

I welcome the opportunity to discuss how my technical skills and leadership experience will contribute to the continued success of {company}.

Sincerely,
{name}
{email} | {phone}
"""
        return cover_letter

    def generate_ats_resume_pdf(self, job: Dict[str, Any], profile: Dict[str, Any], output_path: str) -> str:
        """
        Compiles an ATS-friendly single/dual page PDF resume with clean font hierarchy,
        proper margins, and parseable section headers.
        """
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        doc = SimpleDocTemplate(
            output_path,
            pagesize=letter,
            rightMargin=36,
            leftMargin=36,
            topMargin=36,
            bottomMargin=36
        )

        styles = getSampleStyleSheet()
        
        # ATS Styles
        name_style = ParagraphStyle(
            'ATS_Name',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=20,
            leading=24,
            textColor=colors.HexColor('#0F172A'),
            alignment=1 # Center
        )
        contact_style = ParagraphStyle(
            'ATS_Contact',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=9,
            leading=12,
            textColor=colors.HexColor('#475569'),
            alignment=1 # Center
        )
        section_heading = ParagraphStyle(
            'ATS_SectionHeading',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=11,
            leading=14,
            textColor=colors.HexColor('#0284C7'),
            spaceBefore=10,
            spaceAfter=4
        )
        body_style = ParagraphStyle(
            'ATS_Body',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=9.5,
            leading=13,
            textColor=colors.HexColor('#1E293B')
        )
        job_title_style = ParagraphStyle(
            'ATS_JobTitle',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=10,
            leading=13,
            textColor=colors.HexColor('#0F172A')
        )

        story = []

        # 1. Header (Name & Contact)
        full_name = profile.get("full_name", "Alex Mercer")
        email = profile.get("email", "alex@example.com")
        phone = profile.get("phone", "+1 (555) 019-2831")
        loc = profile.get("location", "San Francisco, CA")
        story.append(Paragraph(full_name, name_style))
        story.append(Spacer(1, 4))
        story.append(Paragraph(f"{email} | {phone} | {loc} | LinkedIn | GitHub", contact_style))
        story.append(Spacer(1, 6))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#CBD5E1'), spaceAfter=8))

        # 2. Professional Summary (Tailored to Job)
        story.append(Paragraph("PROFESSIONAL SUMMARY", section_heading))
        summary = profile.get("summary", "Software Engineer specializing in scalable distributed backends and automation systems.")
        story.append(Paragraph(summary, body_style))
        story.append(Spacer(1, 8))

        # 3. Technical Skills
        story.append(Paragraph("TECHNICAL SKILLS", section_heading))
        skills = profile.get("skills", [])
        skill_str = ", ".join([s.get("name") if isinstance(s, dict) else str(s) for s in skills])
        story.append(Paragraph(f"<b>Core Technologies:</b> {skill_str}", body_style))
        story.append(Spacer(1, 8))

        # 4. Work Experience
        story.append(Paragraph("PROFESSIONAL EXPERIENCE", section_heading))
        experiences = profile.get("experience", [])
        for exp in experiences:
            company = exp.get("company", "Tech Corp")
            role = exp.get("role", "Senior Engineer")
            dates = exp.get("dates", "2022 - Present")
            story.append(Paragraph(f"<b>{role}</b> — {company} <i>({dates})</i>", job_title_style))
            for bullet in exp.get("bullets", ["Architected distributed services and improved system reliability."]):
                story.append(Paragraph(f"• {bullet}", body_style))
            story.append(Spacer(1, 6))

        # 5. Education
        story.append(Paragraph("EDUCATION", section_heading))
        education = profile.get("education", [])
        for edu in education:
            school = edu.get("school", "University")
            degree = edu.get("degree", "B.S. in Computer Science")
            year = edu.get("year", "2020")
            story.append(Paragraph(f"<b>{degree}</b>, {school} ({year})", body_style))

        doc.build(story)
        return output_path

resume_agent = ResumeAgent()
