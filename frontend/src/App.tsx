import React, { useEffect, useState } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { ToastProvider } from './components/ToastProvider';
import { AppLayout } from './layouts/AppLayout';
import { DashboardPage } from './pages/DashboardPage';
import { ReviewsPage } from './pages/ReviewsPage';
import { ResponseGenerationPage } from './pages/ResponseGenerationPage';
import { ApprovalsPage } from './pages/ApprovalsPage';
import { HistoryPage } from './pages/HistoryPage';
import { BrandsPage } from './pages/BrandsPage';
import { UniquenessConfigPage } from './pages/UniquenessConfigPage';
import { ExportsPage } from './pages/ExportsPage';
import { authApi } from './services/api';

export const App: React.FC = () => {
  const [authRequired, setAuthRequired] = useState(false);
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [authError, setAuthError] = useState('');

  useEffect(() => {
    const handler = () => setAuthRequired(true);
    window.addEventListener('gbp-auth-required', handler);
    return () => window.removeEventListener('gbp-auth-required', handler);
  }, []);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setAuthError('');
    try {
      await authApi.login(username, password);
      setAuthRequired(false);
      window.location.reload();
    } catch {
      setAuthError('Invalid credentials.');
    }
  };

  return (
    <ToastProvider>
      {authRequired && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/70 p-4">
          <form
            onSubmit={handleLogin}
            className="w-full max-w-sm rounded-xl bg-white p-6 shadow-xl space-y-4"
          >
            <h2 className="text-lg font-bold text-slate-900">Sign In Required</h2>
            <p className="text-xs text-slate-500">
              API authentication is enabled. Enter your Django account credentials.
            </p>
            {authError && <div className="text-xs text-rose-600">{authError}</div>}
            <input
              type="text"
              placeholder="Username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
              className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
            />
            <input
              type="password"
              placeholder="Password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
            />
            <button
              type="submit"
              className="w-full rounded-lg bg-indigo-600 py-2 text-sm font-medium text-white hover:bg-indigo-700"
            >
              Sign In
            </button>
          </form>
        </div>
      )}
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<AppLayout />}>
            <Route index element={<DashboardPage />} />
            <Route path="reviews" element={<ReviewsPage />} />
            <Route path="generate" element={<ResponseGenerationPage />} />
            <Route path="approvals" element={<ApprovalsPage />} />
            <Route path="history" element={<HistoryPage />} />
            <Route path="brands" element={<BrandsPage />} />
            <Route path="uniqueness" element={<UniquenessConfigPage />} />
            <Route path="exports" element={<ExportsPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </ToastProvider>
  );
};

export default App;
