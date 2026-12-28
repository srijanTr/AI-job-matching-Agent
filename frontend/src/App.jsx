/**
 * Route table.  Public: landing/login/register.  Protected: the app shell.
 */
import { Navigate, Route, Routes } from 'react-router-dom';
import { useAuth } from './context/AuthContext';
import DashboardLayout from './layouts/DashboardLayout';
import Landing from './pages/Landing';
import Login from './pages/Login';
import ForgotPassword from './pages/ForgotPassword';
import Register from './pages/Register';
import Dashboard from './pages/Dashboard';
import Profile from './pages/Profile';
import ResumeAnalyzer from './pages/ResumeAnalyzer';
import Jobs from './pages/Jobs';
import JobDetail from './pages/JobDetail';
import MatchResults from './pages/MatchResults';
import SkillGap from './pages/SkillGap';
import Assistant from './pages/Assistant';
import Interview from './pages/Interview';
import Applications from './pages/Applications';
import Analytics from './pages/Analytics';
import AdminDashboard from './pages/AdminDashboard';
import Notifications from './pages/Notifications';
import Settings from './pages/Settings';

function Protected({ children }) {
  const { isAuthenticated } = useAuth();
  return isAuthenticated ? children : <Navigate to="/login" replace />;
}

function AdminOnly({ children }) {
  const { role } = useAuth();
  return role === 'admin' ? children : <Navigate to="/dashboard" replace />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="/forgot-password" element={<ForgotPassword />} />

      <Route element={<Protected><DashboardLayout /></Protected>}>
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/profile" element={<Profile />} />
        <Route path="/resume" element={<ResumeAnalyzer />} />
        <Route path="/jobs" element={<Jobs />} />
        <Route path="/jobs/:id" element={<JobDetail />} />
        <Route path="/matching" element={<MatchResults />} />
        <Route path="/skills" element={<SkillGap />} />
        <Route path="/assistant" element={<Assistant />} />
        <Route path="/interview" element={<Interview />} />
        <Route path="/applications" element={<Applications />} />
        <Route path="/analytics" element={<Analytics />} />
        <Route path="/notifications" element={<Notifications />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="/admin" element={<AdminOnly><AdminDashboard /></AdminOnly>} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}