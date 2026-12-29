// Browser entry for @remotion/renderer. Mirrors Remotion 4's renderEntry.tsx so
// the renderer can select a composition, calculate metadata and switch modes.
import React, { useContext, useEffect, useRef, useState } from 'react';
import ReactDOM from 'react-dom/client';
import {
  continueRender as globalContinueRender,
  delayRender as globalDelayRender,
  getInputProps,
  getRemotionEnvironment,
  Internals,
  useDelayRender,
} from 'remotion';
import { NoReactInternals } from 'remotion/no-react';
import './index';

const I = Internals as any;
const win = window as any;

type BundleCompositionState = {
  type: 'composition';
  compositionName: string;
  serializedResolvedPropsWithSchema: string;
  compositionDurationInFrames: number;
  compositionFps: number;
  compositionHeight: number;
  compositionWidth: number;
  compositionDefaultCodec?: string | null;
  compositionDefaultOutName?: string | null;
  compositionDefaultVideoImageFormat?: string | null;
  compositionDefaultPixelFormat?: string | null;
  compositionDefaultProResProfile?: string | null;
  compositionDefaultSampleRate?: number | null;
};

type BundleState = BundleCompositionState | { type: 'evaluation' } | { type: 'index' };

let currentBundleMode: BundleState = { type: 'index' };
let latestRoot: React.FC | null = null;
let mediaState = { video: true, audio: true };

if (I.CSSUtils?.injectCSS && I.CSSUtils?.makeDefaultPreviewCSS) {
  I.CSSUtils.injectCSS(I.CSSUtils.makeDefaultPreviewCSS(null, '#1f2428'));
}

const GetVideoComposition: React.FC<{ state: BundleCompositionState }> = ({ state }) => {
  const { compositions, currentCompositionMetadata, canvasContent } = useContext(I.CompositionManager) as any;
  const { setCanvasContent } = useContext(I.CompositionSetters) as any;
  const portalContainer = useRef<HTMLDivElement | null>(null);
  const { delayRender, continueRender } = useDelayRender();
  const [handle] = useState(() => delayRender(`Waiting for Composition "${state.compositionName}"`));

  useEffect(() => {
    return () => continueRender(handle);
  }, [handle, continueRender]);

  useEffect(() => {
    if (compositions.length === 0) {
      return;
    }
    const foundComposition = compositions.find((c: any) => c.id === state.compositionName);
    if (!foundComposition) {
      throw new Error(
        `Found no composition with the name ${state.compositionName}. Available: ${compositions
          .map((c: any) => c.id)
          .join(', ')}`,
      );
    }
    setCanvasContent({ type: 'composition', compositionId: foundComposition.id });
  }, [compositions, state, currentCompositionMetadata, setCanvasContent]);

  useEffect(() => {
    if (!canvasContent) {
      return;
    }
    const { current } = portalContainer;
    if (!current) {
      throw new Error('portal did not render');
    }
    current.appendChild(I.portalNode());
    continueRender(handle);
    return () => {
      current.removeChild(I.portalNode());
    };
  }, [canvasContent, handle, continueRender]);

  if (!currentCompositionMetadata) {
    return null;
  }

  return <div ref={portalContainer} />;
};

const videoContainer = document.getElementById('video-container') as HTMLElement;
let reactRoot: ReturnType<typeof ReactDOM.createRoot> | null = null;

const renderToDOM = (content: React.ReactElement) => {
  if (!reactRoot) {
    reactRoot = ReactDOM.createRoot(videoContainer);
  }
  reactRoot.render(content);
};

const renderContent = (Root: React.FC) => {
  latestRoot = Root;
  const bundleMode = currentBundleMode;

  if (bundleMode.type === 'composition') {
    renderToDOM(
      <I.CompositionManagerProvider
        initialCanvasContent={null}
        onlyRenderComposition={bundleMode.compositionName}
        currentCompositionMetadata={{
          props: NoReactInternals.deserializeJSONWithSpecialTypes(
            bundleMode.serializedResolvedPropsWithSchema,
          ),
          durationInFrames: bundleMode.compositionDurationInFrames,
          fps: bundleMode.compositionFps,
          height: bundleMode.compositionHeight,
          width: bundleMode.compositionWidth,
          defaultCodec: bundleMode.compositionDefaultCodec,
          defaultOutName: bundleMode.compositionDefaultOutName,
          defaultVideoImageFormat: bundleMode.compositionDefaultVideoImageFormat,
          defaultPixelFormat: bundleMode.compositionDefaultPixelFormat,
          defaultProResProfile: bundleMode.compositionDefaultProResProfile,
          defaultSampleRate: bundleMode.compositionDefaultSampleRate,
        }}
        initialCompositions={[]}
      >
        <I.RemotionRootContexts
          frameState={null}
          audioEnabled={mediaState.audio}
          videoEnabled={mediaState.video}
          logLevel={win.remotion_logLevel ?? 'info'}
          numberOfAudioTags={0}
          audioLatencyHint={win.remotion_audioLatencyHint ?? 'interactive'}
          audioContextMode="suspend-when-idle"
          previewSampleRate={48000}
          visualModeEnabled={false}
        >
          <I.RenderAssetManagerProvider collectAssets={null}>
            <Root />
            <GetVideoComposition state={bundleMode} />
          </I.RenderAssetManagerProvider>
        </I.RemotionRootContexts>
      </I.CompositionManagerProvider>,
    );
  }

  if (bundleMode.type === 'evaluation') {
    renderToDOM(
      <I.CompositionManagerProvider
        initialCanvasContent={null}
        onlyRenderComposition={null}
        currentCompositionMetadata={null}
        initialCompositions={[]}
      >
        <I.RemotionRootContexts
          frameState={null}
          audioEnabled={mediaState.audio}
          videoEnabled={mediaState.video}
          logLevel={win.remotion_logLevel ?? 'info'}
          numberOfAudioTags={0}
          audioLatencyHint={win.remotion_audioLatencyHint ?? 'interactive'}
          audioContextMode="suspend-when-idle"
          previewSampleRate={48000}
          visualModeEnabled={false}
        >
          <I.RenderAssetManagerProvider collectAssets={null}>
            <Root />
          </I.RenderAssetManagerProvider>
        </I.RemotionRootContexts>
      </I.CompositionManagerProvider>,
    );
  }
};

const waitForRootHandle = globalDelayRender(
  'Loading root component - See https://remotion.dev/docs/troubleshooting/loading-root-component',
  { timeoutInMilliseconds: win.remotion_puppeteerTimeout ?? 15000 },
);

I.waitForRoot((Root: React.FC) => {
  renderContent(Root);
  globalContinueRender(waitForRootHandle);
});

const setBundleModeAndUpdate = (state: BundleState) => {
  currentBundleMode = state;
  const delay = globalDelayRender('Waiting for root component to load');
  I.waitForRoot((Root: React.FC) => {
    renderContent(Root);
    requestAnimationFrame(() => {
      globalContinueRender(delay);
    });
  });
};

const serialize = (data: unknown) =>
  NoReactInternals.serializeJSONWithSpecialTypes({
    data: data as Record<string, unknown>,
    indent: undefined,
    staticBase: null,
  }).serializedString;

const getUnevaluatedComps = () => {
  if (!I.getRoot()) {
    throw new Error('registerRoot() was never called.');
  }
  if (!I.compositionsRef.current) {
    throw new Error('Unexpectedly did not have a CompositionManager');
  }
  return I.compositionsRef.current.getCompositions();
};

if (typeof window !== 'undefined') {
  win.getStaticCompositions = (): Promise<any[]> => {
    const compositions = getUnevaluatedComps();
    const inputProps: Record<string, unknown> = getRemotionEnvironment().isPlayer
      ? {}
      : (getInputProps() as Record<string, unknown>) ?? {};
    return Promise.all(
      compositions.map(async (c: any) => {
        const handle = globalDelayRender(`Running calculateMetadata() for composition ${c.id}`);
        const originalProps = { ...(c.defaultProps ?? {}), ...inputProps };
        const resolved = await Promise.resolve(
          I.resolveVideoConfig({
            calculateMetadata: c.calculateMetadata,
            compositionDurationInFrames: c.durationInFrames ?? null,
            compositionFps: c.fps ?? null,
            compositionHeight: c.height ?? null,
            compositionWidth: c.width ?? null,
            signal: new AbortController().signal,
            inputProps: originalProps,
            defaultProps: c.defaultProps ?? {},
            compositionId: c.id,
          }),
        );
        globalContinueRender(handle);
        const { props, defaultProps, ...data } = resolved;
        return {
          ...data,
          serializedResolvedPropsWithCustomSchema: serialize(props),
          serializedDefaultPropsWithCustomSchema: serialize(defaultProps),
        };
      }),
    );
  };

  win.remotion_getCompositionNames = () => getUnevaluatedComps().map((c: any) => c.id);

  win.remotion_calculateComposition = async (compId: string) => {
    const compositions = getUnevaluatedComps();
    const selectedComp = compositions.find((c: any) => c.id === compId);
    if (!selectedComp) {
      throw new Error(
        `Could not find composition with ID ${compId}. Available compositions: ${compositions
          .map((c: any) => c.id)
          .join(', ')}`,
      );
    }
    const abortController = new AbortController();
    const handle = globalDelayRender(`Running calculateMetadata() for composition ${compId}`);
    const inputProps: Record<string, unknown> = getRemotionEnvironment().isPlayer
      ? {}
      : (getInputProps() as Record<string, unknown>) ?? {};
    const originalProps = { ...(selectedComp.defaultProps ?? {}), ...inputProps };
    const resolved = await Promise.resolve(
      I.resolveVideoConfig({
        calculateMetadata: selectedComp.calculateMetadata,
        compositionDurationInFrames: selectedComp.durationInFrames ?? null,
        compositionFps: selectedComp.fps ?? null,
        compositionHeight: selectedComp.height ?? null,
        compositionWidth: selectedComp.width ?? null,
        inputProps: originalProps,
        signal: abortController.signal,
        defaultProps: selectedComp.defaultProps ?? {},
        compositionId: selectedComp.id,
      }),
    );
    globalContinueRender(handle);
    const { props, defaultProps, ...data } = resolved;
    return {
      ...data,
      serializedResolvedPropsWithCustomSchema: serialize(props),
      serializedDefaultPropsWithCustomSchema: serialize(defaultProps),
    };
  };

  win.remotion_setMediaEnabled = (video: boolean, audio: boolean) => {
    mediaState = { video, audio };
    if (latestRoot) {
      renderContent(latestRoot);
    }
  };

  win.remotion_setBundleMode = setBundleModeAndUpdate;
}
