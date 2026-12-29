/**
 * PVSE API Service Layer
 * Communicates with the FastAPI backend (localhost:8000 in dev, embedded in production).
 */

import type {
  Project,
  ProjectCreate,
  Scene,
  SceneCreate,
  Asset,
  AssetCreate,
  Shot,
  ShotCreate,
  RenderJob,
  RenderRequest,
  Approval,
  VsdlScene,
} from "@/types";

let API_BASE = ((import.meta as any).env).VITE_API_BASE || "http://localhost:8000/api/v1";

// Allow runtime override from Electron preload
export function setApiBase(base: string) {
  API_BASE = base;
}

// In Electron, the API base is provided via window.electronAPI
if (typeof window !== "undefined" && (window as any).electronAPI) {
  (window as any).electronAPI.onApiBase((base: string) => {
    setApiBase(base);
  });
}

class ApiError extends Error {
  status_code: number;
  detail?: unknown;

  constructor(message: string, status_code: number, detail?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status_code = status_code;
    this.detail = detail;
  }
}

async function request<T>(
  input: RequestInfo | URL,
  init?: RequestInit
): Promise<T> {
  const res = await fetch(input, {
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
    ...init,
  });

  if (!res.ok) {
    let detail: unknown;
    try {
      detail = await res.json();
    } catch {
      detail = res.statusText;
    }
    throw new ApiError(
      detail instanceof Object && "detail" in detail
        ? String((detail as any).detail)
        : `Request failed: ${res.status}`,
      res.status,
      detail
    );
  }

  if (res.status === 204) return undefined as T;
  return res.json();
}

// ---------------------------------------------------------------------------
// Projects
// ---------------------------------------------------------------------------

export const projectApi = {
  list: () => request<Project[]>(`${API_BASE}/projects/`),
  get: (id: string) => request<Project>(`${API_BASE}/projects/${id}`),
  create: (data: ProjectCreate) =>
    request<Project>(`${API_BASE}/projects/`, {
      method: "POST",
      body: JSON.stringify(data),
    }),
  update: (id: string, data: Partial<ProjectCreate>) =>
    request<Project>(`${API_BASE}/projects/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),
  archive: (id: string) =>
    request<void>(`${API_BASE}/projects/${id}`, { method: "DELETE" }),
};

// ---------------------------------------------------------------------------
// Scenes
// ---------------------------------------------------------------------------

export const sceneApi = {
  list: (projectId: string) =>
    request<Scene[]>(`${API_BASE}/projects/${projectId}/scenes/`),
  get: (id: string) => request<Scene>(`${API_BASE}/scenes/${id}`),
  create: (data: SceneCreate) =>
    request<Scene>(`${API_BASE}/scenes/`, {
      method: "POST",
      body: JSON.stringify(data),
    }),
  update: (id: string, data: Partial<SceneCreate>) =>
    request<Scene>(`${API_BASE}/scenes/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),
  validate: (id: string, vsdlDocument: VsdlScene) =>
    request<{ valid: boolean; errors: string[] }>(
      `${API_BASE}/scenes/${id}/validate`,
      { method: "POST", body: JSON.stringify(vsdlDocument) }
    ),
};

// ---------------------------------------------------------------------------
// Assets
// ---------------------------------------------------------------------------

export const assetApi = {
  list: (projectId: string) =>
    request<Asset[]>(`${API_BASE}/projects/${projectId}/assets/`),
  get: (id: string) => request<Asset>(`${API_BASE}/assets/${id}`),
  create: (data: AssetCreate) =>
    request<Asset>(`${API_BASE}/assets/`, {
      method: "POST",
      body: JSON.stringify(data),
    }),
  uploadFile: (assetId: string, file: File, role: string) => {
    const formData = new FormData();
    formData.append("file", file);
    formData.append("role", role);
    return request<{ file_id: string }>(
      `${API_BASE}/assets/${assetId}/files`,
      { method: "POST", body: formData }
    );
  },
};

// ---------------------------------------------------------------------------
// Shots
// ---------------------------------------------------------------------------

export const shotApi = {
  create: (sceneId: string, data: ShotCreate) =>
    request<Shot>(`${API_BASE}/scenes/${sceneId}/shots/`, {
      method: "POST",
      body: JSON.stringify(data),
    }),
  update: (id: string, data: Partial<ShotCreate>) =>
    request<Shot>(`${API_BASE}/shots/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),
  delete: (id: string) =>
    request<void>(`${API_BASE}/shots/${id}`, { method: "DELETE" }),
};

// ---------------------------------------------------------------------------
// Render Jobs
// ---------------------------------------------------------------------------

export const renderApi = {
  queue: (sceneId: string, data: RenderRequest) =>
    request<RenderJob>(`${API_BASE}/render-jobs/${sceneId}`, {
      method: "POST",
      body: JSON.stringify(data),
    }),
  list: () => request<RenderJob[]>(`${API_BASE}/render-jobs/`),
  get: (id: string) => request<RenderJob>(`${API_BASE}/render-jobs/${id}`),
  cancel: (id: string) =>
    request<void>(`${API_BASE}/render-jobs/${id}/cancel`, {
      method: "POST",
    }),
};

// ---------------------------------------------------------------------------
// Approvals
// ---------------------------------------------------------------------------

export const approvalApi = {
  list: (projectId: string) =>
    request<Approval[]>(`${API_BASE}/projects/${projectId}/approvals/`),
  create: (data: any) =>
    request<Approval>(`${API_BASE}/approvals/`, {
      method: "POST",
      body: JSON.stringify(data),
    }),
  decide: (id: string, decision: "approved" | "rejected" | "changes_requested", comments?: string) =>
    request<Approval>(`${API_BASE}/approvals/${id}/decide`, {
      method: "POST",
      body: JSON.stringify({ decision, comments }),
    }),
};

// ---------------------------------------------------------------------------
// Health
// ---------------------------------------------------------------------------

export const healthApi = {
  check: () => request<{ status: string }>(`${API_BASE}/health`),
};

export { ApiError };
