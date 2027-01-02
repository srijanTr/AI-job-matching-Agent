# AI Job Matching Agent

**AI-Powered Career Intelligence and Job Recommendation Platform**

A complete, production-oriented full-stack application that helps job seekers analyze
resumes, discover relevant jobs, calculate explainable compatibility scores, identify
missing skills, and prepare for interviews.

---

## Features

| Module | What it does |
|---|---|
| **Authentication** | JWT login/register, bcrypt hashing, password reset flow, role-based access (user/admin) |
| **Resume Analyzer** | PDF/DOCX upload (PyMuPDF, python-docx), NLP extraction of skills/education/projects/experience, 0-100 quality report with ATS tips |
| **Job Matching Engine** | TF-IDF + cosine similarity, optional Sentence-Transformer embeddings, weighted scoring (skills 40%, education 15%, experience 15%, projects 10%, role 10%, location 10%), full explainability |
| **Recommendations** | Ranked personalized job list, filters, bookmarks, similar-job suggestions |
| **Skill Gap Analysis** | Missing/partial/matched skills, priority classification, weekly learning roadmaps, progress tracking |
| **Career Assistant** | Tool-calling LLM agent: it chooses which tools to run (profile, job search, ranking, match explanation) and returns a validated JSON answer. Rule-based replies when no LLM is configured |
| **Resume Optimizer** | Job-specific keyword suggestions and bullet improvement |
| **Interview Prep** | Curated question bank, answer evaluation (relevance/coverage heuristic), voice input via Web Speech API |
| **Application Tracker** | Kanban board: Saved, Applied, Assessment, Interview, Offer / Rejected, notes, follow-up dates |
| **Analytics** | All charts computed from real database records (Recharts) |
| **Admin Dashboard** | User management, job CRUD, system analytics, duplicate-job detection |
| **Agents** | 1 tool-calling LLM agent (Career Assistant) and 6 fixed-step modules (Resume, Matching, Recommendation, Career Guidance, Resume Optimization, Interview) behind one orchestrator |

### Honesty guarantees
- Compatibility scores are **estimates**, clearly disclaimed as not-guaranteed hiring probabilities.
- Sample job listings are labeled `SAMPLE` everywhere (`source='sample'` in the DB).
- Resume extraction is evidence-based: **nothing is invented**.
- The LLM runs in clearly-labeled **demo mode** (rule-based, data-grounded fallback) unless you configure an API key.
- Protected attributes (gender, religion, caste, ethnicity...) are never used in matching.

---

## Tech Stack

- **Frontend:** React 18, Vite, Tailwind CSS, React Router, Recharts, Lucide icons, Axios
- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2, Pydantic v2, PyJWT, bcrypt
- **Database:** PostgreSQL (Docker) / SQLite (zero-setup local default)
- **AI/ML:** scikit-learn (TF-IDF, cosine similarity), NumPy, optional Sentence-Transformers
- **Generative AI:** any OpenAI-compatible API via `LLM_API_KEY` env var
- **Testing:** pytest (auth, parsing, matching, ranking quality, assistant tool calls, API integration)

---

## Quick Start (Local, zero setup)

### 1. Backend
```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/Mac:
source .venv/bin/activate

pip install -r requirements-dev.txt

# Create .env from the example (from project root)
copy ..\.env.example .env    # Windows
# cp ../.env.example .env    # Linux/Mac

# Seed database (admin account + 10 labeled sample jobs)
python -m app.database.seed

# Run the API
uvicorn app.main:app --reload --port 8000
```
- API docs: http://localhost:8000/docs
- Default admin: `admin@example.com` / `Admin@12345` (change via `.env` before seeding)

### 2. Frontend
Needs Node.js 22.12 or newer (or 20.19+).

```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173 — the dev server proxies `/api` to the backend.

### 3. Run tests
```bash
cd backend
.venv\Scripts\python.exe -m pytest tests -q
```

---

The tests use their own temporary database, ignore your `.env`, and never call a real LLM.

### 4. Measure ranking quality
```bash
cd backend
.venv\Scripts\python.exe -m evaluation.ranking_eval
```
Current result on 16 synthetic, hand-labelled candidates and the 10 sample jobs:

| Ranker | hit@1 | recall@3 | MRR |
|---|---|---|---|
| Weighted engine | 0.94 | 0.94 | 0.95 |
| Plain TF-IDF baseline | 1.00 | 0.97 | 1.00 |

The set is small and its resumes share many keywords with the jobs, which favours TF-IDF.
It is a regression check, not proof of real-world accuracy. The weighted engine's advantage
today is explainability, not a better score on this set.

---

## Docker (PostgreSQL + API)

```bash
docker compose up --build
```
- Postgres 16 with persistent volume
- API on http://localhost:8000 (auto-creates tables, serves `/api`)
- Seed data: `docker compose exec api python -m app.database.seed`

---

## Deploy to Vercel

1. Import this repository in Vercel (the settings come from `vercel.json`).
2. Storage tab: add a **Neon** Postgres database; it sets `DATABASE_URL`.
3. Environment variables: `SECRET_KEY` (32+ random characters), `ADMIN_EMAIL`,
   `ADMIN_PASSWORD`, `LLM_API_KEY`, and the `SMTP_*` values for password reset.
4. Redeploy. Check `/api/health`.

The web app and API share one domain, so no CORS setting is needed.

## Environment Configuration

Copy `.env.example` to `.env` and adjust:

| Variable | Purpose | Default |
|---|---|---|
| `SECRET_KEY` | JWT signing key (use 32+ random chars) | dev value |
| `DATABASE_URL` | SQLAlchemy URL | SQLite local file |
| `LLM_API_KEY` | Enables real generative AI (any OpenAI-compatible endpoint) | empty → demo mode |
| `LLM_BASE_URL` / `LLM_MODEL` | Endpoint + model | OpenAI / gpt-4o-mini |
| `ENABLE_SENTENCE_TRANSFORMERS` | Semantic embeddings (heavy install) | false |
| `MAX_UPLOAD_MB` | Resume upload cap | 4 |
| `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASSWORD` / `EMAIL_FROM` | Emails password-reset tokens | empty |
| `UPLOAD_DIR` | Folder for uploaded resumes and pictures | `backend/storage/uploads` |

---

## Project Structure

```
AI-Job-Matching-Agent/
├── frontend/            # React + Vite + Tailwind SPA
│   └── src/
│       ├── components/  # Reusable UI (StatCard, ScoreBadge)
│       ├── layouts/     # Dashboard shell (sidebar + topbar)
│       ├── pages/       # 17 route pages
│       ├── context/     # AuthContext (JWT state)
│       └── services/    # Axios API client
├── backend/
│   ├── app/
│   │   ├── api/routes/  # 12 REST modules under /api
│   │   ├── core/        # config, security (JWT/bcrypt), deps (RBAC)
│   │   ├── models/      # 17 SQLAlchemy tables
│   │   ├── schemas/     # Pydantic validation
│   │   ├── services/    # job + matching business logic
│   │   ├── ai/          # parser, taxonomy, matcher, LLM wrapper
│   │   ├── agents/      # assistant (tool calling), 6 modules, orchestrator
│   │   └── database/    # session, seed script
│   ├── evaluation/      # ranking quality check
│   └── tests/           # pytest suite
├── ml/
│   └── data/            # 82-skill taxonomy, ranking evaluation cases
├── docs/ARCHITECTURE.md
├── docker-compose.yml
└── .env.example
```

## Key API Endpoints

```
POST /api/auth/register | login | logout | forgot-password | reset-password
GET/PUT /api/users/profile          DELETE /api/users/account
POST /api/resume/upload             GET /api/resume/results
POST /api/resume/compare            DELETE /api/resume/{id}
GET  /api/jobs | /api/jobs/search | /api/jobs/recommendations | /api/jobs/{id}/similar
POST /api/jobs/{id}/save
POST /api/matching/analyze          GET /api/matching/results   POST /api/matching/compare
POST /api/skills/gap-analysis       GET /api/skills/roadmap     POST /api/skills/progress
POST /api/ai/chat                   POST /api/ai/career-guidance | /api/ai/resume-improvement
POST /api/interview/questions | evaluate   GET /api/interview/history
CRUD /api/applications              PATCH /api/applications/{id}/update-status
GET  /api/analytics/dashboard       GET /api/notifications
GET/POST/DELETE /api/admin/users | /api/admin/jobs | /api/admin/analytics | /api/admin/duplicates
```

## Connecting Real Job Data

The seeded jobs are **sample data** for demonstration. To integrate a licensed feed:
1. Add a row to `companies` with `source='api'`.
2. POST jobs via `/api/admin/jobs` (`source='api'`) from your integration script, or
   write a small importer using the `Job`/`JobSkill` models directly.
Never scrape sites in violation of their terms of service.

## Connecting a Real LLM

Set in `.env`:
```
LLM_API_KEY=sk-...
LLM_BASE_URL=https://api.openai.com/v1     # or OpenRouter/Groq/Ollama
LLM_MODEL=gpt-4o-mini
```
The career assistant needs a model that supports **tool calling**. Career guidance and resume
suggestions work with any chat model. Short rate limits are retried for up to
30 seconds. If a call still fails, the reason is written to the server log
and the app answers in labeled demo mode.

## License

MIT — built as a portfolio / final-year project reference implementation.