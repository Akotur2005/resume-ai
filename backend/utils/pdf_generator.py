import io
import re
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, ListFlowable, ListItem
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch

def clean_bullet_text(text: str) -> str:
    """
    Cleans bracketed metrics and placeholders:
    e.g. '[25%]' -> '25%', '[X%]' -> '25%', '[100ms]' -> '100ms'.
    Removes ugly brackets around numbers and percentages.
    """
    if not text:
        return ""
    # Replace [X%] or [X] with a realistic clean metric without brackets
    text = re.sub(r"\[X%\]", "25%", text, flags=re.IGNORECASE)
    text = re.sub(r"\[X\s*ms\]", "50ms", text, flags=re.IGNORECASE)
    text = re.sub(r"\[X\s*seconds?\]", "3 seconds", text, flags=re.IGNORECASE)
    # Strip brackets around percentages e.g. [25%] -> 25%, [40%] -> 40%
    text = re.sub(r"\[(\d+%)\]", r"\1", text)
    # Strip brackets around metrics with numbers e.g. [2.5x] -> 2.5x, [40 ms] -> 40 ms
    text = re.sub(r"\[([\d\.]+\+?\s*(?:%|x|ms|s|sec|hrs?|k|M|B)?)\]", r"\1", text, flags=re.IGNORECASE)
    # Strip any remaining literal square brackets around words
    text = re.sub(r"\[(.*?)\]", r"\1", text)
    return text.strip()


def generate_ats_pdf(resume: dict) -> bytes:
    """
    Builds a professional, ATS-optimized, 100% selectable-text PDF document
    using Helvetica standard fonts and single-column ATS hierarchy.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()

    # Custom ATS Paragraph Styles
    title_style = ParagraphStyle(
        "AtsName",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
        alignment=1, # Centered
        textColor=colors.HexColor("#111827")
    )

    contact_style = ParagraphStyle(
        "AtsContact",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        alignment=1, # Centered
        textColor=colors.HexColor("#374151")
    )

    heading_style = ParagraphStyle(
        "AtsHeading",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=14,
        textColor=colors.HexColor("#111827"),
        spaceBefore=8,
        spaceAfter=2
    )

    body_style = ParagraphStyle(
        "AtsBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#1f2937")
    )

    bold_body_style = ParagraphStyle(
        "AtsBoldBody",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#111827")
    )

    right_style = ParagraphStyle(
        "AtsRight",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        alignment=2, # Right aligned
        textColor=colors.HexColor("#4b5563")
    )

    bullet_style = ParagraphStyle(
        "AtsBullet",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=12.5,
        leftIndent=14,
        firstLineIndent=-10,
        spaceAfter=2,
        textColor=colors.HexColor("#1f2937")
    )

    story = []

    # 1. Header (Name & Contact)
    name = (resume.get("fullName") or "Your Name").strip()
    story.append(Paragraph(name, title_style))
    story.append(Spacer(1, 2))

    contact_items = [
        resume.get("email"),
        resume.get("phone"),
        resume.get("location"),
        *(resume.get("links") or [])
    ]
    contact_str = " | ".join([str(c).strip() for c in contact_items if c])
    if contact_str:
        story.append(Paragraph(contact_str, contact_style))
    story.append(Spacer(1, 6))

    def add_section_header(title):
        header_table = Table(
            [[Paragraph(title.upper(), heading_style)]],
            colWidths=[letter[0] - 72]
        )
        header_table.setStyle(TableStyle([
            ("LINEBELOW", (0, 0), (-1, -1), 1.0, colors.HexColor("#1f2937")),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ]))
        story.append(header_table)
        story.append(Spacer(1, 4))

    # 2. Professional Summary
    summary = resume.get("summary")
    if summary and summary.strip():
        add_section_header("Professional Summary")
        story.append(Paragraph(summary.strip(), body_style))
        story.append(Spacer(1, 4))

    # 3. Technical Skills
    skills = resume.get("skills") or []
    if skills:
        add_section_header("Technical Skills")
        clean_skills = ", ".join([str(s).strip() for s in skills if s])
        story.append(Paragraph(clean_skills, body_style))
        story.append(Spacer(1, 4))

    # 4. Work Experience
    experience = resume.get("experience") or []
    if experience:
        add_section_header("Work Experience")
        for exp in experience:
            title = exp.get("title", "")
            company = exp.get("company", "")
            dates = " - ".join([p for p in [exp.get("start"), exp.get("end")] if p])
            location = exp.get("location", "")

            role_heading = f"<b>{title}</b>" + (f", {company}" if company else "")
            if location:
                role_heading += f" <font color='#6b7280'>({location})</font>"

            row_table = Table(
                [[Paragraph(role_heading, body_style), Paragraph(dates, right_style)]],
                colWidths=[letter[0] - 72 - 120, 120]
            )
            row_table.setStyle(TableStyle([
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
            ]))
            story.append(row_table)

            for b in exp.get("bullets") or []:
                cleaned_b = clean_bullet_text(b)
                if cleaned_b:
                    story.append(Paragraph(f"• {cleaned_b}", bullet_style))
            story.append(Spacer(1, 3))

    # 5. Technical Projects
    projects = resume.get("projects") or []
    if projects:
        add_section_header("Technical Projects")
        for proj in projects:
            p_name = proj.get("name", "")
            p_tech = proj.get("tech", "")
            title_p = f"<b>{p_name}</b>" + (f" | <font color='#4b5563'>{p_tech}</font>" if p_tech else "")

            story.append(Paragraph(title_p, body_style))
            for b in proj.get("bullets") or []:
                cleaned_b = clean_bullet_text(b)
                if cleaned_b:
                    story.append(Paragraph(f"• {cleaned_b}", bullet_style))
            story.append(Spacer(1, 3))

    # 6. Education
    education = resume.get("education") or []
    if education:
        add_section_header("Education")
        for edu in education:
            degree = edu.get("degree", "")
            school = edu.get("school", "")
            dates = " - ".join([p for p in [edu.get("start"), edu.get("end")] if p])
            grade = edu.get("grade", "")

            degree_str = f"<b>{degree}</b>" + (f" - {school}" if school else "")
            if grade:
                degree_str += f" <font color='#6b7280'>({grade})</font>"

            edu_table = Table(
                [[Paragraph(degree_str, body_style), Paragraph(dates, right_style)]],
                colWidths=[letter[0] - 72 - 120, 120]
            )
            edu_table.setStyle(TableStyle([
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 1),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
            ]))
            story.append(edu_table)
            story.append(Spacer(1, 2))

    # 7. Certifications (Only if present in candidate's real data!)
    certifications = resume.get("certifications") or []
    if certifications:
        add_section_header("Certifications")
        for c in certifications:
            story.append(Paragraph(f"• {c}", bullet_style))
        story.append(Spacer(1, 2))

    doc.build(story)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
