/** Ask for a reset token and set a new password; works signed in or signed out. */
import { useEffect, useState } from 'react';
import { KeyRound } from 'lucide-react';
import api, { errorMessage } from '../services/api';

export default function PasswordReset({ email = '', title = 'Change password' }) {
  // Password reset (demo flow: backend returns the token because no email
  // service is configured).
  const [resetEmail, setResetEmail] = useState('');
  const [resetToken, setResetToken] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [resetStatus, setResetStatus] = useState('');
  const [resetError, setResetError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => { setResetEmail(email); }, [email]);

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
    setResetStatus('');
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

  return (
    <form onSubmit={submitReset} className="card space-y-4">
      <h2 className="flex items-center gap-2 font-semibold">
        <KeyRound size={17} className="text-brand-600" /> {title}
      </h2>
      <p className="text-sm text-slate-500">
        Request a reset token, then set a new password. In demo mode the token is
        shown in the confirmation message instead of being emailed.
      </p>
      {resetError && <p className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-600">{resetError}</p>}
      {resetStatus && <p className="break-words rounded-xl bg-emerald-50 px-3 py-2 text-sm text-emerald-700">{resetStatus}</p>}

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
  );
}
