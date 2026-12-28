"""Shared pytest fixtures: isolated SQLite DB + FastAPI test client."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest

# Ensure the backend package is importable and tests use an isolated DB.
BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

os.environ["SKIP_DOTENV"] = "1"  # ignore the developer's .env files
_uploads = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["UPLOAD_DIR"] = _uploads.name  # keep test files out of the real folder
os.environ["DATABASE_URL"] = "sqlite:///./test_jobagent.db"
os.environ["SECRET_KEY"] = "test-secret-key-0123456789abcdef0123456789abcdef"
os.environ["LLM_API_KEY"] = ""  # force deterministic demo mode in tests
os.environ["ENABLE_SENTENCE_TRANSFORMERS"] = "false"


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient

    from app.database.session import Base, engine
    import app.models  # noqa: F401  (register all models on the metadata)
    from app.main import app as fastapi_app

    # Fresh schema for the whole test session.
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    with TestClient(fastapi_app) as test_client:
        yield test_client

    Base.metadata.drop_all(bind=engine)
    # Release pooled SQLite connections before deleting the file (Windows
    # keeps locked files inaccessible until every handle is closed).
    engine.dispose()
    db_file = Path("./test_jobagent.db")
    for _ in range(5):
        try:
            db_file.unlink(missing_ok=True)
            break
        except PermissionError:
            import time
            time.sleep(0.5)


@pytest.fixture(scope="session")
def user_token(client) -> str:
    """Register a test user and return its access token."""
    response = client.post("/api/auth/register", json={
        "full_name": "Test User",
        "email": "testuser@example.com",
        "password": "Password123",
    })
    assert response.status_code == 201, response.text
    return response.json()["access_token"]


@pytest.fixture(scope="session")
def auth_headers(user_token) -> dict:
    return {"Authorization": f"Bearer {user_token}"}