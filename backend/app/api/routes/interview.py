"""Interview preparation routes: questions, evaluation, session history."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.agents.orchestrator import get_orchestrator
from app.core.deps import get_current_user
from app.database.session import get_db
from app.models.ai import InterviewSession
from app.models.user import User
from app.schemas.ai import EvaluateAnswerRequest, InterviewQuestionsRequest

router = APIRouter(prefix="/api/interview", tags=["interview"])


@router.post("/questions")
def get_questions(
    payload: InterviewQuestionsRequest,
    current_user: User = Depends(get_current_user),
):
    """Role-specific questions from the curated bank (or LLM when configured)."""
    return get_orchestrator().interview_questions(payload.role, payload.category, payload.count)


@router.post("/evaluate")
def evaluate_answer(
    payload: EvaluateAnswerRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Evaluate one answer; persists a scored interview session.

    Voice-based practice uses the browser's Web Speech API on the frontend;
    the transcribed text is evaluated here exactly like typed answers.
    """
    question = {
        "question": payload.question,
        "sample_answer": payload.sample_answer,
        "category": payload.category,
    }
    evaluation = get_orchestrator().evaluate_answer(question, payload.user_answer)

    session = InterviewSession(
        user_id=current_user.id,
        target_role=payload.category,
        mode="practice",
        questions=[{**question, "user_answer": payload.user_answer,
                    "evaluation": evaluation}],
        total_questions=1,
        score=evaluation["score"],
        feedback=evaluation,
        weak_topics=evaluation.get("weak_topics", []),
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return {"session_id": session.id, **evaluation}


@router.get("/history")
def history(
    limit: int = 20,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sessions = (
        db.query(InterviewSession)
        .filter(InterviewSession.user_id == current_user.id)
        .order_by(InterviewSession.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": s.id,
            "target_role": s.target_role,
            "mode": s.mode,
            "score": s.score,
            "total_questions": s.total_questions,
            "weak_topics": s.weak_topics,
            "created_at": s.created_at,
        }
        for s in sessions
    ]