/** Settings: account summary, password reset and the account danger zone. */
import { useEffect, useState } from 'react';
import { KeyRound, ShieldAlert, Trash2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import api, { errorMessage } from '../services/api';
import PasswordReset from '../components/PasswordReset';

export default function Settings() {
  const { role, logout } = useAuth();
  const [account, setAccount] = useState({ full_name: '', email: '' });

  // Danger zone.
  const [confirmText, setConfirmText] = useState('');
  const [deleteError, setDeleteError] = useState('');
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    api.get('/users/profile').then(({ data }) => {
      setAccount({ full_name: data.full_name || '', email: data.email || '' });
    }).catch(() => { /* non-fatal: settings still usable */ });
  }, []);

  const deleteAccount = async () => {
    setDeleting(true);
    setDeleteError('');
    try {
      await api.delete('/users/account');
      // The JWT is now invalid - clear the session locally and go home
      // (calling logout() would hit a dead token and force a /login bounce).
      localStorage.removeItem('ajma_token');
      localStorage.removeItem('ajma_role');
      window.location.href = '/';
    } catch (err) {
      setDeleteError(errorMessage(err));
      setDeleting(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Settings</h1>
        <p className="text-sm text-slate-500">Manage your account, password and data.</p>
      </div>

      {/* Account summary */}
      <div className="card space-y-3">
        <h2 className="flex items-center gap-2 font-semibold">
          <KeyRound size={17} className="text-brand-600" /> Account
        </h2>
        <dl className="grid gap-3 text-sm sm:grid-cols-3">
          <div>
            <dt className="text-slate-400">Name</dt>
            <dd className="font-medium">{account.full_name || '-'}</dd>
          </div>
          <div>
            <dt className="text-slate-400">Email</dt>
            <dd className="break-words font-medium">{account.email || '-'}</dd>
          </div>
          <div>
            <dt className="text-slate-400">Role</dt>
            <dd><span className="badge bg-brand-50 capitalize text-brand-700">{role}</span></dd>
          </div>
        </dl>
      </div>

      <PasswordReset email={account.email} />

      {/* Danger zone */}
      <div className="card space-y-4 border-red-100">
        <h2 className="flex items-center gap-2 font-semibold text-red-600">
          <ShieldAlert size={17} /> Danger zone
        </h2>
        <p className="text-sm text-slate-500">
          Permanently delete your account, profile, resumes, matches and all
          associated data. This cannot be undone.
        </p>
        {deleteError && <p className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-600">{deleteError}</p>}
        <div className="flex flex-wrap items-end gap-3">
          <div className="min-w-56 flex-1">
            <label className="mb-1 block text-sm font-medium">
              Type <span className="font-mono font-bold text-red-600">DELETE</span> to confirm
            </label>
            <input className="input" value={confirmText}
                   onChange={(e) => setConfirmText(e.target.value)} placeholder="DELETE" />
          </div>
          <button
            type="button"
            onClick={deleteAccount}
            disabled={deleting || confirmText !== 'DELETE'}
            className="inline-flex items-center gap-2 rounded-xl bg-red-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-red-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Trash2 size={15} /> {deleting ? 'Deleting...' : 'Delete my account'}
          </button>
        </div>
      </div>

      <button onClick={logout} className="btn-secondary">Log out of this device</button>
    </div>
  );
}