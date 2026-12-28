/** In-app notifications: match alerts, application reminders and more. */
import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Bell, CheckCheck, ClipboardList, FileSearch, GraduationCap, Info,
  MessageSquare, Target,
} from 'lucide-react';
import api, { errorMessage } from '../services/api';

const TYPE_META = {
  new_match: { icon: Target, classes: 'bg-brand-50 text-brand-700', label: 'New match' },
  application_reminder: { icon: ClipboardList, classes: 'bg-amber-50 text-amber-700', label: 'Reminder' },
  interview_reminder: { icon: MessageSquare, classes: 'bg-sky-50 text-sky-700', label: 'Interview' },
  learning: { icon: GraduationCap, classes: 'bg-emerald-50 text-emerald-700', label: 'Learning' },
  resume_improvement: { icon: FileSearch, classes: 'bg-violet-50 text-violet-700', label: 'Resume' },
  info: { icon: Info, classes: 'bg-slate-100 text-slate-600', label: 'Info' },
};

/** Compact relative timestamp ("5m ago", "2d ago"). */
const timeAgo = (iso) => {
  const mins = Math.floor((Date.now() - new Date(iso).getTime()) / 60000);
  if (Number.isNaN(mins)) return '';
  if (mins < 1) return 'just now';
  if (mins < 60) return `${mins}m ago`;
  if (mins < 1440) return `${Math.floor(mins / 60)}h ago`;
  return `${Math.floor(mins / 1440)}d ago`;
};

export default function Notifications() {
  const [notifications, setNotifications] = useState([]);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();

  const load = useCallback(() => {
    setLoading(true);
    api.get('/notifications', { params: unreadOnly ? { unread_only: true } : {} })
      .then(({ data }) => { setNotifications(data); setError(''); })
      .catch((err) => setError(errorMessage(err)))
      .finally(() => setLoading(false));
  }, [unreadOnly]);

  useEffect(() => { load(); }, [load]);

  const markRead = async (notification, { open = true } = {}) => {
    const link = open && notification.link;
    if (notification.is_read) {
      if (link) navigate(link);
      return;
    }
    try {
      await api.post(`/notifications/${notification.id}/read`);
      window.dispatchEvent(new Event('notifications-read'));
      if (link) {
        navigate(link);
      } else {
        load();
      }
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const markAllRead = async () => {
    setBusy(true);
    setError('');
    try {
      await api.post('/notifications/read-all');
      window.dispatchEvent(new Event('notifications-read'));
      load();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Notifications</h1>
          <p className="text-sm text-slate-500">
            Match alerts, application reminders and career tips.
          </p>
        </div>
        <button onClick={markAllRead} disabled={busy || unreadCount === 0} className="btn-secondary">
          <CheckCheck size={16} /> Mark all read
        </button>
      </div>

      <div className="flex gap-2">
        {[['All', false], ['Unread only', true]].map(([label, value]) => (
          <button
            key={label}
            onClick={() => setUnreadOnly(value)}
            className={`rounded-xl px-3.5 py-1.5 text-sm font-medium transition ${
              unreadOnly === value
                ? 'bg-brand-600 text-white shadow-sm'
                : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {error && <p className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-600">{error}</p>}
      {loading ? (
        <p className="text-sm text-slate-500">Loading notifications...</p>
      ) : notifications.length === 0 ? (
        <div className="card flex flex-col items-center gap-2 py-12 text-center">
          <div className="flex h-12 w-12 items-center justify-center rounded-full bg-slate-100 text-slate-400">
            <Bell size={22} />
          </div>
          <p className="font-medium">You're all caught up</p>
          <p className="text-sm text-slate-500">
            {unreadOnly ? 'No unread notifications right now.' : 'New matches and reminders will appear here.'}
          </p>
        </div>
      ) : (
        <ul className="space-y-3">
          {notifications.map((n) => {
            const meta = TYPE_META[n.type] || TYPE_META.info;
            const Icon = meta.icon;
            return (
              <li key={n.id}>
                <div
                  role={n.link ? 'button' : undefined}
                  tabIndex={n.link ? 0 : undefined}
                  onClick={() => markRead(n)}
                  onKeyDown={(e) => { if (n.link && (e.key === 'Enter' || e.key === ' ')) markRead(n); }}
                  className={`card flex items-start gap-4 transition ${
                    n.link ? 'cursor-pointer hover:border-brand-200 hover:shadow-md' : ''
                  } ${n.is_read ? 'opacity-70' : 'border-brand-100'}`}
                >
                  <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${meta.classes}`}>
                    <Icon size={18} />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className={`badge ${meta.classes}`}>{meta.label}</span>
                      <span className="text-xs text-slate-400">{timeAgo(n.created_at)}</span>
                      {!n.is_read && <span className="h-2 w-2 rounded-full bg-brand-600" />}
                    </div>
                    <p className="mt-1 truncate text-sm font-semibold">{n.title}</p>
                    <p className="text-sm text-slate-500">{n.message}</p>
                  </div>
                  {!n.is_read && (
                    <button
                      onClick={(e) => { e.stopPropagation(); markRead(n, { open: false }); }}
                      onKeyDown={(e) => e.stopPropagation()}
                      className="shrink-0 rounded-lg p-2 text-slate-400 transition hover:bg-slate-100 hover:text-brand-600"
                      title="Mark as read"
                    >
                      <CheckCheck size={16} />
                    </button>
                  )}
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}