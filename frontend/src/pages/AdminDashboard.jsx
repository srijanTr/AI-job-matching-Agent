/** Admin dashboard: users, jobs, system analytics, duplicate detection. */
import { useCallback, useEffect, useState } from 'react';
import { Building2, Copy, Shield, Users } from 'lucide-react';
import StatCard from '../components/StatCard';
import api, { errorMessage } from '../services/api';

const EMPTY_JOB = {
  company_name: '', title: '', description: '', required_skills: '',
  location: '', work_mode: 'onsite', min_experience_years: 0,
};

export default function AdminDashboard() {
  const [tab, setTab] = useState('overview');
  const [analytics, setAnalytics] = useState(null);
  const [users, setUsers] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [duplicates, setDuplicates] = useState([]);
  const [form, setForm] = useState(EMPTY_JOB);
  const [error, setError] = useState('');
  const [status, setStatus] = useState('');

  const loadAll = useCallback(async () => {
    try {
      const [a, u, j] = await Promise.all([
        api.get('/admin/analytics'),
        api.get('/admin/users', { params: { page_size: 100 } }),
        api.get('/admin/jobs', { params: { page_size: 100 } }),
      ]);
      setAnalytics(a.data);
      setUsers(u.data.items);
      setJobs(j.data.items);
    } catch (err) {
      setError(errorMessage(err));
    }
  }, []);

  useEffect(() => { loadAll(); }, [loadAll]);

  const createJob = async (e) => {
    e.preventDefault();
    setError('');
    setStatus('');
    try {
      await api.post('/admin/jobs', {
        ...form,
        min_experience_years: Number(form.min_experience_years) || 0,
        required_skills: form.required_skills.split(',').map((s) => s.trim()).filter(Boolean),
      });
      setForm(EMPTY_JOB);
      setStatus('Job created successfully.');
      loadAll();
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const toggleUser = async (userId) => {
    setError('');
    try {
      await api.patch(`/admin/users/${userId}/toggle-active`);
      loadAll();
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const removeJob = async (jobId) => {
    if (!window.confirm('Remove this job listing?')) return;
    setError('');
    setStatus('');
    try {
      await api.delete(`/admin/jobs/${jobId}`);
      loadAll();
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const findDuplicates = async () => {
    setError('');
    setStatus('');
    try {
      const { data } = await api.get('/admin/duplicates');
      setDuplicates(data.duplicates);
      setStatus(data.duplicates.length
        ? `Found ${data.duplicates.length} likely duplicate pair(s).`
        : 'No duplicates detected above the similarity threshold.');
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const TABS = ['overview', 'users', 'jobs', 'duplicates'];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Admin Dashboard</h1>
        <p className="text-sm text-slate-500">Platform management and system analytics.</p>
      </div>

      {error && <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-600">{error}</p>}
      {status && <p className="rounded-xl bg-emerald-50 px-4 py-3 text-sm text-emerald-700">{status}</p>}

      <div className="flex flex-wrap gap-2">
        {TABS.map((t) => (
          <button key={t}
                  className={`rounded-xl px-4 py-2 text-sm font-semibold capitalize ${
                    tab === t ? 'bg-brand-600 text-white' : 'bg-white text-slate-600 shadow-sm'
                  }`}
                  onClick={() => { setTab(t); setStatus(''); setError(''); }}>
            {t}
          </button>
        ))}
      </div>

      {tab === 'overview' && analytics && (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard label="Total Users" value={analytics.total_users} icon={Users} />
          <StatCard label="Active Users" value={analytics.active_users} icon={Users} tone="green" />
          <StatCard label="Active Jobs" value={analytics.total_jobs} icon={Building2} tone="accent" />
          <StatCard label="Companies" value={analytics.total_companies} icon={Building2} tone="amber" />
          <StatCard label="Resumes Uploaded" value={analytics.total_resumes} />
          <StatCard label="Matches Computed" value={analytics.total_matches} tone="accent" />
          <StatCard label="Applications" value={analytics.total_applications} tone="green" />
          <StatCard label="Avg Match Score" icon={Shield}
                    value={analytics.avg_match_score != null ? `${analytics.avg_match_score}%` : '--'} />
        </div>
      )}

      {tab === 'users' && (
        <div className="card overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-100 text-left text-xs uppercase text-slate-400">
                <th className="py-2 pr-4">Name</th><th className="py-2 pr-4">Email</th>
                <th className="py-2 pr-4">Role</th><th className="py-2 pr-4">Status</th>
                <th className="py-2">Action</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id} className="border-b border-slate-50">
                  <td className="py-2.5 pr-4 font-medium">{u.full_name}</td>
                  <td className="py-2.5 pr-4 text-slate-500">{u.email}</td>
                  <td className="py-2.5 pr-4 capitalize">{u.role}</td>
                  <td className="py-2.5 pr-4">
                    <span className={`badge ${u.is_active ? 'bg-emerald-100 text-emerald-700' : 'bg-red-100 text-red-600'}`}>
                      {u.is_active ? 'active' : 'disabled'}
                    </span>
                  </td>
                  <td className="py-2.5">
                    {u.role !== 'admin' && (
                      <button className="text-xs font-semibold text-brand-600 hover:underline"
                              onClick={() => toggleUser(u.id)}>
                        {u.is_active ? 'Deactivate' : 'Activate'}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'jobs' && (
        <div className="space-y-6">
          <form onSubmit={createJob} className="card grid gap-3 sm:grid-cols-2">
            <p className="font-semibold sm:col-span-2">Add New Job</p>
            <input className="input" required placeholder="Company name"
                   value={form.company_name} onChange={(e) => setForm({ ...form, company_name: e.target.value })} />
            <input className="input" required minLength={2} placeholder="Job title"
                   value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
            <textarea className="input sm:col-span-2" required minLength={20} placeholder="Job description (min 20 chars)"
                      value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
            <input className="input" placeholder="Required skills (comma separated)"
                   value={form.required_skills} onChange={(e) => setForm({ ...form, required_skills: e.target.value })} />
            <input className="input" placeholder="Location"
                   value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} />
            <select className="input" value={form.work_mode} onChange={(e) => setForm({ ...form, work_mode: e.target.value })}>
              <option value="onsite">Onsite</option><option value="hybrid">Hybrid</option><option value="remote">Remote</option>
            </select>
            <input className="input" type="number" min="0" placeholder="Min experience years"
                   value={form.min_experience_years} onChange={(e) => setForm({ ...form, min_experience_years: e.target.value })} />
            <button type="submit" className="btn-primary sm:col-span-2">Create Job</button>
          </form>

          <div className="card overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-100 text-left text-xs uppercase text-slate-400">
                  <th className="py-2 pr-4">Title</th><th className="py-2 pr-4">Company</th>
                  <th className="py-2 pr-4">Source</th><th className="py-2 pr-4">Status</th>
                  <th className="py-2">Action</th>
                </tr>
              </thead>
              <tbody>
                {jobs.map((j) => (
                  <tr key={j.id} className="border-b border-slate-50">
                    <td className="py-2.5 pr-4 font-medium">{j.title}</td>
                    <td className="py-2.5 pr-4 text-slate-500">{j.company?.name}</td>
                    <td className="py-2.5 pr-4">
                      <span className={`badge ${j.source === 'sample' ? 'bg-amber-100 text-amber-700' : 'bg-slate-100 text-slate-600'}`}>
                        {j.source}
                      </span>
                    </td>
                    <td className="py-2.5 pr-4 capitalize">{j.status}</td>
                    <td className="py-2.5">
                      {j.status === 'active' && (
                        <button className="text-xs font-semibold text-red-500 hover:underline"
                                onClick={() => removeJob(j.id)}>Remove</button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'duplicates' && (
        <div className="card space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="flex items-center gap-2 font-semibold">
              <Copy size={17} className="text-brand-600" /> Duplicate Job Detection
            </h2>
            <button className="btn-primary" onClick={findDuplicates}>Scan for Duplicates</button>
          </div>
          {duplicates.length === 0 ? (
            <p className="text-sm text-slate-400">Run a scan to find likely duplicate listings (same company + similar description).</p>
          ) : (
            <ul className="divide-y divide-slate-100 text-sm">
              {duplicates.map((d, i) => (
                <li key={i} className="flex items-center justify-between py-2">
                  <span>{d.title} (jobs #{d.job_a} vs #{d.job_b})</span>
                  <span className="badge bg-amber-100 text-amber-700">{Math.round(d.similarity * 100)}% similar</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}