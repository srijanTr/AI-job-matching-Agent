/** Job details: full description, AI match analysis, track application. */
import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  ArrowLeft, Bookmark, BookmarkCheck, Building2, CalendarClock,
  GraduationCap, MapPin, Target, ExternalLink,
} from 'lucide-react';
import ScoreBadge from '../components/ScoreBadge';
import api, { errorMessage, today } from '../services/api';

const COMPONENT_LABELS = {
  technical_skills: 'Technical Skills (40%)',
  education: 'Education (15%)',
  experience: 'Experience (15%)',
  projects: 'Projects (10%)',
  role_relevance: 'Role Relevance (10%)',
  location_preferences: 'Location & Preferences (10%)',
};

export default function JobDetail() {
  const { id } = useParams();
  const [job, setJob] = useState(null);
  const [match, setMatch] = useState(null);
  const [similar, setSimilar] = useState([]);
  const [error, setError] = useState('');
  const [analyzing, setAnalyzing] = useState(false);
  const [notice, setNotice] = useState('');

  useEffect(() => {
    // "Similar Opportunities" links here too, so clear the previous job first.
    let cancelled = false;
    setJob(null);
    setMatch(null);
    setSimilar([]);
    setError('');
    setNotice('');
    api.get(`/jobs/${id}`)
      .then(({ data }) => { if (!cancelled) setJob(data); })
      .catch((err) => { if (!cancelled) setError(errorMessage(err)); });
    api.get(`/jobs/${id}/similar`)
      .then(({ data }) => { if (!cancelled) setSimilar(data.items); })
      .catch(() => {});
    return () => { cancelled = true; };
  }, [id]);

  const runMatch = async () => {
    setAnalyzing(true);
    setError('');
    try {
      const { data } = await api.post('/matching/analyze', { job_id: Number(id) });
      setMatch(data);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setAnalyzing(false);
    }
  };

  const toggleSave = async () => {
    try {
      if (job.is_saved) await api.delete(`/jobs/${id}/save`);
      else await api.post(`/jobs/${id}/save`);
      const { data } = await api.get(`/jobs/${id}`);
      setJob(data);
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const trackApplication = async (status) => {
    setError('');
    setNotice('');
    try {
      await api.post('/applications', {
        company_name: job.company?.name || 'Unknown',
        job_title: job.title,
        job_id: job.id,
        status,
        applied_date: status === 'saved' ? null : today(),
      });
      setNotice(`Added to your applications as "${status}".`);
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  if (error && !job) return <p className="text-red-600">{error}</p>;
  if (!job) return <p className="text-sm text-slate-400">Loading job...</p>;

  return (
    <div className="space-y-6">
      <Link to="/jobs" className="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-brand-600">
        <ArrowLeft size={15} /> Back to jobs
      </Link>

      <div className="card">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-2xl font-bold">{job.title}</h1>
              {job.source === 'sample' && (
                <span className="badge bg-amber-100 text-amber-700">SAMPLE DATA</span>
              )}
            </div>
            <p className="mt-1 flex flex-wrap items-center gap-3 text-sm text-slate-500">
              <span className="flex items-center gap-1"><Building2 size={15} /> {job.company?.name}</span>
              <span className="flex items-center gap-1"><MapPin size={15} /> {job.location || 'Not specified'}</span>
              <span className="badge bg-slate-100 capitalize">{job.work_mode}</span>
              <span className="badge bg-slate-100 capitalize">{job.employment_type}</span>
            </p>
          </div>
          <div className="flex gap-2">
            <button className="btn-secondary" onClick={toggleSave}>
              {job.is_saved ? <BookmarkCheck size={16} /> : <Bookmark size={16} />}
              {job.is_saved ? 'Saved' : 'Save'}
            </button>
            {job.application_url && (
              <a href={job.application_url} target="_blank" rel="noreferrer" className="btn-primary">
                Apply Now <ExternalLink size={14} />
              </a>
            )}
          </div>
        </div>

        <div className="mt-4 grid gap-3 text-sm sm:grid-cols-3">
          <p className="flex items-center gap-2 text-slate-600">
            <GraduationCap size={16} className="text-slate-400" />
            {job.required_education || 'Education not specified'}
          </p>
          <p className="text-slate-600">Experience: {job.min_experience_years ? `${job.min_experience_years}+ yr(s)` : 'Open to freshers'}</p>
          {job.application_deadline && (
            <p className="flex items-center gap-2 text-slate-600">
              <CalendarClock size={16} className="text-slate-400" />
              {job.is_expired ? 'Closed on' : 'Apply by'} {job.application_deadline}
            </p>
          )}
        </div>

        <div className="mt-4 flex flex-wrap gap-1.5">
          {job.required_skills?.map((s) => (
            <span key={s} className="badge bg-brand-50 text-brand-700">{s}</span>
          ))}
        </div>

        <h2 className="mt-6 font-semibold">Job Description</h2>
        <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-slate-600">{job.description}</p>
      </div>

      {/* AI match analysis */}
      <div className="card space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="flex items-center gap-2 font-semibold">
            <Target size={18} className="text-brand-600" /> AI Compatibility Analysis
          </h2>
          <button className="btn-primary" onClick={runMatch} disabled={analyzing}>
            {analyzing ? 'Analyzing...' : match ? 'Re-analyze' : 'Analyze My Match'}
          </button>
        </div>

        {match ? (
          <>
            <div className="flex items-center gap-3">
              <ScoreBadge score={match.overall_score} size="lg" />
              <p className="text-xs text-slate-400">{match.disclaimer}</p>
            </div>

            <div className="grid gap-2">
              {Object.entries(match.component_scores).map(([key, comp]) => (
                <div key={key}>
                  <div className="mb-0.5 flex justify-between text-xs">
                    <span className="text-slate-600">{COMPONENT_LABELS[key] || key}</span>
                    <span className="font-semibold">{Math.round(comp.score * 100)}%</span>
                  </div>
                  <div className="h-1.5 overflow-hidden rounded-full bg-slate-100">
                    <div className="h-full rounded-full bg-brand-500" style={{ width: `${comp.score * 100}%` }} />
                  </div>
                  {comp.reason && <p className="mt-0.5 text-xs text-slate-400">{comp.reason}</p>}
                </div>
              ))}
            </div>

            <div className="grid gap-4 text-sm sm:grid-cols-3">
              <div>
                <p className="mb-1 font-semibold text-emerald-600">Matched ({match.matched_skills.length})</p>
                <div className="flex flex-wrap gap-1">
                  {match.matched_skills.map((s) => (
                    <span key={s} className="badge bg-emerald-50 text-emerald-700">{s}</span>
                  ))}
                </div>
              </div>
              <div>
                <p className="mb-1 font-semibold text-amber-600">Partial ({match.partial_skills.length})</p>
                <div className="flex flex-wrap gap-1">
                  {match.partial_skills.map((s) => (
                    <span key={s} className="badge bg-amber-50 text-amber-700">{s}</span>
                  ))}
                </div>
              </div>
              <div>
                <p className="mb-1 font-semibold text-red-500">Missing ({match.missing_skills.length})</p>
                <div className="flex flex-wrap gap-1">
                  {match.missing_skills.map((s) => (
                    <span key={s} className="badge bg-red-50 text-red-600">{s}</span>
                  ))}
                </div>
              </div>
            </div>

            {match.recommendations?.length > 0 && (
              <div className="rounded-xl bg-slate-50 p-4">
                <p className="mb-1 text-sm font-semibold">Improvement recommendations</p>
                <ul className="list-inside list-disc text-sm text-slate-600">
                  {match.recommendations.map((r, i) => <li key={i}>{r}</li>)}
                </ul>
              </div>
            )}

            <div className="flex flex-wrap gap-2">
              <button className="btn-secondary" onClick={() => trackApplication('applied')}>Track as Applied</button>
              <button className="btn-secondary" onClick={() => trackApplication('saved')}>Track as Saved</button>
              <Link to={`/skills?job_id=${job.id}`} className="btn-secondary">Skill Gap for this Role</Link>
            </div>
            {notice && (
              <p className="rounded-xl bg-emerald-50 px-4 py-3 text-sm text-emerald-700">
                {notice} <Link to="/applications" className="font-semibold underline">Open tracker</Link>
              </p>
            )}
          </>
        ) : (
          <p className="text-sm text-slate-400">
            Run the analysis to see your explainable compatibility score for this role.
          </p>
        )}
      </div>

      {/* Similar jobs */}
      {similar.length > 0 && (
        <div className="card">
          <h2 className="mb-3 font-semibold">Similar Opportunities</h2>
          <ul className="divide-y divide-slate-100 text-sm">
            {similar.map((s) => (
              <li key={s.id} className="flex items-center justify-between py-2.5">
                <Link to={`/jobs/${s.id}`} className="hover:text-brand-600">
                  {s.title} <span className="text-slate-400">- {s.company?.name}</span>
                </Link>
                <span className="text-xs text-slate-400">similarity {Math.round(s.similarity * 100)}%</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {error && <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-600">{error}</p>}
    </div>
  );
}