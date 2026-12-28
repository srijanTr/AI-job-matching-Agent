"""Interview preparation routes: questions, evaluation, session history."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.agents.orchestrator import get_orchestrator
from app.ai.interview_bank import pick_mcqs
from app.core.deps import get_current_user
from app.database.session import get_db
from app.models.ai import InterviewSession
from app.models.user import User
from app.schemas.ai import (
    EvaluateAnswerRequest, InterviewQuestionsRequest, MockSubmitRequest,
)

router = APIRouter(prefix="/api/interview", tags=["interview"])


@router.post("/questions")
def get_questions(
    payload: InterviewQuestionsRequest,
    current_user: User = Depends(get_current_user),
):
    """Role-specific questions from the curated bank.

    ``category='mcq'`` returns multiple-choice questions with options.
    """
    if payload.category == "mcq":
        return {"questions": pick_mcqs(count=payload.count), "source": "mcq_bank", "mode": "mcq"}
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
        target_role=payload.role.strip() or payload.category,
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


@router.post("/mock/submit")
def mock_interview_submit(
    payload: MockSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Complete a mock interview session: evaluate all answers at once.

    Returns an aggregated performance score, per-question feedback and
    weak-topic identification; the session is persisted to history.
    """
    orchestrator = get_orchestrator()
    evaluated = []
    scores: list[float] = []
    weak_topics: set[str] = set()

    for answer in payload.answers:
        question = {
            "question": answer.question,
            "sample_answer": answer.sample_answer,
            "category": answer.category,
        }
        evaluation = orchestrator.evaluate_answer(question, answer.user_answer)
        evaluated.append({**question, "user_answer": answer.user_answer,
                          "evaluation": evaluation})
        scores.append(evaluation["score"])
        weak_topics.update(evaluation.get("weak_topics", []))

    overall = round(sum(scores) / len(scores), 1) if scores else 0.0
    session = InterviewSession(
        user_id=current_user.id,
        target_role=payload.role or "mock_interview",
        mode="mock",
        questions=evaluated,
        total_questions=len(evaluated),
        score=overall,
        feedback={"per_question": evaluated, "weak_topics": sorted(weak_topics)},
        weak_topics=sorted(weak_topics),
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return {
        "session_id": session.id,
        "role": payload.role,
        "total_questions": session.total_questions,
        "overall_score": overall,
        "weak_topics": sorted(weak_topics),
        "questions": evaluated,
    }


@router.get("/history")
def history(
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sessions = (
        db.query(InterviewSession)
        .filter(InterviewSession.user_id == current_user.id)
        .order_by(InterviewSession.id.desc())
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