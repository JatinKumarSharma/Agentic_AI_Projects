/**
 * PVSE UI Zustand Store
 * Central state management for the desktop application.
 */

import { create } from "zustand";
import { persist, createJSONStorage } from "zustand/middleware";
import type {
  Theme,
  Project,
  Scene,
  Asset,
  Shot,
  RenderJob,
  Approval,
  CanvasViewState,
  SelectedElement,
  VsdlScene,
  LayerInstance,
} from "@/types";

type UUID = string;

// ---------------------------------------------------------------------------
// Theme slice
// ---------------------------------------------------------------------------

interface ThemeState {
  theme: Theme;
  setTheme: (theme: Theme) => void;
  toggleTheme: () => void;
}

// ---------------------------------------------------------------------------
// Project slice
// ---------------------------------------------------------------------------

interface ProjectState {
  projects: Project[];
  activeProjectId: UUID | null;
  setProjects: (projects: Project[]) => void;
  addProject: (project: Project) => void;
  setActiveProject: (id: UUID | null) => void;
  updateProject: (id: UUID, updates: Partial<Project>) => void;
  removeProject: (id: UUID) => void;
}

// ---------------------------------------------------------------------------
// Scene slice
// ---------------------------------------------------------------------------

interface SceneState {
  scenes: Scene[];
  activeSceneId: UUID | null;
  setScenes: (scenes: Scene[]) => void;
  addScene: (scene: Scene) => void;
  setActiveScene: (id: UUID | null) => void;
  updateScene: (id: UUID, updates: Partial<Scene>) => void;
  removeScene: (id: UUID) => void;
}

// ---------------------------------------------------------------------------
// Canvas / editor slice
// ---------------------------------------------------------------------------

interface CanvasState {
  viewState: CanvasViewState;
  selectedElement: SelectedElement | null;
  vsdlScene: VsdlScene | null;
  setViewState: (state: CanvasViewState) => void;
  setSelectedElement: (element: SelectedElement | null) => void;
  setVsdlScene: (scene: VsdlScene | null) => void;
  addShot: (shot: Shot) => void;
  updateShot: (shotId: UUID, updates: Partial<Shot>) => void;
  removeShot: (shotId: UUID) => void;
  addLayerToShot: (shotId: UUID, layer: LayerInstance) => void;
  updateLayerInShot: (shotId: UUID, layerId: string, updates: Partial<LayerInstance>) => void;
  removeLayerFromShot: (shotId: UUID, layerId: string) => void;
}

// ---------------------------------------------------------------------------
// Asset slice
// ---------------------------------------------------------------------------

interface AssetState {
  assets: Asset[];
  setAssets: (assets: Asset[]) => void;
  addAsset: (asset: Asset) => void;
  updateAsset: (id: UUID, updates: Partial<Asset>) => void;
  removeAsset: (id: UUID) => void;
}

// ---------------------------------------------------------------------------
// Render slice
// ---------------------------------------------------------------------------

interface RenderState {
  renderJobs: RenderJob[];
  activeJobId: UUID | null;
  setRenderJobs: (jobs: RenderJob[]) => void;
  addRenderJob: (job: RenderJob) => void;
  updateRenderJob: (id: UUID, updates: Partial<RenderJob>) => void;
  removeRenderJob: (id: UUID) => void;
  setActiveJob: (id: UUID | null) => void;
}

// ---------------------------------------------------------------------------
// Approval slice
// ---------------------------------------------------------------------------

interface ApprovalState {
  approvals: Approval[];
  setApprovals: (approvals: Approval[]) => void;
  addApproval: (approval: Approval) => void;
  updateApproval: (id: UUID, updates: Partial<Approval>) => void;
}

// ---------------------------------------------------------------------------
// Combined store
// ---------------------------------------------------------------------------

type StoreState = ThemeState &
  ProjectState &
  SceneState &
  CanvasState &
  AssetState &
  RenderState &
  ApprovalState;

export const useStore = create<StoreState>()(
  persist(
    (set) => ({
      // Theme
      theme: "dark",
      setTheme: (theme) => set({ theme }),
      toggleTheme: () =>
        set((state) => ({ theme: state.theme === "light" ? "dark" : "light" })),

      // Projects
      projects: [],
      activeProjectId: null,
      setProjects: (projects) => set({ projects }),
      addProject: (project) =>
        set((state) => ({ projects: [...state.projects, project] })),
      setActiveProject: (id) => set({ activeProjectId: id }),
      updateProject: (id, updates) =>
        set((state) => ({
          projects: state.projects.map((p) =>
            p.project_id === id ? { ...p, ...updates } : p
          ),
        })),
      removeProject: (id) =>
        set((state) => ({
          projects: state.projects.filter((p) => p.project_id !== id),
          activeProjectId:
            state.activeProjectId === id ? null : state.activeProjectId,
        })),

      // Scenes
      scenes: [],
      activeSceneId: null,
      setScenes: (scenes) => set({ scenes }),
      addScene: (scene) => set((state) => ({ scenes: [...state.scenes, scene] })),
      setActiveScene: (id) => set({ activeSceneId: id }),
      updateScene: (id, updates) =>
        set((state) => ({
          scenes: state.scenes.map((s) =>
            s.scene_id === id ? { ...s, ...updates } : s
          ),
        })),
      removeScene: (id) =>
        set((state) => ({
          scenes: state.scenes.filter((s) => s.scene_id !== id),
          activeSceneId:
            state.activeSceneId === id ? null : state.activeSceneId,
        })),

      // Canvas
      viewState: { zoom: 1, panX: 0, panY: 0 },
      selectedElement: null,
      vsdlScene: null,
      setViewState: (viewState) => set({ viewState }),
      setSelectedElement: (selectedElement) => set({ selectedElement }),
      setVsdlScene: (vsdlScene) => set({ vsdlScene }),
      addShot: (shot) =>
        set((state) => {
          if (!state.vsdlScene) return state;
          return {
            vsdlScene: {
              ...state.vsdlScene,
              shots: [...state.vsdlScene.shots, shot],
            },
          };
        }),
      updateShot: (shotId, updates) =>
        set((state) => {
          if (!state.vsdlScene) return state;
          return {
            vsdlScene: {
              ...state.vsdlScene,
              shots: state.vsdlScene.shots.map((s) =>
                s.shot_id === shotId ? { ...s, ...updates } : s
              ),
            },
          };
        }),
      removeShot: (shotId) =>
        set((state) => {
          if (!state.vsdlScene) return state;
          return {
            vsdlScene: {
              ...state.vsdlScene,
              shots: state.vsdlScene.shots.filter((s) => s.shot_id !== shotId),
            },
          };
        }),
      addLayerToShot: (shotId, layer) =>
        set((state) => {
          if (!state.vsdlScene) return state;
          return {
            vsdlScene: {
              ...state.vsdlScene,
              shots: state.vsdlScene.shots.map((s) => {
                if (s.shot_id !== shotId) return s;
                return {
                  ...s,
                  layers: [...s.layers, layer],
                };
              }),
            },
          };
        }),
      updateLayerInShot: (shotId, layerId, updates) =>
        set((state) => {
          if (!state.vsdlScene) return state;
          return {
            vsdlScene: {
              ...state.vsdlScene,
              shots: state.vsdlScene.shots.map((s) => {
                if (s.shot_id !== shotId) return s;
                return {
                  ...s,
                  layers: s.layers.map((l) =>
                    l.layer_id === layerId ? { ...l, ...updates } : l
                  ),
                };
              }),
            },
          };
        }),
      removeLayerFromShot: (shotId, layerId) =>
        set((state) => {
          if (!state.vsdlScene) return state;
          return {
            vsdlScene: {
              ...state.vsdlScene,
              shots: state.vsdlScene.shots.map((s) => {
                if (s.shot_id !== shotId) return s;
                return {
                  ...s,
                  layers: s.layers.filter((l) => l.layer_id !== layerId),
                };
              }),
            },
          };
        }),

      // Assets
      assets: [],
      setAssets: (assets) => set({ assets }),
      addAsset: (asset) => set((state) => ({ assets: [...state.assets, asset] })),
      updateAsset: (id, updates) =>
        set((state) => ({
          assets: state.assets.map((a) =>
            a.asset_id === id ? { ...a, ...updates } : a
          ),
        })),
      removeAsset: (id) =>
        set((state) => ({ assets: state.assets.filter((a) => a.asset_id !== id) })),

      // Render jobs
      renderJobs: [],
      activeJobId: null,
      setRenderJobs: (jobs) => set({ renderJobs: jobs }),
      addRenderJob: (job) => set((state) => ({ renderJobs: [...state.renderJobs, job] })),
      updateRenderJob: (id, updates) =>
        set((state) => ({
          renderJobs: state.renderJobs.map((j) =>
            j.job_id === id ? { ...j, ...updates } : j
          ),
        })),
      removeRenderJob: (id) =>
        set((state) => ({
          renderJobs: state.renderJobs.filter((j) => j.job_id !== id),
          activeJobId: state.activeJobId === id ? null : state.activeJobId,
        })),
      setActiveJob: (id) => set({ activeJobId: id }),

      // Approvals
      approvals: [],
      setApprovals: (approvals) => set({ approvals }),
      addApproval: (approval) =>
        set((state) => ({ approvals: [...state.approvals, approval] })),
      updateApproval: (id, updates) =>
        set((state) => ({
          approvals: state.approvals.map((a) =>
            a.approval_id === id ? { ...a, ...updates } : a
          ),
        })),
    }),
    {
      name: "pvse-storage",
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({
        theme: state.theme,
        projects: state.projects,
        assets: state.assets,
      }),
    }
  )
);

// ---------------------------------------------------------------------------
// Selector hooks - each returns the relevant slice
// ---------------------------------------------------------------------------

export const useThemeState = () => useStore((s) => ({
  theme: s.theme,
  setTheme: s.setTheme,
  toggleTheme: s.toggleTheme,
}));

export const useProjectState = () => useStore((s) => ({
  projects: s.projects,
  activeProjectId: s.activeProjectId,
  setActiveProject: s.setActiveProject,
  addProject: s.addProject,
  updateProject: s.updateProject,
  removeProject: s.removeProject,
  setProjects: s.setProjects,
}));

export const useSceneState = () => useStore((s) => ({
  scenes: s.scenes,
  activeSceneId: s.activeSceneId,
  setActiveScene: s.setActiveScene,
  addScene: s.addScene,
  updateScene: s.updateScene,
  removeScene: s.removeScene,
  setScenes: s.setScenes,
}));

export const useCanvasState = () => useStore((s) => ({
  viewState: s.viewState,
  selectedElement: s.selectedElement,
  vsdlScene: s.vsdlScene,
  setViewState: s.setViewState,
  setSelectedElement: s.setSelectedElement,
  setVsdlScene: s.setVsdlScene,
}));

export const useEditorState = () => useStore((s) => ({
  addShot: s.addShot,
  updateShot: s.updateShot,
  removeShot: s.removeShot,
  addLayerToShot: s.addLayerToShot,
  updateLayerInShot: s.updateLayerInShot,
  removeLayerFromShot: s.removeLayerFromShot,
}));

export const useAssetState = () => useStore((s) => ({
  assets: s.assets,
  setAssets: s.setAssets,
  addAsset: s.addAsset,
  updateAsset: s.updateAsset,
  removeAsset: s.removeAsset,
}));

export const useRenderState = () => useStore((s) => ({
  renderJobs: s.renderJobs,
  activeJobId: s.activeJobId,
  setActiveJob: s.setActiveJob,
  addRenderJob: s.addRenderJob,
  updateRenderJob: s.updateRenderJob,
  removeRenderJob: s.removeRenderJob,
  setRenderJobs: s.setRenderJobs,
}));

export const useApprovalState = () => useStore((s) => ({
  approvals: s.approvals,
  setApprovals: s.setApprovals,
  addApproval: s.addApproval,
  updateApproval: s.updateApproval,
}));
