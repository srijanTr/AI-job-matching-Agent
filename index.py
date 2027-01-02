"""Vercel entrypoint. Vercel looks for ``app`` at the project root."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from sqlalchemy.exc import IntegrityError  # noqa: E402

from app.database.seed import seed  # noqa: E402
from app.main import app  # noqa: E402,F401

# Vercel has no one-off shell, so add the sample data when an instance starts.
# Skipped without ADMIN_PASSWORD, so the default password is never used online.
if os.getenv("VERCEL") and os.getenv("ADMIN_PASSWORD"):
    try:
        seed()
    except IntegrityError:
        pass  # another instance seeded at the same moment
