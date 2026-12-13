import React from 'react';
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

export const App: React.FC = () => {
  return (
    <ToastProvider>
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
