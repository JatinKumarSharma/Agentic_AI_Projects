export type Keyframe = {
  frame: number;
  value: number;
  easing?: string;
};

export type LayerAnimation = {
  property: 'opacity' | 'position_x' | 'position_y' | 'scale' | 'rotation';
  keyframes: Keyframe[];
};

export type ShotEffects = {
  look?: string;
  accent?: string;
  bloom?: number;
  light_sweep?: number;
  vignette?: number;
  grain?: number;
  halftone?: number;
  boil?: number;
  parallax?: number;
  depth_of_field?: number;
  smear?: number;
  easing?: string;
};

export type Layer = {
  id: string;
  zIndex: number;
  svg: string;
  width: number;
  height: number;
  position: { x: number; y: number };
  anchor?: { x: number; y: number };
  scale?: number;
  rotation?: number;
  depth?: number;
  opacity?: number;
  animations?: LayerAnimation[];
};

export type CameraKeyframe = {
  frame: number;
  x: number;
  y: number;
  scale: number;
  rotation?: number;
  easing?: string;
};

export type Shot = {
  id: string;
  startFrame: number;
  endFrame: number;
  background?: string;
  effects?: ShotEffects;
  camera?: { movement: string; keyframes: CameraKeyframe[] };
  layers: Layer[];
};

export type SceneProps = {
  fps: number;
  width: number;
  height: number;
  durationInFrames: number;
  backgroundColor: string;
  shots: Shot[];
};

export const DEFAULT_PROPS: SceneProps = {
  fps: 30,
  width: 1920,
  height: 1080,
  durationInFrames: 30,
  backgroundColor: '#0b0d12',
  shots: [],
};
