import React from 'react';
import {
  AbsoluteFill,
  Easing,
  Img,
  Sequence,
  useCurrentFrame,
} from 'remotion';
import type {
  CameraKeyframe,
  Keyframe,
  Layer,
  LayerAnimation,
  SceneProps,
  Shot,
  ShotEffects,
} from './props';

const EASINGS: Record<string, (t: number) => number> = {
  linear: (t) => t,
  ease_in: Easing.in(Easing.cubic),
  ease_out: Easing.out(Easing.cubic),
  ease_in_out: Easing.inOut(Easing.cubic),
  ease_out_back: Easing.out(Easing.back(1.4)),
  expo_out: Easing.out(Easing.exp),
  expo_in: Easing.in(Easing.exp),
  expo_in_out: Easing.inOut(Easing.exp),
  back_out: Easing.out(Easing.back(1.7)),
};

const evaluateKeyframes = (
  keyframes: Keyframe[],
  frame: number,
  fallback: number,
): number => {
  if (keyframes.length === 0) {
    return fallback;
  }
  const sorted = [...keyframes].sort((a, b) => a.frame - b.frame);
  if (frame <= sorted[0].frame) {
    return sorted[0].value;
  }
  const last = sorted[sorted.length - 1];
  if (frame >= last.frame) {
    return last.value;
  }
  for (let i = 0; i < sorted.length - 1; i++) {
    const a = sorted[i];
    const b = sorted[i + 1];
    if (frame >= a.frame && frame <= b.frame) {
      const progress = b.frame === a.frame ? 1 : (frame - a.frame) / (b.frame - a.frame);
      const ease = EASINGS[b.easing ?? 'ease_in_out'] ?? EASINGS.ease_in_out;
      return a.value + (b.value - a.value) * ease(progress);
    }
  }
  return last.value;
};

const evaluateCamera = (
  keyframes: CameraKeyframe[],
  frame: number,
): CameraKeyframe => {
  if (keyframes.length === 0) {
    return { frame, x: 0.5, y: 0.5, scale: 1, rotation: 0 };
  }
  const easing = (k: CameraKeyframe) => k.easing ?? 'ease_in_out';
  const channels: LayerAnimation[] = [
    { property: 'position_x', keyframes: keyframes.map((k) => ({ frame: k.frame, value: k.x, easing: easing(k) })) },
    { property: 'position_y', keyframes: keyframes.map((k) => ({ frame: k.frame, value: k.y, easing: easing(k) })) },
    { property: 'scale', keyframes: keyframes.map((k) => ({ frame: k.frame, value: k.scale, easing: easing(k) })) },
    { property: 'rotation', keyframes: keyframes.map((k) => ({ frame: k.frame, value: k.rotation ?? 0, easing: easing(k) })) },
  ];
  const value = (property: LayerAnimation['property'], fallback: number) => {
    const channel = channels.find((c) => c.property === property);
    return evaluateKeyframes(channel?.keyframes ?? [], frame, fallback);
  };
  return {
    frame,
    x: value('position_x', 0.5),
    y: value('position_y', 0.5),
    scale: value('scale', 1),
    rotation: value('rotation', 0),
  };
};

const hash01 = (n: number): number => {
  const x = Math.sin(n * 127.1 + 311.7) * 43758.5453;
  return x - Math.floor(x);
};

const hexToRgba = (hex: string, alpha: number): string => {
  const raw = hex.replace('#', '');
  if (raw.length !== 6) {
    return `rgba(255,255,255,${alpha})`;
  }
  const r = parseInt(raw.slice(0, 2), 16);
  const g = parseInt(raw.slice(2, 4), 16);
  const b = parseInt(raw.slice(4, 6), 16);
  return `rgba(${r},${g},${b},${alpha})`;
};

const grainUri = (seed: number): string => {
  const svg =
    '<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256">' +
    '<filter id="n" x="0" y="0" width="100%" height="100%">' +
    `<feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" seed="${seed}" stitchTiles="stitch"/>` +
    '<feColorMatrix type="saturate" values="0"/>' +
    '</filter><rect width="256" height="256" filter="url(#n)"/></svg>';
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
};

type LayerViewProps = {
  layer: Layer;
  frame: number;
  width: number;
  height: number;
  effects: ShotEffects;
};

const LayerView: React.FC<LayerViewProps> = ({ layer, frame, width, height, effects }) => {
  const valueAt = (property: LayerAnimation['property'], fallback: number, f: number) => {
    const animation = layer.animations?.find((a) => a.property === property);
    return animation ? evaluateKeyframes(animation.keyframes, f, fallback) : fallback;
  };

  const x = valueAt('position_x', layer.position.x, frame);
  const y = valueAt('position_y', layer.position.y, frame);
  const scale = valueAt('scale', layer.scale ?? 1, frame);
  const rotation = valueAt('rotation', layer.rotation ?? 0, frame);
  const opacity = valueAt('opacity', layer.opacity ?? 1, frame);
  const anchor = layer.anchor ?? { x: 0.5, y: 0.5 };

  const smear = effects.smear ?? 0;
  let smearTransform = '';
  if (smear > 0) {
    const prevX = valueAt('position_x', layer.position.x, frame - 1);
    const prevY = valueAt('position_y', layer.position.y, frame - 1);
    const dx = (x - prevX) * width;
    const dy = (y - prevY) * height;
    const speed = Math.hypot(dx, dy);
    if (speed > Math.max(8, width * 0.004)) {
      const stretch = 1 + Math.min(0.45, (speed / width) * 2.4 * smear);
      const squash = 1 / (0.5 + 0.5 * stretch);
      const angle = (Math.atan2(dy, dx) * 180) / Math.PI;
      smearTransform = ` rotate(${angle}deg) scale(${stretch}, ${squash}) rotate(${-angle}deg)`;
    }
  }

  const boil = effects.boil ?? 0;
  let boilTransform = '';
  if (boil > 0 && layer.id !== 'background') {
    const bucket = Math.floor(frame / 2.5);
    const seed = bucket * 13.7 + layer.id.length * 7.1 + layer.zIndex * 3.3;
    const jx = (hash01(seed) - 0.5) * boil * width * 0.0035;
    const jy = (hash01(seed + 1.7) - 0.5) * boil * height * 0.004;
    const jr = (hash01(seed + 3.1) - 0.5) * boil * 0.5;
    boilTransform = ` translate(${jx.toFixed(2)}px, ${jy.toFixed(2)}px) rotate(${jr.toFixed(3)}deg)`;
  }

  const transform =
    `translate(${-anchor.x * 100}%, ${-anchor.y * 100}%) scale(${scale}) rotate(${rotation}deg)` +
    smearTransform +
    boilTransform;
  const baseStyle: React.CSSProperties = {
    position: 'absolute',
    left: `${x * 100}%`,
    top: `${y * 100}%`,
    width: layer.width,
    height: layer.height,
    maxWidth: 'none',
    transform,
    transformOrigin: `${anchor.x * 100}% ${anchor.y * 100}%`,
  };

  const bloom = effects.bloom ?? 0;
  const showGlow = bloom > 0 && (layer.id === 'title' || layer.id === 'subtitle');
  return (
    <>
      {showGlow ? (
        <Img
          src={layer.svg}
          style={{
            ...baseStyle,
            opacity: opacity * Math.min(1, bloom + 0.15),
            filter: `blur(${(6 + 14 * bloom).toFixed(1)}px) brightness(1.55) saturate(1.35)`,
            mixBlendMode: 'screen',
          }}
        />
      ) : null}
      <Img src={layer.svg} style={{ ...baseStyle, opacity }} />
    </>
  );
};

const ShotView: React.FC<{ shot: Shot; width: number; height: number }> = ({ shot, width, height }) => {
  const localFrame = useCurrentFrame();
  const frame = localFrame + shot.startFrame;
  const effects = shot.effects ?? {};
  const camera = evaluateCamera(shot.camera?.keyframes ?? [], frame);
  const layers = [...shot.layers].sort((a, b) => a.zIndex - b.zIndex);

  const parallax = effects.parallax ?? 0;
  const dof = effects.depth_of_field ?? 0;
  const depthFor = (layer: Layer) =>
    parallax > 0 ? 1 + ((layer.depth ?? 1) - 1) * parallax : 1;
  const cameraTransform = (depth: number) =>
    [
      `translate(${(0.5 - camera.x) * width * depth}px, ${(0.5 - camera.y) * height * depth}px)`,
      `scale(${1 + (camera.scale - 1) * depth})`,
      `rotate(${(camera.rotation ?? 0) * depth}deg)`,
    ].join(' ');

  const duration = Math.max(1, shot.endFrame - shot.startFrame);
  const progress = Math.min(1, Math.max(0, (frame - shot.startFrame) / duration));
  const accent = effects.accent ?? '#ffd166';

  const lightSweep = effects.light_sweep ?? 0;
  const vignette = effects.vignette ?? 0;
  const grain = effects.grain ?? 0;
  const halftone = effects.halftone ?? 0;
  const dot = Math.max(5, Math.round(height / 150));

  return (
    <AbsoluteFill style={{ backgroundColor: shot.background ?? '#0b0d12', overflow: 'hidden' }}>
      {layers.map((layer) => {
        const depth = depthFor(layer);
        const blur = depth < 1 && dof > 0 ? (1 - depth) * dof * 9 : 0;
        return (
          <AbsoluteFill
            key={layer.id}
            style={{
              transform: cameraTransform(depth),
              transformOrigin: '50% 50%',
              filter: blur > 0.05 ? `blur(${blur.toFixed(2)}px)` : undefined,
            }}
          >
            <LayerView layer={layer} frame={frame} width={width} height={height} effects={effects} />
          </AbsoluteFill>
        );
      })}
      {lightSweep > 0 ? (
        <AbsoluteFill
          style={{
            background: `radial-gradient(circle at ${(24 + 52 * progress).toFixed(1)}% ${(32 + 10 * Math.sin(progress * Math.PI * 2)).toFixed(1)}%, ${hexToRgba(
              accent,
              0.32 * lightSweep,
            )} 0%, ${hexToRgba(accent, 0)} 44%)`,
            mixBlendMode: 'screen',
          }}
        />
      ) : null}
      {halftone > 0 ? (
        <AbsoluteFill
          style={{
            backgroundImage: 'radial-gradient(circle, rgba(0,0,0,0.6) 1.3px, transparent 1.8px)',
            backgroundSize: `${dot}px ${dot}px`,
            mixBlendMode: 'multiply',
            opacity: halftone * 0.38,
          }}
        />
      ) : null}
      {grain > 0 ? (
        <Img
          src={grainUri(Math.floor(frame / 2.5) % 24)}
          style={{
            position: 'absolute',
            left: 0,
            top: 0,
            width: '100%',
            height: '100%',
            maxWidth: 'none',
            objectFit: 'cover',
            mixBlendMode: 'overlay',
            opacity: Math.min(1, grain * 0.55),
          }}
        />
      ) : null}
      {vignette > 0 ? (
        <AbsoluteFill
          style={{
            background: `radial-gradient(ellipse at center, rgba(0,0,0,0) 48%, rgba(0,0,0,${(0.62 * vignette).toFixed(3)}) 100%)`,
          }}
        />
      ) : null}
    </AbsoluteFill>
  );
};

export const SceneComposition: React.FC<SceneProps> = ({ shots, backgroundColor, width, height }) => {
  return (
    <AbsoluteFill style={{ backgroundColor }}>
      {shots.map((shot) => (
        <Sequence
          key={shot.id}
          from={shot.startFrame}
          durationInFrames={Math.max(1, shot.endFrame - shot.startFrame)}
          name={shot.id}
        >
          <ShotView shot={shot} width={width} height={height} />
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};
