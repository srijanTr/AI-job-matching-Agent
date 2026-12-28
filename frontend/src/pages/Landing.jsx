/** Public landing page: hero, features, how-it-works, benefits, CTA, footer. */
import { Link } from 'react-router-dom';
import {
  Bot, Briefcase, Brain, FileSearch, GraduationCap, MessageSquare,
  Radar, ShieldCheck, Sparkles, Target, TrendingUp, Users,
} from 'lucide-react';

const FEATURES = [
  { icon: FileSearch, title: 'AI Resume Analyzer', text: 'Upload PDF/DOCX and get instant skill extraction, quality scoring and ATS improvement suggestions.' },
  { icon: Target, title: 'Explainable Job Matching', text: 'TF-IDF text matching and weighted factors score every job 0-100 and explain exactly why - matched, partial and missing skills.' },
  { icon: GraduationCap, title: 'Skill Gap Roadmaps', text: 'See what you lack for any role and follow a personalized weekly learning plan with resources.' },
  { icon: Bot, title: 'AI Career Assistant', text: 'A context-aware chatbot grounded in your real profile, matches and skill data.' },
  { icon: MessageSquare, title: 'Interview Preparation', text: 'Role-specific technical and HR questions with sample answers and instant answer evaluation.' },
  { icon: Briefcase, title: 'Application Tracker', text: 'Kanban-style tracking from Saved to Offer with notes, reminders and follow-ups.' },
];

const STEPS = [
  { n: '01', title: 'Create your profile', text: 'Register and add your skills, education and preferences - or upload a resume for automatic extraction.' },
  { n: '02', title: 'Analyze your resume', text: 'Our NLP engine extracts skills, education, projects and experience, then scores resume quality.' },
  { n: '03', title: 'Match with jobs', text: 'The matching engine ranks every opening against your profile with transparent, explainable scores.' },
  { n: '04', title: 'Grow and apply', text: 'Close skill gaps with roadmaps, prep for interviews, and track every application in one place.' },
];

export default function Landing() {
  return (
    <div className="min-h-screen bg-white">
      {/* Nav */}
      <header className="sticky top-0 z-30 border-b border-slate-100 bg-white/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
          <div className="flex items-center gap-2">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-600 text-white">
              <Radar size={20} />
            </div>
            <span className="font-bold">AI Job Matching Agent</span>
          </div>
          <div className="flex items-center gap-2">
            <Link to="/login" className="btn-secondary">Login</Link>
            <Link to="/register" className="btn-primary">Get Started</Link>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="bg-gradient-to-b from-brand-50 to-white">
        <div className="mx-auto max-w-6xl px-4 py-20 text-center">
          <span className="badge mx-auto mb-4 bg-accent-500/10 text-accent-600">
            <Sparkles size={13} className="mr-1" /> AI-Powered Career Intelligence
          </span>
          <h1 className="mx-auto max-w-3xl text-4xl font-extrabold leading-tight text-slate-900 md:text-5xl">
            Match your resume to the right jobs with <span className="text-brand-600">real AI</span>
          </h1>
          <p className="mx-auto mt-4 max-w-2xl text-lg text-slate-600">
            Resume analysis, explainable compatibility scoring, skill-gap roadmaps,
            interview prep and application tracking - all in one professional platform.
          </p>
          <div className="mt-8 flex justify-center gap-3">
            <Link to="/register" className="btn-primary px-6 py-3">Analyze My Resume</Link>
            <Link to="/login" className="btn-secondary px-6 py-3">Sign In</Link>
          </div>
          <p className="mt-6 text-xs text-slate-400">
            Compatibility scores are algorithmic estimates, not guaranteed hiring probabilities.
          </p>
        </div>
      </section>

      {/* Features */}
      <section className="mx-auto max-w-6xl px-4 py-16">
        <h2 className="text-center text-3xl font-bold">Everything you need to land the job</h2>
        <div className="mt-10 grid gap-6 md:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map(({ icon: Icon, title, text }) => (
            <div key={title} className="card transition hover:shadow-lg">
              <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-brand-50 text-brand-600">
                <Icon size={22} />
              </div>
              <h3 className="font-semibold">{title}</h3>
              <p className="mt-1.5 text-sm text-slate-500">{text}</p>
            </div>
          ))}
        </div>
      </section>

      {/* How it works */}
      <section className="bg-slate-50 py-16">
        <div className="mx-auto max-w-6xl px-4">
          <h2 className="text-center text-3xl font-bold">How it works</h2>
          <div className="mt-10 grid gap-6 md:grid-cols-4">
            {STEPS.map(({ n, title, text }) => (
              <div key={n} className="card">
                <span className="text-3xl font-extrabold text-brand-100">{n}</span>
                <h3 className="mt-2 font-semibold">{title}</h3>
                <p className="mt-1.5 text-sm text-slate-500">{text}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Benefits */}
      <section className="mx-auto max-w-6xl px-4 py-16">
        <div className="grid items-center gap-10 md:grid-cols-2">
          <div>
            <h2 className="text-3xl font-bold">Built on honest, explainable AI</h2>
            <ul className="mt-6 space-y-4 text-sm text-slate-600">
              <li className="flex gap-3"><Brain className="mt-0.5 shrink-0 text-brand-600" size={18} />
                Real TF-IDF vectorization and cosine similarity, with optional semantic embeddings - no fake scores.</li>
              <li className="flex gap-3"><ShieldCheck className="mt-0.5 shrink-0 text-brand-600" size={18} />
                Protected attributes are never used for matching. Your resume data stays isolated to your account.</li>
              <li className="flex gap-3"><TrendingUp className="mt-0.5 shrink-0 text-brand-600" size={18} />
                Every dashboard statistic is computed from your actual database records.</li>
              <li className="flex gap-3"><Users className="mt-0.5 shrink-0 text-brand-600" size={18} />
                Supports freshers and experienced candidates with fair, role-relevant scoring.</li>
            </ul>
          </div>
          <div className="card bg-gradient-to-br from-brand-600 to-accent-600 text-white">
            <h3 className="text-xl font-bold">Ready to accelerate your job search?</h3>
            <p className="mt-2 text-sm text-white/80">
              Create a free account, upload your resume and see your top matches in under two minutes.
            </p>
            <Link to="/register" className="mt-6 inline-flex rounded-xl bg-white px-5 py-2.5 text-sm font-semibold text-brand-700">
              Create Free Account
            </Link>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-100 bg-slate-50">
        <div className="mx-auto max-w-6xl px-4 py-8 text-center text-sm text-slate-500">
          <p className="font-semibold text-slate-700">AI Job Matching Agent</p>
          <p className="mt-1">Resume Intelligence • Explainable Matching • Career Growth</p>
          <p className="mt-2 text-xs text-slate-400">
            Sample job listings are clearly labeled demonstration data. Built with FastAPI, React and scikit-learn.
          </p>
        </div>
      </footer>
    </div>
  );
}