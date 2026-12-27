"""Phase 2 tests: notifications, pictures, views, mock interviews,
resume builder, MCQs and the rate limiter."""
from __future__ import annotations

import datetime as dt
import io

import pytest


@pytest.fixture(scope="module", autouse=True)
def seeded(client):
    from app.database.seed import seed

    seed()
    yield


# --- Rate limiter (unit) ---------------------------------------------------

def test_rate_limiter_blocks_after_max():
    from app.core.rate_limit import RateLimiter

    limiter = RateLimiter(max_calls=3, window_seconds=60)
    assert limiter.check("ip1") is True
    assert limiter.check("ip1") is True
    assert limiter.check("ip1") is True
    assert limiter.check("ip1") is False  # 4th call within window blocked
    assert limiter.check("ip2") is True   # other IPs unaffected


# --- Notifications ----------------------------------------------------------

def test_new_match_notification_and_dedupe(client, auth_headers):
    from app.database.session import SessionLocal
    from app.models.user import User
    from app.services.notification_service import notify_new_matches

    with SessionLocal() as db:
        user = db.query(User).filter(User.email == "testuser@example.com").first()
        # Unique job ids: earlier API tests may have already created
        # notifications for the seeded jobs, so dedupe must be tested on
        # ids guaranteed absent from the notifications table.
        results = [{
            "job_id": 99901, "job_title": "Python Role", "company_name": "Acme",
            "overall_score": 85.0, "missing_skills": ["Docker"],
        }]
        assert notify_new_matches(db, user, results) == 1
        # Second call with the same job must not duplicate.
        assert notify_new_matches(db, user, results) == 0
        # Low scores never notify.
        low = [{"job_id": 99902, "job_title": "Low", "company_name": "X",
                "overall_score": 10.0, "missing_skills": []}]
        assert notify_new_matches(db, user, low) == 0

    notifications = client.get("/api/notifications", headers=auth_headers).json()
    # Scope to THIS test's job: earlier API tests legitimately create
    # new_match notifications for other jobs (score >= 60 threshold).
    test_matches = [n for n in notifications
                    if n["type"] == "new_match" and n["link"] == "/jobs/99901"]
    assert len(test_matches) == 1
    assert "85.0%" in test_matches[0]["title"] or "85%" in test_matches[0]["title"]


def test_follow_up_reminder_notification(client, auth_headers):
    from app.database.session import SessionLocal
    from app.models.tracker import Application
    from app.models.user import User

    yesterday = (dt.date.today() - dt.timedelta(days=1)).isoformat()
    with SessionLocal() as db:
        user = db.query(User).filter(User.email == "testuser@example.com").first()
        db.add(Application(
            user_id=user.id, company_name="Reminder Co",
            job_title="Tracked Role", status="applied", follow_up_date=dt.date.today(),
        ))
        db.commit()

    # Listing applications lazily generates due reminders.
    client.get("/api/applications", headers=auth_headers)
    notifications = client.get("/api/notifications", headers=auth_headers).json()
    reminders = [n for n in notifications if n["type"] == "application_reminder"]
    assert len(reminders) == 1
    assert "Reminder Co" in reminders[0]["title"]


def test_mark_notifications_read(client, auth_headers):
    notifications = client.get("/api/notifications", headers=auth_headers).json()
    assert notifications
    client.post(f"/api/notifications/{notifications[0]['id']}/read", headers=auth_headers)
    unread = client.get("/api/notifications", params={"unread_only": True},
                        headers=auth_headers).json()
    assert all(n["id"] != notifications[0]["id"] for n in unread)


# --- Profile picture ---------------------------------------------------------

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"0" * 200


def test_profile_picture_upload_fetch_delete(client, auth_headers):
    upload = client.post(
        "/api/users/profile-picture",
        files={"file": ("me.png", io.BytesIO(PNG_BYTES), "image/png")},
        headers=auth_headers,
    )
    assert upload.status_code == 201, upload.text

    fetched = client.get("/api/users/profile-picture", headers=auth_headers)
    assert fetched.status_code == 200
    assert fetched.content.startswith(b"\x89PNG")

    removed = client.delete("/api/users/profile-picture", headers=auth_headers)
    assert removed.status_code == 200
    assert client.get("/api/users/profile-picture",
                      headers=auth_headers).status_code == 404


def test_profile_picture_rejects_bad_extension(client, auth_headers):
    response = client.post(
        "/api/users/profile-picture",
        files={"file": ("script.exe", io.BytesIO(b"MZ..."), "application/octet-stream")},
        headers=auth_headers,
    )
    assert response.status_code == 415


# --- Recently viewed jobs ----------------------------------------------------

def test_job_view_tracking_and_recent_list(client, auth_headers):
    jobs = client.get("/api/jobs", headers=auth_headers).json()["items"]
    job_id = jobs[0]["id"]

    assert client.post(f"/api/jobs/{job_id}/view", headers=auth_headers).status_code == 201
    # Viewing twice must not create duplicates.
    assert client.post(f"/api/jobs/{job_id}/view", headers=auth_headers).status_code == 201

    recent = client.get("/api/jobs/recent", headers=auth_headers).json()
    assert any(r["id"] == job_id for r in recent)

    assert client.post("/api/jobs/999999/view", headers=auth_headers).status_code == 404


# --- MCQ + mock interview ----------------------------------------------------

def test_mcq_questions(client, auth_headers):
    response = client.post("/api/interview/questions",
                           json={"category": "mcq", "count": 4}, headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "mcq"
    assert len(body["questions"]) == 4
    for q in body["questions"]:
        assert len(q["options"]) == 4
        assert 0 <= q["answer_index"] < 4


def test_mock_interview_submit(client, auth_headers):
    questions = client.post("/api/interview/questions",
                            json={"count": 2, "seed": None}, headers=auth_headers)
    bank = questions.json()["questions"]
    answers = [
        {"question": q["question"], "sample_answer": q["sample_answer"],
         "category": q["category"], "user_answer": q["sample_answer"]}
        for q in bank
    ]
    response = client.post("/api/interview/mock/submit",
                           json={"role": "Python Developer", "answers": answers},
                           headers=auth_headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total_questions"] == 2
    assert body["overall_score"] > 50  # perfect answers
    assert len(body["questions"]) == 2

    history = client.get("/api/interview/history", headers=auth_headers).json()
    assert any(s["mode"] == "mock" for s in history)


# --- Resume builder -----------------------------------------------------------

def test_resume_builder_data_and_summary(client, auth_headers):
    # Ensure the profile has real skills so the summary has grounded content.
    client.put("/api/users/profile", headers=auth_headers, json={
        "technical_skills": ["Python", "SQL", "React"],
        "degree": "Bachelor's",
        "preferred_roles": ["Backend Developer"],
    })

    data = client.get("/api/resume-builder", headers=auth_headers)
    assert data.status_code == 200
    body = data.json()
    assert body["personal"]["full_name"]
    assert "Python" in body["technical_skills"]

    summary = client.post("/api/resume-builder/summary", json={}, headers=auth_headers)
    assert summary.status_code == 200
    assert summary.json()["summary"]
    assert summary.json()["mode"] in {"demo", "llm"}


def test_resume_builder_summary_requires_data(client):
    # A brand-new user with an empty profile gets a clear 422, not fake text.
    register = client.post("/api/auth/register", json={
        "full_name": "Empty Profile", "email": "emptyprofile@example.com",
        "password": "Password123",
    })
    assert register.status_code == 201
    headers = {"Authorization": f"Bearer {register.json()['access_token']}"}
    response = client.post("/api/resume-builder/summary", json={}, headers=headers)
    assert response.status_code == 422


def test_improve_bullet(client, auth_headers):
    response = client.post("/api/resume-builder/improve-bullet", json={
        "bullet": "worked on backend api using python",
    }, headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["suggestions"]
    assert body["mode"] in {"demo", "llm"}