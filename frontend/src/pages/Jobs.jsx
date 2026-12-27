/** Job search with filters, save/bookmark and sample-data labeling. */
import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bookmark, BookmarkCheck, Building2, MapPin, Search } from 'lucide-react';
import api, { errorMessage } from '../services/api';

const EMPTY_FILTERS = {
  q: '', company: '', location: '', work_mode: '', employment_type: '',
  skill: '', min_salary: '', max_experience: '',
};

export default function Jobs() {
  const [filters, setFilters] = useState(EMPTY_FILTERS);
  const [data, setData] = useState({ items: [], total: 0, page: 1, page_size: 20 });
  const [page, setPage] = useState(1);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  const load = useCallback(async (targetPage = 1) => {
    setLoading(true);
    setError('');
    try {
      const params = Object.fromEntries(
        Object.entries({ ...filters, page: targetPage }).filter(([, v]) => v !== '')
      );
      const { data: body } = await api.get('/jobs/search', { params });
      setData(body);
      setPage(targetPage);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [filters]);

  useEffect(() => { load(1); }, [load]);

  const setFilter = (field) => (e) => setFilters({ ...filters, [field]: e.target.value });

  const toggleSave = async (jobId, currentlySaved) => {
    try {
      if (currentlySaved) await api.delete(`/jobs/${jobId}/save`);
      else await api.post(`/jobs/${jobId}/save`);
      load(page);
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const totalPages = Math.max(1, Math.ceil(data.total / data.page_size));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Job Search</h1>
        <p className="text-sm text-slate-500">
          Listings marked <span className="badge bg-amber-100 text-amber-700">SAMPLE</span> are
          demonstration data, not live postings.
        </p>
      </div>

      {/* Filters */}
      <form className="card grid gap-3 sm:grid-cols-2 lg:grid-cols-4"
            onSubmit={(e) => { e.preventDefault(); load(1); }}>
        <div className="relative lg:col-span-2">
          <Search size={16} className="absolute left-3 top-3 text-slate-400" />
          <input className="input pl-9" placeholder="Job title or keyword..."
                 value={filters.q} onChange={setFilter('q')} />
        </div>
        <input className="input" placeholder="Company" value={filters.company} onChange={setFilter('company')} />
        <input className="input" placeholder="Location" value={filters.location} onChange={setFilter('location')} />
        <input className="input" placeholder="Skill (e.g. Python)" value={filters.skill} onChange={setFilter('skill')} />
        <input className="input" type="number" placeholder="Min salary" value={filters.min_salary} onChange={setFilter('min_salary')} />
        <select className="input" value={filters.work_mode} onChange={setFilter('work_mode')}>
          <option value="">Any work mode</option>
          <option value="remote">Remote</option>
          <option value="hybrid">Hybrid</option>
          <option value="onsite">Onsite</option>
        </select>
        <select className="input" value={filters.employment_type} onChange={setFilter('employment_type')}>
          <option value="">Any type</option>
          <option value="full-time">Full-time</option>
          <option value="internship">Internship</option>
          <option value="part-time">Part-time</option>
          <option value="contract">Contract</option>
        </select>
        <button type="submit" className="btn-primary">Search</button>
      </form>

      {error && <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-600">{error}</p>}

      {/* Results */}
      <p className="text-sm text-slate-500">{data.total} job(s) found</p>
      {loading ? (
        <p className="text-sm text-slate-400">Loading jobs...</p>
      ) : (
        <div className="grid gap-4">
          {data.items.map((job) => (
            <div key={job.id} className="card flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <Link to={`/jobs/${job.id}`} className="font-semibold hover:text-brand-600">
                    {job.title}
                  </Link>
                  {job.source === 'sample' && (
                    <span className="badge bg-amber-100 text-amber-700">SAMPLE</span>
                  )}
                  <span className="badge bg-slate-100 capitalize text-slate-600">{job.work_mode}</span>
                </div>
                <p className="mt-1 flex flex-wrap items-center gap-3 text-xs text-slate-500">
                  <span className="flex items-center gap-1"><Building2 size={13} /> {job.company?.name}</span>
                  <span className="flex items-center gap-1"><MapPin size={13} /> {job.location || 'Not specified'}</span>
                  {job.salary_min ? <span>{(job.salary_min / 100000).toFixed(0)}-{(job.salary_max / 100000).toFixed(0)} LPA</span> : null}
                </p>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {job.required_skills?.slice(0, 5).map((s) => (
                    <span key={s} className="badge bg-brand-50 text-brand-700">{s}</span>
                  ))}
                </div>
              </div>
              <div className="flex shrink-0 gap-2">
                <button className="btn-secondary !px-3" onClick={() => toggleSave(job.id, job.is_saved)}
                        title={job.is_saved ? 'Remove bookmark' : 'Bookmark job'}>
                  {job.is_saved ? <BookmarkCheck size={16} className="text-brand-600" /> : <Bookmark size={16} />}
                </button>
                <Link to={`/jobs/${job.id}`} className="btn-primary !px-3">View</Link>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-center gap-3">
          <button className="btn-secondary" disabled={page <= 1} onClick={() => load(page - 1)}>Previous</button>
          <span className="text-sm text-slate-500">Page {page} of {totalPages}</span>
          <button className="btn-secondary" disabled={page >= totalPages} onClick={() => load(page + 1)}>Next</button>
        </div>
      )}
    </div>
  );
}