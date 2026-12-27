/** Settings: account summary, password reset and the account danger zone. */
import { useEffect, useState } from 'react';
import { KeyRound, ShieldAlert, Trash2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import api, { errorMessage } from '../services/api';

export default function Settings() {
  const { role, logout } = useAuth();
  const [account, setAccount] = useState({ full_name: '', email: '' });

  // Password reset (demo flow: backend returns the token because no email
  // service is configured).
  const [resetEmail, setResetEmail] = useState('');
  const [resetToken, setResetToken] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [resetStatus, setResetStatus] = useState('');
  const [resetError, setResetError] = useState('');
  const [busy, setBusy] = useState(false);

  // Danger zone.
  const [confirmText, setConfirmText] = useState('');
  const [deleteError, setDeleteError] = useState('');
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    api.get('/users/profile').then(({ data }) => {
      setAccount({ full_name: data.full_name || '', email: data.email || '' });
      setResetEmail(data.email || '');
    }).catch(() => { /* non-fatal: settings still usable */ });
  }, []);

  const requestResetToken = async () => {
    setBusy(true);
    setResetError('');
    setResetStatus('');
    try {
      const { data } = await api.post('/auth/forgot-password', { email: resetEmail });
      setResetStatus(data.message);
    } catch (err) {
      setResetError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const submitReset = async (e) => {
    e.preventDefault();
    if (newPassword !== confirmPassword) {
      setResetError('New password and confirmation do not match.');
      return;
    }
    setBusy(true);
    setResetError('');
    setResetStatus('');
    try {
      const { data } = await api.post('/auth/reset-password', {
        email: resetEmail, reset_token: resetToken, new_password: newPassword,
      });
      setResetStatus(data.message);
      setResetToken('');
      setNewPassword('');
      setConfirmPassword('');
    } catch (err) {
      setResetError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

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
            <dd className="font-medium">{account.email || '-'}</dd>
          </div>
          <div>
            <dt className="text-slate-400">Role</dt>
            <dd><span className="badge bg-brand-50 capitalize text-brand-700">{role}</span></dd>
          </div>
        </dl>
      </div>

      {/* Password reset (demo flow) */}
      <form onSubmit={submitReset} className="card space-y-4">
        <h2 className="flex items-center gap-2 font-semibold">
          <KeyRound size={17} className="text-brand-600" /> Change password
        </h2>
        <p className="text-sm text-slate-500">
          Request a reset token, then set a new password. In demo mode the token is
          shown in the confirmation message instead of being emailed.
        </p>
        {resetError && <p className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-600">{resetError}</p>}
        {resetStatus && <p className="rounded-xl bg-emerald-50 px-3 py-2 text-sm text-emerald-700">{resetStatus}</p>}

        <div>
          <label className="mb-1 block text-sm font-medium">Email</label>
          <input className="input" type="email" value={resetEmail}
                 onChange={(e) => setResetEmail(e.target.value)} required />
        </div>
        <button type="button" onClick={requestResetToken} disabled={busy || !resetEmail} className="btn-secondary">
          Request reset token
        </button>

        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <label className="mb-1 block text-sm font-medium">Reset token</label>
            <input className="input" value={resetToken} required
                   onChange={(e) => setResetToken(e.target.value)} placeholder="Paste token here" />
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium">New password</label>
            <input className="input" type="password" value={newPassword} required minLength={8}
                   onChange={(e) => setNewPassword(e.target.value)} />
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium">Confirm password</label>
            <input className="input" type="password" value={confirmPassword} required
                   onChange={(e) => setConfirmPassword(e.target.value)} />
          </div>
        </div>
        <button type="submit" disabled={busy || !resetToken} className="btn-primary">
          {busy ? 'Working...' : 'Set new password'}
        </button>
      </form>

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