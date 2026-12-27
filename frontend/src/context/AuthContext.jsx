/**
 * Authentication context: token storage, login/register/logout, role.
 */
import { createContext, useCallback, useContext, useMemo, useState } from 'react';
import api from '../services/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem('ajma_token'));
  const [role, setRole] = useState(() => localStorage.getItem('ajma_role') || 'user');

  const persist = useCallback((accessToken, userRole) => {
    localStorage.setItem('ajma_token', accessToken);
    localStorage.setItem('ajma_role', userRole);
    setToken(accessToken);
    setRole(userRole);
  }, []);

  const login = useCallback(async (email, password) => {
    const { data } = await api.post('/auth/login', { email, password });
    persist(data.access_token, data.role);
    return data;
  }, [persist]);

  const register = useCallback(async (payload) => {
    const { data } = await api.post('/auth/register', payload);
    persist(data.access_token, data.role);
    return data;
  }, [persist]);

  const logout = useCallback(async () => {
    try { await api.post('/auth/logout'); } catch { /* token already invalid */ }
    localStorage.removeItem('ajma_token');
    localStorage.removeItem('ajma_role');
    setToken(null);
    setRole('user');
  }, []);

  const value = useMemo(
    () => ({ token, role, isAuthenticated: Boolean(token), login, register, logout }),
    [token, role, login, register, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>');
  return ctx;
}