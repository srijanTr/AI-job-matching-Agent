"""Database seeding: admin account + clearly-labeled SAMPLE job dataset.

All sample jobs carry ``source='sample'`` so the UI can distinguish them
from real/licensed feed listings.  Run with:  python -m app.database.seed
"""
from __future__ import annotations

import datetime as dt

from app.core.config import settings
from app.core.security import hash_password
from app.database.session import SessionLocal, init_db
from app.models.job import Company, Job, JobSkill
from app.models.tracker import LearningResource
from app.models.user import User, UserProfile

SAMPLE_COMPANIES = [
    {"name": "TechNova Solutions", "industry": "Software Products", "location": "Bengaluru, India"},
    {"name": "DataSphere Analytics", "industry": "Data & Analytics", "location": "Hyderabad, India"},
    {"name": "CloudBridge Systems", "industry": "Cloud Infrastructure", "location": "Pune, India"},
    {"name": "FinEdge Technologies", "industry": "FinTech", "location": "Remote"},
    {"name": "MedCore HealthTech", "industry": "HealthTech", "location": "Chennai, India"},
]

SAMPLE_JOBS = [
    {
        "title": "Junior Python Backend Developer",
        "company": "TechNova Solutions",
        "description": "We are looking for a Python backend developer to build and maintain REST APIs. You will work with FastAPI or Django, PostgreSQL, SQLAlchemy, Docker and Git. Good understanding of OOP, data structures and SQL is required. Experience with cloud deployment is a plus.",
        "required_skills": ["Python", "REST API", "SQL", "PostgreSQL", "Git", "Docker", "Object Oriented Programming"],
        "required_education": "Bachelor's in Computer Science or related field",
        "min_experience_years": 0, "location": "Bengaluru, India", "work_mode": "hybrid",
        "salary_min": 400000, "salary_max": 800000,
    },
    {
        "title": "Frontend React Developer",
        "company": "CloudBridge Systems",
        "description": "Build modern responsive web interfaces with React, TypeScript, Tailwind CSS and REST APIs. Component-driven development, state management with Redux, and testing with Jest are part of the role. Familiarity with HTML, CSS and Git workflows expected.",
        "required_skills": ["React", "JavaScript", "TypeScript", "Tailwind CSS", "REST API", "Git", "Testing"],
        "required_education": "Bachelor's degree",
        "min_experience_years": 1, "location": "Pune, India", "work_mode": "onsite",
        "salary_min": 500000, "salary_max": 1000000,
    },
    {
        "title": "Machine Learning Intern",
        "company": "DataSphere Analytics",
        "description": "Assist the data science team with model development using Python, scikit-learn, Pandas and NumPy. Tasks include data cleaning, feature engineering, TF-IDF and embeddings-based text similarity, and evaluating model performance. Statistics knowledge required.",
        "required_skills": ["Python", "Machine Learning", "Pandas", "Scikit-learn", "Statistics", "Data Analysis"],
        "required_education": "Bachelor's or Master's in any engineering discipline",
        "min_experience_years": 0, "location": "Hyderabad, India", "work_mode": "onsite",
        "salary_min": 150000, "salary_max": 300000,
    },
    {
        "title": "Full Stack Developer (MERN)",
        "company": "FinEdge Technologies",
        "description": "Develop end-to-end features with MongoDB, Express, React and Node.js. You will design REST APIs, build responsive frontends, write unit tests and deploy services with Docker. Strong JavaScript fundamentals and problem-solving skills are essential.",
        "required_skills": ["JavaScript", "React", "Node.js", "MongoDB", "REST API", "Docker", "Git"],
        "required_education": "Bachelor's degree",
        "min_experience_years": 2, "location": "Remote", "work_mode": "remote",
        "salary_min": 800000, "salary_max": 1600000,
    },
    {
        "title": "Data Analyst",
        "company": "DataSphere Analytics",
        "description": "Transform raw data into actionable insights using SQL, Python (Pandas) and data visualization tools like Tableau or Power BI. You will build dashboards, run statistical analysis and communicate findings to stakeholders. Strong communication skills required.",
        "required_skills": ["SQL", "Python", "Data Analysis", "Data Visualization", "Statistics", "Communication"],
        "required_education": "Bachelor's degree",
        "min_experience_years": 0, "location": "Hyderabad, India", "work_mode": "hybrid",
        "salary_min": 450000, "salary_max": 900000,
    },
    {
        "title": "DevOps Engineer",
        "company": "CloudBridge Systems",
        "description": "Automate deployment pipelines with Docker, Kubernetes and CI/CD tools. Manage AWS or Azure cloud infrastructure, monitor systems with Linux administration skills, and implement security best practices.",
        "required_skills": ["Docker", "Kubernetes", "CI/CD", "AWS", "Linux", "Cybersecurity"],
        "required_education": "Bachelor's degree",
        "min_experience_years": 3, "location": "Pune, India", "work_mode": "hybrid",
        "salary_min": 1000000, "salary_max": 2000000,
    },
    {
        "title": "AI/ML Engineer - NLP",
        "company": "FinEdge Technologies",
        "description": "Build NLP pipelines for document intelligence: text extraction, embeddings, semantic search and LLM integration. Requires Python, TensorFlow or PyTorch, transformer models, and production ML experience. Generative AI and RAG exposure strongly preferred.",
        "required_skills": ["Python", "NLP", "Deep Learning", "PyTorch", "LLM", "Machine Learning", "Sentence Transformers"],
        "required_education": "Master's preferred",
        "min_experience_years": 2, "location": "Remote", "work_mode": "remote",
        "salary_min": 1200000, "salary_max": 2400000,
    },
    {
        "title": "Software Engineer - Java",
        "company": "MedCore HealthTech",
        "description": "Design and develop backend services in Java with Spring Boot and PostgreSQL. You will write clean, tested code, participate in code reviews and work with microservices architecture. Data structures and algorithms fundamentals are required.",
        "required_skills": ["Java", "Spring Boot", "PostgreSQL", "System Design", "Data Structures", "Testing"],
        "required_education": "Bachelor's in Computer Science",
        "min_experience_years": 1, "location": "Chennai, India", "work_mode": "onsite",
        "salary_min": 600000, "salary_max": 1200000,
    },
    {
        "title": "Graduate Trainee Engineer - Python",
        "company": "TechNova Solutions",
        "description": "12-month paid trainee program for fresh graduates. You will learn Python, SQL, Git and web development fundamentals through guided projects, then join a delivery team. Excellent for candidates with academic projects in Python.",
        "required_skills": ["Python", "SQL", "Git", "Object Oriented Programming"],
        "required_education": "Bachelor's or Master's degree",
        "min_experience_years": 0, "location": "Bengaluru, India", "work_mode": "onsite",
        "salary_min": 300000, "salary_max": 500000,
    },
    {
        "title": "Cloud Support Associate",
        "company": "CloudBridge Systems",
        "description": "Provide technical support for cloud-hosted applications. Troubleshoot issues across Linux servers, databases and networking. Basic scripting in Python or Bash and good communication skills required. Great entry point into cloud computing.",
        "required_skills": ["Linux", "SQL", "Computer Networks", "Communication", "Python"],
        "required_education": "Bachelor's degree",
        "min_experience_years": 0, "location": "Remote", "work_mode": "remote",
        "salary_min": 350000, "salary_max": 600000,
    },
]

SAMPLE_RESOURCES = [
    {"skill": "Python", "title": "Python Official Tutorial", "url": "https://docs.python.org/3/tutorial/", "provider": "docs", "level": "beginner"},
    {"skill": "React", "title": "React Official Learn", "url": "https://react.dev/learn", "provider": "docs", "level": "beginner"},
    {"skill": "Machine Learning", "title": "Scikit-learn User Guide", "url": "https://scikit-learn.org/stable/user_guide.html", "provider": "docs", "level": "intermediate"},
    {"skill": "SQL", "title": "SQLZoo Interactive Tutorials", "url": "https://sqlzoo.net/", "provider": "community", "level": "beginner"},
    {"skill": "Docker", "title": "Docker Get Started", "url": "https://docs.docker.com/get-started/", "provider": "docs", "level": "beginner"},
]


def seed() -> None:
    init_db()
    db = SessionLocal()
    try:
        # --- Admin account ---------------------------------------------------
        if not db.query(User).filter(User.email == settings.admin_email.lower()).first():
            admin = User(
                email=settings.admin_email.lower(),
                full_name="Platform Administrator",
                hashed_password=hash_password(settings.admin_password),
                role="admin",
            )
            db.add(admin)
            db.flush()
            db.add(UserProfile(user_id=admin.id))
            print(f"Created admin account: {settings.admin_email}")
        else:
            print("Admin account already exists - skipping.")

        # --- Companies ---------------------------------------------------------
        company_map: dict[str, Company] = {}
        for data in SAMPLE_COMPANIES:
            company = db.query(Company).filter(Company.name == data["name"]).first()
            if not company:
                company = Company(**data, source="sample")
                db.add(company)
                db.flush()
            company_map[data["name"]] = company

        # --- Sample jobs ---------------------------------------------------------
        if db.query(Job).count() == 0:
            posted = dt.datetime.now(dt.timezone.utc)
            for i, data in enumerate(SAMPLE_JOBS):
                job = Job(
                    company_id=company_map[data["company"]].id,
                    title=data["title"],
                    description=data["description"],
                    required_education=data["required_education"],
                    min_experience_years=data["min_experience_years"],
                    location=data["location"],
                    work_mode=data["work_mode"],
                    salary_min=data["salary_min"],
                    salary_max=data["salary_max"],
                    posted_date=posted - dt.timedelta(days=i),
                    application_deadline=(posted + dt.timedelta(days=30)).date(),
                    source="sample",  # clearly labeled demonstration data
                )
                db.add(job)
                db.flush()
                for skill in data["required_skills"]:
                    db.add(JobSkill(job_id=job.id, skill=skill))
            print(f"Seeded {len(SAMPLE_JOBS)} SAMPLE jobs (source='sample').")
        else:
            print("Jobs already present - skipping job seed.")

        # --- Learning resources ----------------------------------------------------
        if db.query(LearningResource).count() == 0:
            for resource in SAMPLE_RESOURCES:
                db.add(LearningResource(**resource))
            print(f"Seeded {len(SAMPLE_RESOURCES)} learning resources.")

        db.commit()
        print("Seed complete.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()