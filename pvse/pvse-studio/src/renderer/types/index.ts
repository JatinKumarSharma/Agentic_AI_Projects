/**
 * PVSE Studio - Core Type Definitions
 * Shared types across agents, UI, and database
 */

// ============================================================================
// Base Types
// ============================================================================

export type UUID = string;
export type Timestamp = number; // Unix ms

// ============================================================================
// Input Types
// ============================================================================

export type InputType = "screenplay" | "synopsis" | "bullet_points";

export interface RawInput {
  type: InputType;
  content: string;
  metadata?: Record<string, unknown>;
}

export interface NormalizedNarrative {
  goal: "explain_concept" | "tell_story" | "marketing" | "educational_series" | "social_short";
  targetAudience: string;
  tone: "serious" | "playful" | "cinematic" | "minimalist" | "technical";
  informationDensity: "low" | "medium" | "high";
  visualMetaphors: string[];
  structure: {
    acts: Act[];
    scenes: Scene[];
    characters: CharacterBrief[];
    settings: SettingBrief[];
  };
  constraints: {
    maxDurationSeconds?: number;
    stylePreset?: StylePresetName;
    styleMix?: StyleMixRule[];
    characterContinuity: boolean;
  };
  project?: {
    title?: string;
    maxDurationSeconds?: number;
  };
}

export interface Act {
  actNumber: number;
  title: string;
  description: string;
  sceneIds: UUID[];
}

export interface Scene {
  sceneId: UUID;
  actNumber: number;
  sceneNumber: number;
  slugline: string; // INT. LOCATION - DAY
  description: string;
  characters: UUID[];
  settingId: UUID;
  estimatedDurationSeconds: number;
  emotionalBeats: EmotionalBeat[];
  visualIntent: VisualIntent;
}

export interface EmotionalBeat {
  beatId: UUID;
  timestamp: number; // Relative to scene start
  emotion: string;
  intensity: number; // 0-1
  characters: UUID[];
}

export interface VisualIntent {
  mood: string;
  palette: string[];
  compositionHints: string[];
  lightingMood: string;
}

export interface CharacterBrief {
  characterId: UUID;
  name: string;
  role: "protagonist" | "antagonist" | "supporting" | "narrator" | "ensemble";
  description: string;
  visualTraits: string[];
  voiceNotes?: string;
}

export interface SettingBrief {
  settingId: UUID;
  name: string;
  type: "interior" | "exterior" | "virtual" | "abstract";
  description: string;
  timeOfDay?: string;
  atmosphere?: string;
}

// ============================================================================
// Style System
// ============================================================================

export type StylePresetName = 
  // Core Vector
  | "vector" | "motion_graphics"
  // 2D Traditional
  | "simple" | "flat" | "cutout" | "whiteboard" | "silhouette" | "line_art"
  // 2.5D/Hybrid
  | "isometric" | "claymation" | "paper" | "pop_up"
  // Specialized
  | "cel_shaded" | "watercolor" | "sketch" | "retro" | "glitch" | "neon"
  // Abstract
  | "abstract" | "particle" | "data_viz";

export interface StyleMixRule {
  scenes: UUID[];                    // Scene IDs this applies to
  primaryStyle: StylePresetName;     // Base preset
  secondaryStyle?: StylePresetName;  // Optional blend
  blendRatio: number;                // 0-1, how much secondary influences
  overrideProperties?: Partial<StyleProperties>;
}

export interface StyleProperties {
  use_gradients: boolean;
  use_textures: boolean;
  color_palette_type: "flat" | "gradient" | "monochrome" | "limited";
  line_weight: number;
  line_style: "solid" | "dashed" | "sketchy" | "brush";
  corner_radius: number;
  use_shadows: boolean;
  shadow_style: "drop" | "cast" | "contact" | "none";
  easing_preset: "linear" | "ease_in" | "ease_out" | "ease_in_out" | "spring" | "bounce" | "elastic";
  frame_rate: number;
  use_smear_frames: boolean;
  use_squash_stretch: boolean;
  line_boil: boolean;
  texture_overlay: string | null;
  grain_amount: number;
  vignette: boolean;
  prefer_3d: boolean;
  use_meshes: boolean;
  use_particles: boolean;
  color_palette_override?: Record<string, Record<string, string>>;
}

// ============================================================================
// Production Screenplay
// ============================================================================

export interface ProductionScreenplay {
  metadata: {
    title: string;
    logline: string;
    genre: string;
    estimatedRuntime: number;
  };
  characters: CharacterProfile[];
  scenes: ProductionScene[];
  visualIntent: Map<UUID, VisualIntent>; // sceneId -> VisualIntent
}

export interface CharacterProfile {
  characterId: UUID;
  name: string;
  role: "protagonist" | "antagonist" | "supporting" | "narrator" | "ensemble";
  backstory: string;
  personality: string[];
  speechPatterns: string[];
  arc: string; // Character arc summary
  visualRefs: string[]; // References to visual design
}

export interface ProductionScene {
  sceneId: UUID;
  actNumber: number;
  sceneNumber: number;
  slugline: string;
  description: string;
  characters: UUID[];
  settingId: UUID;
  estimatedDurationSeconds: number;
  emotionalBeats: EmotionalBeat[];
  visualCues: VisualCue[];
  cameraSuggestions: CameraSuggestion[];
}

export interface VisualCue {
  timestamp: number;
  cue: string;
  type: "composition" | "lighting" | "color" | "movement" | "transition";
}

export interface CameraSuggestion {
  shotType: "wide" | "medium" | "close" | "extreme_close" | "insert" | "pov";
  movement: "static" | "pan" | "tilt" | "dolly" | "zoom" | "handheld";
  lens: "wide" | "normal" | "telephoto" | "macro";
  purpose: string;
}

// ============================================================================
// Director Plan
// ============================================================================

export interface DirectorPlan {
  shotList: Shot[];
  editingRhythm: "slow" | "medium" | "fast" | "varied";
  visualLanguage: {
    establishingShotStyle: "wide" | "aerial" | "detail_montage";
    coveragePattern: "master_single_reverse" | "triangulation" | "fluid";
    insertStrategy: "minimal" | "generous" | "metaphorical";
  };
  lightingMood: Map<UUID, LightingPlan>; // sceneId -> LightingPlan
  pacingMap: Map<UUID, { durationFrames: number; emotionalWeight: number }>; // shotId
}

export interface Shot {
  shotId: UUID;
  sceneId: UUID;
  shotNumber: number;
  shotType: "wide" | "medium" | "close" | "extreme_close" | "insert" | "pov" | "establishing";
  camera: CameraSpec;
  composition: CompositionGuide;
  durationFrames: number;
  emotionalWeight: number; // 0-1
  transition: TransitionSpec;
  visualNotes: string;
}

export interface CameraSpec {
  type: "static" | "pan" | "tilt" | "dolly" | "zoom" | "crane" | "handheld" | "drone";
  lens: "wide" | "normal" | "telephoto" | "macro" | "fisheye";
  aperture: number;
  focus: "deep" | "shallow" | "rack";
  movement?: CameraMovement;
}

export interface CameraMovement {
  type: "pan" | "tilt" | "dolly_in" | "dolly_out" | "truck" | "pedestal" | "zoom" | "rack_focus";
  speed: "slow" | "medium" | "fast";
  easing: string;
  startFrame: number;
  endFrame: number;
}

export interface CompositionGuide {
  rule: "rule_of_thirds" | "center" | "golden_ratio" | "leading_lines" | "frame_within_frame" | "negative_space";
  subjectPlacement: "left" | "center" | "right" | "top" | "bottom";
  backgroundTreatment: "sharp" | "soft" | "abstract" | "environmental";
}

export interface LightingPlan {
  keyLight: LightSource;
  fillLight: LightSource;
  backLight: LightSource;
  practicalLights: LightSource[];
  mood: "high_key" | "low_key" | "chiaroscuro" | "silhouette" | "flat" | "motivated";
  colorTemperature: number; // Kelvin
  ratio: number; // Key:Fill
}

export interface LightSource {
  type: "key" | "fill" | "back" | "practical" | "ambient" | "rim" | "kicker";
  position: "front" | "side" | "back" | "top" | "bottom" | "custom";
  intensity: number; // 0-1
  color: string; // Hex
  quality: "hard" | "soft" | "diffused";
}

export interface TransitionSpec {
  type: "cut" | "dissolve" | "fade" | "wipe" | "slide" | "zoom" | "morph" | "match_cut" | "j_cut" | "l_cut";
  durationFrames: number;
  easing: string;
  styleAware: boolean; // Adapts to style preset
}

export interface CompositionGuide {
  rule: "rule_of_thirds" | "center" | "golden_ratio" | "leading_lines" | "frame_within_frame" | "negative_space";
  subjectPlacement: "left" | "center" | "right" | "top" | "bottom";
  backgroundTreatment: "sharp" | "soft" | "abstract" | "environmental";
}

// ============================================================================
// Character Design
// ============================================================================

export interface CharacterPackage {
  characterId: UUID;
  visualDesign: {
    turnarounds: Map<ViewAngle, AssetRef>;
    expressions: Map<ExpressionName, AssetRef>;
    poses: Map<PoseName, AssetRef>;
  };
  costumes: Map<UUID, CostumeDesign>; // sceneId -> CostumeDesign
  rigSpec: RigSpecification;
  styleApplication: StyleApplicationResult;
  lipSyncSetup: VisemeMap;
}

export type ViewAngle = "front" | "three_quarter" | "side" | "back" | "top" | "bottom";

export type ExpressionName = 
  | "neutral" | "happy" | "sad" | "angry" | "surprised" | "fearful" | "disgusted"
  | "confused" | "thinking" | "determined" | "worried" | "excited" | "bored"
  | "skeptical" | "amused" | "concerned" | "shocked" | "embarrassed" | "proud";

export type PoseName = 
  | "standing_neutral" | "sitting_neutral" | "walking" | "running" | "reaching"
  | "pointing" | "gesturing" | "holding" | "leaning" | "crouching" | "lying"
  | "action_1" | "action_2" | "action_3" | "react_shock" | "react_pain" | "react_joy";

export interface AssetRef {
  assetId: UUID;
  version: string;
  url: string;
  checksum: string;
  metadata: Record<string, unknown>;
}

export interface CostumeDesign {
  sceneId: UUID;
  outfitName: string;
  layers: CostumeLayer[];
  aging?: "pristine" | "worn" | "damaged" | "battle_worn";
  season?: "spring" | "summer" | "autumn" | "winter";
}

export interface CostumeLayer {
  layerName: string;
  assetRef: AssetRef;
  colorOverrides?: Record<string, string>;
  visible: boolean;
}

export interface RigSpecification {
  bodyType: "humanoid" | "quadruped" | "bird" | "insect" | "mechanical" | "abstract";
  height: number; // cm
  proportions: Record<string, number>;
  facialRig: FacialRigSpec;
  bodyRig: BodyRigSpec;
  complexity: "proxy" | "standard" | "hero" | "cinematic";
}

export interface FacialRigSpec {
  blendshapeCount: number;
  visemeShapes: string[]; // 14-22 visemes
  expressionControls: string[]; // High-level expression controllers
  eyeRig: boolean;
  browRig: boolean;
  mouthRig: boolean;
  tongueRig: boolean;
}

export interface BodyRigSpec {
  jointCount: number;
  ikLimbs: string[]; // Which limbs have IK
  spineControls: number;
  fingerControls: boolean;
  toeControls: boolean;
  tailRig: boolean;
  wingRig: boolean;
}

export interface StyleApplicationResult {
  presetUsed: StylePresetName;
  mixRulesApplied: StyleMixRule[];
  finalProperties: StyleProperties;
  warnings: string[];
}

export interface VisemeMap {
  visemes: Map<string, VisemeData>;
  defaultViseme: string;
}

export interface VisemeData {
  viseme: string;
  mouthShape: string; // Asset reference or blendshape target
  duration: number; // Typical duration in frames
  transitions: Map<string, number>; // viseme -> transition frames
}

// ============================================================================
// Environment Design
// ============================================================================

export interface EnvironmentPackage {
  settingId: UUID;
  name: string;
  type: "interior" | "exterior" | "virtual" | "abstract";
  detailTier: EnvironmentTier;
  layout: LayoutDesign;
  lighting: LightingPlan;
  props: PropDesign[];
  dressing: DressingDesign[];
  styleApplication: StyleApplicationResult;
  continuityRefs: Map<UUID, UUID>; // sceneId -> assetId for continuity
}

export type EnvironmentTier = "sketch" | "matte" | "3d_set" | "procedural";

export interface LayoutDesign {
  floorPlan?: AssetRef; // SVG/PNG of floor plan
  cameraPositions: CameraPosition[];
  blockingZones: BlockingZone[];
}

export interface CameraPosition {
  positionId: UUID;
  name: string;
  position: { x: number; y: number; z: number };
  rotation: { x: number; y: number; z: number };
  lens: string;
}

export interface BlockingZone {
  zoneId: UUID;
  name: string;
  bounds: { x: number; y: number; width: number; height: number };
  allowedCharacters: UUID[];
}

export interface PropDesign {
  propId: UUID;
  name: string;
  type: "hero" | "background" | "interactive" | "effects";
  assetRef: AssetRef;
  position: { x: number; y: number; z: number };
  rotation: { x: number; y: number; z: number };
  scale: { x: number; y: number; z: number };
  states: PropState[];
}

export interface PropState {
  stateName: string;
  assetRef: AssetRef;
  trigger: "manual" | "timeline" | "character_interaction" | "physics";
}

export interface DressingDesign {
  layerName: string;
  assetRefs: AssetRef[];
  density: number; // 0-1
  distribution: "uniform" | "clustered" | "edges" | "center";
  colorVariation: number; // 0-1
}

// ============================================================================
// Animation Planning
// ============================================================================

export interface AnimationPlan {
  shotId: UUID;
  characterAnimations: Map<UUID, CharacterAnimation>; // characterId -> CharacterAnimation
  cameraAnimation?: CameraAnimation;
  propAnimations: Map<UUID, PropAnimation>;
  effectsAnimations: EffectsAnimation[];
}

export interface CharacterAnimation {
  characterId: UUID;
  stateMachine: AnimationStateMachine;
  tracks: AnimationTrack[];
  lipSync: LipSyncTrack;
}

export interface AnimationStateMachine {
  states: AnimationState[];
  transitions: AnimationTransition[];
  initialState: string;
}

export interface AnimationState {
  name: string;
  tracks: AnimationTrack[];
  duration: number; // frames
  loop: boolean;
}

export interface AnimationTransition {
  from: string;
  to: string;
  condition: string; // e.g., "dialogue_start" | "emotion_change"
  blendFrames: number;
  easing: string;
}

export interface AnimationTrack {
  property: string; // "position.x" | "rotation.y" | "scale" | "opacity" | "morph_target"
  keyframes: Keyframe[];
  loop: boolean;
  easing: string;
}

export interface Keyframe {
  frame: number;
  value: number | string;
  easing?: string;
  holdFrames?: number;
}

export interface CameraAnimation {
  tracks: AnimationTrack[];
}

export interface PropAnimation {
  propId: UUID;
  tracks: AnimationTrack[];
}

export interface EffectsAnimation {
  effectId: UUID;
  type: "particles" | "simulation" | "magic" | "sci_fi" | "natural" | "motion_graphics";
  tracks: AnimationTrack[];
  parameters: Record<string, unknown>;
}

export interface LipSyncTrack {
  characterId: UUID;
  visemeTrack: VisemeKeyframe[];
  emotionTrack: EmotionKeyframe[];
}

export interface VisemeKeyframe {
  frame: number;
  viseme: string;
  intensity: number; // 0-1
}

export interface EmotionKeyframe {
  frame: number;
  emotion: string;
  intensity: number; // 0-1
}

// ============================================================================
// Storyboard / Animatic
// ============================================================================

export interface StoryboardPanel {
  panelId: UUID;
  shotId: UUID;
  order: number;
  imageRef: AssetRef; // Thumbnail/full image
  durationFrames: number;
  annotations: PanelAnnotation[];
  audioCue?: AudioCueRef;
}

export interface PanelAnnotation {
  type: "camera_move" | "character_action" | "effect" | "transition" | "note";
  text: string;
  position: { x: number; y: number };
  color: string;
}

export interface AudioCueRef {
  cueId: UUID;
  type: "dialogue" | "sfx" | "music" | "ambience";
  startFrame: number;
  durationFrames: number;
}

export interface Animatic {
  panels: StoryboardPanel[];
  totalDurationFrames: number;
  scratchAudioRef: AssetRef; // Combined scratch track
  pacingMap: Map<UUID, number>; // panelId -> actual duration
}

// ============================================================================
// Audio Types
// ============================================================================

export type RecordingMode = "single_narrator" | "character_wise";

export interface RecordingSessionConfig {
  mode: RecordingMode;
  narratorVoiceProfile?: VoiceProfile;
  characterVoiceMap?: Map<UUID, VoiceProfile>;
  overlapHandling: "merge" | "sequential";
  crossfadeDurationMs: number;
  sampleRate?: number;
  channels?: number;
  format?: string;
  guideTrack?: boolean;
  autoAlign?: boolean;
  lines?: AudioLine[];
  recordings?: Map<string, AudioFile>;
}

export interface VoiceProfile {
  characterId: UUID;
  voiceDescription: string;
  pitch: number; // semitones from baseline
  rate: number; // 0.5-2.0
  volume: number; // 0-1
  style: "neutral" | "dramatic" | "calm" | "energetic" | "whisper" | "shout";
}

export interface AudioLine {
  lineId: UUID;
  characterId: UUID;
  text: string;
  startTime: number; // seconds
  endTime: number;
  duration: number;
  emotion?: string;
  overlapGroupId?: UUID;
}

export interface OverlapGroup {
  groupId: UUID;
  lines: AudioLine[];
  overlapStart: number;
  overlapEnd: number;
  mergeStrategy: "crossfade" | "priority" | "ducking";
}

export interface RecordingSession {
  sessionId: UUID;
  mode: RecordingMode;
  lines: AudioLine[];
  characterVoiceMap: Map<UUID, VoiceProfile>;
  recordings: Map<UUID, AudioFile>; // lineId -> AudioFile
  overlapGroups: OverlapGroup[];
  alignment: AlignmentResult;
  qualityMetrics: QualityMetrics;
}

export interface AudioFile {
  fileId: UUID;
  url: string;
  format: "wav" | "mp3" | "ogg" | "flac";
  sampleRate: number;
  channels: number;
  duration: number; // seconds
  checksum: string;
  metadata: Record<string, unknown>;
}

export interface AlignmentResult {
  aligned: boolean;
  method: "whisperx" | "mfa" | "gentle" | "manual";
  confidence: number; // 0-1
  offsets: Map<UUID, number>; // lineId -> offset in ms
  errors: AlignmentError[];
}

export interface AlignmentError {
  lineId: UUID;
  error: string;
  severity: "warning" | "error";
}

export interface QualityMetrics {
  snr: number; // Signal-to-noise ratio in dB
  clarity: number; // 0-1
  consistency: number; // 0-1
  loudness: number; // LUFS
  truePeak: number; // dBTP
}

export interface ProcessedAudioStems {
  dialogue: AudioFile;
  music: AudioFile;
  sfx: AudioFile;
  finalMix: AudioFile;
  approvalPreview: AudioFile;
}

export interface BackgroundMusicConfig {
  enabled: boolean;
  fileRef: AssetRef;
  duckingRatio: number; // LUFS below dialogue
  fadeInOut: number; // seconds
  loopDetection: boolean;
  beatAlign: boolean;
}

// ============================================================================
// Editor / Post Production
// ============================================================================

export interface EditDecision {
  editId: UUID;
  shotId: UUID;
  inFrame: number;
  outFrame: number;
  transition: TransitionSpec;
  notes: string;
}

export interface RoughCut {
  edits: EditDecision[];
  totalDurationFrames: number;
  audioStems: ProcessedAudioStems;
  tempColorGrade: boolean;
}

export interface FineCut {
  edits: EditDecision[];
  totalDurationFrames: number;
  audioStems: ProcessedAudioStems;
  colorGrade: ColorGrade;
  effects: EffectInstance[];
}

export interface ColorGrade {
  gradeId: UUID;
  lutRef?: AssetRef;
  primaryCorrection: PrimaryCorrection;
  secondaryCorrections: SecondaryCorrection[];
  look: "cinematic" | "documentary" | "vintage" | "modern" | "stylized" | "custom";
}

export interface PrimaryCorrection {
  exposure: number;
  contrast: number;
  highlights: number;
  shadows: number;
  whites: number;
  blacks: number;
  saturation: number;
  temperature: number;
  tint: number;
}

export interface SecondaryCorrection {
  type: "hue_vs_hue" | "hue_vs_sat" | "luma_vs_sat" | "sat_vs_sat" | "custom";
  curve: ControlPoint[];
  mask?: MaskSpec;
}

export interface ControlPoint {
  x: number;
  y: number;
}

export interface MaskSpec {
  type: "window" | "gradient" | "luma_key" | "chroma_key" | "custom";
  parameters: Record<string, unknown>;
}

export interface EffectInstance {
  effectId: UUID;
  type: "particles" | "simulation" | "magic" | "sci_fi" | "natural" | "motion_graphics" | "transition" | "text" | "logo";
  shotId: UUID;
  startFrame: number;
  endFrame: number;
  parameters: Record<string, unknown>;
  renderOrder: number;
}

// ============================================================================
// Production State
// ============================================================================

export type ProductionStatus = 
  | "initializing"
  | "input_processing"
  | "screenwriting"
  | "directing"
  | "designing_characters"
  | "designing_environments"
  | "planning_animation"
  | "storyboarding"
  | "awaiting_gate1"
  | "audio_recording"
  | "audio_processing"
  | "rendering"
  | "editing"
  | "effects"
  | "awaiting_gate2"
  | "finalizing"
  | "awaiting_gate3"
  | "completed"
  | "failed";

export interface ProductionState {
  productionId: UUID;
  projectId: UUID;
  episodeId?: UUID;
  status: ProductionStatus;
  currentStage: StageName;
  narrative: NormalizedNarrative;
  screenplay?: ProductionScreenplay;
  directorPlan?: DirectorPlan;
  characterPackages: Map<UUID, CharacterPackage>;
  environmentPackages: Map<UUID, EnvironmentPackage>;
  animationPlans: Map<UUID, AnimationPlan>;
  animatic?: Animatic;
  audioSession?: RecordingSession;
  processedAudio?: ProcessedAudioStems;
  roughCut?: RoughCut;
  fineCut?: FineCut;
  budgets: ProducerBudgets;
  budgetAllocations: Map<StageName, AllocatedBudgets>;
  feedbackEvents: FeedbackEvent[];
  preferenceModelVersion: number;
  createdAt: Timestamp;
  updatedAt: Timestamp;
  completedAt?: Timestamp;
}

export type StageName = 
  | "input_processing"
  | "screenwriting"
  | "directing"
  | "designing_characters"
  | "designing_environments"
  | "planning_animation"
  | "storyboarding"
  | "audio_recording"
  | "audio_processing"
  | "rendering"
  | "editing"
  | "effects"
  | "finalizing";

export interface ProducerBudgets {
  compute: {
    cpuPercent: number;
    gpuPercent: number;
    maxConcurrentRenders: number;
  };
  renderQuality: {
    defaultTier: RenderTier;
    heroShotTier: RenderTier;
    maxTierPerProject: RenderTier;
  };
  assetComplexity: {
    maxPolygonBudget: number;
    maxTextureResolution: number;
    maxRigComplexity: RigTier;
    maxCharactersPerScene: number;
  };
  time: {
    maxWallClockMinutes: number;
    stageTimeouts: Map<StageName, number>;
  };
}

export type RenderTier = "draft" | "preview" | "production" | "master";

export type RigTier = "proxy" | "standard" | "hero" | "cinematic";

export interface AllocatedBudgets {
  compute: { cpuPercent: number; gpuPercent: number; maxConcurrent: number };
  renderQuality: { tier: RenderTier; maxTier: RenderTier };
  assetComplexity: { polygonBudget: number; textureRes: number; rigTier: RigTier };
  time: { allocatedMinutes: number; deadline: Timestamp };
}

// ============================================================================
// Budget Requirements per Agent
// ============================================================================

export interface BudgetRequirements {
  compute: { minCpuPercent: number; minGpuPercent: number; preferredConcurrent: number };
  renderQuality: { minTier: RenderTier; preferredTier: RenderTier };
  assetComplexity: { minPolygonBudget: number; minTextureRes: number; minRigTier: RigTier };
  time: { estimatedMinutes: number; maxMinutes: number };
}

// ============================================================================
// Agent Interface
// ============================================================================

export type AgentName = 
  | "InputProcessor"
  | "Screenwriter"
  | "Director"
  | "CharacterDesigner"
  | "EnvironmentDesigner"
  | "AnimationPlanner"
  | "StoryboardArtist"
  | "AudioRecording"
  | "AudioProcessing"
  | "Editor"
  | "Effects"
  | "Producer";

export interface AgentProgress {
  agent: AgentName;
  stage: StageName;
  progress: number; // 0-1
  currentTask: string;
  estimatedRemainingMs: number;
  budgetUsage: BudgetUsage;
}

export interface BudgetUsage {
  cpuPercent: number;
  gpuPercent: number;
  memoryMb: number;
  timeElapsedMs: number;
}

export interface AgentCheckpoint {
  agent: AgentName;
  stage: StageName;
  timestamp: Timestamp;
  state: unknown; // Agent-specific state
  outputHash: string;
}

export interface Agent<Input, Output, Config> {
  name: AgentName;
  stage: StageName;
  requiredBudgets: BudgetRequirements;
  
  execute(input: Input, config: Config, budgets: AllocatedBudgets): Promise<Output>;
  onProgress: (progress: AgentProgress) => void;
  checkpoint(): AgentCheckpoint;
  restore(checkpoint: AgentCheckpoint): void;
}

// ============================================================================
// Learning & Feedback
// ============================================================================

export type ElementType = 
  | "character" | "environment" | "shot" | "audio_line" | "edit" | "effect" 
  | "character_design" | "environment_design" | "shot_list" | "animatic" 
  | "rough_cut" | "fine_cut" | "audio_mix" | "color_grade" | "effect";

export interface FeedbackEvent {
  eventId: UUID;
  timestamp: Timestamp;
  userId: string;
  projectId: UUID;
  productionId?: UUID;
  episodeId?: UUID;
  
  agent: AgentName;
  stage: StageName;
  elementType: ElementType;
  elementId: UUID;
  contextEmbedding: number[]; // 384-dim
  
  action: "approve" | "reject" | "modify" | "skip";
  modification?: {
    field: string;
    before: unknown;
    after: unknown;
  };
  rating?: 1 | 2 | 3 | 4 | 5;
  
  timeSpentMs: number;
  redoCount: number;
  zoomLevel?: number;
  viewportSize?: { w: number; h: number };
  viewportWidth?: number;
  viewportHeight?: number;

  finalVersionHash: string;
}

export interface UserPreferenceModel {
  userId: string;
  version: number;
  updatedAt: Timestamp;
  
  global: {
    preferredStyles: Map<StylePresetName, number>;
    avoidedStyles: Map<StylePresetName, number>;
    defaultBudgets: ProducerBudgets;
    qualityThreshold: RenderTier;
    gateStrictness: "lenient" | "normal" | "strict";
  };
  
  byAgent: Map<AgentName, AgentPreferences>;
  
  byElementType: Map<ElementType, ElementTypePreferences>;
}

export interface AgentPreferences {
  // Character Designer
  characterComplexity?: "minimal" | "standard" | "detailed";
  expressionCountPreference?: number;
  poseVarietyPreference?: number;
  
  // Environment Designer
  environmentDetailTier?: EnvironmentTier;
  reuseThreshold?: number;
  
  // Director
  shotDensity?: "sparse" | "normal" | "dense";
  pacingPreference?: "slow" | "medium" | "fast";
  cameraMovementPreference?: "static" | "subtle" | "dynamic";
  
  // Editor
  cutFrequency?: number;
  transitionStyle?: Map<string, number>;
  
  // Audio
  voiceStyle?: Map<string, VoiceProfile>;
  musicGenrePreference?: Map<string, number>;
  musicVolumeRatio?: number;
  
  // Effects
  effectIntensity?: "subtle" | "moderate" | "bold";
  motionGraphicsStyle?: "minimal" | "standard" | "rich";
}

export interface ElementTypePreferences {
  approvedPatterns: EmbeddingCluster[];
  rejectedPatterns: EmbeddingCluster[];
  modificationRules: ModificationRule[];
}

export interface EmbeddingCluster {
  centroid: number[];
  count: number;
  variance: number;
  examples: UUID[]; // elementIds
}

export interface ModificationRule {
  pattern: string; // Description of pattern
  field: string;
  typicalChange: { from: unknown; to: unknown };
  frequency: number;
  confidence: number;
}

// ============================================================================
// Gate System
// ============================================================================

export type GateNumber = 1 | 2 | 3;

export interface GateConfig {
  gateNumber: GateNumber;
  title: string;
  description: string;
  sections: GateSection[];
  requiredApproval: "all" | "majority" | "critical_only";
}

export interface GateSection {
  id: string;
  title: string;
  component: string; // Component name for dynamic import
  required: boolean;
  collapsible: boolean;
  order: number;
}

export interface GateReviewData {
  gateNumber: GateNumber;
  productionId: UUID;
  sections: GateSectionData[];
  feedback: FeedbackEvent[];
  decision: "approve" | "request_changes" | "reject";
  modifications: Modification[];
  decidedAt?: Timestamp;
  decidedBy: string;
}

export interface GateSectionData {
  sectionId: string;
  status: "pending" | "approved" | "changes_requested" | "rejected";
  feedback: ElementFeedback[];
}

export interface ElementFeedback {
  elementId: UUID;
  elementType: ElementType;
  action: "approve" | "reject" | "modify";
  modification?: { field: string; before: unknown; after: unknown };
  comment?: string;
  rating?: 1 | 2 | 3 | 4 | 5;
  finalVersionHash?: string;
}

export interface Modification {
  elementId: UUID;
  field: string;
  before: unknown;
  after: unknown;
  reason: string;
}

export interface ChangeRequest {
  elementId: UUID;
  field: string;
  requestedValue: unknown;
  reason: string;
  priority: "low" | "medium" | "high" | "critical";
}

export interface PreferenceImpact {
  learnedPatterns: string[];
  willApplyTo: AgentName[];
  confidence: number;
}

// ============================================================================
// Configuration
// ============================================================================

export interface ProductionConfig {
  project: {
    title: string;
    goal: "explain_concept" | "tell_story" | "marketing" | "educational_series" | "social_short";
    targetAudience: string;
    maxDurationSeconds: number;
  };
  input: {
    type: InputType;
    content: string;
  };
  style: {
    preset: StylePresetName;
    mix: StyleMixRule[];
  };
  budgets: ProducerBudgets;
  audio: {
    recording: {
      mode: RecordingMode;
      sampleRate: number;
      channels: number;
      format: string;
      guideTrack: boolean;
      autoAlign: boolean;
      overlapHandling: "merge" | "sequential";
      crossfadeDurationMs: number;
    };
    processing: {
      noiseReduction: boolean;
      noiseReductionStrength: number;
      normalizeLUFS: number;
      truePeakLimit: number;
      speedRange: [number, number];
    };
    backgroundMusic: BackgroundMusicConfig;
  };
  continuity: {
    seriesMode: boolean;
    reuseCharacters: UUID[];
    reuseEnvironments: UUID[];
  };
  approval: {
    gate1: boolean;
    gate2: boolean;
    gate3: boolean;
    autoApproveIfUnderBudget: boolean;
  };
  learning: {
    enabled: boolean;
    embeddingModel: string;
    updateFrequency: "per_gate" | "per_element";
    decayFactor: number;
    minSamplesForPattern: number;
    privacy: {
      localOnly: boolean;
      exportFormat: "json";
      allowReset: boolean;
    };
  };
  gates: {
    style: "modal_overlay";
    showPreferenceImpact: boolean;
    requireAllSections: boolean;
    allowPartialApprove: boolean;
  };
}

// ============================================================================
// Utility Types
// ============================================================================

export type DeepPartial<T> = {
  [P in keyof T]?: T[P] extends object ? DeepPartial<T[P]> : T[P];
};

export type RequiredFields<T, K extends keyof T> = T & Required<Pick<T, K>>;

export type OptionalFields<T, K extends keyof T> = Omit<T, K> & Partial<Pick<T, K>>;