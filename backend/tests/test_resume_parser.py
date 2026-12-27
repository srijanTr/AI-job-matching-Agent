"""Resume parsing tests using a generated DOCX fixture."""
from __future__ import annotations

import pytest

from app.ai.resume_parser import extract_text, parse_resume

SAMPLE_RESUME_TEXT = """
Aarav Sharma
aarav.sharma@example.com | +91 98765 43210 | github.com/aaravsharma

SUMMARY
Motivated computer science graduate with hands-on Python and web development experience.

EDUCATION
B.Tech in Computer Science, Indian Institute of Technology (2021-2025), CGPA 8.4

SKILLS
Technical Skills: Python, SQL, React, JavaScript, Git, Docker, REST API
Soft Skills: Communication, Teamwork, Problem Solving

EXPERIENCE
Software Engineering Intern, TechNova Solutions (Jun 2024 - Aug 2024)
- Built REST APIs with FastAPI and PostgreSQL serving 10k requests per day
- Improved query performance by 35% through indexing

PROJECTS
Job Portal - Full stack job board built with React, Node.js and MongoDB
Resume Parser - NLP-based resume information extraction using Python

CERTIFICATIONS
AWS Cloud Practitioner (2024)

ACHIEVEMENTS
Winner - National Hackathon 2024 among 200+ teams
"""


@pytest.fixture(scope="module")
def docx_path(tmp_path_factory):
    """Create a real DOCX fixture file for extraction testing."""
    docx = pytest.importorskip("docx")
    path = tmp_path_factory.mktemp("resume") / "sample_resume.docx"
    document = docx.Document()
    for line in SAMPLE_RESUME_TEXT.strip().splitlines():
        document.add_paragraph(line)
    document.save(str(path))
    return path


def test_extract_text_from_docx(docx_path):
    text = extract_text(docx_path)
    assert "Aarav Sharma" in text
    assert "Python" in text


def test_unsupported_extension(tmp_path):
    fake = tmp_path / "resume.txt"
    fake.write_text("some text")
    with pytest.raises(ValueError):
        extract_text(fake)


def test_parse_name_email_phone():
    data = parse_resume(SAMPLE_RESUME_TEXT)
    assert data["name"] == "Aarav Sharma"
    assert data["email"] == "aarav.sharma@example.com"
    assert data["phone"] is not None


def test_parse_skills():
    data = parse_resume(SAMPLE_RESUME_TEXT)
    technical = set(data["technical_skills"])
    assert {"Python", "SQL", "React", "Git", "Docker"} <= technical
    assert "Communication" in data["soft_skills"]


def test_parse_education_and_sections():
    data = parse_resume(SAMPLE_RESUME_TEXT)
    assert data["degree"] == "Bachelor's"
    assert data["graduation_year"] == 2025
    assert "education" in data["sections_found"]
    assert "projects" in data["sections_found"]


def test_parse_does_not_invent_missing_fields():
    minimal = "John Doe\njohn@x.com\n\nI know Python."
    data = parse_resume(minimal)
    assert data["email"] == "john@x.com"
    assert data["degree"] is None
    assert data["graduation_year"] is None
    assert data["certifications"] == []


def test_empty_text():
    data = parse_resume("")
    assert data["name"] is None
    assert data["email"] is None
    assert data["technical_skills"] == []