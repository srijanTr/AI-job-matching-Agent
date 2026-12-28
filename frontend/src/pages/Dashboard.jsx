/** User dashboard: summary cards + recent recommendations, all from real data. */
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Briefcase, ClipboardList, FileSearch, Gauge, Target, TrendingUp,
} from 'lucide-react';
import StatCard from '../components/StatCard';
import ScoreBadge from '../components/ScoreBadge';
import api, { errorMessage } from '../services/api';

export default function Dashboard() {
  const [stats, setStats] = useState(null);
  const [recs, setRecs] = useState([]);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        // Matching first: the statistics below count its results.
        const recsRes = await api.get('/jobs/recommendations', { params: { top_n: 5 } });
        const statsRes = await api.get('/analytics/dashboard');
        if (cancelled) return;
        setRecs(recsRes.data.recommendations);
        setStats(statsRes.data);
      } catch (err) {
        if (!cancelled) setError(errorMessage(err));
      }
    })();
    return () => { cancelled = true; };
  }, []);

  if (error) return <p className="text-red-600">{error}</p>;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Dashboard</h1>
        <p className="text-sm text-slate-500">
          Your career intelligence at a glance - every number below is computed from your real data.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <StatCard label="Available Jobs" value={stats?.total_available_jobs} icon={Briefcase} />
        <StatCard label="Recommended Matches" value={stats?.total_recommended} icon={Target} tone="accent" />
        <StatCard label="Applications Sent" value={stats?.total_applied} icon={ClipboardList} tone="green" />
        <StatCard label="Average Match Score"
                   value={stats?.average_match_score != null ? `${stats.average_match_score}%` : null}
                   icon={Gauge} tone="amber" />
        <StatCard label="Best Match"
                   value={stats?.highest_match_score != null ? `${stats.highest_match_score}%` : null}
                   icon={TrendingUp} tone="green" />
        <StatCard label="Resume Quality"
                   value={stats && (stats.resume_quality_score != null ? `${stats.resume_quality_score}/100` : 'No resume')}
                   sub={stats && (stats.resume_quality_score != null ? `${stats.total_extracted_skills} skills extracted` : 'Upload a resume to analyze')}
                   icon={FileSearch} />
      </div>

      <div className="card">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="font-semibold">Top Recommendations</h2>
          <Link to="/matching" className="text-sm font-semibold text-brand-600">View all matches</Link>
        </div>
        {!stats ? (
          <p className="text-sm text-slate-400">Loading...</p>
        ) : recs.length === 0 ? (
          <p className="text-sm text-slate-500">
            No recommendations yet. Upload your resume in the Resume Analyzer, then run Job Matching.
          </p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {recs.map((rec, i) => (
              <li key={rec.job_id ?? i} className="flex items-center justify-between gap-3 py-3">
                <div className="min-w-0">
                  <Link to={rec.job_id ? `/jobs/${rec.job_id}` : '#'} className="font-medium hover:text-brand-600">
                    {rec.job_title}
                  </Link>
                  <p className="truncate text-xs text-slate-500">{rec.company_name}</p>
                </div>
                <ScoreBadge score={rec.overall_score} />
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}