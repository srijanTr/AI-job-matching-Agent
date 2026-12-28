/**
 * Central axios instance.
 * - Attaches the JWT to every request.
 * - Redirects to /login on 401 (token expired/invalid).
 * - Vite proxies /api to the FastAPI backend in development.
 */
import axios from 'axios';

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  headers: { 'Content-Type': 'application/json' },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('ajma_token');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401 && window.location.pathname !== '/login') {
      localStorage.removeItem('ajma_token');
      localStorage.removeItem('ajma_role');
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);

/** Extract a human-readable message from a FastAPI error response. */
export const errorMessage = (error) => {
  const detail = error.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    // Validation errors: say which field is wrong, e.g. "Graduation year: ...".
    return detail.map(({ loc, msg }) => {
      const field = loc?.slice(1).filter((part) => typeof part === 'string').pop();
      const text = msg.replace(/^Value error, /, '');
      if (!field) return text;
      const label = field.replaceAll('_', ' ');
      return `${label[0].toUpperCase()}${label.slice(1)}: ${text}`;
    }).join('. ');
  }
  // An empty reply comes from the dev proxy when the API is down.
  if (!error.response?.data) return 'Cannot reach the server. Check that the API is running.';
  return error.message || 'Something went wrong. Please try again.';
};

/** Local calendar date as YYYY-MM-DD (toISOString would give the UTC date). */
export const today = () => {
  const now = new Date();
  const pad = (n) => String(n).padStart(2, '0');
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
};

export default api;
