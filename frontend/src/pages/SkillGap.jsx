/** Skill Gap Analysis: missing skills, priority, roadmap and progress. */
import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { GraduationCap, Route } from 'lucide-react';
import api, { errorMessage } from '../services/api';

const STATUS_STYLES = {
  not_started: 'bg-slate-100 text-slate-600',
  in_progress: 'bg-amber-100 text-amber-700',
  completed: 'bg-emerald-100 text-emerald-700',
};

export default function SkillGap() {
  const [searchParams] = useSearchParams();
  const [targetRole, setTargetRole] = useState('');
  const [jobs, setJobs] = useState([]);
  const [selectedJob, setSelectedJob] = useState(searchParams.get('job_id') || '');
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api.get('/jobs', { params: { page_size: 100 } })
      .then(({ data }) => setJobs(data.items))
      .catch((err) => setError(errorMessage(err)));
  }, []);

  const analyze = async () => {
    if (!selectedJob && !targetRole.trim()) {
      setError('Choose a job or type a target role first.');
      return;
    }
    setLoading(true);
    setError('');
    try {
      const payload = selectedJob ? { job_id: Number(selectedJob) } : { target_role: targetRole };
      const { data } = await api.post('/skills/gap-analysis', payload);
      setResult(data);
    } catch (err) {
      setResult(null);
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const setProgress = async (skill, status) => {
    setError('');
    try {
      await api.post('/skills/progress', {
        skill_gap_id: result.skill_gap_id, skill, status,
      });
      setResult((prev) => ({
        ...prev,
        progress: [...prev.progress.filter((p) => p.skill !== skill), { skill, status }],
      }));
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const progressOf = (skill) =>
    (result?.progress || []).find((p) => p.skill === skill)?.status || 'not_started';

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Skill Gap Analysis</h1>
        <p className="text-sm text-slate-500">
          Compare your skills against a target role and get a personalized weekly roadmap.
        </p>
      </div>

      {/* Selector */}
      <div className="card flex flex-wrap items-end gap-3">
        <div className="min-w-56 flex-1">
          <label className="mb-1 block text-sm font-medium">Target job (preferred)</label>
          <select className="input" value={selectedJob} onChange={(e) => setSelectedJob(e.target.value)}>
            <option value="">-- Or type a role below --</option>
            {jobs.map((j) => (
              <option key={j.id} value={j.id}>{j.title} - {j.company?.name}</option>
            ))}
          </select>
        </div>
        <div className="min-w-56 flex-1">
          <label className="mb-1 block text-sm font-medium">Target role</label>
          <input className="input" placeholder="e.g. Data Analyst"
                 value={targetRole} onChange={(e) => setTargetRole(e.target.value)}
                 disabled={Boolean(selectedJob)} />
        </div>
        <button className="btn-primary" onClick={analyze} disabled={loading}>
          {loading ? 'Analyzing...' : 'Analyze Gap'}
        </button>
      </div>

      {error && <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-600">{error}</p>}

      {result && (
        <>
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="card text-center">
              <p className="text-xs uppercase text-slate-400">Target Role</p>
              <p className="mt-1 font-semibold">{result.target_role}</p>
            </div>
            <div className="card text-center">
              <p className="text-xs uppercase text-slate-400">Skill Gap</p>
              <p className="mt-1 text-2xl font-bold text-amber-600">{result.gap_percentage}%</p>
            </div>
            <div className="card text-center">
              <p className="text-xs uppercase text-slate-400">Matched Skills</p>
              <p className="mt-1 text-2xl font-bold text-emerald-600">{result.matched_skills.length}</p>
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <div className="card space-y-4">
              <h2 className="flex items-center gap-2 font-semibold">
                <GraduationCap size={18} className="text-brand-600" /> Skills to Learn (by priority)
              </h2>
              <ul className="space-y-2">
                {result.missing_skills.map((m) => (
                  <li key={m.skill} className="flex items-center justify-between rounded-xl bg-slate-50 px-3 py-2">
                    <span className="text-sm font-medium">{m.skill}
                      <span className="ml-2 text-xs capitalize text-slate-400">({m.level})</span>
                    </span>
                    <select
                      className={`badge cursor-pointer border-0 ${STATUS_STYLES[progressOf(m.skill)]}`}
                      value={progressOf(m.skill)}
                      onChange={(e) => setProgress(m.skill, e.target.value)}
                    >
                      <option value="not_started">Not started</option>
                      <option value="in_progress">In progress</option>
                      <option value="completed">Completed</option>
                    </select>
                  </li>
                ))}
                {result.missing_skills.length === 0 && (
                  <li className="text-sm text-emerald-600">No required skill is completely missing.</li>
                )}
              </ul>
              {result.partial_skills.length > 0 && (
                <p className="text-sm text-slate-500">
                  Partly covered by a related skill: {result.partial_skills.join(', ')}
                </p>
              )}
            </div>

            <div className="card space-y-4">
              <h2 className="flex items-center gap-2 font-semibold">
                <Route size={18} className="text-accent-600" /> Weekly Learning Roadmap
              </h2>
              <ol className="space-y-3">
                {(result.roadmap || []).map((week) => (
                  <li key={week.week} className="rounded-xl border border-slate-100 p-3">
                    <p className="text-sm font-semibold">Week {week.week}: {week.focus_skills.join(', ')}</p>
                    <p className="mt-1 text-xs text-slate-500">{week.goal}</p>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {week.resources.map((r, i) => (
                        <a key={i} href={r.url} target="_blank" rel="noreferrer"
                           className="badge bg-brand-50 text-brand-700 hover:underline">
                          {r.title}
                        </a>
                      ))}
                    </div>
                  </li>
                ))}
                {(result.roadmap || []).length === 0 && (
                  <li className="text-sm text-slate-400">No roadmap needed - no missing skills.</li>
                )}
              </ol>
            </div>
          </div>
        </>
      )}
    </div>
  );
}