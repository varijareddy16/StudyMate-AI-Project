import { useState } from 'react';
import { BrowserRouter, Navigate, Outlet, Route, Routes } from 'react-router-dom';
import { Toaster } from 'react-hot-toast';

import { AuthContext, clearAuth, loadPersistedAuth, persistAuth } from './store/authStore';
import type { User } from './types';

import AppLayout from './components/layout/AppLayout';
import LoginPage from './pages/LoginPage';
import SignupPage from './pages/SignupPage';
import DashboardPage from './pages/DashboardPage';
import PlannerPage from './pages/PlannerPage';
import StudyPage from './pages/StudyPage';
import DocumentsPage from './pages/DocumentsPage';
import BrowserPage from './pages/BrowserPage';
import AssistantPage from './pages/AssistantPage';
import NotificationsPage from './pages/NotificationsPage';

// Guard: redirect unauthenticated users to /login
function PrivateRoute() {
  const { isAuthenticated } = { isAuthenticated: !!localStorage.getItem('access_token') };
  return isAuthenticated ? <Outlet /> : <Navigate to="/login" replace />;
}

// Guard: redirect authenticated users away from auth pages
function PublicRoute() {
  const isAuthenticated = !!localStorage.getItem('access_token');
  return isAuthenticated ? <Navigate to="/dashboard" replace /> : <Outlet />;
}

export default function App() {
  const persisted = loadPersistedAuth();
  const [token, setToken] = useState<string | null>(persisted.token);
  const [user, setUser] = useState<User | null>(persisted.user);

  const login = (newToken: string, refreshToken: string, newUser: User) => {
    persistAuth(newToken, refreshToken, newUser);
    setToken(newToken);
    setUser(newUser);
  };

  const logout = () => {
    clearAuth();
    setToken(null);
    setUser(null);
    window.location.href = '/login';
  };

  return (
    <AuthContext.Provider value={{ user, token, isAuthenticated: !!token, login, logout }}>
      <BrowserRouter>
        <Routes>
          {/* Public routes */}
          <Route element={<PublicRoute />}>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/signup" element={<SignupPage />} />
          </Route>

          {/* Protected routes */}
          <Route element={<PrivateRoute />}>
            <Route element={<AppLayout />}>
              <Route path="/dashboard" element={<DashboardPage />} />
              <Route path="/planner" element={<PlannerPage />} />
              <Route path="/study" element={<StudyPage />} />
              <Route path="/documents" element={<DocumentsPage />} />
              <Route path="/browser" element={<BrowserPage />} />
              <Route path="/assistant" element={<AssistantPage />} />
              <Route path="/notifications" element={<NotificationsPage />} />
            </Route>
          </Route>

          {/* Root redirect */}
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </BrowserRouter>
      <Toaster
        position="top-right"
        toastOptions={{
          duration: 4000,
          style: { fontSize: '14px' },
        }}
      />
    </AuthContext.Provider>
  );
}
