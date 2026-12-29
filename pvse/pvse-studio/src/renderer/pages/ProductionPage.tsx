import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Clapperboard,
  Clock,
  Download,
  FileText,
  Film,
  Image as ImageIcon,
  Loader2,
  RotateCcw,
  XCircle,
} from 'lucide-react';
import {
  api,
  mediaUrl,
  type ProductionDetail,
  type SceneView,
  type StageView,
} from '../lib/api';

const STAGE_NOTES: Record<string, string> = {
  script: 'Turns your idea into a title, scenes and narration.',
  storyboard: 'Draws one frame for every scene, ready to be animated.',
  render: 'Turns the frames into one MP4 video file.',
};

const STAGE_ICONS: Record<string, typeof FileText> = {
  script: FileText,
  storyboard: ImageIcon,
  render: Film,
};

const SHAPE_LABELS: Record<string, string> = {
  '16:9': 'Wide',
  '9:16': 'Vertical',
  '1:1': 'Square',
};

const STYLE_LABELS: Record<string, string> = {
  cinematic: 'Cinematic',
  documentary: 'Documentary',
  minimal: 'Minimal',
  ad: 'Ad',
};

function aspectStyle(aspect: string): { aspectRatio: string } {
  return { aspectRatio: aspect.replace(':', ' / ') };
}

function progressSummary(production: ProductionDetail): { line: string; note: string } {
  const scenes = production.scenes ?? [];
  const drawn = scenes.filter((scene) => scene.preview_ready).length;
  const total = scenes.length;

  if (production.review) {
    return {
      line: `Waiting for your approval — ${production.review.title}`,
      note: 'Open the run to review the output, then approve it or ask for changes.',
    };
  }
  if (production.status === 'queued') {
    return { line: 'Getting ready…', note: 'Your video is next in line and will start in a moment.' };
  }
  if (production.status === 'completed') {
    return { line: 'Your video is ready.', note: 'Watch it below, then download the MP4 to keep or share it.' };
  }
  if (production.status === 'failed') {
    return { line: 'This video could not be finished.', note: 'Read the message below to see what went wrong.' };
  }

  switch (production.stage) {
    case 'script':
      return { line: 'Writing the script…', note: 'Turning your idea into scenes and narration.' };
    case 'storyboard':
      if (total > 0 && drawn < total) {
        return {
          line: `Drawing the storyboard — ${drawn} of ${total} frames ready`,
          note: 'Each scene gets its own frame. They appear below as they finish.',
        };
      }
      if (total > 0) {
        return { line: 'Storyboard ready', note: 'Next, the frames are turned into a video.' };
      }
      return { line: 'Drawing the storyboard…', note: 'Each scene gets its own frame. They appear below as they finish.' };
    case 'render':
      return {
        line: `Rendering the video — ${production.progress}%`,
        note: 'Fitting the frames together into one MP4 file. This is the longest step.',
      };
    default:
      return { line: 'Getting ready…', note: 'Preparing the studio for your idea.' };
  }
}

export function ProductionPage() {
  const { productionId } = useParams<{ productionId: string }>();
  const navigate = useNavigate();
  const [production, setProduction] = useState<ProductionDetail | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!productionId) return;
    try {
      const detail = await api.getProduction(productionId);
      setProduction(detail);
      setLoadError(null);
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : 'Could not load this video.');
    }
  }, [productionId]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (!production) return;
    if (production.status === 'completed' || production.status === 'failed' || production.review) return;
    const timer = window.setInterval(() => void load(), 1200);
    return () => window.clearInterval(timer);
  }, [production, load]);

  if (!production) {
    return (
      <div className="mx-auto flex w-full max-w-4xl flex-col items-start gap-4">
        <Link
          to="/"
          className="inline-flex items-center gap-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Produce
        </Link>
        {loadError ? (
          <div className="flex w-full items-start gap-3 rounded-2xl border border-destructive/40 bg-destructive/10 px-4 py-4 text-sm">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-destructive" />
            <div className="space-y-1">
              <p className="font-medium">This video could not be loaded.</p>
              <p className="break-words text-xs text-muted-foreground">{loadError}</p>
            </div>
          </div>
        ) : (
          <div className="flex items-center gap-2 text-sm text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" />
            Loading your video…
          </div>
        )}
      </div>
    );
  }

  const scenes = production.scenes ?? [];
  const drawn = scenes.filter((scene) => scene.preview_ready).length;
  const summary = progressSummary(production);
  const completed = production.status === 'completed';
  const failed = production.status === 'failed';
  const progressValue = completed ? 100 : Math.max(0, Math.min(100, production.progress));
  const videoSrc = mediaUrl(production.output_url);
  const downloadSrc = mediaUrl(production.download_url ?? production.output_url);
  const poster = mediaUrl(scenes.find((scene) => scene.preview_ready)?.preview_url);

  return (
    <div className="mx-auto w-full max-w-5xl space-y-8">
      <header className="space-y-3">
        <Link
          to="/"
          className="inline-flex items-center gap-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Produce
        </Link>
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="min-w-0 space-y-1">
            <p className="text-xs font-medium uppercase tracking-[0.18em] text-muted-foreground">
              {completed
                ? 'Finished video'
                : failed
                  ? 'Video not finished'
                  : production.review
                    ? 'Waiting for you'
                    : 'Making your video'}
            </p>
            <h1 className="break-words font-display text-2xl font-semibold leading-tight tracking-tight md:text-4xl">
              {production.title || 'Untitled video'}
            </h1>
          </div>
          <p className="text-xs text-muted-foreground">
            {production.duration_seconds}s · {SHAPE_LABELS[production.aspect] ?? production.aspect} ·{' '}
            {STYLE_LABELS[production.style] ?? production.style}
          </p>
        </div>
        {production.idea && (
          <p className="max-w-3xl text-sm leading-relaxed text-muted-foreground">
            <span className="text-foreground">Your idea: </span>
            {production.idea}
          </p>
        )}
      </header>

      <section
        aria-live="polite"
        className={`rounded-2xl border bg-card/85 p-5 shadow-xl shadow-black/20 md:p-6 ${
          failed
            ? 'border-destructive/40'
            : completed
              ? 'border-emerald-500/40'
              : production.review
                ? 'border-amber-500/40'
                : 'border-primary/30'
        }`}
      >
        <div className="flex items-start gap-3">
          {completed ? (
            <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-500" />
          ) : failed ? (
            <XCircle className="mt-0.5 h-5 w-5 shrink-0 text-destructive" />
          ) : production.review ? (
            <Clock className="mt-0.5 h-5 w-5 shrink-0 text-amber-500" />
          ) : (
            <Loader2 className="mt-0.5 h-5 w-5 shrink-0 animate-spin text-primary" />
          )}
          <div className="min-w-0 flex-1 space-y-1">
            <p className="font-display text-lg font-semibold leading-snug tracking-tight md:text-xl">
              {summary.line}
            </p>
            <p className="text-sm leading-relaxed text-muted-foreground">{summary.note}</p>
            {production.review && (
              <Link
                to={production.review.run_url}
                className="inline-flex items-center gap-1.5 pt-1 text-sm font-medium text-primary underline-offset-4 hover:underline"
              >
                Review and approve
              </Link>
            )}
          </div>
        </div>

        {!failed && !production.review && (
          <div
            className="mt-4 h-1.5 w-full overflow-hidden rounded-full bg-muted"
            role="progressbar"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={progressValue}
            aria-label="Overall progress"
          >
            <div
              className="h-full rounded-full bg-primary transition-all duration-700 ease-out"
              style={{ width: `${progressValue}%` }}
            />
          </div>
        )}

        {failed && production.error && (
          <p className="mt-4 break-words rounded-xl border border-destructive/30 bg-destructive/10 px-4 py-3 font-mono text-xs leading-relaxed text-muted-foreground">
            {production.error}
          </p>
        )}

        <ol className="mt-6 grid gap-3 sm:grid-cols-3">
          {production.stages.map((stage) => (
            <StageStep key={stage.id} stage={stage} />
          ))}
        </ol>

        {failed && (
          <div className="mt-5 flex flex-wrap gap-3 border-t pt-5">
            <button
              type="button"
              onClick={() => navigate('/')}
              className="inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground transition-all hover:brightness-105"
            >
              <RotateCcw className="h-4 w-4" />
              Try again
            </button>
          </div>
        )}
      </section>

      {completed && videoSrc && (
        <section className="space-y-4">
          <div className="overflow-hidden rounded-2xl border bg-black">
            <video
              key={videoSrc}
              src={videoSrc}
              poster={poster ?? undefined}
              controls
              playsInline
              className="mx-auto max-h-[72vh] w-full bg-black object-contain"
            >
              Your browser cannot play this video. Use the download button below.
            </video>
          </div>
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-sm leading-relaxed text-muted-foreground">
              The MP4 file plays on phones, browsers and YouTube.
            </p>
            <div className="flex flex-wrap gap-3">
              <button
                type="button"
                onClick={() => navigate('/')}
                className="inline-flex items-center gap-2 rounded-xl border px-4 py-2.5 text-sm font-medium text-foreground transition-colors hover:border-primary/50"
              >
                <RotateCcw className="h-4 w-4" />
                Make another
              </button>
              {downloadSrc && (
                <a
                  href={downloadSrc}
                  download
                  className="inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground transition-all hover:brightness-105"
                >
                  <Download className="h-4 w-4" />
                  Download MP4
                </a>
              )}
            </div>
          </div>
        </section>
      )}

      <section className="space-y-4">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <div>
            <h2 className="font-display text-xl font-semibold tracking-tight">Storyboard</h2>
            <p className="text-sm text-muted-foreground">
              {scenes.length === 0
                ? 'One frame per scene, drawn as the script is written.'
                : completed
                  ? `${scenes.length} scenes — what appears on screen and what is said in each one.`
                  : `${drawn} of ${scenes.length} frames drawn so far.`}
            </p>
          </div>
          {production.provider && (
            <p className="text-xs text-muted-foreground">Script by {production.provider}</p>
          )}
        </div>

        {scenes.length === 0 ? (
          <div className="flex flex-col items-center gap-2 rounded-2xl border border-dashed px-6 py-10 text-center">
            <Clapperboard className="h-5 w-5 text-muted-foreground" />
            <p className="text-sm font-medium">The scenes will appear here</p>
            <p className="max-w-sm text-xs leading-relaxed text-muted-foreground">
              First the script is written. Then each scene gets a frame, and you can watch them
              arrive one by one.
            </p>
          </div>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {scenes.map((scene) => (
              <SceneCard
                key={scene.index}
                scene={scene}
                aspect={production.aspect}
                drawing={production.status === 'running' && !scene.preview_ready}
              />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

function StageStep({ stage }: { stage: StageView }) {
  const Icon = STAGE_ICONS[stage.id] ?? Clapperboard;
  const done = stage.status === 'done';
  const active = stage.status === 'active';
  const failed = stage.status === 'failed';

  return (
    <li
      className={`flex gap-3 rounded-xl border px-3 py-3 ${
        active
          ? 'border-primary/50 bg-primary/5'
          : failed
            ? 'border-destructive/40 bg-destructive/10'
            : done
              ? 'border-border bg-background/40'
              : 'border-border/60 opacity-60'
      }`}
    >
      <span
        className={`mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg ${
          done
            ? 'bg-primary/15 text-primary'
            : active
              ? 'bg-primary text-primary-foreground'
              : failed
                ? 'bg-destructive/15 text-destructive'
                : 'bg-muted text-muted-foreground'
        }`}
      >
        {done ? (
          <CheckCircle2 className="h-4 w-4" />
        ) : failed ? (
          <XCircle className="h-4 w-4" />
        ) : active ? (
          <Loader2 className="h-4 w-4 animate-spin" />
        ) : (
          <Icon className="h-4 w-4" />
        )}
      </span>
      <span className="min-w-0">
        <span className={`block text-sm font-medium ${active ? 'text-primary' : ''}`}>
          {stage.label}
        </span>
        <span className="block text-xs leading-relaxed text-muted-foreground">
          {STAGE_NOTES[stage.id] ?? ''}
        </span>
      </span>
    </li>
  );
}

function SceneCard({
  scene,
  aspect,
  drawing,
}: {
  scene: SceneView;
  aspect: string;
  drawing: boolean;
}) {
  const preview = mediaUrl(scene.preview_url);

  return (
    <article className="overflow-hidden rounded-2xl border bg-card/85">
      <div className="relative w-full overflow-hidden bg-black/40" style={aspectStyle(aspect)}>
        {preview ? (
          <img
            src={preview}
            alt={`Storyboard frame for scene ${scene.index + 1}: ${scene.title}`}
            className="h-full w-full object-contain"
          />
        ) : (
          <div className="flex h-full w-full flex-col items-center justify-center gap-2 text-xs text-muted-foreground">
            {drawing ? (
              <>
                <Loader2 className="h-5 w-5 animate-spin text-primary" />
                Drawing this frame…
              </>
            ) : (
              <>
                <ImageIcon className="h-5 w-5" />
                Waiting its turn
              </>
            )}
          </div>
        )}
      </div>
      <div className="space-y-3 p-4">
        <div className="flex items-center justify-between gap-2">
          <p className="text-xs font-medium uppercase tracking-[0.14em] text-muted-foreground">
            Scene {scene.index + 1}
          </p>
          <span className="rounded-full border px-2 py-0.5 font-mono text-[11px] text-muted-foreground">
            {scene.duration_seconds}s
          </span>
        </div>
        <div>
          <p className="text-[11px] font-medium uppercase tracking-[0.14em] text-primary">On screen</p>
          <p className="mt-0.5 break-words font-display text-base font-semibold leading-snug">
            {scene.on_screen_text || scene.title}
          </p>
        </div>
        <div>
          <p className="text-[11px] font-medium uppercase tracking-[0.14em] text-muted-foreground">
            Narration
          </p>
          <p className="mt-0.5 break-words text-sm leading-relaxed text-muted-foreground">
            {scene.narration || '—'}
          </p>
        </div>
      </div>
    </article>
  );
}
