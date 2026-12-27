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
| **Career Assistant** | Chatbot grounded in your real profile + match data (never invents details) |
| **Resume Optimizer** | Job-specific keyword suggestions and bullet improvement |
| **Interview Prep** | Curated question bank, answer evaluation (relevance/coverage heuristic), voice input via Web Speech API |
| **Application Tracker** | Kanban board: Saved, Applied, Assessment, Interview, Offer / Rejected, notes, follow-up dates |
| **Analytics** | All charts computed from real database records (Recharts) |
| **Admin Dashboard** | User management, job CRUD, system analytics, duplicate-job detection |
| **Multi-Agent AI** | 6 real agents (Resume, Matching, Recommendation, Career Guidance, Resume Optimization, Interview) + orchestrator |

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
- **Testing:** pytest (41 tests covering auth, parsing, matching, API integration)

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

pip install -r requirements.txt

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

## Docker (PostgreSQL + API)

```bash
docker compose up --build
```
- Postgres 16 with persistent volume
- API on http://localhost:8000 (auto-creates tables, serves `/api`)
- Seed data: `docker compose exec api python -m app.database.seed`

---

## Environment Configuration

Copy `.env.example` to `.env` and adjust:

| Variable | Purpose | Default |
|---|---|---|
| `SECRET_KEY` | JWT signing key (use 32+ random chars) | dev value |
| `DATABASE_URL` | SQLAlchemy URL | SQLite local file |
| `LLM_API_KEY` | Enables real generative AI (any OpenAI-compatible endpoint) | empty → demo mode |
| `LLM_BASE_URL` / `LLM_MODEL` | Endpoint + model | OpenAI / gpt-4o-mini |
| `ENABLE_SENTENCE_TRANSFORMERS` | Semantic embeddings (heavy install) | false |
| `MAX_UPLOAD_MB` | Resume upload cap | 10 |

---

## Project Structure

```
AI-Job-Matching-Agent/
├── frontend/            # React + Vite + Tailwind SPA
│   └── src/
│       ├── components/  # Reusable UI (StatCard, ScoreBadge)
│       ├── layouts/     # Dashboard shell (sidebar + topbar)
│       ├── pages/       # 15 route pages
│       ├── context/     # AuthContext (JWT state)
│       └── services/    # Axios API client
├── backend/
│   ├── app/
│   │   ├── api/routes/  # 12 REST modules under /api
│   │   ├── core/        # config, security (JWT/bcrypt), deps (RBAC)
│   │   ├── models/      # 16 SQLAlchemy tables
│   │   ├── schemas/     # Pydantic validation
│   │   ├── services/    # job + matching business logic
│   │   ├── ai/          # parser, taxonomy, matcher, LLM wrapper
│   │   ├── agents/      # 6 AI agents + orchestrator
│   │   └── database/    # session, seed script
│   └── tests/           # 41 pytest tests
├── ml/
│   └── data/skills_taxonomy.json   # 87-skill shared taxonomy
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
All AI features automatically switch from labeled demo mode to real generation,
with automatic fallback to demo mode if the API is unreachable.

## License

MIT — built as a portfolio / final-year project reference implementation.