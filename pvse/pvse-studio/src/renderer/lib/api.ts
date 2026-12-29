export type ProductionStatus = 'queued' | 'running' | 'completed' | 'failed';
export type AspectRatio = '16:9' | '9:16' | '1:1';
export type VideoStyle = 'cinematic' | 'documentary' | 'minimal' | 'ad';

export interface VectorStylePreset {
  id: string;
  label: string;
  category: string;
  description: string;
  palette: { bg_top: string; bg_bottom: string; accent: string; ink: string };
  effect_tags?: string[];
}

export interface SceneKindOption {
  id: string;
  label: string;
  description: string;
}

export interface SceneStyleRule {
  style: string;
  scene_kind: string;
  keywords: string[];
}

export interface StageView {
  id: string;
  label: string;
  status: 'pending' | 'active' | 'done' | 'failed';
}

export interface SceneView {
  index: number;
  title: string;
  on_screen_text: string;
  narration: string;
  duration_seconds: number;
  motif: string;
  style?: string | null;
  preview_ready: boolean;
  preview_url: string | null;
}

export interface ProductionDetail {
  id: string;
  title: string;
  review?: RunReview | null;
  idea: string;
  duration_seconds: number;
  aspect: AspectRatio;
  style: VideoStyle;
  status: ProductionStatus;
  stage: string;
  progress: number;
  error: string | null;
  provider: string | null;
  created_at: string;
  updated_at: string;
  stages: StageView[];
  scenes: SceneView[];
  script: { title: string; logline: string } | null;
  output_url: string | null;
  download_url: string | null;
}

export interface RunReview {
  station: string;
  title: string;
  run_url: string;
}

export interface ProductionSummary {
  id: string;
  title: string;
  review?: RunReview | null;
  idea: string;
  duration_seconds: number;
  aspect: AspectRatio;
  style: VideoStyle;
  status: ProductionStatus;
  stage: string;
  progress: number;
  error: string | null;
  provider: string | null;
  scene_count: number;
  preview_count: number;
  poster_url: string | null;
  created_at: string;
  updated_at: string;
  output_url: string | null;
}

export interface ProviderInfo {
  id: string;
  label: string;
  kind: 'cloud' | 'local';
  model: string;
  available: boolean;
}

export interface ProvidersResponse {
  active: string;
  fallback: string;
  authenticated?: boolean;
  providers: ProviderInfo[];
}

export interface SetupPreset {
  id: string;
  label: string;
  kind: 'router' | 'provider';
  free: boolean;
  base_url: string;
  default_model: string;
  signup_url: string | null;
  env_vars: string[];
  env_present: boolean;
  env_name: string | null;
  note: string | null;
  connected: boolean;
}

export interface SetupProviderRef {
  id: string;
  label: string;
  kind: 'router' | 'provider';
  free: boolean;
  base_url: string;
  default_model: string;
  signup_url: string | null;
  env_vars: string[];
  env_present: boolean;
  note: string | null;
}

export interface SetupModelOption {
  id: string;
  label: string;
  size_gb: number;
  note: string;
}

export interface SetupQuestion {
  id: string;
  kind: 'use_local' | 'install_model' | 'install_runtime' | 'enable_env' | 'connect_router' | 'connect_key';
  title: string;
  detail: string;
  provider: SetupProviderRef | null;
  env_var: string | null;
  model: string | null;
  runtime: string | null;
  base_url?: string | null;
  options: SetupModelOption[];
  install?: {
    os: string;
    title: string;
    url: string;
    command: string | null;
    steps: string[];
  };
}

export interface LocalModelEntry {
  name: string;
  size_bytes: number;
  usable: boolean;
}

export interface LocalRuntime {
  id: string;
  label: string;
  protocol: 'ollama' | 'openai';
  base_url: string;
  running: boolean;
  models: LocalModelEntry[];
  binary: string | null;
  install_url: string | null;
}

export interface LocalModelFile {
  name: string;
  path: string;
  size_bytes: number;
  format: string;
}

export interface InstallStatus {
  id: string;
  runtime: string;
  model: string;
  status: 'running' | 'done' | 'failed';
  started_at: string;
  finished_at: string | null;
  returncode: number | null;
  output_tail: string;
}

export interface EnvKeyStatus {
  env_var: string;
  provider: string;
  label: string;
  set: boolean;
}

export interface ProviderConnectionInfo {
  provider: string;
  label: string;
  base_url: string;
  model: string;
  kind: 'local' | 'cloud';
}

export interface RoutingTask {
  task: string;
  label: string;
  detail: string;
  used_by: string | null;
  source: 'manual' | 'auto';
  assigned: { provider: string; model?: string } | null;
  provider: string | null;
  provider_label: string | null;
  model: string | null;
  kind: 'cloud' | 'local' | null;
  score: number | null;
  reason: string | null;
  note: string | null;
  auto_provider: string | null;
  auto_provider_label: string | null;
  auto_model: string | null;
  alternatives: { provider: string; provider_label: string; model: string; kind: 'cloud' | 'local' }[];
}

export interface RoutingModel {
  provider: string;
  provider_label: string;
  model: string;
  kind: 'cloud' | 'local';
  tier: 'strong' | 'balanced' | 'light';
  free: boolean;
  local: boolean;
  source: 'env' | 'key' | 'local';
  preferred_for: string[];
}

export interface RoutingState {
  tasks: RoutingTask[];
  models: RoutingModel[];
  any_manual: boolean;
  manual_tasks: string[];
}

export interface BatchKeyInput {
  provider: string;
  api_key: string;
  use_env?: boolean;
}

export interface StorageLocation {
  path: string;
  label: string;
}

export interface StorageInfo {
  current: string;
  default: string;
  source: 'environment' | 'settings' | 'default';
  locked_by_env: boolean;
  settings_file: string;
  locations: StorageLocation[];
  exists: boolean;
  writable: boolean | null;
}

export interface StorageUpdateResult extends StorageInfo {
  previous: string;
  copied: number;
}

export interface StorageBrowse {
  path: string;
  parent: string | null;
  folders: string[];
  separator: string;
}

export interface PlatformOption {
  id: string;
  label: string;
  description: string;
}

export interface PlatformSuggestion {
  key: string;
  label: string;
  current: string | number | null;
  recommended: string | number;
  reason: string;
  changes: boolean;
}

export interface PlatformRecommendation {
  platform: string;
  label: string;
  description: string;
  current: { aspect: string | null; duration_seconds: number | null };
  recommended: { aspect: string | null; duration_seconds: number };
  suggestions: PlatformSuggestion[];
  tips: string[];
  changes_any: boolean;
}

export interface BatchKeyResult {
  provider: string;
  label: string | null;
  ok: boolean;
  model?: string | null;
  error: string | null;
}

export interface ProviderConnection {
  connected: boolean;
  provider?: string;
  label?: string;
  base_url?: string;
  model?: string;
}

export interface CatalogModel {
  id: string;
  name: string;
  category: 'open_source_free' | 'paid';
  open_weights: boolean;
  tier: 'small' | 'medium' | 'large' | 'flagship';
  params: string;
  provider: string;
  model_id: string;
  ollama_tag: string | null;
  size_gb: number | null;
  context: string;
  license: string;
  tasks: string[];
  best_for: string;
  strengths: string[];
  alternatives: string[];
  alternative_names: string[];
  pricing: string;
  source: string;
  installed: boolean;
  provider_connected: boolean;
}

export interface CatalogRecommendation {
  id: string;
  label: string;
  description: string;
  picks: {
    role: string;
    role_label: string;
    model_id: string;
    name: string;
    best_for: string;
    pricing: string;
    alternatives: string[];
    alternative_names: string[];
  }[];
}

export interface ModelCatalog {
  tasks: { id: string; label: string; description: string }[];
  models: CatalogModel[];
  recommendations: CatalogRecommendation[];
  install_picks: CatalogModel[];
}

export interface ProviderSetupResponse {
  needs_setup: boolean;
  onboarded: boolean;
  catalog: ModelCatalog;
  active: string;
  local_mode: boolean;
  authenticated: boolean;
  providers: ProviderInfo[];
  connection: ProviderConnection;
  connections: ProviderConnectionInfo[];
  routing: RoutingState;
  env_keys: EnvKeyStatus[];
  other_env_keys: string[];
  presets: SetupPreset[];
  local: {
    runtimes: LocalRuntime[];
    binaries: Record<string, string | null>;
    model_files: LocalModelFile[];
    runtime_install: {
      os: string;
      title: string;
      url: string;
      command: string | null;
      steps: string[];
    };
  };
  installs: InstallStatus[];
  questions: SetupQuestion[];
}

export interface SetupConnectInput {
  provider: string;
  api_key?: string;
  use_env?: boolean;
  base_url?: string;
  model?: string;
}

export interface ProviderModelList {
  provider: string;
  label: string;
  current: string;
  models: { id: string; free: boolean }[];
}

export interface VideoResolutionPreset {
  id: string;
  label: string;
  width: number;
  height: number;
}

export interface LanguageRecord {
  code: string;
  name: string;
  native_name: string;
  script: string;
  direction: 'ltr' | 'rtl';
  font_stack: string;
  requested?: boolean;
}

export interface LanguagePreferences {
  ui_language: string;
  video_language: string;
  languages: LanguageRecord[];
}

export interface VideoSettings {
  preset: string;
  width: number;
  height: number;
  presets: VideoResolutionPreset[];
  custom: { min: number; max: number; step: number };
  aspects: Record<AspectRatio, { width: number; height: number }>;
}

export interface CreateProductionInput {
  language?: string;
  idea: string;
  duration_seconds: number;
  aspect: AspectRatio;
  style: VideoStyle;
  styles?: string[];
  style_rules?: SceneStyleRule[];
  title?: string;
  resolution?: string | null;
  width?: number | null;
  height?: number | null;
}

const API_KEY = (import.meta.env.VITE_PVSE_API_KEY as string | undefined) || '';

export const API_BASE: string =
  (import.meta.env.VITE_PVSE_API as string | undefined) ||
  (typeof window !== 'undefined' && window.location.protocol === 'file:'
    ? 'http://127.0.0.1:8000/api/v1'
    : '/api/v1');

const ORIGIN = API_BASE.startsWith('http') ? API_BASE.replace(/\/api\/v1\/?$/, '') : '';

export function mediaUrl(path: string | null | undefined): string | null {
  if (!path) return null;
  const separator = path.includes('?') ? '&' : '?';
  return API_KEY ? `${ORIGIN}${path}${separator}api_key=${encodeURIComponent(API_KEY)}` : `${ORIGIN}${path}`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: {
        ...(API_KEY ? { 'X-API-Key': API_KEY } : {}),
        ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
        ...(init?.headers ?? {}),
      },
    });
  } catch {
    throw new Error(
      'Engine is not reachable. Start it with: .venv/Scripts/python.exe -m uvicorn pvse.api.main:app --host 127.0.0.1 --port 8000',
    );
  }
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`;
    try {
      const body = await response.json();
      if (body?.detail) {
        detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
      }
    } catch {
      // keep status text
    }
    throw new Error(detail);
  }
  return response.json() as Promise<T>;
}

export interface LocalModelSpec {
  id: string;
  label: string;
  kind: 'dense' | 'sparse';
  quantization: string;
  min_ram_gb: number;
  recommended_vram_gb: number;
  vram_required: boolean;
  disk_gb: number;
  cpu_friendly: boolean;
  recommended: boolean;
  note: string;
}

export interface ModelGuide {
  version: number;
  one_model_enough: boolean;
  api_minimum: {
    ram_gb: number;
    disk_gb: number;
    gpu_required: boolean;
    internet_required: boolean;
    os: string;
    note: string;
    free_providers: string[];
    paid_providers: string[];
  };
  local_models: LocalModelSpec[];
  dense_vs_sparse: { dense: string; sparse: string; rule_of_thumb: string };
  two_models: { one_is_enough: boolean; summary: string; can_mix: string };
  kaggle: {
    settings_url: string;
    weekly_gpu_hours: number;
    gpu: string;
    file: string;
    credential_types: string[];
    steps: string[];
    note: string;
  };
  guide_page: string;
}

export const api = {
  providers: () => request<ProvidersResponse>('/providers'),
  modelGuide: () => request<ModelGuide>('/model-guide'),
  storage: () => request<StorageInfo>('/storage'),
  setStorage: (path: string | null, copyExisting = false) =>
    request<StorageUpdateResult>('/storage', {
      method: 'PUT',
      body: JSON.stringify({ path, copy_existing: copyExisting }),
    }),
  browseStorage: (path?: string) =>
    request<StorageBrowse>(`/storage/browse${path ? `?path=${encodeURIComponent(path)}` : ''}`),
  languages: () => request<{ default: string; languages: LanguageRecord[] }>('/languages'),
  preferences: () => request<LanguagePreferences>('/settings/preferences'),
  savePreferences: (input: { ui_language: string; video_language: string }) =>
    request<LanguagePreferences>('/settings/preferences', { method: 'PUT', body: JSON.stringify(input) }),
  videoSettings: () => request<VideoSettings>('/settings/video'),
  saveVideoSettings: (input: { preset: string; width?: number | null; height?: number | null }) =>
    request<VideoSettings>('/settings/video', { method: 'PUT', body: JSON.stringify(input) }),
  platforms: () => request<{ platforms: PlatformOption[] }>('/platforms'),
  vectorStyles: () =>
    request<{ styles: VectorStylePreset[]; scene_kinds: SceneKindOption[] }>('/vector-styles'),
  platformRecommendation: (input: { platform: string; line?: string; brief?: Record<string, unknown> }) =>
    request<PlatformRecommendation>('/platforms/recommend', {
      method: 'POST',
      body: JSON.stringify(input),
    }),
  providerSetup: () => request<ProviderSetupResponse>('/providers/setup'),
  modelCatalog: () => request<ModelCatalog>('/providers/model-catalog'),
  completeOnboarding: () =>
    request<ProviderSetupResponse>('/providers/onboarding/complete', { method: 'POST' }),
  setupConnect: (input: SetupConnectInput) =>
    request<{ connected: boolean; connection: ProviderConnection }>('/providers/setup/connect', {
      method: 'POST',
      body: JSON.stringify(input),
    }),
  setupDisconnect: (provider?: string) =>
    request<{ connected: boolean; removed: boolean; connections?: ProviderConnectionInfo[] }>(
      '/providers/setup/disconnect',
      { method: 'POST', body: provider ? JSON.stringify({ provider }) : undefined },
    ),
  connectBatch: (keys: BatchKeyInput[]) =>
    request<{ results: BatchKeyResult[]; connections: ProviderConnectionInfo[]; state: ProviderSetupResponse }>(
      '/providers/connect-batch',
      { method: 'POST', body: JSON.stringify({ keys }) },
    ),
  routing: () => request<RoutingState>('/providers/routing'),
  setRoute: (task: string, provider: string | null, model?: string | null) =>
    request<RoutingState>('/providers/routing', {
      method: 'POST',
      body: JSON.stringify({ task, provider, model: model ?? null }),
    }),
  planSeries: (tasks: string[]) =>
    request<{ plan: RoutingTask[] }>('/providers/routing/plan', {
      method: 'POST',
      body: JSON.stringify({ tasks }),
    }),
  setupInstall: (model: string, runtime = 'ollama') =>
    request<InstallStatus>('/providers/setup/install', {
      method: 'POST',
      body: JSON.stringify({ model, runtime }),
    }),
  providerModels: (provider: string) =>
    request<ProviderModelList>(`/providers/${encodeURIComponent(provider)}/models`),
  selectProviderModel: (provider: string, model: string | null) =>
    request<ProviderSetupResponse>('/providers/model', {
      method: 'POST',
      body: JSON.stringify({ provider, model }),
    }),
  gpuStatus: () => request<GpuStatus>('/gpu/status'),
  saveGpuSettings: (patch: { mode?: GpuMode; kernel_slug?: string; weekly_hours?: number }) =>
    request<GpuStatus>('/gpu/settings', { method: 'POST', body: JSON.stringify(patch) }),
  verifyGpu: () => request<{ ok: boolean; username?: string; error?: string }>('/gpu/verify', { method: 'POST' }),
  addGpuAccount: (input: { username: string; key?: string; token?: string }) =>
    request<GpuStatus>('/gpu/accounts', { method: 'POST', body: JSON.stringify(input) }),
  removeGpuAccount: (username: string) =>
    request<GpuStatus & { removed: boolean }>(`/gpu/accounts/${encodeURIComponent(username)}`, { method: 'DELETE' }),
  verifyGpuAccount: (username: string) =>
    request<{ ok: boolean; username?: string; error?: string }>(
      `/gpu/accounts/${encodeURIComponent(username)}/verify`,
      { method: 'POST' },
    ),
  listProductions: () => request<{ productions: ProductionSummary[] }>('/productions'),
  deleteProduction: (id: string) => request<{ deleted: boolean }>(`/productions/${id}`, { method: 'DELETE' }),
  getProduction: (id: string) => request<ProductionDetail>(`/productions/${id}`),
  createProduction: (input: CreateProductionInput) =>
    request<ProductionDetail>('/productions', { method: 'POST', body: JSON.stringify(input) }),
};

export type GpuMode = 'auto' | 'off' | 'kaggle';

export interface GpuQuota {
  week: string;
  limit_hours: number;
  used_hours: number;
  remaining_hours: number;
  percent: number;
  jobs: number;
  exhausted: boolean;
}

export interface GpuJob {
  id: string;
  kernel?: string;
  status: string;
  started?: string;
  finished?: string | null;
  seconds?: number;
  week?: string;
  device?: string;
  note?: string;
}

export interface GpuAccount {
  source: string;
  username: string;
  method: string;
  saved: boolean;
  available: boolean;
  exhausted: boolean;
  marked_exhausted: boolean;
  quota: GpuQuota;
}

export interface GpuSetupQuestion {
  needed: boolean;
  kind: string;
  title: string;
  message: string;
  env: string[];
  file: string;
  url: string;
  steps: string[];
}

export interface GpuStatus {
  mode: GpuMode;
  configured: boolean;
  usable: boolean;
  reason: string;
  credentials: { source: string; username: string; method: string } | null;
  active_account: { source: string; username: string; method: string } | null;
  accounts: GpuAccount[];
  kernel: string;
  kernel_slug: string;
  weekly: GpuQuota;
  local_gpu: { torch_installed: boolean; device_mode: string; uses_torch: boolean };
  setup: GpuSetupQuestion | null;
  active_job: GpuJob | null;
  last_job: GpuJob | null;
  recent_jobs: GpuJob[];
  backend: string;
}

export interface RunIssue {
  code: string;
  message: string;
  severity: 'error' | 'warn';
  field?: string | null;
  hint?: string | null;
}

export interface ColonyCritique {
  kind?: string;
  passed?: boolean;
  answers?: { id: string; passed: boolean; quote?: string }[];
}

export interface ColonyUnit {
  unit: string;
  kind: string;
  source: 'model' | 'repaired' | 'fallback' | 'cached' | string;
  provider?: string;
  model?: string;
  score?: number;
  attempts?: number | null;
  candidates?: number;
  repairs?: number;
  critiques?: ColonyCritique[];
  data?: Record<string, any> | null;
}

export interface ColonySummary {
  units: ColonyUnit[];
  accepted?: number;
  fallbacks?: number;
  repaired?: number;
  cached?: number;
  attempts?: number;
  budget_reduced?: boolean;
  seconds?: number;
  settings?: { k?: number; critics?: number; profile?: string };
  errors?: string[];
}

export interface RunStation {
  id: string;
  index: number;
  title: string;
  kind: 'deterministic' | 'assisted';
  checkpoint: boolean;
  state: 'pending' | 'running' | 'passed' | 'needs_review' | 'failed' | 'superseded';
  source: 'model' | 'fallback' | 'deterministic' | null;
  task?: string | null;
  model?: string | null;
  attempts: number;
  fallback_reason: string | null;
  issues: RunIssue[];
  error: string | null;
  decision_token: string | null;
  previews: string[];
  preview_urls: string[];
  artifact_rel: string | null;
  colony?: ColonySummary | null;
  render_progress?: {
    completed: number;
    total: number;
    percent: number;
    duration_seconds: number | null;
  } | null;
}

export interface RunDetail {
  id: string;
  line: string;
  line_title?: string;
  title: string;
  display_title?: string;
  status: 'queued' | 'running' | 'awaiting_user' | 'paused' | 'done' | 'failed';
  pause_requested?: boolean;
  render_progress?: {
    completed: number;
    total: number;
    percent: number;
    duration_seconds: number | null;
  };
  current: string | null;
  brief: Record<string, unknown>;
  stations: RunStation[];
  error: string | null;
  artifact_urls: Record<string, string>;
  video_url: string | null;
  created_at: string;
  updated_at: string;
}

export interface RunSummary {
  id: string;
  line: string;
  line_title?: string;
  title: string;
  display_title?: string;
  status: string;
  current: string | null;
  current_title?: string | null;
  created_at: string;
  updated_at: string;
}

export interface LineQuestion {
  key: string;
  question?: string;
  label?: string;
  default: unknown;
  kind?: string;
  options?: unknown[];
  min?: number;
  max?: number;
  fixed?: boolean;
}

export interface LineInfo {
  id: string;
  title: string;
  stations: { id: string; title: string; kind: string; checkpoint: boolean }[];
  questions: { layer: number; id: string; questions: LineQuestion[] }[];
  brief_keys?: string[];
}

export interface Build3DStage {
  id: string;
  label: string;
  day_start: number;
  day_end: number;
  frame_start: number;
  frame_end: number;
}

export interface Build3DRenderState {
  id: string;
  status: 'none' | 'queued' | 'rendering' | 'completed' | 'failed' | 'cancelled';
  progress: number;
  total_frames: number;
  error: string | null;
  backend?: string;
  note?: string | null;
}

export interface Build3DProject {
  id: string;
  title: string;
  brief: Record<string, any>;
  summary: { elements: number; stages: number; total_days: number; by_kind: Record<string, number> };
  total_days: number;
  duration_frames: number;
  fps: number;
  footprint_m: number[];
  total_height_m: number;
  courses_per_floor: number;
  stages: Build3DStage[];
  preview_url: string;
  stills: string[];
  video_url: string | null;
  world_url?: string;
  render: Build3DRenderState | null;
}

export interface Build3DWorldElement {
  kind: string;
  material: string;
  position: [number, number, number];
  size: [number, number, number];
  rotation: number;
  floor?: number | null;
}

export interface Build3DWorldRoom {
  id: string;
  floor: number;
  name: string;
  label: string;
  x0: number;
  x1: number;
  z0: number;
  z1: number;
  cx: number;
  cz: number;
  area: number;
  stair: boolean;
}

export interface Build3DWorldCollider {
  x1: number;
  z1: number;
  x2: number;
  z2: number;
  floor: number;
  thickness: number;
}

export interface Build3DWorld {
  version: number;
  title: string;
  units: string;
  floors: number;
  floor_height: number;
  floor_levels: number[];
  eye_height: number;
  player_radius: number;
  footprint: { width: number; depth: number; height: number };
  background: string;
  ground_color: string;
  materials: Record<string, { color: string; opacity: number }>;
  elements: Build3DWorldElement[];
  rooms: Build3DWorldRoom[];
  colliders: Build3DWorldCollider[];
  stairs: null | {
    cell: { x0: number; x1: number; z0: number; z1: number };
    landing: { x: number; z: number };
    room_ids: string[];
    floors: number;
  };
  spawn: { x: number; z: number; yaw: number; floor: number };
}

export const build3dApi = {
  catalog: () => request<{ parameters: any[]; questions: any[]; defaults: Record<string, any> }>('/build3d/catalog'),
  createPlan: (input: Record<string, unknown>) =>
    request<Build3DProject>('/build3d/plan', { method: 'POST', body: JSON.stringify(input) }),
  renderStills: (id: string) => request<Build3DProject>(`/build3d/projects/${id}/stills`, { method: 'POST' }),
  getProject: (id: string) => request<Build3DProject>(`/build3d/projects/${id}`),
  world: (id: string) => request<Build3DWorld>(`/build3d/projects/${id}/world`),
  startRender: (id: string, size?: { width?: number; height?: number }) =>
    request<Build3DRenderState>(`/build3d/projects/${id}/render`, {
      method: 'POST',
      body: JSON.stringify(size ?? {}),
    }),
  renderStatus: (id: string) => request<Build3DRenderState>(`/build3d/projects/${id}/render`),
  deleteProject: (id: string) => request<{ deleted: boolean }>(`/build3d/projects/${id}`, { method: 'DELETE' }),
};

export const runsApi = {
  lines: () => request<{ lines: LineInfo[] }>('/runs/lines'),
  list: () => request<{ runs: RunSummary[] }>('/runs'),
  create: (line: string, brief: Record<string, unknown>) =>
    request<RunDetail>('/runs', { method: 'POST', body: JSON.stringify({ line, brief }) }),
  get: (id: string) => request<RunDetail>(`/runs/${id}`),
  remove: (id: string) => request<{ deleted: boolean }>(`/runs/${id}`, { method: 'DELETE' }),
  pause: (id: string) => request<RunDetail>(`/runs/${id}/pause`, { method: 'POST' }),
  resume: (id: string) => request<RunDetail>(`/runs/${id}/resume`, { method: 'POST' }),
  artifact: (id: string, station: string) =>
    request<Record<string, any>>(`/runs/${id}/artifact/${station}`),
  decide: (
    id: string,
    station: string,
    action: 'approve' | 'change' | 'reject',
    token: string | null,
    note?: string,
    edits?: Record<string, unknown>,
  ) =>
    request<RunDetail>(`/runs/${id}/decide`, {
      method: 'POST',
      body: JSON.stringify({ station, action, token, note, edits }),
    }),
  retry: (id: string, station: string) =>
    request<RunDetail>(`/runs/${id}/retry`, {
      method: 'POST',
      body: JSON.stringify({ station }),
    }),
  regenerate: (id: string, station: string, unit: string, token: string | null, note?: string) =>
    request<RunDetail>(`/runs/${id}/regenerate`, {
      method: 'POST',
      body: JSON.stringify({ station, unit, token, note }),
    }),
};

export interface Studio3DProject {
  id: string;
  name: string;
  description: string;
  created_at: string;
  updated_at: string;
}

export interface Studio3DPart {
  id: string;
  primitive: string;
  bone: string;
  size: Record<string, number>;
  position: [number, number, number] | number[];
  rotation?: [number, number, number] | number[];
  material: string;
  blend?: number;
}

export interface Studio3DCharacter {
  id: string;
  name: string;
  height: number;
  parts: Studio3DPart[];
  skeleton: { name: string; parent: string | null }[];
  materials: Record<string, { color: string; roughness?: number; metallic?: number }>;
}

export interface Studio3DAnimation {
  id: string;
  name?: string;
  preset?: string;
  character: string;
  duration: number;
  fps: number;
  loop?: boolean;
}

export interface Studio3DRender {
  id: string;
  kind?: string;
  status: 'queued' | 'rendering' | 'completed' | 'failed';
  character: string;
  animation?: string | null;
  camera?: string;
  profile?: string;
  frames?: number;
  fps?: number;
  seconds?: number;
  error?: string;
  backend?: string;
  note?: string | null;
  still_path?: string | null;
  video_path?: string | null;
  created_at: string;
}

export interface Studio3DProjectDetail {
  project: Studio3DProject;
  characters: { id: string; name: string; parts: number }[];
  animations: { id: string; name?: string; preset?: string; character?: string }[];
  renders: Studio3DRender[];
}

export interface CreateStudio3DRenderInput {
  character: string;
  kind?: 'video' | 'still';
  animation?: string | null;
  camera?: string;
  profile?: string;
  duration?: number | null;
  pose?: string;
  width?: number;
  height?: number;
}

export function studio3dMediaUrl(path: string): string {
  const separator = path.includes('?') ? '&' : '?';
  return API_KEY ? `${API_BASE}${path}${separator}api_key=${encodeURIComponent(API_KEY)}` : `${API_BASE}${path}`;
}

export const studio3dApi = {
  listProjects: () => request<{ projects: Studio3DProject[] }>('/studio3d/projects'),
  createProject: (name: string, description = '') =>
    request<Studio3DProject>('/studio3d/projects', {
      method: 'POST',
      body: JSON.stringify({ name, description }),
    }),
  getProject: (id: string) => request<Studio3DProjectDetail>(`/studio3d/projects/${id}`),
  deleteProject: (id: string) =>
    request<{ deleted: boolean }>(`/studio3d/projects/${id}`, { method: 'DELETE' }),
  listCharacters: (project: string) =>
    request<{ characters: Studio3DCharacter[] }>(`/studio3d/projects/${project}/characters`),
  createCharacter: (project: string, name: string, height = 1.8, template = 'human') =>
    request<Studio3DCharacter>(`/studio3d/projects/${project}/characters`, {
      method: 'POST',
      body: JSON.stringify({ name, height, template }),
    }),
  getCharacter: (project: string, character: string) =>
    request<Studio3DCharacter>(`/studio3d/projects/${project}/characters/${character}`),
  addPart: (project: string, character: string, part: Studio3DPart) =>
    request<Studio3DCharacter>(`/studio3d/projects/${project}/characters/${character}/parts`, {
      method: 'POST',
      body: JSON.stringify(part),
    }),
  removePart: (project: string, character: string, partId: string) =>
    request<Studio3DCharacter>(`/studio3d/projects/${project}/characters/${character}/parts/${partId}`, {
      method: 'DELETE',
    }),
  listAnimations: (project: string, character?: string) =>
    request<{ animations: Studio3DAnimation[] }>(
      `/studio3d/projects/${project}/animations${character ? `?character=${encodeURIComponent(character)}` : ''}`,
    ),
  createAnimation: (project: string, character: string, name: string, preset: string, duration: number | null, fps = 24) =>
    request<Studio3DAnimation>(`/studio3d/projects/${project}/animations`, {
      method: 'POST',
      body: JSON.stringify({ character, name, preset, duration, fps }),
    }),
  listRenders: (project: string) =>
    request<{ renders: Studio3DRender[] }>(`/studio3d/projects/${project}/renders`),
  createRender: (project: string, input: CreateStudio3DRenderInput) =>
    request<Studio3DRender>(`/studio3d/projects/${project}/renders`, {
      method: 'POST',
      body: JSON.stringify(input),
    }),
  getRender: (project: string, renderId: string) =>
    request<Studio3DRender>(`/studio3d/projects/${project}/renders/${renderId}`),
  exportCharacter: (project: string, character: string) =>
    request<{ path: string; binary: string }>(`/studio3d/projects/${project}/characters/${character}/export`, {
      method: 'POST',
      body: JSON.stringify({}),
    }),
};
