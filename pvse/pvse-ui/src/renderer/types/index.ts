/**
 * PVSE UI TypeScript Types
 * Mirrors the backend VSDL models and storage models for type-safe API integration.
 */

export type UUID = string;

export interface NormalizedPoint {
  x: number;
  y: number;
}

export interface Transform2D {
  position?: NormalizedPoint;
  rotation?: number;
  scale?: { x: number; y: number };
  anchor?: NormalizedPoint;
}

export interface AssetRef {
  asset_id: UUID;
  version: string;
  transform?: Transform2D;
  z_index?: number;
  opacity?: number;
  blend_mode?: string;
  mask?: AssetRef;
}

export interface Layer {
  layer_id: string;
  asset_ref: AssetRef;
  z_index?: number;
  visible?: boolean;
}

export interface CameraMovement {
  type: string;
  target_layer_id?: UUID;
  keyframes: Array<{ frame: number; value: number | string; easing?: string; hold_frames?: number }>;
  constraints: Array<Record<string, unknown>>;
}

export interface Camera {
  type: string;
  transform?: Transform2D;
  movement?: CameraMovement;
  field_of_view?: number;
  near_clip?: number;
  far_clip?: number;
}

export interface AnimationTrack {
  property: string;
  keyframes: Array<{ frame: number; value: number | string; easing?: string; hold_frames?: number }>;
  loop?: boolean;
  loop_start_frame?: number;
}

export interface LayerInstance {
  layer_id: string;
  asset_ref: AssetRef;
  animations?: AnimationTrack[];
  opacity?: number;
  blend_mode?: string;
  mask?: AssetRef;
  visible?: boolean;
  clipping?: boolean;
}

export interface AudioCue {
  asset_id: UUID;
  start_frame: number;
  duration_frames: number;
  volume?: number;
  fade_in_frames?: number;
  fade_out_frames?: number;
  pan?: number;
  loop?: boolean;
}

export interface Constraint {
  type: string;
  source_layer_id?: string;
  target_layer_id?: string;
  parameters?: Record<string, unknown>;
  enabled?: boolean;
}

export interface Canvas {
  width: number;
  height: number;
  frame_rate: number;
  background_color?: string;
  pixel_aspect_ratio?: number;
}

export interface Shot {
  shot_id: UUID;
  start_frame: number;
  end_frame: number;
  camera: Camera;
  layers: LayerInstance[];
  audio_overrides?: Array<Record<string, unknown>>;
}

export interface VsdlScene {
  schema_version?: string;
  project_id: UUID;
  sequence_id?: UUID;
  scene_id: UUID;
  canvas: Canvas;
  duration_frames?: number;
  environment?: any;
  shots: Shot[];
  audio_cues?: AudioCue[];
  constraints?: Constraint[];
  metadata?: Record<string, unknown>;
}

// ============================================================================
// Storage Models (from backend storage/models.py)
// ============================================================================

export interface Project {
  project_id: UUID;
  name: string;
  slug: string;
  description: string;
  owner_id: UUID;
  status: "active" | "archived" | "deleted";
  settings: Record<string, unknown>;
  default_resolution_width: number;
  default_resolution_height: number;
  default_frame_rate: number;
  default_render_profile: string;
  created_at: string;
  updated_at: string;
  deleted_at?: string;
}

export interface Sequence {
  sequence_id: UUID;
  project_id: UUID;
  title: string;
  ordering: number;
  status: "draft" | "storyboard" | "approved" | "rendering" | "rendered" | "archived";
  created_at: string;
  updated_at: string;
}

export interface Scene {
  scene_id: UUID;
  sequence_id: UUID;
  title?: string;
  description?: string;
  duration_frames: number;
  frame_rate: number;
  canvas_width: number;
  canvas_height: number;
  background_color: string;
  status: "draft" | "storyboard" | "approved" | "rendering" | "rendered" | "archived";
  vsdl_document: VsdlScene;
  vsdl_version: string;
  validation_errors: string[];
  created_at: string;
  updated_at: string;
  approved_at?: string;
  approved_by?: UUID;
}

export interface Asset {
  asset_id: UUID;
  project_id: UUID;
  type: "character" | "environment" | "object" | "graphic" | "effect" | "audio" | "animation_preset";
  name: string;
  display_name?: string;
  description?: string;
  current_version_id?: UUID;
  status: "active" | "deprecated" | "archived";
  style_id?: UUID;
  tags: string[];
  created_at: string;
  updated_at: string;
  deprecated_at?: string;
}

export interface AssetVersion {
  version_id: UUID;
  asset_id: UUID;
  version: string;
  status: "draft" | "review" | "approved" | "deprecated";
  metadata: Record<string, unknown>;
  technical_metadata: Record<string, unknown>;
  approved_by?: UUID;
  approved_at?: string;
  created_at: string;
}

export interface RenderJob {
  job_id: UUID;
  project_id: UUID;
  scene_id?: UUID;
  renderer_id: string;
  profile_name: string;
  status: "queued" | "running" | "completed" | "failed" | "cancelled";
  priority: number;
  input_hash: string;
  output_uri?: string;
  frames_total?: number;
  frames_completed: number;
  error_message?: string;
  error_code?: string;
  started_at?: string;
  completed_at?: string;
  celery_task_id?: string;
  created_at: string;
  updated_at: string;
}

export interface Approval {
  approval_id: UUID;
  project_id: UUID;
  object_type: "project" | "asset" | "asset_version" | "scene" | "sequence" | "render_job";
  object_id: UUID;
  object_version?: string;
  decision: "approved" | "rejected" | "changes_requested" | "pending";
  requested_by: UUID;
  decided_by?: UUID;
  comments?: string;
  requested_at: string;
  decided_at?: string;
}

// ============================================================================
// Request types
// ============================================================================

export interface ProjectCreate {
  name: string;
  slug: string;
  description?: string;
  settings?: Record<string, unknown>;
}

export interface AssetCreate {
  type: string;
  name: string;
  description?: string;
  project_id?: string;
}

export interface SceneCreate {
  title: string;
  duration_frames: number;
  frame_rate: number;
  canvas_width: number;
  canvas_height: number;
  background_color?: string;
  vsdl_document: VsdlScene;
}

export interface ShotCreate {
  shot_index: number;
  start_frame: number;
  end_frame: number;
  camera_config: Camera;
  layer_refs: LayerInstance[];
}

export interface RenderRequest {
  renderer_id?: string;
  profile_name?: string;
  priority?: number;
}

// ============================================================================
// UI-specific types
// ============================================================================

export type Theme = "light" | "dark";

export interface CanvasViewState {
  zoom: number;
  panX: number;
  panY: number;
}

export interface SelectedElement {
  type: "shot" | "layer" | "asset" | "character";
  id: string;
}

export interface KeyframeUI {
  frame: number;
  property: string;
  value: number | string;
  easing: string;
}

export interface AnimationState {
  shotId: string;
  layerId: string;
  tracks: AnimationTrack[];
}

export interface RenderJobWithProgress extends RenderJob {
  progress: number;
  previewUrl?: string;
}

export interface CharacterPose {
  pose_id: string;
  name: string;
  thumbnail_url: string;
  asset_id: UUID;
}

export interface CharacterExpression {
  expression_id: string;
  name: string;
  thumbnail_url: string;
  asset_id: UUID;
}

export interface ApiError {
  message: string;
  status_code: number;
  detail?: unknown;
}
