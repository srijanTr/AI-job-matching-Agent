/**
 * Avatar with upload/delete support for the authenticated user.
 * Backend rules mirrored client-side: jpg/png/webp only, max 2 MB.
 * The picture is served only through the authenticated GET endpoint, so it
 * is fetched as a blob and rendered via an object URL.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { Camera, Trash2, User } from 'lucide-react';
import api, { errorMessage } from '../services/api';

const ALLOWED_TYPES = ['image/jpeg', 'image/png', 'image/webp'];
const MAX_BYTES = 2 * 1024 * 1024; // 2 MB, matches backend limit

export default function ProfilePictureUploader() {
  const [pictureUrl, setPictureUrl] = useState(null);
  const [status, setStatus] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const inputRef = useRef(null);
  const urlRef = useRef(null); // current object URL so it can be revoked

  const setUrl = useCallback((next) => {
    if (urlRef.current) URL.revokeObjectURL(urlRef.current);
    urlRef.current = next;
    setPictureUrl(next);
  }, []);

  const loadPicture = useCallback(async () => {
    try {
      const { data } = await api.get('/users/profile-picture', {
        responseType: 'blob',
        params: { v: Date.now() }, // bust any caching after uploads
      });
      setUrl(URL.createObjectURL(data));
    } catch {
      setUrl(null); // 404 = no picture set yet
    }
  }, [setUrl]);

  useEffect(() => {
    loadPicture();
    return () => { if (urlRef.current) URL.revokeObjectURL(urlRef.current); };
  }, [loadPicture]);

  const onFileChosen = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = ''; // allow re-selecting the same file
    if (!file) return;
    setError('');
    setStatus('');
    if (!ALLOWED_TYPES.includes(file.type)) {
      setError('Please choose a JPG, PNG or WEBP image.');
      return;
    }
    if (file.size > MAX_BYTES) {
      setError('Image must be 2 MB or smaller.');
      return;
    }
    setBusy(true);
    try {
      const formData = new FormData();
      // Field name must match the backend's `file: UploadFile = File(...)`
      // parameter in app/api/routes/users.py.
      formData.append('file', file);
      // The shared axios instance defaults to Content-Type: application/json,
      // which makes axios JSON-stringify the FormData; FastAPI then never sees
      // the multipart `file` field and replies 422 "Field required". Dropping
      // the header (null) lets the browser send multipart/form-data with the
      // correct boundary.
      await api.post('/users/profile-picture', formData, {
        headers: { 'Content-Type': null },
      });
      setStatus('Profile picture updated.');
      await loadPicture();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    setBusy(true);
    setError('');
    setStatus('');
    try {
      await api.delete('/users/profile-picture');
      setUrl(null);
      setStatus('Profile picture removed.');
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex items-center gap-5">
      <div className="flex h-20 w-20 shrink-0 items-center justify-center overflow-hidden rounded-full bg-slate-100 text-slate-400">
        {pictureUrl
          ? <img src={pictureUrl} alt="Profile" className="h-full w-full object-cover" />
          : <User size={32} />}
      </div>
      <div className="space-y-2">
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => inputRef.current?.click()}
            disabled={busy}
            className="btn-secondary"
          >
            <Camera size={15} /> {busy ? 'Working...' : (pictureUrl ? 'Change photo' : 'Upload photo')}
          </button>
          {pictureUrl && (
            <button
              type="button"
              onClick={remove}
              disabled={busy}
              className="inline-flex items-center gap-2 rounded-xl border border-red-200 bg-white px-4 py-2.5 text-sm font-semibold text-red-600 shadow-sm transition hover:bg-red-50 disabled:opacity-50"
            >
              <Trash2 size={15} /> Remove
            </button>
          )}
        </div>
        <p className="text-xs text-slate-400">JPG, PNG or WEBP. Max 2 MB.</p>
        <input
          ref={inputRef}
          type="file"
          accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
          onChange={onFileChosen}
          className="hidden"
        />
        {error && <p className="text-sm text-red-600">{error}</p>}
        {status && <p className="text-sm text-emerald-600">{status}</p>}
      </div>
    </div>
  );
}