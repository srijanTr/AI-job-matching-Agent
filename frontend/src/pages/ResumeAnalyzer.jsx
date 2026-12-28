/** Resume Analyzer: upload PDF/DOCX, view extraction + quality report. */
import { useEffect, useRef, useState } from 'react';
import { FileCheck, FileSearch, Upload } from 'lucide-react';
import api, { errorMessage } from '../services/api';

const CheckRow = ({ check }) => (
  <li className="flex items-start gap-2 text-sm">
    <span className={check.passed ? 'text-emerald-500' : 'text-red-400'}>
      <FileCheck size={16} className="mt-0.5" />
    </span>
    <span className={check.passed ? 'text-slate-600' : 'text-slate-800'}>
      {check.item}{!check.passed && <em className="block text-xs text-slate-500">{check.tip}</em>}
    </span>
  </li>
);

export default function ResumeAnalyzer() {
  const fileInput = useRef(null);
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [error, setError] = useState('');
  const [uploading, setUploading] = useState(false);

  const loadHistory = () =>
    api.get('/resume/results').then(({ data }) => setHistory(data)).catch(() => {});

  useEffect(() => { loadHistory(); }, []);

  const upload = async (file) => {
    if (!file) return;
    setUploading(true);
    setError('');
    try {
      const body = new FormData();
      body.append('file', file);
      const { data } = await api.post('/resume/upload', body, {
        headers: { 'Content-Type': null }, // the browser adds the multipart boundary
      });
      setResult(data);
      loadHistory();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setUploading(false);
    }
  };

  const remove = async ({ id, filename }) => {
    if (!window.confirm(`Delete ${filename}?`)) return;
    setError('');
    try {
      await api.delete(`/resume/${id}`);
      if (result?.resume_id === id) setResult(null);
      loadHistory();
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const onDrop = (e) => {
    e.preventDefault();
    upload(e.dataTransfer.files[0]);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Resume Analyzer</h1>
        <p className="text-sm text-slate-500">
          Upload a PDF or DOCX resume. Extraction is evidence-based - nothing is invented.
        </p>
      </div>

      {/* Upload zone */}
      <div
        onDragOver={(e) => e.preventDefault()}
        onDrop={onDrop}
        className="card flex flex-col items-center justify-center border-2 border-dashed border-slate-200 py-10 text-center"
      >
        <Upload className="mb-2 text-brand-500" size={28} />
        <p className="text-sm text-slate-600">Drag & drop your resume here, or</p>
        <button className="btn-primary mt-3" disabled={uploading}
                onClick={() => fileInput.current?.click()}>
          {uploading ? 'Analyzing...' : 'Choose File'}
        </button>
        <input ref={fileInput} type="file" accept=".pdf,.docx" className="hidden"
               onChange={(e) => {
                 upload(e.target.files[0]);
                 e.target.value = ''; // so the same file can be chosen again
               }} />
        <p className="mt-2 text-xs text-slate-400">PDF or DOCX, max 10 MB</p>
      </div>

      {error && <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-600">{error}</p>}

      {/* Analysis result */}
      {result && (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="card space-y-4">
            <div className="flex items-center justify-between gap-3">
              <h2 className="shrink-0 font-semibold">Extracted Profile</h2>
              <span className="badge min-w-0 break-all bg-brand-50 text-brand-700">{result.filename}</span>
            </div>
            <dl className="space-y-2 text-sm">
              <div className="flex gap-2"><dt className="w-28 shrink-0 text-slate-400">Name</dt>
                <dd className="min-w-0 break-words font-medium">{result.extracted.name || 'Not found'}</dd></div>
              <div className="flex gap-2"><dt className="w-28 shrink-0 text-slate-400">Email</dt>
                <dd className="min-w-0 break-words font-medium">{result.extracted.email || 'Not found'}</dd></div>
              <div className="flex gap-2"><dt className="w-28 shrink-0 text-slate-400">Phone</dt>
                <dd className="min-w-0 break-words font-medium">{result.extracted.phone || 'Not found'}</dd></div>
              <div className="flex gap-2"><dt className="w-28 shrink-0 text-slate-400">Degree</dt>
                <dd className="min-w-0 break-words font-medium">{result.extracted.degree || 'Not found'}</dd></div>
            </dl>
            <div>
              <p className="mb-1 text-xs font-semibold uppercase text-slate-400">Technical skills</p>
              <div className="flex flex-wrap gap-1.5">
                {(result.extracted.technical_skills || []).map((s) => (
                  <span key={s} className="badge bg-brand-50 text-brand-700">{s}</span>
                ))}
                {!result.extracted.technical_skills?.length &&
                  <span className="text-sm text-slate-400">None detected</span>}
              </div>
            </div>
            <div>
              <p className="mb-1 text-xs font-semibold uppercase text-slate-400">Projects</p>
              <ul className="list-inside list-disc text-sm text-slate-600">
                {(result.extracted.projects || []).slice(0, 4).map((p, i) => <li key={i}>{p}</li>)}
                {!result.extracted.projects?.length &&
                  <li className="text-slate-400">None detected</li>}
              </ul>
            </div>
          </div>

          <div className="card space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold">Quality Report</h2>
              <span className="badge bg-accent-500/10 text-accent-600">
                {result.report.quality_score}/100
              </span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-slate-100">
              <div className="h-full rounded-full bg-gradient-to-r from-brand-500 to-accent-500"
                   style={{ width: `${result.report.quality_score}%` }} />
            </div>
            <ul className="space-y-2">
              {result.report.checks.map((c) => <CheckRow key={c.item} check={c} />)}
            </ul>
          </div>
        </div>
      )}

      {/* History */}
      {history.length > 0 && (
        <div className="card">
          <h2 className="mb-3 font-semibold">Your Resumes</h2>
          <ul className="divide-y divide-slate-100 text-sm">
            {history.map((r) => (
              <li key={r.id} className="flex items-center justify-between gap-3 py-2.5">
                <span className="flex min-w-0 items-center gap-2">
                  <FileSearch size={15} className="shrink-0 text-slate-400" />
                  <span className="truncate" title={r.filename}>{r.filename}</span>
                </span>
                <span className="flex shrink-0 items-center gap-3">
                  <span className="text-slate-400">{r.file_type.toUpperCase()}</span>
                  <span className="badge bg-slate-100 text-slate-600">{r.quality_score}/100</span>
                  <button className="text-xs font-semibold text-red-500 hover:underline"
                          onClick={() => remove(r)}>
                    Delete
                  </button>
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}