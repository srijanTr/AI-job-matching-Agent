"""Agent orchestrator.

Coordinates the agents and passes structured results between them.
Every API-level AI feature goes through this orchestrator so agent
boundaries stay clean and testable.
"""
from __future__ import annotations

from app.agents.agents import (
    CareerGuidanceAgent, InterviewPreparationAgent, JobMatchingAgent,
    JobRecommendationAgent, ResumeAnalysisAgent, ResumeOptimizationAgent,
)
from app.agents.assistant import AssistantResult, CareerAssistantAgent, Toolbox


class AgentOrchestrator:
    """Single entry point for all AI agent operations."""

    def __init__(self) -> None:
        self.resume_agent = ResumeAnalysisAgent()
        self.matching_agent = JobMatchingAgent()
        self.recommendation_agent = JobRecommendationAgent()
        self.career_agent = CareerGuidanceAgent()
        self.optimization_agent = ResumeOptimizationAgent()
        self.interview_agent = InterviewPreparationAgent()
        self.assistant_agent = CareerAssistantAgent()

    # -- Resume pipeline: analysis -> (optionally) optimization guidance ----
    def analyze_resume(self, resume_text: str) -> dict:
        analysis = self.resume_agent.analyze(resume_text)
        return {
            "agent": self.resume_agent.name,
            "extracted": analysis["extracted"],
            "report": analysis["report"],
        }

    def rank_jobs(self, resume_text: str, candidate: dict, jobs: list[dict],
                  top_n: int = 20) -> list[dict]:
        return self.recommendation_agent.rank(resume_text, candidate, jobs, top_n)

    def match_job(self, resume_text: str, candidate: dict, job: dict,
                  skills_sim: float | None = None) -> dict:
        return self.matching_agent.match(resume_text, candidate, job, skills_sim)

    def career_guidance(self, candidate: dict, question: str = "") -> dict:
        return self.career_agent.guide(candidate, question)

    def answer_question(self, toolbox: Toolbox, history: list[dict],
                        question: str) -> AssistantResult:
        return self.assistant_agent.run(toolbox, history, question)

    def improve_resume(self, resume_text: str, job: dict | None = None,
                       bullet: str = "") -> dict:
        return self.optimization_agent.suggest(resume_text, job, bullet)

    def interview_questions(self, role: str, category: str = "mixed",
                            count: int = 5) -> dict:
        return self.interview_agent.questions(role, category, count)

    def evaluate_answer(self, question: dict, user_answer: str) -> dict:
        return self.interview_agent.evaluate(question, user_answer)


_orchestrator: AgentOrchestrator | None = None


def get_orchestrator() -> AgentOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = AgentOrchestrator()
    return _orchestrator