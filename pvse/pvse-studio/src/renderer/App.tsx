import React from 'react';
import { BrowserRouter, Navigate, Routes, Route } from 'react-router-dom';
import { ThemeProvider } from './theme/ThemeContext';
import { LanguageProvider } from './i18n/LanguageContext';
import { MainLayout } from './components/layout/MainLayout';
import { DashboardPage } from './pages/DashboardPage';
import { ProductionPage } from './pages/ProductionPage';
import { RunPage } from './pages/RunPage';
import { Build3DPage } from './pages/Build3DPage';
import { Build3DWalkthroughPage } from './pages/Build3DWalkthroughPage';
import { Studio3DPage } from './pages/Studio3DPage';
import { ModelsPage } from './pages/ModelsPage';
import GuidePage from './pages/GuidePage';

function App() {
  return (
    <ThemeProvider>
      <LanguageProvider>
        <BrowserRouter>
          <MainLayout>
            <Routes>
              <Route path="/" element={<DashboardPage />} />
              <Route path="/production/:productionId" element={<ProductionPage />} />
              <Route path="/runs" element={<RunPage />} />
              <Route path="/runs/:runId" element={<RunPage />} />
              <Route path="/build3d" element={<Build3DPage />} />
              <Route path="/build3d/:projectId/walk" element={<Build3DWalkthroughPage />} />
              <Route path="/studio3d" element={<Studio3DPage />} />
              <Route path="/settings" element={<ModelsPage />} />
              <Route path="/models" element={<ModelsPage />} />
              <Route path="/setup-guide" element={<GuidePage />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </MainLayout>
        </BrowserRouter>
      </LanguageProvider>
    </ThemeProvider>
  );
}

export default App;
