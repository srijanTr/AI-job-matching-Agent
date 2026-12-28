/** Analytics dashboard: charts computed from real database records. */
import { useEffect, useState } from 'react';
import {
  Bar, BarChart, Cell, Legend, Pie, PieChart, ResponsiveContainer,
  Tooltip, XAxis, YAxis,
} from 'recharts';
import { Award, Gauge, Target, TrendingUp } from 'lucide-react';
import StatCard from '../components/StatCard';
import api, { errorMessage } from '../services/api';

const STATUS_COLORS = {
  saved: '#94a3b8', applied: '#3b82f6', assessment: '#8b5cf6',
  interview: '#f59e0b', offer: '#10b981', rejected: '#ef4444',
};

export default function Analytics() {
  const [stats, setStats] = useState(null);
  const [matches, setMatches] = useState([]);
  const [error, setError] = useState('');

  useEffect(() => {
    Promise.all([
      api.get('/analytics/dashboard'),
      api.get('/matching/results', { params: { page_size: 10 } }),
    ])
      .then(([statsRes, matchesRes]) => {
        setStats(statsRes.data);
        setMatches(matchesRes.data.items || []);
      })
      .catch((err) => setError(errorMessage(err)));
  }, []);

  if (error) return <p className="text-red-600">{error}</p>;
  if (!stats) return <p className="text-sm text-slate-400">Loading analytics...</p>;

  const statusData = Object.entries(stats.application_status_distribution || {})
    .map(([status, count]) => ({ status, name: status[0].toUpperCase() + status.slice(1), count }))
    .filter((d) => d.count > 0);

  const scoreData = matches.slice(0, 8).map((m) => ({
    id: m.job_id,
    name: m.job_title.length > 18 ? `${m.job_title.slice(0, 17).trim()}…` : m.job_title,
    title: m.job_title,
    score: m.overall_score,
  }));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Analytics</h1>
        <p className="text-sm text-slate-500">
          Every statistic is computed live from your actual database records.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Avg Match Score" icon={Gauge}
                  value={stats.average_match_score != null ? `${stats.average_match_score}%` : '--'} />
        <StatCard label="Highest Match" icon={TrendingUp} tone="green"
                  value={stats.highest_match_score != null ? `${stats.highest_match_score}%` : '--'} />
        <StatCard label="Resume Quality" icon={Award} tone="accent"
                  value={stats.resume_quality_score != null ? `${stats.resume_quality_score}/100` : '--'} />
        <StatCard label="Skills Extracted" icon={Target} tone="amber"
                  value={stats.total_extracted_skills} />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Application status distribution */}
        <div className="card">
          <h2 className="mb-4 font-semibold">Application Status Distribution</h2>
          {statusData.length === 0 ? (
            <p className="text-sm text-slate-400">No applications tracked yet.</p>
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <PieChart>
                <Pie data={statusData} dataKey="count" nameKey="name"
                     cx="50%" cy="50%" outerRadius={90} label>
                  {statusData.map((entry) => (
                    <Cell key={entry.name} fill={STATUS_COLORS[entry.status] || '#64748b'} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          )}
        </div>

        {/* Top match scores */}
        <div className="card">
          <h2 className="mb-4 font-semibold">Recent Match Scores</h2>
          {scoreData.length === 0 ? (
            <p className="text-sm text-slate-400">Run job matching to populate this chart.</p>
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={scoreData} layout="vertical" margin={{ left: 8 }}>
                <XAxis type="number" domain={[0, 100]} />
                <YAxis type="category" dataKey="id" width={110}
                       tickFormatter={(id) => scoreData.find((d) => d.id === id)?.name} tick={{ fontSize: 11 }} />
                <Tooltip labelFormatter={(id) => scoreData.find((d) => d.id === id)?.title} />
                <Bar dataKey="score" fill="#3b82f6" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Learning progress */}
        <div className="card">
          <h2 className="mb-4 font-semibold">Skill Development Progress</h2>
          {(stats.learning_progress || []).length === 0 ? (
            <p className="text-sm text-slate-400">Run a Skill Gap Analysis to track learning.</p>
          ) : (
            <ul className="space-y-3">
              {stats.learning_progress.map((lp, i) => (
                <li key={i}>
                  <div className="mb-1 flex justify-between text-sm">
                    <span>{lp.target_role}</span>
                    <span className="text-slate-500">{lp.completed}/{lp.total} ({lp.percent}%)</span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                    <div className="h-full rounded-full bg-emerald-500" style={{ width: `${lp.percent}%` }} />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>

        {/* Weekly activity */}
        <div className="card">
          <h2 className="mb-4 font-semibold">This Week's Activity</h2>
          <div className="grid grid-cols-2 gap-4">
            <div className="rounded-xl bg-brand-50 p-4 text-center">
              <p className="text-3xl font-bold text-brand-700">{stats.weekly_activity.matches}</p>
              <p className="text-xs text-slate-500">New matches</p>
            </div>
            <div className="rounded-xl bg-accent-500/10 p-4 text-center">
              <p className="text-3xl font-bold text-accent-600">{stats.weekly_activity.applications}</p>
              <p className="text-xs text-slate-500">Applications added</p>
            </div>
          </div>
          <div className="mt-4 grid grid-cols-2 gap-4 text-center text-sm">
            <div className="rounded-xl bg-slate-50 p-3">
              <p className="font-bold">{stats.interview_stage_applications}</p>
              <p className="text-xs text-slate-500">At interview/offer stage</p>
            </div>
            <div className="rounded-xl bg-slate-50 p-3">
              <p className="font-bold">{stats.interview_sessions}</p>
              <p className="text-xs text-slate-500">Interview practice sessions</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}