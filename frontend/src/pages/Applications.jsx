/** Kanban-style job application tracker. */
import { useCallback, useEffect, useState } from 'react';
import { CalendarClock, Plus, Trash2 } from 'lucide-react';
import api, { errorMessage, today } from '../services/api';

const COLUMNS = [
  { key: 'saved', label: 'Saved', color: 'bg-slate-100 text-slate-600' },
  { key: 'applied', label: 'Applied', color: 'bg-brand-50 text-brand-700' },
  { key: 'assessment', label: 'Assessment', color: 'bg-accent-500/10 text-accent-600' },
  { key: 'interview', label: 'Interview', color: 'bg-amber-100 text-amber-700' },
  { key: 'offer', label: 'Offer', color: 'bg-emerald-100 text-emerald-700' },
  { key: 'rejected', label: 'Rejected', color: 'bg-red-50 text-red-600' },
];

const EMPTY_FORM = { company_name: '', job_title: '', status: 'applied', notes: '', follow_up_date: '' };

export default function Applications() {
  const [applications, setApplications] = useState([]);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const [error, setError] = useState('');

  const load = useCallback(() => {
    api.get('/applications').then(({ data }) => { setApplications(data); setError(''); }).catch((err) => setError(errorMessage(err)));
  }, []);

  useEffect(() => { load(); }, [load]);

  const add = async (e) => {
    e.preventDefault();
    setError('');
    try {
      await api.post('/applications', {
        ...form,
        follow_up_date: form.follow_up_date || null,
        applied_date: form.status !== 'saved' ? today() : null,
      });
      setForm(EMPTY_FORM);
      setShowForm(false);
      load();
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const move = async (app, direction) => {
    const idx = COLUMNS.findIndex((c) => c.key === app.status);
    const next = COLUMNS[idx + direction];
    if (!next) return;
    try {
      await api.patch(`/applications/${app.id}/update-status`, { status: next.key });
      load();
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const remove = async ({ id, job_title: title }) => {
    if (!window.confirm(`Delete "${title}" from your tracker?`)) return;
    try {
      await api.delete(`/applications/${id}`);
      load();
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const needsFollowUp = ({ status, follow_up_date: dateStr }) => {
    if (['offer', 'rejected'].includes(status)) return false;
    // Overdue ones stay highlighted; both dates are plain calendar days.
    return (new Date(dateStr) - new Date(today())) / 86400000 <= 3;
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Application Tracker</h1>
          <p className="text-sm text-slate-500">
            Move cards through your pipeline: Saved, Applied, Assessment, Interview, Offer.
          </p>
        </div>
        <button className="btn-primary" onClick={() => setShowForm(!showForm)}>
          <Plus size={15} /> Add Application
        </button>
      </div>

      {error && <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-600">{error}</p>}

      {showForm && (
        <form onSubmit={add} className="card grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <input className="input" required placeholder="Company"
                 value={form.company_name} onChange={(e) => setForm({ ...form, company_name: e.target.value })} />
          <input className="input" required placeholder="Job title"
                 value={form.job_title} onChange={(e) => setForm({ ...form, job_title: e.target.value })} />
          <select className="input" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
            {COLUMNS.map((c) => <option key={c.key} value={c.key}>{c.label}</option>)}
          </select>
          <input className="input" type="date" title="Follow-up reminder date"
                 value={form.follow_up_date} onChange={(e) => setForm({ ...form, follow_up_date: e.target.value })} />
          <input className="input" placeholder="Notes (optional)"
                 value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
          <button type="submit" className="btn-primary sm:col-span-2 lg:col-span-5">Save Application</button>
        </form>
      )}

      {/* Kanban board */}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-6">
        {COLUMNS.map((col) => {
          const items = applications.filter((a) => a.status === col.key);
          return (
            <div key={col.key} className="rounded-2xl bg-slate-100/60 p-3">
              <p className={`badge mb-3 ${col.color}`}>{col.label} ({items.length})</p>
              <div className="space-y-2">
                {items.map((app) => (
                  <div key={app.id} className="rounded-xl bg-white p-3 shadow-sm">
                    <p className="text-sm font-semibold">{app.job_title}</p>
                    <p className="text-xs text-slate-500">{app.company_name}</p>
                    {app.follow_up_date && (
                      <p className={`mt-1 flex items-center gap-1 text-xs ${needsFollowUp(app) ? 'font-semibold text-red-500' : 'text-slate-400'}`}>
                        <CalendarClock size={12} /> Follow up {app.follow_up_date}
                      </p>
                    )}
                    {app.notes && <p className="mt-1 text-xs text-slate-500">{app.notes}</p>}
                    <div className="mt-2 flex items-center justify-between">
                      <div className="flex gap-1">
                        <button className="rounded bg-slate-100 px-2 py-0.5 text-xs hover:bg-slate-200 disabled:opacity-40"
                                disabled={col.key === COLUMNS[0].key}
                                onClick={() => move(app, -1)} title="Move left">&larr;</button>
                        <button className="rounded bg-slate-100 px-2 py-0.5 text-xs hover:bg-slate-200 disabled:opacity-40"
                                disabled={col.key === COLUMNS.at(-1).key}
                                onClick={() => move(app, 1)} title="Move right">&rarr;</button>
                      </div>
                      <button className="text-red-400 hover:text-red-600" title="Delete"
                              onClick={() => remove(app)}>
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </div>
                ))}
                {items.length === 0 && <p className="py-2 text-center text-xs text-slate-400">Empty</p>}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}