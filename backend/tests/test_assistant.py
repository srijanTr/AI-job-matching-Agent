"""Tool-calling assistant tests.

The LLM is replaced at the HTTP layer with scripted replies, so these check our
loop, tools and validation - not how well a real model behaves.
"""
from __future__ import annotations

import json

import httpx
import pytest

from app.ai import llm
from app.core.config import settings


def call(name: str, arguments: dict | str, call_id: str = "c1") -> dict:
    raw = arguments if isinstance(arguments, str) else json.dumps(arguments)
    return {"role": "assistant", "content": None, "tool_calls": [
        {"id": call_id, "type": "function", "function": {"name": name, "arguments": raw}}]}


def text(content: str) -> dict:
    return {"role": "assistant", "content": content}


@pytest.fixture
def scripted_llm(monkeypatch):
    """Queue replies; returns the list of request bodies the app sent."""
    def install(*replies):
        requests, queue = [], list(replies)

        def handler(request: httpx.Request) -> httpx.Response:
            requests.append(json.loads(request.content))
            reply = queue.pop(0) if len(queue) > 1 else queue[0]
            if isinstance(reply, int):
                return httpx.Response(reply, json={"error": "nope"})
            if isinstance(reply, httpx.Response):
                return reply
            return httpx.Response(200, json={"choices": [{"message": reply}]})

        monkeypatch.setattr(settings, "llm_api_key", "test-key")
        monkeypatch.setattr(
            llm, "_client", lambda: httpx.Client(transport=httpx.MockTransport(handler)))
        return requests
    return install


@pytest.fixture
def user_headers(client):
    """A fresh user per test, so chat history never leaks between tests."""
    from uuid import uuid4

    from app.core.security import create_access_token
    from app.database.seed import seed
    from app.database.session import SessionLocal
    from app.models.user import User, UserProfile

    seed()
    # Created directly: registering through the API would hit its rate limit.
    with SessionLocal() as db:
        user = User(email=f"{uuid4().hex}@example.com", full_name="Chat User",
                    hashed_password="unused", role="user")
        user.profile = UserProfile()
        db.add(user)
        db.commit()
        headers = {"Authorization": f"Bearer {create_access_token(str(user.id), user.role)}"}
    client.put("/api/users/profile", headers=headers, json={
        "technical_skills": ["Python", "SQL", "Git"], "degree": "B.Tech"})
    return headers


def ask(client, headers, message="Which jobs suit me?") -> dict:
    response = client.post("/api/ai/chat", json={"message": message}, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def tool_outputs(request: dict) -> list[dict]:
    return [json.loads(m["content"]) for m in request["messages"] if m["role"] == "tool"]


def test_agent_calls_tool_then_returns_structured_answer(client, user_headers, scripted_llm):
    job = client.get("/api/jobs", params={"q": "Python Backend"},
                     headers=user_headers).json()["items"][0]
    requests = scripted_llm(
        call("rank_jobs", {"top_n": 10}),
        call("submit_answer", {"reply": "Try this one.", "recommended_job_ids": [job["id"]],
                               "next_steps": ["Learn Docker"]}),
    )
    body = ask(client, user_headers)

    assert body["mode"] == "llm"
    assert body["reply"] == "Try this one."
    assert body["tools_used"] == ["rank_jobs"]
    assert body["recommended_jobs"][0]["title"] == job["title"]
    assert body["next_steps"] == ["Learn Docker"]
    # The real ranking was sent back to the model.
    ranked = tool_outputs(requests[1])[0]["jobs"]
    assert len(ranked) == 10
    assert ranked == sorted(ranked, key=lambda j: j["score_out_of_100"], reverse=True)


def test_invented_job_id_is_rejected_and_model_can_retry(client, user_headers, scripted_llm):
    requests = scripted_llm(
        call("submit_answer", {"reply": "Apply!", "recommended_job_ids": [424242]}),
        call("submit_answer", {"reply": "I found no job."}),
    )
    body = ask(client, user_headers)
    assert body["reply"] == "I found no job."
    assert body["recommended_jobs"] == []
    assert "Unknown job ids" in tool_outputs(requests[1])[0]["error"]


@pytest.mark.parametrize("bad_call, expected", [
    (call("search_jobs", {"limit": 500}), "limit"),
    (call("search_jobs", "{not json"), "valid JSON"),
    (call("get_profile", {"user_id": 1}), "user_id"),  # cannot ask for another user
    (call("delete_user", {}), "Unknown tool"),
    (call("explain_match", {"job_id": 999999}), "No active job"),
])
def test_bad_tool_calls_return_errors_to_the_model(client, user_headers, scripted_llm,
                                                   bad_call, expected):
    requests = scripted_llm(bad_call, text("Sorry."))
    assert ask(client, user_headers)["reply"] == "Sorry."
    assert expected in tool_outputs(requests[1])[0]["error"]


def test_search_and_explain_tools_return_real_data(client, user_headers, scripted_llm):
    job = client.get("/api/jobs", params={"q": "Data Analyst"},
                     headers=user_headers).json()["items"][0]
    requests = scripted_llm(
        call("search_jobs", {"skill": "SQL", "work_mode": "hybrid"}),
        call("explain_match", {"job_id": job["id"]}),
        text("Done."),
    )
    ask(client, user_headers)
    found, explained = tool_outputs(requests[2])
    assert found["jobs"] and all(j["work_mode"] == "hybrid" for j in found["jobs"])
    assert "SQL" in explained["matched_skills"]
    # "B.Tech" is a bachelor's, so it earns every education point.
    assert explained["factors"]["education"]["points"] == 15
    assert explained["factors"]["education"]["max_points"] == 15
    assert all(f["reason"] for f in explained["factors"].values())


def test_history_is_sent_once_and_in_order(client, user_headers, scripted_llm):
    requests = scripted_llm(text("First answer."), text("Second answer."))
    ask(client, user_headers, "First question")
    ask(client, user_headers, "Second question")
    assert [m["content"] for m in requests[1]["messages"][1:]] == [
        "First question", "First answer.", "Second question"]


def test_contact_details_are_not_sent_to_the_llm(client, user_headers, scripted_llm):
    requests = scripted_llm(call("get_profile", {}), text("Done."))
    ask(client, user_headers)
    assert "@example.com" not in json.dumps(requests)


@pytest.mark.parametrize("reply", [401, 500, call("get_profile", {})])
def test_failure_falls_back_to_rules_and_is_logged(client, user_headers, scripted_llm,
                                                   caplog, reply):
    """HTTP errors, and a model that never finishes, must not break the chat."""
    requests = scripted_llm(reply)
    body = ask(client, user_headers)
    assert body["mode"] == "demo"
    assert "see the server log" in body["reply"]
    assert "fell back to rules" in caplog.text
    assert "test-key" not in caplog.text
    assert len(requests) <= 6


@pytest.mark.parametrize("retry_after, waits, mode", [
    (["5", "4"], [5.0, 4.0], "llm"),        # short waits: keep trying
    (["600"], [], "demo"),                  # long wait: answer with rules now
    (["20", "20"], [20.0], "demo"),         # total would pass 30 seconds
    (["1"] * 4, [1.0, 1.0, 1.0], "demo"),   # at most three retries
])
def test_rate_limit_retries(client, user_headers, scripted_llm, monkeypatch,
                            retry_after, waits, mode):
    slept = []
    monkeypatch.setattr(llm.time, "sleep", slept.append)
    scripted_llm(*(httpx.Response(429, headers={"retry-after": s}) for s in retry_after),
                 text("Hello."))
    assert ask(client, user_headers)["mode"] == mode
    assert slept == waits


def test_repeated_analysis_keeps_one_match_per_job(client, user_headers):
    for _ in range(3):
        client.get("/api/jobs/recommendations", headers=user_headers)
    jobs = client.get("/api/jobs", headers=user_headers).json()["items"]
    client.post("/api/matching/analyze", json={"job_id": jobs[0]["id"]}, headers=user_headers)
    items = client.get("/api/matching/results", params={"page_size": 100},
                       headers=user_headers).json()["items"]
    ids = [i["job_id"] for i in items]
    assert ids and len(ids) == len(set(ids))


def test_old_duplicate_matches_are_cleaned_up(client, user_headers):
    """A database from before the unique index is repaired on startup."""
    from app.database.session import SessionLocal, engine, init_db
    from app.models.job import Job, JobMatch
    from app.models.user import User

    with engine.begin() as conn:
        conn.exec_driver_sql("DROP INDEX uq_job_matches_user_job")
    with SessionLocal() as db:
        uid = db.query(User).order_by(User.id.desc()).first().id
        job_id = db.query(Job.id).filter(Job.status == "active").first()[0]
        db.add_all([JobMatch(user_id=uid, job_id=job_id, overall_score=float(n)) for n in (1, 2, 3)])
        db.commit()
    init_db()
    init_db()  # safe to run on every start
    with SessionLocal() as db:
        rows = db.query(JobMatch).filter_by(user_id=uid, job_id=job_id).all()
        assert [r.overall_score for r in rows] == [3.0]
    client.post("/api/matching/analyze", json={"job_id": job_id}, headers=user_headers)
    with SessionLocal() as db:
        rows = db.query(JobMatch).filter_by(user_id=uid, job_id=job_id).all()
        assert len(rows) == 1 and rows[0].overall_score != 3.0


def test_parallel_requests_do_not_duplicate_matches(client, user_headers):
    """The page can ask for recommendations twice at once (React StrictMode)."""
    from concurrent.futures import ThreadPoolExecutor

    from app.database.session import SessionLocal
    from app.models.job import JobMatch
    from app.models.user import User

    with SessionLocal() as db:
        uid = db.query(User).order_by(User.id.desc()).first().id
    with ThreadPoolExecutor(2) as pool:
        for _ in range(10):
            with SessionLocal() as db:
                db.query(JobMatch).filter_by(user_id=uid).delete()
                db.commit()
            replies = pool.map(
                lambda _: client.get("/api/jobs/recommendations", headers=user_headers), range(2))
            assert [r.status_code for r in replies] == [200, 200]
            with SessionLocal() as db:
                jobs = [j for (j,) in db.query(JobMatch.job_id).filter_by(user_id=uid)]
            assert jobs and len(jobs) == len(set(jobs))
