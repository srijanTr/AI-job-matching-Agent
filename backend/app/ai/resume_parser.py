"""Resume text extraction (PDF/DOCX) and NLP-based information extraction.

Extraction is heuristic and strictly evidence-based: only information
actually present in the document is returned.  Nothing is invented.
"""
from __future__ import annotations

import io
import re
from pathlib import Path

from app.ai.taxonomy import extract_skills
from app.ai.text_utils import (
    clean_text, extract_emails, extract_phones, extract_urls,
    extract_years_of_experience,
)

# --------------------------------------------------------------------------
# File-level extraction
# --------------------------------------------------------------------------

def extract_text_from_pdf(path: str | Path) -> str:
    """Extract text from a PDF using PyMuPDF."""
    import fitz  # PyMuPDF

    # From memory: a file opened by path stays locked on Windows if it is broken.
    doc = fitz.open(stream=Path(path).read_bytes(), filetype="pdf")
    try:
        return "\n".join(page.get_text("text") for page in doc)
    finally:
        doc.close()


def extract_text_from_docx(path: str | Path) -> str:
    """Extract text from a DOCX file using python-docx."""
    import docx

    document = docx.Document(io.BytesIO(Path(path).read_bytes()))
    paragraphs = [p.text for p in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                paragraphs.append(cell.text)
    return "\n".join(paragraphs)


def extract_text(path: str | Path) -> str:
    """Dispatch to the correct extractor based on file extension."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return extract_text_from_pdf(path)
    if suffix == ".docx":
        return extract_text_from_docx(path)
    raise ValueError(f"Unsupported resume file type: {suffix}")


# --------------------------------------------------------------------------
# Section detection helpers
# --------------------------------------------------------------------------

SECTION_PATTERNS = {
    "summary": r"(professional\s+)?summary|objective|profile|about\s+me",
    "education": r"educat|academic|qualifications?",
    "experience": r"(work\s+)?experience|employment|career",
    "internships": r"intern(ship)?s?",
    "projects": r"projects?",
    "skills": r"(technical\s+)?skills?|technologies|tech\s+stack",
    "certifications": r"certifications?|certificates?|licen[sc]es?",
    "achievements": r"achievements?|awards?|honors?|accomplishments?",
    "contact": r"contact|personal\s+(details|information)",
}


def _split_sections(text: str) -> dict[str, str]:
    """Split resume text into named sections using heading patterns."""
    lines = text.splitlines()
    sections: dict[str, list[str]] = {name: [] for name in SECTION_PATTERNS}
    current: str | None = None
    for line in lines:
        stripped = line.strip()
        lowered = stripped.lower()
        matched = None
        if stripped and len(stripped) <= 60:
            for name, pattern in SECTION_PATTERNS.items():
                if re.search(pattern, lowered) and len(stripped) < 50:
                    matched = name
                    break
        if matched:
            current = matched
            continue
        if current:
            sections[current].append(line)
    return {name: "\n".join(lines_).strip() for name, lines_ in sections.items()}


DEGREE_KEYWORDS = [
    ("phd", "PhD"), ("doctorate", "PhD"),
    ("master", "Master's"), ("m.tech", "Master's"), ("mca", "Master's"),
    ("mba", "MBA"), ("b.tech", "Bachelor's"), ("b.e.", "Bachelor's"),
    ("bachelor", "Bachelor's"), ("b.sc", "Bachelor's"), ("bca", "Bachelor's"),
    ("diploma", "Diploma"), ("high school", "High School"),
    ("12th", "High School"),
]

YEARS_RE = re.compile(r"(?:19|20)\d{2}")


def _extract_name(text: str) -> str | None:
    """Heuristic: first non-empty line that is not contact info, <= 5 words."""
    for line in text.splitlines()[:12]:
        stripped = line.strip()
        if not stripped or len(stripped) > 60:
            continue
        if "@" in stripped or extract_phones(stripped):
            continue
        if re.search(r"(resume|curriculum\s+vita|\bcv\b)", stripped, re.IGNORECASE):
            continue
        words = stripped.split()
        if 1 < len(words) <= 5 and re.fullmatch(r"[A-Za-z][A-Za-z.\s'-]*", stripped):
            if any(re.search(p, stripped.lower()) for p in SECTION_PATTERNS.values()):
                continue
            return stripped
    return None


def _extract_bullets(section_text: str, limit: int = 10) -> list[str]:
    """Return non-trivial lines from a section as list items."""
    items = []
    for line in section_text.splitlines():
        stripped = line.strip().lstrip("-•*–").strip()
        if len(stripped) >= 4:
            items.append(stripped)
        if len(items) >= limit:
            break
    return items


def parse_resume(text: str) -> dict:
    """Extract structured candidate data from resume text.

    Only returns fields whose evidence exists in the document; everything
    else is ``None``/empty.
    """
    text = text or ""
    sections = _split_sections(text)
    emails = extract_emails(text)
    phones = extract_phones(text)
    skills = extract_skills(text)

    education_text = sections.get("education") or ""
    degree = None
    for keyword, label in DEGREE_KEYWORDS:
        if keyword in education_text.lower():
            degree = label
            break
    years = YEARS_RE.findall(education_text)
    grad_year = int(max(years)) if years else None

    return {
        "name": _extract_name(text),
        "email": emails[0] if emails else None,
        "all_emails": emails,
        "phone": phones[0] if phones else None,
        "all_phones": phones,
        "links": extract_urls(text),
        "degree": degree,
        "graduation_year": grad_year,
        "technical_skills": [s["name"] for s in skills if s["category"] == "technical"],
        "soft_skills": [s["name"] for s in skills if s["category"] == "soft"],
        "languages_listed": [s["name"] for s in skills if s["category"] == "language"],
        "projects": _extract_bullets(sections.get("projects", "")),
        "experience": _extract_bullets(sections.get("experience", "")),
        "internships": _extract_bullets(sections.get("internships", "")),
        "certifications": _extract_bullets(sections.get("certifications", "")),
        "achievements": _extract_bullets(sections.get("achievements", "")),
        "summary": sections.get("summary") or None,
        "years_of_experience": extract_years_of_experience(text),
        "word_count": len(text.split()),
        "sections_found": sorted(k for k, v in sections.items() if v),
    }