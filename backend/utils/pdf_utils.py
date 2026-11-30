import io
import re
from pypdf import PdfReader  # type: ignore

def clean_extracted_text(text: str) -> str:
    """
    Cleans raw PDF text by normalizing ligatures, bullet characters, hyphenations,
    and irregular whitespace from multi-column/custom layouts.
    """
    if not text:
        return ""

    # Remove null bytes and non-printable control characters (except newline, tab)
    text = text.replace("\x00", "")
    text = re.sub(r"[\x01-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)

    # Normalize unicode ligatures
    ligatures = {
        "\ufb00": "ff",
        "\ufb01": "fi",
        "\ufb02": "fl",
        "\ufb03": "ffi",
        "\ufb04": "ffl",
        "\ufb05": "ft",
        "\ufb06": "st",
    }
    for lig, replacement in ligatures.items():
        text = text.replace(lig, replacement)

    # Normalize various bullet glyphs and symbols across fonts to standard "- "
    bullet_pattern = r"[\u2022\u2023\u25E6\u2043\u2219\u25AA\u25AB\u25CF\u25CB\u25A0\u25A1\u25C6\u25C7\u27A4\u279C\u2794\u27A2\u2713\u2714\u25B8\u25B9\u25B6\u25B7\uf0b7\uf0a7\uf0d8\x95\xb7]"
    text = re.sub(bullet_pattern, " - ", text)

    # Normalize non-breaking spaces and zero-width spaces
    text = re.sub(r"[\xa0\u200b\u200c\u200d\ufeff\u202f]", " ", text)

    # Fix hyphenated words broken across line breaks (e.g. 'imple-\nmentation' -> 'implementation')
    text = re.sub(r"(\b\w+)-\n\s*(\w+\b)", r"\1\2", text)

    # Fix line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # Collapse horizontal spaces while keeping structure
    text = re.sub(r"[ \t]{3,}", "  ", text)

    # Clean up excessive blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def extract_text_from_pdf(file_bytes_or_stream) -> str:
    """
    Adaptable multi-strategy PDF text extractor for modern, complex, multi-column,
    and rotated PDF layouts.
    """
    if isinstance(file_bytes_or_stream, (bytes, bytearray)):
        stream = io.BytesIO(file_bytes_or_stream)
    else:
        stream = file_bytes_or_stream

    try:
        reader = PdfReader(stream, strict=False)
    except Exception:
        return ""

    text_parts = []

    for page in reader.pages:
        page_text = ""
        # Strategy 1: Layout extraction mode (best for 2-column & multi-column resumes)
        try:
            layout_text = page.extract_text(extraction_mode="layout")
            if layout_text and len(layout_text.strip()) > 20:
                page_text = layout_text
        except Exception:
            page_text = ""

        # Strategy 2: Standard extraction mode if layout mode returned insufficient text
        if not page_text or len(page_text.strip()) < 20:
            try:
                std_text = page.extract_text()
                if std_text and len(std_text.strip()) > len(page_text.strip()):
                    page_text = std_text
            except Exception:
                pass

        # Strategy 3: Multi-orientation fallback (for rotated documents / scans)
        if not page_text or len(page_text.strip()) < 20:
            try:
                rotated_text = page.extract_text(orientations=(0, 90, 180, 270))
                if rotated_text and len(rotated_text.strip()) > len(page_text.strip()):
                    page_text = rotated_text
            except Exception:
                pass

        if page_text:
            text_parts.append(page_text)

    # Strategy 4: Check if PDF has interactive form fields (e.g. Acrobat form resumes)
    try:
        form_fields = reader.get_form_text_fields()
        if form_fields:
            field_lines = [f"{k}: {v}" for k, v in form_fields.items() if v]
            if field_lines:
                text_parts.append("\n".join(field_lines))
    except Exception:
        pass

    full_text = "\n\n".join(text_parts)
    return clean_extracted_text(full_text)


def resume_to_text(r: dict) -> str:
    """Turn the structured resume dictionary into plain text for ATS review."""
    if not isinstance(r, dict):
        return ""
        
    lines = []
    full_name = r.get("fullName", "")
    contact_parts = [
        r.get("email"),
        r.get("phone"),
        r.get("location"),
        *(r.get("links") or [])
    ]
    contact_str = " | ".join([p for p in contact_parts if p])
    
    if full_name:
        lines.append(full_name)
    if contact_str:
        lines.append(contact_str)
        
    if r.get("summary"):
        lines.extend(["\nSUMMARY", r.get("summary")])
        
    skills = r.get("skills")
    if skills:
        lines.extend(["\nSKILLS", ", ".join(skills)])
        
    experience = r.get("experience")
    if experience:
        lines.append("\nEXPERIENCE")
        for e in experience:
            title = e.get("title", "")
            company = e.get("company", "")
            location = e.get("location", "")
            start = e.get("start", "")
            end = e.get("end", "")
            lines.append(f"{title} - {company}, {location} ({start} - {end})")
            for b in (e.get("bullets") or []):
                lines.append(f"- {b}")
                
    projects = r.get("projects")
    if projects:
        lines.append("\nPROJECTS")
        for p in projects:
            name = p.get("name", "")
            tech = p.get("tech", "")
            lines.append(f"{name} ({tech})")
            for b in (p.get("bullets") or []):
                lines.append(f"- {b}")
                
    education = r.get("education")
    if education:
        lines.append("\nEDUCATION")
        for ed in education:
            degree = ed.get("degree", "")
            school = ed.get("school", "")
            start = ed.get("start", "")
            end = ed.get("end", "")
            grade = ed.get("grade", "")
            lines.append(f"{degree} - {school} ({start} - {end}) {grade}".strip())
            
    certifications = r.get("certifications")
    if certifications:
        lines.extend(["\nCERTIFICATIONS", ", ".join(certifications)])
        
    return "\n".join(lines)
