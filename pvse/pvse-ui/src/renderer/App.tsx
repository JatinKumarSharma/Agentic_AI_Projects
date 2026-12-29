import { ThemeProvider } from "@/theme/ThemeContext";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { MainLayout } from "@/components/layout/MainLayout";
import { DashboardPage } from "@/pages/DashboardPage";
import { ProjectsPage } from "@/pages/ProjectsPage";
import { ProjectDetailPage } from "@/pages/ProjectDetailPage";
import { SceneEditorPage } from "@/pages/SceneEditorPage";
import { AssetLibraryPage } from "@/pages/AssetLibraryPage";
import { CharacterLibraryPage } from "@/pages/CharacterLibraryPage";
import { TimelineEditorPage } from "@/pages/TimelineEditorPage";
import { RenderQueuePage } from "@/pages/RenderQueuePage";
import { ApprovalsPage } from "@/pages/ApprovalsPage";
import { SettingsPage } from "@/pages/SettingsPage";

export default function App() {
  return (
    <ThemeProvider>
      <BrowserRouter basename={((import.meta as any).env).BASE_URL}>
        <MainLayout>
          <Routes>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/projects" element={<ProjectsPage />} />
            <Route path="/projects/new" element={<ProjectsPage />} />
            <Route path="/projects/:id" element={<ProjectDetailPage />} />
            <Route path="/scenes/:id/editor" element={<SceneEditorPage />} />
            <Route path="/assets" element={<AssetLibraryPage />} />
            <Route path="/characters" element={<CharacterLibraryPage />} />
            <Route path="/timeline" element={<TimelineEditorPage />} />
            <Route path="/render" element={<RenderQueuePage />} />
            <Route path="/approvals" element={<ApprovalsPage />} />
            <Route path="/settings" element={<SettingsPage />} />
          </Routes>
        </MainLayout>
      </BrowserRouter>
    </ThemeProvider>
  );
}
