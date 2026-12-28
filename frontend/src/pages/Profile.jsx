/** Candidate profile editor - supports freshers and experienced hires. */
import { useEffect, useState } from 'react';
import api, { errorMessage } from '../services/api';
import ProfilePictureUploader from '../components/ProfilePictureUploader';

const EMPTY = {
  full_name: '', phone: '', degree: '', college: '', graduation_year: '',
  technical_skills: '', soft_skills: '', work_experience_years: 0,
  preferred_roles: '', preferred_locations: '', expected_salary: '',
  employment_type: 'full-time', work_mode_preference: '', candidate_type: 'fresher',
};

const toList = (value) => value.split(',').map((s) => s.trim()).filter(Boolean);

export default function Profile() {
  const [form, setForm] = useState(EMPTY);
  const [status, setStatus] = useState('');
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.get('/users/profile').then(({ data }) => {
      setForm({
        full_name: data.full_name || '',
        phone: data.phone || '',
        degree: data.degree || '',
        college: data.college || '',
        graduation_year: data.graduation_year || '',
        technical_skills: (data.technical_skills || []).join(', '),
        soft_skills: (data.soft_skills || []).join(', '),
        work_experience_years: data.work_experience_years || 0,
        preferred_roles: (data.preferred_roles || []).join(', '),
        preferred_locations: (data.preferred_locations || []).join(', '),
        expected_salary: data.expected_salary || '',
        employment_type: data.employment_type || 'full-time',
        work_mode_preference: data.work_mode_preference || '',
        candidate_type: data.candidate_type || 'fresher',
      });
    }).catch((err) => setError(errorMessage(err)));
  }, []);

  const set = (field) => (e) => setForm({ ...form, [field]: e.target.value });

  const save = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError('');
    setStatus('');
    try {
      await api.put('/users/profile', {
        full_name: form.full_name,
        phone: form.phone || null,
        degree: form.degree || null,
        college: form.college || null,
        graduation_year: form.graduation_year ? Number(form.graduation_year) : null,
        technical_skills: toList(form.technical_skills),
        soft_skills: toList(form.soft_skills),
        work_experience_years: Number(form.work_experience_years) || 0,
        preferred_roles: toList(form.preferred_roles),
        preferred_locations: toList(form.preferred_locations),
        expected_salary: form.expected_salary || null,
        employment_type: form.employment_type,
        work_mode_preference: form.work_mode_preference || null,
        candidate_type: form.candidate_type,
      });
      setStatus('Profile saved successfully.');
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const input = (label, field, props = {}) => (
    <div>
      <label className="mb-1 block text-sm font-medium">{label}</label>
      <input className="input" value={form[field]} onChange={set(field)} {...props} />
    </div>
  );

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Profile</h1>
        <p className="text-sm text-slate-500">
          This data powers your job matches, skill-gap analysis and the career assistant.
        </p>
      </div>

      <div className="card">
        <ProfilePictureUploader />
      </div>

      <form onSubmit={save} className="card space-y-4">
        {error && <p className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-600">{error}</p>}
        {status && <p className="rounded-xl bg-emerald-50 px-3 py-2 text-sm text-emerald-700">{status}</p>}

        <div className="grid gap-4 sm:grid-cols-2">
          {input('Full name', 'full_name', { required: true, minLength: 2 })}
          {input('Phone', 'phone')}
          {input('Degree', 'degree', { placeholder: "B.Tech, MCA, Bachelor's..." })}
          {input('College / University', 'college')}
          {input('Graduation year', 'graduation_year', { type: 'number', min: 1950, max: 2100, placeholder: '2027' })}
          {input('Years of experience', 'work_experience_years', { type: 'number', step: '0.5', min: 0, max: 60 })}
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          {input('Technical skills (comma separated)', 'technical_skills', { placeholder: 'Python, SQL, React' })}
          {input('Soft skills (comma separated)', 'soft_skills', { placeholder: 'Communication, Teamwork' })}
          {input('Preferred roles (comma separated)', 'preferred_roles', { placeholder: 'Backend Developer, Data Analyst' })}
          {input('Preferred locations (comma separated)', 'preferred_locations', { placeholder: 'Bengaluru, Remote' })}
          {input('Expected salary', 'expected_salary', { placeholder: '6-10 LPA' })}
        </div>

        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <label className="mb-1 block text-sm font-medium">Candidate type</label>
            <select className="input" value={form.candidate_type} onChange={set('candidate_type')}>
              <option value="fresher">Fresher</option>
              <option value="experienced">Experienced</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium">Employment type</label>
            <select className="input" value={form.employment_type} onChange={set('employment_type')}>
              <option value="full-time">Full-time</option>
              <option value="internship">Internship</option>
              <option value="part-time">Part-time</option>
              <option value="contract">Contract</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium">Work mode preference</label>
            <select className="input" value={form.work_mode_preference} onChange={set('work_mode_preference')}>
              <option value="">Any</option>
              <option value="remote">Remote</option>
              <option value="hybrid">Hybrid</option>
              <option value="onsite">Onsite</option>
            </select>
          </div>
        </div>

        <button type="submit" disabled={saving} className="btn-primary">
          {saving ? 'Saving...' : 'Save Profile'}
        </button>
      </form>
    </div>
  );
}