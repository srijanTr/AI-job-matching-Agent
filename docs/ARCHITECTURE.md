# Architecture

## Overview

```
┌────────────────────┐        ┌──────────────────────────────────────┐
│  React SPA (Vite)  │  /api  │            FastAPI backend            │
│  Tailwind/Recharts │◄──────►│  routes → services → repositories     │
│  JWT in localStorage│       │        │                              │
└────────────────────┘        │        ▼                              │
                              │  ┌─────────────┐   ┌───────────────┐  │
                              │  │  Agent       │──►│  AI layer     │  │
                              │  │  Orchestrator│   │  matcher,     │  │
                              │  │  (6 agents)  │   │  parser, LLM  │  │
                              │  └─────────────┘   └───────────────┘  │
                              │        │                              │
                              │        ▼                              │
                              │  SQLAlchemy 2 ORM                     │
                              │  PostgreSQL (prod) / SQLite (local)   │
                              └──────────────────────────────────────┘
```

## Layering

1. **API routes** (`backend/app/api/routes/`) — thin HTTP layer: validation via
   Pydantic schemas, auth dependencies, pagination. No business logic.
2. **Services** (`backend/app/services/`) — orchestration: candidate context
   assembly, match persistence, job search. Transaction boundaries live here.
3. **Agents** (`backend/app/agents/`) — the tool-calling career assistant, six
   fixed-step modules and an orchestrator. Agents are pure(ish): structured in → structured out, so they
   are unit-testable without HTTP or DB.
4. **AI layer** (`backend/app/ai/`) — the algorithms: resume parsing, skills
   taxonomy matching, TF-IDF/cosine/semantic similarity, weighted scoring,
   LLM wrapper with fallback.
5. **Models** (`backend/app/models/`) — 17 normalized SQLAlchemy tables with
   FKs, indexes, timestamps and cascade rules.

## Matching algorithm (the core)

For candidate C and job J:

| Component | Weight | Method |
|---|---|---|
| Technical skills | 40% | Taxonomy extraction; exact match = 1.0, partial (token overlap) = 0.5 |
| Education | 15% | Degree-level ladder comparison vs required education text |
| Experience | 15% | Years-vs-requirement band scoring |
| Projects | 10% | Count + tech-overlap with matched skills |
| Role relevance | 10% | TF-IDF cosine(resume, title+description); blended with Sentence-Transformer embeddings when enabled |
| Location/prefs | 10% | Preferred location tokens + work-mode match |

`overall = Σ(score_i × weight_i) × 100`, clamped to [0, 100]. Weights are
config-driven (`settings.matching_weights`) and validated to sum to 1.0.
Every match returns component scores, reasons, matched/partial/missing skills
and recommendations (explainable AI).

**Fairness:** only job-relevant signals are read. No protected attributes are
stored or scored.

## Multi-agent design

| Agent | Real responsibility |
|---|---|
| ResumeAnalysisAgent | Parse + evidence-based quality scoring (10 weighted checks) |
| JobMatchingAgent | Single user↔job explainable match |
| JobRecommendationAgent | Batch ranking via one vectorized similarity pass |
| CareerGuidanceAgent | Profile-grounded guidance (LLM or rule fallback) |
| ResumeOptimizationAgent | Job-keyword gap suggestions for resume bullets |
| InterviewPreparationAgent | Question selection + answer evaluation |
| CareerAssistantAgent | LLM chooses tools in a loop (see below) |

### Career assistant loop

1. The question, recent chat history and tool descriptions go to the LLM.
2. The LLM calls `get_profile`, `search_jobs`, `rank_jobs` or `explain_match`. Arguments are
   validated with Pydantic; errors are returned to the LLM so it can correct itself.
3. It ends by calling `submit_answer` (reply, recommended job ids, next steps). Job ids that no
   tool returned are rejected.
4. After 6 rounds without an answer, or on an API error, the rule-based reply is used and the
   reason is logged.

All tools are read-only and bound to the signed-in user; the LLM cannot pass a user id.

`AgentOrchestrator` is the single entry point used by routes; it passes
structured results between agents (e.g. analysis → matching context).

## Data model (17 tables)

users, user_profiles, resumes, extracted_skills, companies, jobs, job_skills,
job_matches (one row per user/job), job_views, saved_jobs, applications, skill_gaps, learning_resources,
chat_history, interview_sessions, notifications, admin_logs.

All user-owned data cascades on user deletion (GDPR-style account deletion).
Resumes are stored on disk under `backend/storage/uploads/` (gitignored) with
extension + size validation; deleting a resume removes the file too.

## Security

- bcrypt password hashing; JWT (HS256) with expiry; role checks via
  `require_admin` dependency.
- Parameterized SQLAlchemy queries (no SQL injection surface).
- User-data isolation: every query filters by `user_id` from the token.
- Upload caps: extension whitelist + streamed size limit (413/415/422 errors).
- DB errors return generic 503 (no internals leaked).
- Secrets only via environment variables.

## Scaling notes / next steps

- Alembic migrations for schema evolution (tables auto-create in dev).
- Celery/ARQ for async resume parsing and notification emails.
- Redis-backed JWT denylist for true logout revocation.
- pgvector for large-scale semantic search instead of in-process TF-IDF.
- Rate limiting (e.g. slowapi) on auth + AI endpoints.