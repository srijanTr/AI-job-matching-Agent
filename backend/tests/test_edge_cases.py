"""Mistakes found by using the whole app; each test keeps one of them fixed."""
from __future__ import annotations

import datetime as dt
import io
import uuid

import docx
import pytest

PYTHON_CV = """Asha Rao
Education
B.Tech Computer Science 2025
Skills
Python, SQL, Git, FastAPI, REST API, Docker, PostgreSQL
Projects
Job matcher in Python"""
JAVA_CV = """Asha Rao
Skills
Java, Spring Boot, Testing, Data Structures
Projects
Bank app in Java"""


@pytest.fixture(scope="module", autouse=True)
def seeded(client):
    from app.core.rate_limit import auth_limiter
    from app.database.seed import seed

    seed()
    old, auth_limiter.max_calls = auth_limiter.max_calls, 10_000
    yield
    auth_limiter.max_calls = old
    auth_limiter._hits.clear()


@pytest.fixture
def new_user(client):
    def make() -> dict:
        email = f"{uuid.uuid4().hex}@example.com"
        reply = client.post("/api/auth/register", json={
            "full_name": "Asha Rao", "email": email, "password": "Passw0rd1"})
        client.last_email = email
        return {"Authorization": f"Bearer {reply.json()['access_token']}"}
    return make


@pytest.fixture
def user(new_user):
    return new_user()


@pytest.fixture
def admin(client):
    reply = client.post("/api/auth/login", json={
        "email": "admin@example.com", "password": "Admin@12345"})
    return {"Authorization": f"Bearer {reply.json()['access_token']}"}


def upload(client, headers, text, name="cv.docx") -> dict:
    document, buffer = docx.Document(), io.BytesIO()
    for line in text.splitlines():
        document.add_paragraph(line)
    document.save(buffer)
    reply = client.post("/api/resume/upload", headers=headers,
                        files={"file": (name, buffer.getvalue())})
    assert reply.status_code == 201, reply.text
    return reply.json()


def job_id(client, headers, word) -> int:
    items = client.get("/api/jobs", headers=headers).json()["items"]
    return next(j["id"] for j in items if word in j["title"])


def dashboard(client, headers) -> dict:
    return client.get("/api/analytics/dashboard", headers=headers).json()


# --- Matching ----------------------------------------------------------------

def test_empty_profile_gets_no_scores(client, user):
    reply = client.get("/api/jobs/recommendations", headers=user).json()
    assert reply["recommendations"] == []
    one = client.post("/api/matching/analyze", json={"job_id": job_id(client, user, "Java")}, headers=user)
    assert one.status_code == 422 and "resume" in one.json()["detail"]


def test_list_and_job_page_show_the_same_score(client, user):
    upload(client, user, PYTHON_CV)
    ranked = client.get("/api/jobs/recommendations", params={"top_n": 20}, headers=user).json()
    for r in ranked["recommendations"]:
        one = client.post("/api/matching/analyze", json={"job_id": r["job_id"]}, headers=user).json()
        assert one["overall_score"] == r["overall_score"]


def test_each_resume_is_scored_with_its_own_skills(client, user, new_user):
    first, second = upload(client, user, PYTHON_CV), upload(client, user, JAVA_CV)
    java = job_id(client, user, "Java")
    reply = client.post("/api/resume/compare", headers=user, json={
        "resume_ids": [first["resume_id"], second["resume_id"]], "job_id": java}).json()
    best = max(reply["comparisons"], key=lambda c: c["overall_score"])
    assert best["resume_id"] == second["resume_id"]
    # A resume of somebody else is never used.
    other = client.post("/api/matching/analyze", headers=new_user(),
                        json={"job_id": java, "resume_id": first["resume_id"]})
    assert other.status_code == 404


def test_other_spellings_of_a_skill_match(client, user):
    client.put("/api/users/profile", json={"technical_skills": ["reactjs", "React"]}, headers=user)
    match = client.post("/api/matching/analyze", headers=user,
                        json={"job_id": job_id(client, user, "Frontend")}).json()
    assert "React" in match["matched_skills"]


def test_removed_job_leaves_results_and_dashboard(client, user, admin):
    created = client.post("/api/admin/jobs", headers=admin, json={
        "company_name": "New Co", "title": "Tester", "description": "Test Python software every day.",
        "required_skills": ["Python", "python", " "]})
    assert created.status_code == 201, created.text
    upload(client, user, PYTHON_CV)
    client.get("/api/jobs/recommendations", headers=user)
    before = dashboard(client, user)
    client.delete(f"/api/admin/jobs/{created.json()['id']}", headers=admin)
    after = dashboard(client, user)
    assert after["total_recommended"] == before["total_recommended"] - 1 == after["total_available_jobs"]


# --- Search ------------------------------------------------------------------

@pytest.mark.parametrize("skill", ["SQL", "java", "a"])
def test_skill_search_counts_each_job_once(client, user, skill):
    reply = client.get("/api/jobs/search", params={"skill": skill, "page_size": 100}, headers=user).json()
    assert reply["total"] == len(reply["items"]) == len({j["id"] for j in reply["items"]}) > 0


@pytest.mark.parametrize("params", [{"q": "%"}, {"location": "_"}, {"company": "%"}])
def test_search_wildcards_are_plain_text(client, user, params):
    assert client.get("/api/jobs/search", params=params, headers=user).json()["total"] == 0


# --- Profile, dashboard, tracker ---------------------------------------------

def test_profile_fields_can_be_cleared(client, user):
    client.put("/api/users/profile", headers=user, json={"degree": "B.Tech", "work_mode_preference": "remote"})
    cleared = client.put("/api/users/profile", headers=user,
                         json={"degree": None, "work_mode_preference": None}).json()
    assert cleared["degree"] is None and cleared["work_mode_preference"] is None
    assert client.put("/api/users/profile", json={"full_name": "  "}, headers=user).status_code == 422


def test_dashboard_counts(client, user):
    found = upload(client, user, PYTHON_CV)["extracted"]
    upload(client, user, PYTHON_CV)
    client.post("/api/applications", headers=user,
                json={"company_name": "X", "job_title": "Y", "status": "saved"})
    stats = dashboard(client, user)
    assert stats["total_extracted_skills"] == len(found["technical_skills"] + found["soft_skills"])
    assert stats["total_applied"] == 0  # saved is not sent


def test_application_dates_and_repeats(client, user):
    job = job_id(client, user, "Java")
    body = {"company_name": "X", "job_title": "Y", "job_id": job}
    saved = client.post("/api/applications", json={**body, "status": "saved"}, headers=user).json()
    assert saved["applied_date"] is None
    again = client.post("/api/applications", json={**body, "status": "applied"}, headers=user).json()
    assert again["id"] == saved["id"]
    assert again["applied_date"] == dt.date.today().isoformat()
    assert client.post("/api/applications", json={**body, "job_id": 99999}, headers=user).status_code == 404
    assert client.post("/api/applications", json={**body, "job_title": " "}, headers=user).status_code == 422


def test_skill_gap_progress_survives_a_new_analysis(client, user):
    body = {"job_id": job_id(client, user, "Frontend")}
    gap = client.post("/api/skills/gap-analysis", json=body, headers=user).json()
    done = {"skill": gap["missing_skills"][0]["skill"], "status": "completed"}
    client.post("/api/skills/progress", json={"skill_gap_id": gap["skill_gap_id"], **done}, headers=user)
    again = client.post("/api/skills/gap-analysis", json=body, headers=user).json()
    assert again["progress"] == [done]
    assert len(dashboard(client, user)["learning_progress"]) == 1
    unknown = client.post("/api/skills/progress", headers=user, json={
        "skill_gap_id": gap["skill_gap_id"], "skill": "Cooking", "status": "completed"})
    assert unknown.status_code == 422
    urls = [r["url"] for week in gap["roadmap"] for r in week["resources"]]
    assert urls and not any(" " in url for url in urls)
    order = [skill for week in gap["roadmap"] for skill in week["focus_skills"]]
    assert order.index("JavaScript") < order.index("React")  # basics first


# --- Interview, chat, notifications --------------------------------------------

@pytest.mark.parametrize("category", ["hr", "database", "fundamentals", "technical"])
def test_interview_category_is_respected(client, user, category):
    reply = client.post("/api/interview/questions", json={"category": category}, headers=user).json()
    assert {q["category"] for q in reply["questions"]} == {category}


def test_chat_history_ends_with_the_newest_message(client, user):
    from app.database.session import SessionLocal
    from app.models.ai import ChatHistory

    me = client.get("/api/users/profile", headers=user).json()["user_id"]
    with SessionLocal() as db:
        db.add_all([ChatHistory(user_id=me, role="user", content=str(n)) for n in range(60)])
        db.commit()
    shown = client.get("/api/ai/chat/history", headers=user).json()
    assert [m["content"] for m in shown] == [str(n) for n in range(10, 60)]
    assert shown[0]["created_at"].endswith(("Z", "+00:00"))  # else browsers read it as local time


def test_the_database_refuses_a_repeated_notification(client, user):
    from app.database.session import SessionLocal
    from app.models.user import User
    from app.services.notification_service import notify_new_matches

    result = [{"job_id": 77, "job_title": "T", "company_name": "C", "overall_score": 90.0, "missing_skills": []}]
    with SessionLocal() as db:
        me = db.query(User).filter(User.email == client.last_email).one()
        assert [notify_new_matches(db, me, result * 2), notify_new_matches(db, me, result)] == [1, 0]


# --- Accounts and files ----------------------------------------------------------

def test_reset_token_belongs_to_one_email(client, new_user):
    def reset(address, token):
        return client.post("/api/auth/reset-password", json={
            "email": address, "reset_token": token, "new_password": "Newpass12"}).status_code

    new_user()
    email = client.last_email
    token = client.post("/api/auth/forgot-password", json={"email": email}).json()["message"].split("Token: ")[-1]
    assert reset("admin@example.com", token) == 400
    assert reset(email, token) == 200
    assert reset(email, token) == 400  # single use


def test_reset_token_expires_and_is_never_shown_in_production(client, new_user, monkeypatch):
    from app.api.routes import auth
    from app.core.config import settings

    new_user()
    body = {"email": client.last_email}
    monkeypatch.setattr(auth, "RESET_TOKEN_MINUTES", -1)
    token = client.post("/api/auth/forgot-password", json=body).json()["message"].split("Token: ")[-1]
    late = client.post("/api/auth/reset-password", json={**body, "reset_token": token, "new_password": "Newpass12"})
    assert late.status_code == 400
    monkeypatch.setattr(settings, "env", "production")
    assert "Token" not in client.post("/api/auth/forgot-password", json=body).json()["message"]


def test_production_emails_the_reset_token(client, new_user, monkeypatch):
    from app.api.routes import auth
    from app.core.config import settings

    new_user()
    email, sent = client.last_email, []
    monkeypatch.setattr(settings, "env", "production")
    monkeypatch.setattr(auth, "email_enabled", lambda: True)
    monkeypatch.setattr(auth, "send_email", lambda to, subject, body: sent.append((to, body)))
    reply = client.post("/api/auth/forgot-password", json={"email": email}).json()["message"]
    (to, body), = sent
    token = body.split("\n\n")[1]
    assert to == email and token not in reply
    done = client.post("/api/auth/reset-password",
                       json={"email": email, "reset_token": token, "new_password": "Newpass12"})
    assert done.status_code == 200


def test_damaged_files_are_refused(client, user):
    from app.core.config import settings

    before = set(settings.upload_dir.rglob("*"))
    pdf = client.post("/api/resume/upload", headers=user, files={"file": ("cv.pdf", b"junk" * 50)})
    picture = client.post("/api/users/profile-picture", headers=user, files={"file": ("me.png", b"not an image")})
    assert (pdf.status_code, picture.status_code) == (422, 415)
    assert {f for f in settings.upload_dir.rglob("*") if f.is_file()} <= before


def test_deleting_the_account_removes_its_files(client, user):
    from app.core.config import settings

    upload(client, user, PYTHON_CV)
    me = client.get("/api/users/profile", headers=user).json()["user_id"]
    assert list(settings.upload_dir.glob(f"user{me}_*"))
    assert client.delete("/api/users/account", headers=user).status_code == 200
    assert not list(settings.upload_dir.glob(f"user{me}_*"))


def test_admin_job_salary_range(client, admin):
    body = {"company_name": "New Co", "title": "Tester", "description": "Test software every single day."}
    reply = client.post("/api/admin/jobs", json={**body, "salary_min": 9, "salary_max": 1}, headers=admin)
    assert reply.status_code == 422
