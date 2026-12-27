"""API integration tests: jobs, resume upload, matching, applications."""
from __future__ import annotations

import io

import pytest


@pytest.fixture(scope="module", autouse=True)
def seeded_data(client):
    """Seed sample jobs + an admin for API-level tests."""
    from app.database.seed import seed

    seed()
    yield


def _make_docx_bytes(text: str) -> io.BytesIO:
    docx = pytest.importorskip("docx")
    buffer = io.BytesIO()
    document = docx.Document()
    for line in text.splitlines():
        document.add_paragraph(line)
    document.save(buffer)
    buffer.seek(0)
    return buffer


RESUME_TEXT = """
Riya Verma
riya.verma@example.com | +91 91234 56789

EDUCATION
B.Tech Computer Science, Delhi Technological University (2020-2024)

SKILLS
Python, SQL, React, JavaScript, Git, REST API, Docker

PROJECTS
E-commerce Dashboard - React and Node.js application with REST API
Chat Bot - Python NLP chatbot using scikit-learn

EXPERIENCE
Data Analyst Intern, DataSphere (2023)
- Cleaned and analyzed datasets with Python and SQL
"""


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_job_list(client, auth_headers):
    response = client.get("/api/jobs", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] >= 1
    job = body["items"][0]
    assert job["source"] == "sample"  # demo data clearly labeled
    assert job["required_skills"]


def test_job_search_filter(client, auth_headers):
    response = client.get("/api/jobs/search", params={"skill": "Python"},
                          headers=auth_headers)
    assert response.status_code == 200
    for item in response.json()["items"]:
        assert any("python" in s.lower() for s in item["required_skills"])


def test_job_detail_and_404(client, auth_headers):
    jobs = client.get("/api/jobs", headers=auth_headers).json()["items"]
    job_id = jobs[0]["id"]
    assert client.get(f"/api/jobs/{job_id}", headers=auth_headers).status_code == 200
    assert client.get("/api/jobs/999999", headers=auth_headers).status_code == 404


def test_invalid_file_upload_rejected(client, auth_headers):
    response = client.post(
        "/api/resume/upload",
        files={"file": ("resume.exe", io.BytesIO(b"MZ..."), "application/octet-stream")},
        headers=auth_headers,
    )
    assert response.status_code == 415


def test_resume_upload_and_analyze(client, auth_headers):
    response = client.post(
        "/api/resume/upload",
        files={"file": ("riya.docx", _make_docx_bytes(RESUME_TEXT),
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        headers=auth_headers,
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["extracted"]["email"] == "riya.verma@example.com"
    assert "Python" in body["extracted"]["technical_skills"]
    assert body["report"]["quality_score"] > 0


def test_empty_resume_rejected(client, auth_headers):
    response = client.post(
        "/api/resume/upload",
        files={"file": ("empty.docx", _make_docx_bytes("Hi"), "application/octet-stream")},
        headers=auth_headers,
    )
    assert response.status_code == 422


def test_recommendations_ranked(client, auth_headers):
    response = client.get("/api/jobs/recommendations", headers=auth_headers)
    assert response.status_code == 200
    recs = response.json()["recommendations"]
    assert recs, "Expected recommendations for seeded sample jobs."
    scores = [r["overall_score"] for r in recs]
    assert scores == sorted(scores, reverse=True)
    assert all(0 <= s <= 100 for s in scores)


def test_matching_analyze_explainable(client, auth_headers):
    jobs = client.get("/api/jobs", headers=auth_headers).json()["items"]
    response = client.post("/api/matching/analyze",
                           json={"job_id": jobs[0]["id"]}, headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert 0 <= body["overall_score"] <= 100
    assert body["explanation"]
    assert set(body["component_scores"]) == {
        "technical_skills", "education", "experience",
        "projects", "role_relevance", "location_preferences",
    }


def test_matching_missing_job_404(client, auth_headers):
    response = client.post("/api/matching/analyze", json={"job_id": 999999},
                           headers=auth_headers)
    assert response.status_code == 404


def test_application_lifecycle(client, auth_headers):
    created = client.post("/api/applications", json={
        "company_name": "TechNova Solutions",
        "job_title": "Junior Python Backend Developer",
        "status": "applied",
    }, headers=auth_headers)
    assert created.status_code == 201
    app_id = created.json()["id"]

    updated = client.patch(f"/api/applications/{app_id}/update-status",
                           json={"status": "interview"}, headers=auth_headers)
    assert updated.status_code == 200
    assert updated.json()["status"] == "interview"

    listed = client.get("/api/applications", headers=auth_headers)
    assert any(a["id"] == app_id for a in listed.json())


def test_invalid_application_status(client, auth_headers):
    response = client.get("/api/applications", params={"status": "bogus"},
                          headers=auth_headers)
    assert response.status_code == 422


def test_skill_gap_analysis(client, auth_headers):
    jobs = client.get("/api/jobs", headers=auth_headers).json()["items"]
    python_jobs = [j for j in jobs if "Python" in j["required_skills"]]
    response = client.post("/api/skills/gap-analysis",
                           json={"job_id": python_jobs[0]["id"]}, headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert 0 <= body["gap_percentage"] <= 100
    assert isinstance(body["roadmap"], list)


def test_chat_assistant_grounded(client, auth_headers):
    response = client.post("/api/ai/chat",
                           json={"message": "Which jobs suit my profile?"},
                           headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["reply"]
    assert body["mode"] in {"demo", "llm"}


def test_interview_questions_and_evaluation(client, auth_headers):
    questions = client.post("/api/interview/questions",
                            json={"role": "Python Developer", "count": 3},
                            headers=auth_headers)
    assert questions.status_code == 200
    assert len(questions.json()["questions"]) == 3

    question = questions.json()["questions"][0]
    evaluation = client.post("/api/interview/evaluate", json={
        "question": question["question"],
        "sample_answer": question["sample_answer"],
        "user_answer": question["sample_answer"],  # perfect answer scores high
        "category": question["category"],
    }, headers=auth_headers)
    assert evaluation.status_code == 200
    assert evaluation.json()["score"] > 50


def test_analytics_from_real_records(client, auth_headers):
    response = client.get("/api/analytics/dashboard", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total_recommended"] >= 1
    assert body["total_applied"] >= 1
    assert body["resume_quality_score"] is not None


def test_save_and_unsave_job(client, auth_headers):
    jobs = client.get("/api/jobs", headers=auth_headers).json()["items"]
    job_id = jobs[0]["id"]
    assert client.post(f"/api/jobs/{job_id}/save", headers=auth_headers).status_code == 201
    detail = client.get(f"/api/jobs/{job_id}", headers=auth_headers).json()
    assert detail["is_saved"] is True
    assert client.delete(f"/api/jobs/{job_id}/save", headers=auth_headers).status_code == 200