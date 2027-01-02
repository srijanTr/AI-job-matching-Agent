"""AI Job Matching Agent - FastAPI application entry point."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.api.router import api_router
from app.core.config import settings
from app.database.session import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Create database tables on startup (Alembic is the production path)."""
    init_db()
    yield


app = FastAPI(
    title="AI Job Matching Agent",
    description=(
        "AI-powered career intelligence platform: resume analysis, explainable "
        "job matching, skill-gap roadmaps, career assistant and interview prep."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.exception_handler(SQLAlchemyError)
async def database_error_handler(_request: Request, _exc: Exception):
    """Never leak database internals to clients."""
    return JSONResponse(
        status_code=503,
        content={"detail": "Database is temporarily unavailable. Please retry."},
    )


@app.get("/api/health", tags=["system"])
def health():
    return {
        "status": "ok",
        "service": "AI Job Matching Agent",
        "llm_mode": "enabled" if settings.llm_enabled else "demo",
        "database": settings.database_url.split("://")[0],
    }


# The Docker image puts the built React app here, so one service serves both.
STATIC_DIR = Path(__file__).resolve().parents[1] / "static"

if STATIC_DIR.is_dir():

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str):
        """Serve built frontend files; other paths get index.html for React Router."""
        if path == "api" or path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not Found")
        file = (STATIC_DIR / path).resolve()
        if file.is_file() and file.is_relative_to(STATIC_DIR):
            return FileResponse(file)
        return FileResponse(STATIC_DIR / "index.html")
