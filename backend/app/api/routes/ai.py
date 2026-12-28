"""AI routes: career assistant chat, career guidance, resume improvement.

The chatbot is grounded in the user's real profile/match data - it never
invents personal details.  With an LLM key configured, a tool-calling agent
answers; otherwise a data-grounded rule-based engine responds (demo mode,
clearly labeled).
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.agents.assistant import AssistantResult
from app.agents.orchestrator import get_orchestrator
from app.ai import llm
from app.core.deps import get_current_user
from app.database.session import get_db
from app.models.ai import ChatHistory
from app.models.job import Job, JobMatch
from app.models.resume import Resume
from app.models.user import User
from app.schemas.ai import (
    CareerGuidanceRequest, ChatRequest, ChatResponse, ResumeImprovementRequest,
)
from app.services import matching_service
from app.services.assistant_tools import AssistantToolbox

router = APIRouter(prefix="/api/ai", tags=["ai"])

logger = logging.getLogger(__name__)

HISTORY_MESSAGES = 10


def _build_context(db: Session, user: User) -> dict:
    """Gather real profile/match data to ground the assistant's answers."""
    candidate = matching_service.build_candidate_dict(db, user)
    top_matches = (
        db.query(JobMatch, Job)
        .join(Job, Job.id == JobMatch.job_id)
        .filter(JobMatch.user_id == user.id)
        .order_by(JobMatch.overall_score.desc())
        .limit(5)
        .all()
    )
    latest_resume = (
        db.query(Resume)
        .filter(Resume.user_id == user.id)
        .order_by(Resume.created_at.desc())
        .first()
    )
    return {
        "skills": {
            "technical": candidate["technical_skills"],
            "soft": candidate["soft_skills"],
        },
        "degree": candidate["degree"],
        "experience_years": candidate["years_of_experience"],
        "preferred_roles": (user.profile.preferred_roles if user.profile else []) or [],
        "resume_quality_score": latest_resume.quality_score if latest_resume else None,
        "top_matches": [
            {"job": m.Job.title, "score": m.JobMatch.overall_score,
             "missing": m.JobMatch.missing_skills[:5]}
            for m in top_matches
        ],
    }


def _rule_based_reply(question: str, context: dict) -> str:
    """Data-grounded fallback engine used when no LLM is configured."""
    q = question.lower()
    skills = context["skills"]["technical"]
    matches = context["top_matches"]
    lines: list[str] = []

    if any(w in q for w in ["job", "suitable", "recommend", "opportunity"]):
        if matches:
            lines.append("Top matching jobs for your profile:")
            for m in matches[:3]:
                lines.append(f"- {m['job']} (compatibility {m['score']}/100)")
        else:
            lines.append("No match results yet. Open 'Job Matching' and run an analysis first.")
    if "why" in q and ("match" in q or "score" in q or "low" in q):
        if matches:
            m = matches[0]
            lines.append(
                f"For {m['job']}, your biggest gaps are: {', '.join(m['missing']) or 'none'}. "
                "Check the Match Explanation section for the full breakdown."
            )
    if any(w in q for w in ["skill", "learn", "gap"]):
        if matches and matches[0]["missing"]:
            lines.append(f"Priority skills to learn next: {', '.join(matches[0]['missing'][:5])}.")
        lines.append("Use Skill Gap Analysis for a full roadmap with weekly goals.")
    if "resume" in q and ("improve" in q or "better" in q):
        score = context["resume_quality_score"]
        lines.append(
            f"Your latest resume quality score is {score}/100. " if score
            else "No resume analyzed yet. "
        )
        lines.append("Use the Resume Analyzer report's 'missing information' list, then the Resume Optimizer for job-specific tips.")
    if "career" in q or "path" in q:
        if skills:
            lines.append(
                f"With skills like {', '.join(skills[:6])}, look at roles such as "
                "software engineer, data analyst or AI/ML trainee, then verify with Job Matching."
            )
    if not lines:
        lines.append(
            "I can answer from your real profile data. Try asking: which jobs suit my profile, "
            "why a job's match score is low, which skills to learn, or how to improve my resume."
        )
    lines.append(
        "(Demo mode: the AI service could not answer, see the server log.)" if llm.is_enabled()
        else "(Demo mode: set LLM_API_KEY in .env for full conversational AI.)"
    )
    return "\n".join(lines)


def _recent_history(db: Session, user_id: int) -> list[dict]:
    """Earlier turns, oldest first.  Call before storing the new question."""
    rows = (
        db.query(ChatHistory)
        .filter(ChatHistory.user_id == user_id)
        .order_by(ChatHistory.id.desc())
        .limit(HISTORY_MESSAGES)
        .all()
    )
    return [{"role": r.role, "content": r.content} for r in reversed(rows)]


@router.post("/chat", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Answer with the tool-calling agent, or with rules when no LLM is usable."""
    result: AssistantResult | None = None
    if llm.is_enabled():
        try:
            result = get_orchestrator().answer_question(
                AssistantToolbox(db, current_user),
                _recent_history(db, current_user.id),
                payload.message,
            )
        except llm.LLMUnavailableError as exc:
            logger.warning("Career assistant fell back to rules: %s", exc)

    mode = "llm" if result else "demo"
    if result is None:
        result = AssistantResult(
            reply=_rule_based_reply(payload.message, _build_context(db, current_user))
        )

    context_used = {"mode": mode, "tools": result.tools_used}
    db.add(ChatHistory(user_id=current_user.id, role="user", content=payload.message))
    db.flush()  # keep the question's id below the answer's
    db.add(ChatHistory(user_id=current_user.id, role="assistant", content=result.reply,
                       context_used=context_used))
    db.commit()
    return ChatResponse(
        reply=result.reply, mode=mode, context_used=context_used, tools_used=result.tools_used,
        recommended_jobs=result.recommended_jobs, next_steps=result.next_steps,
    )


@router.get("/chat/history")
def chat_history(
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(ChatHistory)
        .filter(ChatHistory.user_id == current_user.id)
        .order_by(ChatHistory.id.asc())
        .limit(limit)
        .all()
    )
    return [
        {"id": r.id, "role": r.role, "content": r.content, "created_at": r.created_at}
        for r in rows
    ]


@router.post("/career-guidance")
def career_guidance(
    payload: CareerGuidanceRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    candidate = matching_service.build_candidate_dict(db, current_user)
    return get_orchestrator().career_guidance(candidate, payload.question)


@router.post("/resume-improvement")
def resume_improvement(
    payload: ResumeImprovementRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Resume).filter(Resume.user_id == current_user.id)
    if payload.resume_id:
        query = query.filter(Resume.id == payload.resume_id)
    resume = query.order_by(Resume.created_at.desc()).first()
    if not resume or not resume.parsed_text:
        raise HTTPException(status_code=404, detail="No analyzed resume found. Upload one first.")

    job_dict = None
    if payload.job_id:
        job = db.query(Job).options(joinedload(Job.skills)).filter(
            Job.id == payload.job_id
        ).first()
        if not job:
            raise HTTPException(status_code=404, detail="Job not found.")
        job_dict = {
            "id": job.id,
            "title": job.title,
            "required_skills": [s.skill for s in job.skills],
        }
    return get_orchestrator().improve_resume(resume.parsed_text, job_dict, payload.bullet)