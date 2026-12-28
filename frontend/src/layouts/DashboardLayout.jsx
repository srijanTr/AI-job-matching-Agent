/**
 * Application shell: sidebar + top navigation, responsive for mobile.
 */
import { useEffect, useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigate, useNavigationType } from 'react-router-dom';
import {
  BarChart3, Bell, Bot, Briefcase, ClipboardList, FileSearch, LayoutDashboard,
  LogOut, Menu, MessageSquare, Settings, Shield, Target, User, GraduationCap,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import api from '../services/api';

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/profile', label: 'Profile', icon: User },
  { to: '/resume', label: 'Resume Analyzer', icon: FileSearch },
  { to: '/jobs', label: 'Job Search', icon: Briefcase },
  { to: '/matching', label: 'Job Matching', icon: Target },
  { to: '/skills', label: 'Skill Gap', icon: GraduationCap },
  { to: '/assistant', label: 'Career Assistant', icon: Bot },
  { to: '/interview', label: 'Interview Prep', icon: MessageSquare },
  { to: '/applications', label: 'Applications', icon: ClipboardList },
  { to: '/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/notifications', label: 'Notifications', icon: Bell },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export default function DashboardLayout() {
  const { role, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const navigationType = useNavigationType();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [unread, setUnread] = useState(0);

  // Refresh the unread badge when the user navigates or reads notifications.
  useEffect(() => {
    let cancelled = false;
    const refresh = () => {
      api.get('/notifications', { params: { unread_only: true } })
        .then(({ data }) => { if (!cancelled) setUnread(data.length); })
        .catch(() => { /* badge is non-critical */ });
    };
    refresh();
    window.addEventListener('notifications-read', refresh);
    return () => {
      cancelled = true;
      window.removeEventListener('notifications-read', refresh);
    };
  }, [location.pathname]);

  // Open every page at its top; Back and Forward keep their place.
  useEffect(() => {
    if (navigationType !== 'POP') window.scrollTo(0, 0);
  }, [location.pathname, navigationType]);

  const items = [...NAV_ITEMS];
  if (role === 'admin') items.push({ to: '/admin', label: 'Admin', icon: Shield });

  const handleLogout = async () => {
    navigate('/'); // leave first, or the login check sends us to /login
    await logout();
  };

  const sidebar = (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-2 px-5 py-5">
        <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-600 text-white">
          <Target size={20} />
        </div>
        <div>
          <p className="text-sm font-bold leading-tight">AI Job Matching</p>
          <p className="text-xs text-slate-400">Agent</p>
        </div>
      </div>
      <nav className="flex-1 space-y-1 overflow-y-auto px-3 pb-4">
        {items.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
                isActive
                  ? 'bg-brand-600 text-white shadow-sm'
                  : 'text-slate-600 hover:bg-slate-100'
              }`
            }
          >
            <Icon size={17} />
            {label}
          </NavLink>
        ))}
      </nav>
      <button
        onClick={handleLogout}
        className="m-3 flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-slate-600 hover:bg-red-50 hover:text-red-600"
      >
        <LogOut size={17} /> Logout
      </button>
    </div>
  );

  return (
    <div className="min-h-screen">
      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-60 border-r border-slate-100 bg-white lg:block">
        {sidebar}
      </aside>

      {/* Mobile sidebar */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-slate-900/40" onClick={() => setMobileOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-64 bg-white">{sidebar}</aside>
        </div>
      )}

      {/* Top bar */}
      <header className="sticky top-0 z-20 flex items-center justify-between border-b border-slate-100 bg-white/80 px-4 py-3 backdrop-blur lg:pl-64">
        <button className="rounded-lg p-2 hover:bg-slate-100 lg:hidden" aria-label="Open menu"
                onClick={() => setMobileOpen(true)}>
          <Menu size={20} />
        </button>
        <p className="hidden text-sm text-slate-500 lg:block">
          AI-powered career intelligence
        </p>
        <div className="flex items-center gap-2">
          <button
            onClick={() => navigate('/notifications')}
            className="relative rounded-lg p-2 transition hover:bg-slate-100"
            title="Notifications"
          >
            <Bell size={18} className="text-slate-500" />
            {unread > 0 && (
              <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-red-500 px-1 text-[10px] font-bold text-white">
                {unread > 9 ? '9+' : unread}
              </span>
            )}
          </button>
          <span className="badge bg-brand-50 text-brand-700 capitalize">{role}</span>
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-accent-500/10 text-accent-600">
            <User size={16} />
          </div>
        </div>
      </header>

      <main className="px-4 py-6 lg:pl-[17rem] lg:pr-8">
        <Outlet />
      </main>
    </div>
  );
}