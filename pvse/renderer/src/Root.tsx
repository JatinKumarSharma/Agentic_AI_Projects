import React from 'react';
import { Composition } from 'remotion';
import { SceneComposition } from './SceneComposition';
import { DEFAULT_PROPS, type SceneProps } from './props';

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="Scene"
      component={SceneComposition}
      width={DEFAULT_PROPS.width}
      height={DEFAULT_PROPS.height}
      fps={DEFAULT_PROPS.fps}
      durationInFrames={DEFAULT_PROPS.durationInFrames}
      defaultProps={DEFAULT_PROPS}
      calculateMetadata={({ props }: { props: SceneProps }) => ({
        fps: props.fps ?? DEFAULT_PROPS.fps,
        width: props.width ?? DEFAULT_PROPS.width,
        height: props.height ?? DEFAULT_PROPS.height,
        durationInFrames: Math.max(1, props.durationInFrames ?? DEFAULT_PROPS.durationInFrames),
      })}
    />
  );
};
