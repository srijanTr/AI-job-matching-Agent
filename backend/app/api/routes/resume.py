"""Resume routes: upload, analyze, results, compare, delete."""
from __future__ import annotations

import logging
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session, joinedload

from app.agents.orchestrator import get_orchestrator
from app.core.config import settings
from app.core.deps import get_current_user
from app.database.session import get_db
from app.models.job import Job
from app.models.resume import ExtractedSkill, Resume
from app.models.user import User
from app.schemas.ai import CompareResumesRequest, ResumeAnalyzeResponse
from app.services import matching_service

router = APIRouter(prefix="/api/resume", tags=["resume"])

logger = logging.getLogger(__name__)

CHUNK_SIZE = 1024 * 1024  # 1 MB read chunks while enforcing the size cap


def _validate_upload(file: UploadFile) -> None:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in settings.allowed_resume_extensions:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type '{suffix}'. Allowed: {', '.join(settings.allowed_resume_extensions)}",
        )


def _save_upload(file: UploadFile, user_id: int) -> tuple[Path, int]:
    """Stream the upload to disk with a size cap and a unique filename."""
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    stored = settings.upload_dir / (
        f"user{user_id}_{uuid.uuid4().hex}{Path(file.filename).suffix.lower()}"
    )
    size = 0
    max_bytes = settings.max_upload_mb * 1024 * 1024
    with open(stored, "wb") as out:
        while chunk := file.file.read(CHUNK_SIZE):
            size += len(chunk)
            if size > max_bytes:
                out.close()
                stored.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=413,
                    detail=f"File exceeds the {settings.max_upload_mb} MB limit.",
                )
            out.write(chunk)
    if size == 0:
        stored.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail="Uploaded file is empty.")
    return stored, size


@router.post("/upload", response_model=ResumeAnalyzeResponse, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload and immediately parse + analyze the resume."""
    _validate_upload(file)
    stored, size = _save_upload(file, current_user.id)

    from app.ai.resume_parser import extract_text

    try:
        text = extract_text(stored)
    except Exception as exc:
        logger.warning("Could not read an uploaded resume: %s", exc)
        stored.unlink(missing_ok=True)
        raise HTTPException(
            status_code=422,
            detail="Could not read this file. It may be damaged or password protected.",
        ) from exc

    if len(text.strip()) < 50:
        stored.unlink(missing_ok=True)
        raise HTTPException(
            status_code=422,
            detail="Extracted text is too short - the file may be empty or a scanned image.",
        )

    # Vercel's disk is temporary and only the extracted text is used later.
    if settings.on_vercel:
        stored.unlink(missing_ok=True)

    analysis = get_orchestrator().analyze_resume(text)

    resume = Resume(
        user_id=current_user.id,
        original_filename=file.filename or "resume",
        stored_path=str(stored),
        file_type=Path(stored).suffix.lower().lstrip("."),
        file_size_bytes=size,
        status="analyzed",
        parsed_text=text,
        extracted_data=analysis["extracted"],
        analysis_report=analysis["report"],
        quality_score=analysis["report"]["quality_score"],
    )
    db.add(resume)
    db.flush()

    technical = set(analysis["extracted"].get("technical_skills", []))
    for skill in technical | set(analysis["extracted"].get("soft_skills", [])):
        db.add(ExtractedSkill(
            user_id=current_user.id,
            resume_id=resume.id,
            skill_name=skill,
            normalized_name=skill.lower(),
            category="technical" if skill in technical else "soft",
            source="resume",
        ))
    db.commit()
    db.refresh(resume)

    return ResumeAnalyzeResponse(
        resume_id=resume.id,
        filename=resume.original_filename,
        extracted=analysis["extracted"],
        report=analysis["report"],
    )


@router.get("/results")
def list_resumes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resumes = (
        db.query(Resume)
        .filter(Resume.user_id == current_user.id)
        .order_by(Resume.id.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "filename": r.original_filename,
            "file_type": r.file_type,
            "status": r.status,
            "quality_score": r.quality_score,
            "created_at": r.created_at,
        }
        for r in resumes
    ]


@router.get("/results/{resume_id}")
def resume_detail(
    resume_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resume = db.query(Resume).filter(
        Resume.id == resume_id, Resume.user_id == current_user.id
    ).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found.")
    return {
        "id": resume.id,
        "filename": resume.original_filename,
        "extracted": resume.extracted_data,
        "report": resume.analysis_report,
        "quality_score": resume.quality_score,
        "created_at": resume.created_at,
    }


@router.post("/compare")
def compare_resumes(
    payload: CompareResumesRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Compare multiple resume versions against one job (feature C)."""
    job = db.query(Job).options(joinedload(Job.skills), joinedload(Job.company)).filter(
        Job.id == payload.job_id, Job.status == "active"
    ).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")

    results = []
    for resume_id in payload.resume_ids:
        resume = db.query(Resume).filter(
            Resume.id == resume_id, Resume.user_id == current_user.id
        ).first()
        if not resume:
            raise HTTPException(status_code=404, detail=f"Resume {resume_id} not found.")
        match = matching_service.run_match(db, current_user, job, resume_id=resume.id)
        results.append({
            "resume_id": resume.id,
            "filename": resume.original_filename,
            "overall_score": match["overall_score"],
            "matched_skills": match["matched_skills"],
            "missing_skills": match["missing_skills"],
        })
    results.sort(key=lambda r: r["overall_score"], reverse=True)
    return {"job_id": job.id, "job_title": job.title, "comparisons": results}


@router.delete("/{resume_id}", status_code=200)
def delete_resume(
    resume_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resume = db.query(Resume).filter(
        Resume.id == resume_id, Resume.user_id == current_user.id
    ).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found.")
    stored = Path(resume.stored_path)
    db.delete(resume)
    db.commit()
    stored.unlink(missing_ok=True)
    return {"message": "Resume and stored file deleted."}