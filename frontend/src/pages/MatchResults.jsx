/** Job Matching results: ranked recommendations + multi-job comparison. */
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Play, RefreshCw } from 'lucide-react';
import ScoreBadge from '../components/ScoreBadge';
import api, { errorMessage } from '../services/api';

const MAX_COMPARE = 4;

export default function MatchResults() {
  const [recs, setRecs] = useState([]);
  const [selected, setSelected] = useState([]);
  const [comparison, setComparison] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  const runMatching = async () => {
    setLoading(true);
    setError('');
    try {
      const { data } = await api.get('/jobs/recommendations', { params: { top_n: 20 } });
      setRecs(data.recommendations || []);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { runMatching(); }, []);

  const toggleSelect = (jobId) => {
    setComparison([]); // it no longer fits the selection
    setSelected((prev) =>
      prev.includes(jobId) ? prev.filter((id) => id !== jobId)
        : prev.length < MAX_COMPARE ? [...prev, jobId] : prev
    );
  };

  const runComparison = async () => {
    setError('');
    try {
      const { data } = await api.post('/matching/compare', { job_ids: selected });
      setComparison(data.comparisons);
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Job Matching Results</h1>
          <p className="text-sm text-slate-500">
            Ranked by explainable AI compatibility. Scores are estimates, not hiring guarantees.
          </p>
        </div>
        <button className="btn-primary" onClick={runMatching} disabled={loading}>
          {loading ? <RefreshCw size={15} className="animate-spin" /> : <Play size={15} />}
          {loading ? 'Matching...' : 'Run Matching Engine'}
        </button>
      </div>

      {error && <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-600">{error}</p>}
      {loading && recs.length === 0 && (
        <p className="text-sm text-slate-400">Running the matching engine...</p>
      )}
      {!loading && !error && recs.length === 0 && (
        <div className="card text-sm text-slate-500">
          No matches yet. <Link to="/resume" className="font-semibold text-brand-600">Upload a resume</Link> or
          add your skills in your <Link to="/profile" className="font-semibold text-brand-600">profile</Link>,
          then run the matching engine.
        </div>
      )}

      {/* Ranked list */}
      <div className="grid gap-4">
        {recs.map((rec, index) => (
          <div key={rec.job_id ?? index} className="card">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <span className="flex h-7 w-7 items-center justify-center rounded-full bg-brand-50 text-xs font-bold text-brand-700">
                    {index + 1}
                  </span>
                  <Link to={rec.job_id ? `/jobs/${rec.job_id}` : '#'} className="font-semibold hover:text-brand-600">
                    {rec.job_title}
                  </Link>
                </div>
                <p className="mt-1 text-xs text-slate-500">{rec.company_name}</p>
                <p className="mt-2 text-xs text-slate-400">{rec.explanation}</p>
              </div>
              <div className="flex flex-col items-end gap-2">
                <ScoreBadge score={rec.overall_score} />
                <label className="flex items-center gap-1.5 text-xs text-slate-500">
                  <input type="checkbox" checked={selected.includes(rec.job_id)}
                         disabled={!selected.includes(rec.job_id) && selected.length >= MAX_COMPARE}
                         onChange={() => toggleSelect(rec.job_id)} />
                  Compare
                </label>
              </div>
            </div>
            <div className="mt-3 flex flex-wrap gap-1.5 text-xs">
              {rec.matched_skills?.slice(0, 4).map((s) => (
                <span key={s} className="badge bg-emerald-50 text-emerald-700">{s}</span>
              ))}
              {rec.missing_skills?.slice(0, 4).map((s) => (
                <span key={s} className="badge bg-red-50 text-red-600 line-through">{s}</span>
              ))}
            </div>
          </div>
        ))}
      </div>

      {/* Comparison */}
      {selected.length >= 2 && (
        <div className="card space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold">Compare {selected.length} Jobs</h2>
            <button className="btn-primary" onClick={runComparison}>Compare Side by Side</button>
          </div>
          {comparison.length > 0 && (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-100 text-left text-xs uppercase text-slate-400">
                    <th className="py-2 pr-4">Job</th>
                    <th className="py-2 pr-4">Score</th>
                    <th className="py-2 pr-4">Matched</th>
                    <th className="py-2">Missing</th>
                  </tr>
                </thead>
                <tbody>
                  {comparison.map((c) => (
                    <tr key={c.job_id} className="border-b border-slate-50">
                      <td className="py-2.5 pr-4 font-medium">{c.job_title}
                        <span className="block text-xs text-slate-400">{c.company_name}</span></td>
                      <td className="py-2.5 pr-4"><ScoreBadge score={c.overall_score} /></td>
                      <td className="py-2.5 pr-4 text-emerald-600">{c.matched_skills.length}</td>
                      <td className="py-2.5 text-red-500">{c.missing_skills.length}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}