import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { AlertCircle, CheckCircle2, Circle, Loader2, Pause, Play, Sparkles } from 'lucide-react';
import {
  api,
  mediaUrl,
  runsApi,
  type ColonyCritique,
  type LineInfo,
  type LineQuestion,
  type PlatformRecommendation,
  type RunDetail,
  type RunStation,
  type RunSummary,
} from '../lib/api';
import { useLanguage } from '../i18n/LanguageContext';

function ReviewGuide() {
  const { t } = useLanguage();
  const steps = [t('review.g1'), t('review.g2'), t('review.g3'), t('review.g4')];
  return (
    <section className="space-y-3 rounded-2xl border bg-card/60 p-5 md:p-7">
      <h2 className="font-display text-lg font-semibold">{t('review.guide')}</h2>
      <p className="text-sm text-muted-foreground">{t('review.title')}</p>
      <ol className="grid gap-3 sm:grid-cols-2">
        {steps.map((step, index) => (
          <li key={index} className="flex gap-3 rounded-xl border bg-background/70 p-3 text-sm">
            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-primary/15 text-xs font-semibold text-primary">
              {index + 1}
            </span>
            <span>{step}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}

const PLATFORM_LABELS: Record<string, string> = {
  all: 'All platforms',
  youtube: 'YouTube',
  youtube_shorts: 'YouTube Shorts',
  tiktok: 'TikTok',
  instagram_reels: 'Instagram Reels',
  facebook: 'Facebook',
  linkedin: 'LinkedIn',
  x: 'X (Twitter)',
};

function stateIcon(state: RunStation['state']) {
  if (state === 'passed' || state === 'superseded') return <CheckCircle2 className="h-4 w-4 text-emerald-500" />;
  if (state === 'failed') return <AlertCircle className="h-4 w-4 text-destructive" />;
  if (state === 'needs_review' || state === 'running') return <Loader2 className="h-4 w-4 animate-spin text-primary" />;
  return <Circle className="h-4 w-4 text-muted-foreground" />;
}

function PlanPreview({ plan }: { plan: Record<string, any> }) {
  const scenes: any[] = plan.scenes ?? [];
  return (
    <div className="space-y-3 rounded-xl border bg-card/60 p-4">
      <p className="font-medium">{plan.title}</p>
      {plan.logline && <p className="text-sm text-muted-foreground">{plan.logline}</p>}
      {scenes.length > 0 && (
        <ol className="space-y-2 text-sm">
          {scenes.map((scene, i) => (
            <li key={i} className="flex flex-wrap gap-x-3 gap-y-1 rounded-lg border px-3 py-2">
              <span className="font-mono text-xs text-primary">{String(i + 1).padStart(2, '0')}</span>
              <span className="font-medium">{scene.title}</span>
              <span className="text-muted-foreground">{scene.duration_seconds}s</span>
              <span className="w-full text-muted-foreground">“{scene.on_screen_text}”</span>
            </li>
          ))}
        </ol>
      )}
      {scenes.length === 0 && plan.brief && (
        <dl className="grid gap-x-4 gap-y-1 text-sm sm:grid-cols-2">
          {Object.entries(plan.brief as Record<string, unknown>).map(([key, value]) => (
            <div key={key} className="flex gap-2">
              <dt className="text-muted-foreground">{key.replace(/_/g, ' ')}</dt>
              <dd className="font-medium">{typeof value === 'object' && value !== null ? JSON.stringify(value) : String(value)}</dd>
            </div>
          ))}
        </dl>
      )}
    </div>
  );
}

const SCENES_PER_PAGE = 8;

function PlanEditor({
  plan,
  busy,
  onSave,
  onCancel,
}: {
  plan: Record<string, any>;
  busy: boolean;
  onSave: (edits: Record<string, unknown>) => void;
  onCancel: () => void;
}) {
  const [title, setTitle] = useState<string>(String(plan.title ?? ''));
  const [logline, setLogline] = useState<string>(String(plan.logline ?? ''));
  const [scenes, setScenes] = useState<any[]>(() => (plan.scenes ?? []).map((scene: any) => ({ ...scene })));
  const [page, setPage] = useState(0);

  const pages = Math.max(1, Math.ceil(scenes.length / SCENES_PER_PAGE));
  const start = page * SCENES_PER_PAGE;
  const visible = scenes.slice(start, start + SCENES_PER_PAGE);
  const totalDuration = scenes.reduce((sum, scene) => sum + (Number(scene.duration_seconds) || 0), 0);
  const plannedDuration = Number(plan.duration_seconds) || 0;
  const durationOff = Math.abs(totalDuration - plannedDuration) > 0.51;

  const updateScene = (index: number, patch: Record<string, unknown>) => {
    setScenes((previous) => previous.map((scene, i) => (i === index ? { ...scene, ...patch } : scene)));
  };

  const titleError = title.trim().length === 0 ? 'Give the video a title.' : null;
  const loglineError = logline.trim().length === 0 ? 'Write a one-line summary.' : null;
  const sceneErrors = scenes.map((scene) => {
    const duration = Number(scene.duration_seconds);
    if (!String(scene.title ?? '').trim()) return 'Scene needs a title.';
    if (!String(scene.on_screen_text ?? '').trim()) return 'Add the text shown on screen.';
    if (!Number.isFinite(duration) || duration < 0.5) return 'Duration must be at least 0.5 seconds.';
    return null;
  });
  const hasErrors = Boolean(titleError || loglineError || sceneErrors.some(Boolean));
  const firstErrorPage = Math.floor(sceneErrors.findIndex(Boolean) / SCENES_PER_PAGE);

  const save = () => {
    if (hasErrors) {
      if (firstErrorPage >= 0) setPage(firstErrorPage);
      return;
    }
    onSave({
      title: title.trim(),
      logline: logline.trim(),
      scenes: scenes.map((scene) => ({
        ...scene,
        title: String(scene.title).trim(),
        on_screen_text: String(scene.on_screen_text).trim(),
        narration: String(scene.narration ?? '').trim(),
        duration_seconds: Number(scene.duration_seconds),
      })),
    });
  };

  return (
    <div className="space-y-4 rounded-xl border bg-card/60 p-4">
      <div className="grid gap-3">
        <label className="flex flex-col gap-1 text-xs text-muted-foreground">
          Title
          <input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className={field}
            aria-invalid={Boolean(titleError)}
          />
          {titleError && <span className="text-destructive">{titleError}</span>}
        </label>
        <label className="flex flex-col gap-1 text-xs text-muted-foreground">
          Logline
          <input
            value={logline}
            onChange={(e) => setLogline(e.target.value)}
            className={field}
            aria-invalid={Boolean(loglineError)}
          />
          {loglineError && <span className="text-destructive">{loglineError}</span>}
        </label>
      </div>

      {scenes.length > 0 && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
            <span>
              Scenes {start + 1}–{Math.min(start + SCENES_PER_PAGE, scenes.length)} of {scenes.length}
            </span>
            <span className={durationOff ? 'text-amber-600' : ''}>
              Total {totalDuration.toFixed(1)} s · planned {plannedDuration.toFixed(1)} s
            </span>
          </div>
          {visible.map((scene, offset) => {
            const index = start + offset;
            const error = sceneErrors[index];
            return (
              <div key={index} className="space-y-2 rounded-lg border p-3">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs text-primary">{String(index + 1).padStart(2, '0')}</span>
                  <input
                    value={String(scene.title ?? '')}
                    onChange={(e) => updateScene(index, { title: e.target.value })}
                    className={`${field} min-w-0 flex-1`}
                    aria-label={`Scene ${index + 1} title`}
                    aria-invalid={Boolean(error)}
                  />
                  <input
                    type="number"
                    min={0.5}
                    step={0.5}
                    value={String(scene.duration_seconds ?? '')}
                    onChange={(e) => updateScene(index, { duration_seconds: Number(e.target.value) })}
                    className={`${field} w-24`}
                    aria-label={`Scene ${index + 1} duration in seconds`}
                  />
                  <span className="text-xs text-muted-foreground">s</span>
                </div>
                <input
                  value={String(scene.on_screen_text ?? '')}
                  onChange={(e) => updateScene(index, { on_screen_text: e.target.value })}
                  className={`${field} w-full`}
                  aria-label={`Scene ${index + 1} on-screen text`}
                  placeholder="Text shown on screen"
                />
                <textarea
                  value={String(scene.narration ?? '')}
                  onChange={(e) => updateScene(index, { narration: e.target.value })}
                  rows={2}
                  className={`${field} w-full`}
                  aria-label={`Scene ${index + 1} narration`}
                  placeholder="Narration"
                />
                {error && <p className="text-xs text-destructive">{error}</p>}
              </div>
            );
          })}
          {pages > 1 && (
            <div className="flex items-center justify-between gap-3">
              <button
                type="button"
                disabled={page === 0}
                onClick={() => setPage((p) => Math.max(0, p - 1))}
                className="rounded-lg border px-3 py-2 text-xs font-medium disabled:opacity-40"
              >
                Previous scenes
              </button>
              <span className="text-xs text-muted-foreground">
                Page {page + 1} of {pages}
              </span>
              <button
                type="button"
                disabled={page >= pages - 1}
                onClick={() => setPage((p) => Math.min(pages - 1, p + 1))}
                className="rounded-lg border px-3 py-2 text-xs font-medium disabled:opacity-40"
              >
                Next scenes
              </button>
            </div>
          )}
        </div>
      )}

      <div className="flex flex-wrap gap-3">
        <button
          type="button"
          disabled={busy}
          onClick={save}
          className="rounded-xl bg-primary px-5 py-2.5 text-sm font-semibold text-primary-foreground disabled:opacity-50"
        >
          Save edits and continue
        </button>
        <button
          type="button"
          disabled={busy}
          onClick={onCancel}
          className="rounded-xl border px-5 py-2.5 text-sm font-medium disabled:opacity-50"
        >
          Cancel editing
        </button>
      </div>
      {durationOff && (
        <p className="text-xs text-amber-600">
          The scene durations no longer add up to the planned {plannedDuration.toFixed(1)} s. The next station will
          check the total before rendering.
        </p>
      )}
    </div>
  );
}

const field = 'rounded-lg border bg-background px-3 py-2 text-sm';

function isNumericQuestion(q: LineQuestion): boolean {
  return typeof q.min === 'number' || typeof q.max === 'number' || typeof q.default === 'number';
}

function QuestionField({
  question,
  value,
  onChange,
}: {
  question: LineQuestion;
  value: string;
  onChange: (value: string) => void;
}) {
  const label = question.question ?? question.label ?? question.key;
  if (question.options && question.options.length > 0) {
    return (
      <label className="flex flex-col gap-1 text-xs text-muted-foreground">
        {label}
        <select value={value} onChange={(e) => onChange(e.target.value)} className={field} aria-label={label}>
          {question.options.map((option) => (
            <option key={String(option)} value={String(option)}>
              {question.key === 'platform' ? (PLATFORM_LABELS[String(option)] ?? String(option)) : String(option)}
            </option>
          ))}
        </select>
      </label>
    );
  }
  if (isNumericQuestion(question)) {
    return (
      <label className="flex flex-col gap-1 text-xs text-muted-foreground">
        {label}
        <input
          type="number"
          min={question.min}
          max={question.max}
          step="any"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          className={`${field} w-28`}
          aria-label={label}
        />
      </label>
    );
  }
  const long = question.key === 'idea' || question.key === 'prompt' || question.key === 'brief';
  return (
    <label className="flex flex-col gap-1 text-xs text-muted-foreground">
      {label}
      {long ? (
        <textarea
          rows={4}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          placeholder={label}
          className="w-full rounded-xl border bg-background px-3 py-2 text-sm"
          aria-label={label}
        />
      ) : (
        <input
          type="text"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          className={`${field} w-full`}
          aria-label={label}
        />
      )}
    </label>
  );
}

function NewRunForm() {
  const { t } = useLanguage();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [lines, setLines] = useState<LineInfo[]>([]);
  const [lineId, setLineId] = useState(() => searchParams.get('line') ?? '');
  const [values, setValues] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [advice, setAdvice] = useState<PlatformRecommendation | null>(null);
  const [adviceBusy, setAdviceBusy] = useState(false);
  const [adviceError, setAdviceError] = useState<string | null>(null);
  const [acceptAdvice, setAcceptAdvice] = useState(true);

  useEffect(() => {
    runsApi
      .lines()
      .then((res) => {
        setLines(res.lines);
        setLineId((current) => current || res.lines[0]?.id || '');
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Could not load the production lines.'));
  }, []);

  const line = lines.find((item) => item.id === lineId);
  const layers = (line?.questions ?? [])
    .map((layer) => ({
      ...layer,
      questions: layer.questions.filter(
        (q) => !q.fixed && !Array.isArray(q.default) && q.key !== 'accept_platform_advice',
      ),
    }))
    .filter((layer) => layer.questions.length > 0);

  useEffect(() => {
    if (!line) return;
    const next: Record<string, string> = {};
    for (const layer of line.questions) {
      for (const q of layer.questions) {
        if (q.fixed || Array.isArray(q.default)) continue;
        const usable = isNumericQuestion(q) ? typeof q.default === 'number' : q.default !== null && q.default !== undefined;
        next[q.key] = usable ? String(q.default) : '';
      }
    }
    setValues(next);
    setAcceptAdvice(true);
    setAdvice(null);
  }, [line]);

  const hasPlatform = line?.brief_keys?.includes('platform') ?? false;
  const platformValue = values.platform || 'all';
  const aspectValue = values.aspect || '';
  const durationValue = values.duration_seconds || '';

  useEffect(() => {
    if (!line || !hasPlatform) {
      setAdvice(null);
      return;
    }
    let cancelled = false;
    setAdviceBusy(true);
    setAdviceError(null);
    const brief: Record<string, unknown> = {};
    if (aspectValue) brief.aspect = aspectValue;
    if (durationValue !== '' && !Number.isNaN(Number(durationValue))) brief.duration_seconds = Number(durationValue);
    api.platformRecommendation({ platform: platformValue, line: line.id, brief })
      .then((result) => {
        if (!cancelled) setAdvice(result);
      })
      .catch((err) => {
        if (!cancelled) setAdviceError(err instanceof Error ? err.message : 'Could not load platform advice.');
      })
      .finally(() => {
        if (!cancelled) setAdviceBusy(false);
      });
    return () => {
      cancelled = true;
    };
  }, [line, hasPlatform, platformValue, aspectValue, durationValue]);

  const needsIdea = line?.brief_keys?.includes('idea') ?? false;
  const ideaTooShort = needsIdea && (values.idea ?? '').trim().length < 3;

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (busy || !line || ideaTooShort) return;
    const brief: Record<string, unknown> = {};
    const answers: Record<string, unknown> = {};
    const briefKeys = line.brief_keys ?? [];
    for (const layer of layers) {
      for (const q of layer.questions) {
        const raw = (values[q.key] ?? '').trim();
        if (!raw) continue;
        const parsed: unknown = isNumericQuestion(q) ? Number(raw) : raw;
        if (briefKeys.includes(q.key)) brief[q.key] = parsed;
        else if (briefKeys.includes('answers')) answers[q.key] = parsed;
        else brief[q.key] = parsed;
      }
    }
    if (Object.keys(answers).length > 0) brief.answers = answers;
    if (briefKeys.includes('platform')) {
      brief.platform = platformValue;
      brief.accept_platform_advice = acceptAdvice;
    }
    setBusy(true);
    setError(null);
    try {
      const run = await runsApi.create(line.id, brief);
      navigate(`/runs/${run.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not start the run.');
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="space-y-4 rounded-2xl border bg-card/60 p-5 md:p-7">
      <h1 className="font-display text-2xl font-semibold">Produce with review</h1>
      <p className="text-sm text-muted-foreground">
        Pick a production line and answer its questions. Every station's output is checked automatically, and you
        approve the checkpoints before the video is rendered.
      </p>
      <label className="flex flex-col gap-1 text-xs text-muted-foreground">
        Production line
        <select
          value={lineId}
          onChange={(e) => setLineId(e.target.value)}
          className={`${field} w-full sm:w-72`}
          aria-label="Production line"
        >
          {lines.map((item) => (
            <option key={item.id} value={item.id}>
              {item.title}
            </option>
          ))}
        </select>
      </label>
      {line && (
        <p className="text-xs text-muted-foreground">
          {line.stations.map((station) => `${station.title}${station.checkpoint ? ' ★' : ''}`).join(' → ')}
        </p>
      )}
      {layers.map((layer) => (
        <fieldset key={layer.id} className="space-y-2 rounded-xl border p-4">
          <legend className="px-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">
            {layer.id}
          </legend>
          <div className="grid gap-3 sm:grid-cols-2">
            {layer.questions.map((q) => (
              <QuestionField
                key={q.key}
                question={q}
                value={values[q.key] ?? ''}
                onChange={(value) => setValues((current) => ({ ...current, [q.key]: value }))}
              />
            ))}
          </div>
        </fieldset>
      ))}
      {line && hasPlatform && (
        <div className="space-y-3 rounded-xl border bg-card/60 p-4">
          <div className="flex flex-wrap items-center gap-2">
            <Sparkles className="h-4 w-4 text-primary" />
            <p className="text-sm font-medium">
              Platform advice{advice ? ` · ${advice.label}` : ''}
            </p>
            {advice && !advice.changes_any && (
              <span className="rounded-full bg-muted px-2 py-0.5 text-[10px] text-muted-foreground">
                your settings already fit
              </span>
            )}
          </div>
          {adviceBusy && !advice && (
            <p className="flex items-center gap-2 text-xs text-muted-foreground">
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
              Checking what suits {PLATFORM_LABELS[platformValue] ?? platformValue}…
            </p>
          )}
          {adviceError && (
            <p className="text-xs text-muted-foreground">{adviceError} You can still start the run; your settings stay as entered.</p>
          )}
          {advice && (
            <>
              <ul className="space-y-2 text-xs">
                {advice.suggestions.map((item) => (
                  <li key={item.key} className="rounded-lg border bg-background/60 px-3 py-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-medium">{item.label}</span>
                      {item.key === 'hook' ? (
                        <span className="text-muted-foreground">{String(item.recommended)}</span>
                      ) : item.changes ? (
                        <span className="font-mono">
                          {item.current !== null && item.current !== undefined ? `${item.current} → ` : '→ '}
                          {String(item.recommended)}
                        </span>
                      ) : (
                        <span className="font-mono text-muted-foreground">{String(item.recommended)}</span>
                      )}
                      {item.key !== 'hook' && (
                        <span
                          className={`rounded-full px-1.5 py-0.5 text-[10px] font-semibold ${
                            item.changes
                              ? 'bg-primary/15 text-primary'
                              : 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-400'
                          }`}
                        >
                          {item.changes ? 'recommended change' : 'fits'}
                        </span>
                      )}
                    </div>
                    <p className="mt-1 text-muted-foreground">{item.reason}</p>
                  </li>
                ))}
              </ul>
              {advice.tips.length > 0 && (
                <div className="text-xs text-muted-foreground">
                  <p className="font-medium text-foreground">Tips for {advice.label}</p>
                  <ul className="mt-1 list-disc space-y-0.5 pl-4">
                    {advice.tips.map((tip) => (
                      <li key={tip}>{tip}</li>
                    ))}
                  </ul>
                </div>
              )}
              <label className="flex items-start gap-2 text-xs">
                <input
                  type="checkbox"
                  checked={acceptAdvice}
                  onChange={(event) => setAcceptAdvice(event.target.checked)}
                  className="mt-0.5"
                />
                <span>
                  Accept the platform recommendations
                  <span className="block text-muted-foreground">
                    {acceptAdvice
                      ? `When the run starts, the agent will use ${advice.recommended.aspect ?? 'your aspect ratio'} and ${
                          advice.recommended.duration_seconds
                        } s, and aim the first 3 seconds at ${advice.label}.`
                      : 'Your aspect ratio, length and brief stay exactly as entered.'}
                  </span>
                </span>
              </label>
            </>
          )}
        </div>
      )}
      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm">
          <AlertCircle className="h-4 w-4 text-destructive" />
          {error}
        </div>
      )}
      <div className="flex flex-wrap items-center gap-4">
        <button
          type="submit"
          disabled={busy || !line || ideaTooShort}
          className="inline-flex items-center gap-2 rounded-xl bg-primary px-5 py-3 text-sm font-semibold text-primary-foreground disabled:opacity-50"
        >
          {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
          Start run
        </button>
        <Link to="/" className="text-sm text-muted-foreground underline-offset-4 hover:underline">
          Back to dashboard
        </Link>
      </div>
    </form>
  );
}

function runStatusBadge(status: string): { label: string; className: string } {
  if (status === 'awaiting_user') return { label: 'Needs your review', className: 'bg-amber-500/15 text-amber-600' };
  if (status === 'paused') return { label: 'Paused', className: 'bg-violet-500/15 text-violet-600' };
  if (status === 'done') return { label: 'Ready', className: 'bg-emerald-500/15 text-emerald-600' };
  if (status === 'failed') return { label: 'Failed', className: 'bg-destructive/15 text-destructive' };
  if (status === 'running') return { label: 'Running', className: 'bg-sky-500/15 text-sky-600' };
  return { label: status.replace('_', ' '), className: 'bg-muted text-muted-foreground' };
}

function RecentRuns() {
  const { t } = useLanguage();
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState<string | null>(null);

  const remove = async (id: string) => {
    setDeleting(id);
    setError(null);
    try {
      await runsApi.remove(id);
      setRuns((items) => items.filter((item) => item.id !== id));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not delete the run.');
    } finally {
      setDeleting(null);
    }
  };

  const load = useCallback(() => {
    runsApi
      .list()
      .then((res) => {
        setRuns(res.runs);
        setError(null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Could not load runs.'));
  }, []);

  useEffect(() => {
    load();
    const timer = window.setInterval(load, 5000);
    return () => window.clearInterval(timer);
  }, [load]);

  return (
    <section className="space-y-3 rounded-2xl border bg-card/60 p-5 md:p-7">
      <h2 className="font-display text-lg font-semibold">{t('nav.runs')}</h2>
      {error && <p className="text-sm text-destructive">{error}</p>}
      {!error && runs.length === 0 && (
        <p className="text-sm text-muted-foreground">{t('review.empty')}</p>
      )}
      <ul className="space-y-2">
        {runs.map((item) => {
          const badge = runStatusBadge(item.status);
          return (
            <li key={item.id} className="flex items-center gap-2">
              <Link
                to={`/runs/${item.id}`}
                className="flex min-w-0 flex-1 flex-wrap items-center gap-x-3 gap-y-1 rounded-xl border px-4 py-3 text-sm hover:bg-muted/50"
              >
                <span className="min-w-0 flex-1 break-words font-medium">{item.display_title || item.title}</span>
                <span className="text-xs text-muted-foreground">{item.line_title || item.line}</span>
                {item.status === 'awaiting_user' && item.current_title && (
                  <span className="text-xs text-muted-foreground">at {item.current_title}</span>
                )}
                <span className={`rounded-md px-2 py-0.5 text-xs ${badge.className}`}>{badge.label}</span>
              </Link>
              <button
                type="button"
                onClick={() => void remove(item.id)}
                disabled={deleting === item.id || item.status === 'running'}
                className="rounded-lg border px-2.5 py-1.5 text-xs text-muted-foreground hover:bg-destructive/10 hover:text-destructive disabled:opacity-40"
                title={item.status === 'running' ? 'Wait for the run to finish before deleting' : 'Delete run'}
              >
                {deleting === item.id ? 'Deleting…' : 'Delete'}
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function CriticVerdicts({ votes }: { votes: ColonyCritique[] }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="mt-1 text-xs text-muted-foreground">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
        className="cursor-pointer"
      >
        {open ? '▾' : '▸'} Critic verdicts
      </button>
      {open && (
        <ul className="mt-1 space-y-0.5">
          {votes.map((vote, vi) => (
            <li key={vi} className="flex flex-wrap gap-x-2 break-words">
              <span className={vote.passed ? 'shrink-0 text-emerald-600' : 'shrink-0 text-amber-600'}>
                {vote.passed ? 'pass' : 'fail'}
              </span>
              <span>
                {(vote.answers ?? []).map((answer) => `${answer.id}:${answer.passed ? 'yes' : 'no'}`).join(', ')}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function ColonyPanel({
  station,
  busy,
  onRegenerate,
}: {
  station: RunStation;
  busy: boolean;
  onRegenerate: (station: RunStation, unit: string, note: string) => Promise<void>;
}) {
  const [note, setNote] = useState('');
  const colony = station.colony;
  if (!colony || !colony.units?.length) return null;
  const editable = station.state === 'passed' || station.state === 'needs_review';
  return (
    <section className="space-y-3 rounded-2xl border bg-card/60 p-5">
      <div className="flex flex-wrap items-baseline gap-2">
        <h2 className="font-display text-lg font-semibold">Colony: {station.title}</h2>
        <span className="text-xs text-muted-foreground">
          {colony.units.length} units · {colony.fallbacks ?? 0} fallbacks · {colony.cached ?? 0} reused
          {colony.settings?.critics !== undefined ? ` · ${colony.settings.critics} critic(s) per candidate` : ''}
        </span>
      </div>
      {colony.errors && colony.errors.length > 0 && (
        <p className="text-xs text-amber-600">{colony.errors.join(' · ')}</p>
      )}
      {editable && (
        <input
          value={note}
          onChange={(e) => setNote(e.target.value)}
          placeholder="Optional note for the next regenerated unit"
          aria-label="Note for regeneration"
          className="w-full rounded-xl border bg-background px-3 py-2 text-sm"
        />
      )}
      <ul className="space-y-2">
        {colony.units.map((unit) => {
          const votes = unit.critiques ?? [];
          const passedVotes = votes.filter((vote) => vote.passed).length;
          const sourceClass =
            unit.source === 'fallback'
              ? 'bg-amber-500/15 text-amber-600'
              : unit.source === 'model' || unit.source === 'repaired'
                ? 'bg-emerald-500/15 text-emerald-600'
                : 'bg-muted text-muted-foreground';
          return (
            <li key={unit.unit} className="rounded-xl border bg-background/60 px-3 py-2 text-sm">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-xs">{unit.unit}</span>
                <span className="text-xs text-muted-foreground">{unit.kind}</span>
                <span className={`rounded-md px-2 py-0.5 text-[11px] ${sourceClass}`}>{unit.source}</span>
                {votes.length > 0 && (
                  <span className="text-[11px] text-muted-foreground">
                    {passedVotes}/{votes.length} critics passed
                  </span>
                )}
                {typeof unit.candidates === 'number' && unit.candidates > 1 && (
                  <span className="text-[11px] text-muted-foreground">{unit.candidates} candidates</span>
                )}
                {unit.model && (
                  <span className="font-mono text-[11px] text-muted-foreground">
                    {unit.provider ? `${unit.provider} · ` : ''}
                    {unit.model}
                  </span>
                )}
                {editable && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void onRegenerate(station, unit.unit, note.trim())}
                    className="ml-auto rounded-lg border px-2.5 py-1 text-xs font-medium disabled:opacity-50"
                  >
                    Regenerate
                  </button>
                )}
              </div>
              {votes.length > 0 && <CriticVerdicts votes={votes} />}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

export function RunPage() {
  const navigate = useNavigate();
  const { runId } = useParams();
  const [run, setRun] = useState<RunDetail | null>(null);
  const [plan, setPlan] = useState<Record<string, any> | null>(null);
  const [note, setNote] = useState('');
  const [editingPlan, setEditingPlan] = useState(false);
  const [busy, setBusy] = useState(false);
  const [workingSince, setWorkingSince] = useState<number | null>(null);
  const [nowTick, setNowTick] = useState(() => Date.now());
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!runId) return;
    try {
      const next = await runsApi.get(runId);
      setRun(next);
      if (next.artifact_urls?.plan) {
        setPlan(await runsApi.artifact(runId, 'plan'));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load the run.');
    }
  }, [runId]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (!run || run.status === 'done' || run.status === 'failed') return;
    const timer = window.setInterval(() => void load(), 2000);
    return () => window.clearInterval(timer);
  }, [run, load]);

  const working = run?.status === 'running' || run?.status === 'queued';
  useEffect(() => {
    setWorkingSince((previous) => (working ? previous ?? Date.now() : null));
  }, [working]);
  useEffect(() => {
    if (workingSince === null) return;
    const timer = window.setInterval(() => setNowTick(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [workingSince]);
  const elapsedSeconds = workingSince === null ? 0 : Math.max(0, Math.floor((nowTick - workingSince) / 1000));
  const elapsedLabel = `${Math.floor(elapsedSeconds / 60)}:${String(elapsedSeconds % 60).padStart(2, '0')}`;

  if (!runId) {
    return (
      <div className="mx-auto w-full max-w-3xl space-y-6">
        <ReviewGuide />
        <NewRunForm />
        <RecentRuns />
      </div>
    );
  }
  if (!run) {
    return (
      <div className="mx-auto max-w-3xl space-y-4">
        {error ? (
          <p className="text-sm text-destructive">{error}</p>
        ) : (
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading run…
          </p>
        )}
      </div>
    );
  }

  const act = async (
    station: RunStation,
    action: 'approve' | 'change' | 'reject',
    edits?: Record<string, unknown>,
  ) => {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      const next = await runsApi.decide(
        run.id,
        station.id,
        action,
        station.decision_token,
        note.trim() || (edits ? 'Edited at review' : undefined),
        edits,
      );
      setRun(next);
      setNote('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not update the run.');
    } finally {
      setBusy(false);
    }
  };

  const retry = async (station: RunStation) => {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      setRun(await runsApi.retry(run.id, station.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not retry the station.');
    } finally {
      setBusy(false);
    }
  };

  const regenerate = async (station: RunStation, unit: string, regenNote: string) => {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      setRun(await runsApi.regenerate(run.id, station.id, unit, station.decision_token, regenNote || undefined));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not regenerate the unit.');
    } finally {
      setBusy(false);
    }
  };

  const pauseRun = async () => {
    if (busy || !run) return;
    setBusy(true);
    setError(null);
    try {
      setRun(await runsApi.pause(run.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not pause the run.');
    } finally {
      setBusy(false);
    }
  };

  const resumeRun = async () => {
    if (busy || !run) return;
    setBusy(true);
    setError(null);
    try {
      setRun(await runsApi.resume(run.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not resume the run.');
    } finally {
      setBusy(false);
    }
  };

  const current = run.stations.find((station) => station.id === run.current) ?? null;
  const nextStation = current
    ? run.stations.find((station) => station.index > current.index && station.state === 'pending') ?? null
    : null;
  const videoUrl = mediaUrl(run.video_url);
  const renderStation = run.stations.find((station) => station.render_progress) ?? null;
  const progress = renderStation?.render_progress ?? null;
  const pausing = run.pause_requested === true && (run.status === 'running' || run.status === 'queued');
  const badge = pausing ? { label: 'Pausing…', className: 'bg-violet-500/15 text-violet-600' } : runStatusBadge(run.status);

  const removeRun = async () => {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      await runsApi.remove(run.id);
      navigate('/runs');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not delete the run.');
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto w-full max-w-3xl space-y-6">
      <header className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <p className="text-xs font-medium uppercase tracking-[0.18em] text-muted-foreground">Run {run.id}</p>
            <span className={`rounded-md px-2 py-0.5 text-xs font-medium ${badge.className}`}>{badge.label}</span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {(run.status === 'running' || run.status === 'queued') && !run.pause_requested && (
              <button
                type="button"
                onClick={() => void pauseRun()}
                disabled={busy}
                className="inline-flex min-h-[44px] items-center gap-2 rounded-lg border px-4 text-sm font-medium hover:bg-muted/50 disabled:opacity-50"
              >
                <Pause className="h-4 w-4" />
                Pause
              </button>
            )}
            {(run.status === 'paused' || pausing) && (
              <button
                type="button"
                onClick={() => void resumeRun()}
                disabled={busy}
                className="inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground disabled:opacity-50"
              >
                <Play className="h-4 w-4" />
                {run.status === 'paused' ? 'Resume' : 'Cancel pause'}
              </button>
            )}
            <button
              type="button"
              onClick={() => void removeRun()}
              disabled={busy || run.status === 'running'}
              className="min-h-[44px] shrink-0 rounded-lg border px-3 text-xs text-muted-foreground hover:bg-destructive/10 hover:text-destructive disabled:opacity-40"
              title={run.status === 'running' ? 'Wait for the run to finish before deleting' : 'Delete run'}
            >
              Delete run
            </button>
          </div>
        </div>
        <h1 className="font-display text-2xl font-semibold break-words md:text-4xl">
          {(run.brief.title as string) || run.display_title || run.title || 'Production run'}
        </h1>
        <p className="text-sm text-muted-foreground">
          {[run.line_title || run.line, run.brief.idea ? String(run.brief.idea).slice(0, 220) : '']
            .filter(Boolean)
            .join(' · ')}
        </p>
        {working && current && (
          <p className="text-xs text-muted-foreground tabular-nums" aria-live="polite">
            {current.title} is working · {elapsedLabel} elapsed · you can leave this page, the run keeps going
          </p>
        )}
      </header>

      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm">
          <AlertCircle className="h-4 w-4 text-destructive" />
          {error}
        </div>
      )}

      {run.status === 'paused' && (
        <section className="space-y-2 rounded-xl border border-violet-500/40 bg-violet-500/10 px-4 py-3 text-sm">
          <p className="font-medium">Render paused</p>
          <p className="text-muted-foreground">
            Finished render segments are saved on disk. Press Resume to carry on from the next segment, even
            after closing and reopening the app.
          </p>
        </section>
      )}

      {progress && (
        <section className="space-y-2 rounded-xl border bg-card/60 px-4 py-3" aria-label="Render progress">
          <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
            <span className="font-medium">
              {run.status === 'paused' ? 'Render paused' : 'Rendering video'}
            </span>
            <span className="text-muted-foreground tabular-nums">
              {progress.completed} of {progress.total} segments · {progress.percent}%
            </span>
          </div>
          <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
            <div
              className="h-full rounded-full bg-primary transition-[width] duration-300"
              style={{ width: `${progress.percent}%` }}
            />
          </div>
          {run.status !== 'paused' && (
            <p className="text-xs text-muted-foreground">
              Finished segments are saved as they complete. You can pause or close this page at any time and
              resume later from the next segment.
            </p>
          )}
        </section>
      )}

      <ol className="space-y-2">
        {run.stations.map((station) => (
          <li key={station.id} className="rounded-xl border bg-card/60 px-4 py-3">
            <div className="flex flex-wrap items-center gap-3">
              {stateIcon(station.state)}
              <span className="flex-1 text-sm font-medium">{station.title}</span>
              <span className="text-xs text-muted-foreground">{station.state.replace('_', ' ')}</span>
              {station.source === 'model' && (
                <span className="rounded-md bg-emerald-500/15 px-2 py-0.5 text-xs text-emerald-600">model</span>
              )}
              {station.source === 'fallback' && (
                <span className="rounded-md bg-amber-500/15 px-2 py-0.5 text-xs text-amber-600">fallback</span>
              )}
              {station.model && (
                <span className="rounded-md bg-muted px-2 py-0.5 font-mono text-[11px] text-muted-foreground">
                  {station.model}
                </span>
              )}
            </div>
            {station.id !== run.current &&
              station.issues
                .filter((issue) => issue.severity === 'warn')
                .map((issue, i) => (
                  <p key={i} className="mt-1 text-xs text-amber-600">
                    {issue.message}
                  </p>
                ))}
          </li>
        ))}
      </ol>

      {run.stations.map((station) =>
        station.colony && station.colony.units?.length ? (
          <ColonyPanel key={station.id} station={station} busy={busy} onRegenerate={regenerate} />
        ) : null,
      )}

      {current && current.state === 'needs_review' && (
        <section className="space-y-4 rounded-2xl border bg-card/60 p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="font-display text-lg font-semibold">Review: {current.title}</h2>
            {current.id === 'plan' && plan && !editingPlan && (
              <button
                type="button"
                disabled={busy}
                onClick={() => setEditingPlan(true)}
                className="rounded-xl border px-4 py-2 text-sm font-medium disabled:opacity-50"
              >
                Edit plan
              </button>
            )}
          </div>
          {current.id === 'plan' && plan && editingPlan && (
            <PlanEditor
              plan={plan}
              busy={busy}
              onCancel={() => setEditingPlan(false)}
              onSave={(edits) => {
                setEditingPlan(false);
                void act(current, 'change', edits);
              }}
            />
          )}
          {current.id === 'plan' && plan && !editingPlan && <PlanPreview plan={plan} />}
          {current.preview_urls.length > 0 && (
            <div className="grid gap-3 sm:grid-cols-2">
              {current.preview_urls.map((url) => (
                <img
                  key={url}
                  src={mediaUrl(url) ?? url}
                  alt={`${current.title} preview`}
                  className="w-full rounded-xl border bg-black"
                />
              ))}
            </div>
          )}
          {current.issues.filter((issue) => issue.severity === 'warn').map((issue, i) => (
            <p key={i} className="text-xs text-amber-600">
              {issue.message}
            </p>
          ))}
          <textarea
            value={note}
            onChange={(e) => setNote(e.target.value)}
            rows={2}
            placeholder="Optional note for a change request"
            className="w-full rounded-xl border bg-background px-3 py-2 text-sm"
          />
          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              disabled={busy}
              onClick={() => void act(current, 'approve')}
              className="rounded-xl bg-primary px-5 py-2.5 text-sm font-semibold text-primary-foreground disabled:opacity-50"
            >
              Approve and continue
            </button>
            <button
              type="button"
              disabled={busy || note.trim().length < 3}
              onClick={() => void act(current, 'change')}
              className="rounded-xl border px-5 py-2.5 text-sm font-medium disabled:opacity-50"
            >
              Request changes
            </button>
            <Link to="/runs" className="self-center text-sm text-muted-foreground underline-offset-4 hover:underline">
              All runs
            </Link>
          </div>
          <p className="text-xs text-muted-foreground">
            {nextStation
              ? `Approving starts “${nextStation.title}” right away and stops again for your review before anything renders.`
              : 'Approving continues the run to the next step.'}
          </p>
          <div>
            <Link to="/" className="self-center text-sm text-muted-foreground underline-offset-4 hover:underline">
              Back to dashboard
            </Link>
          </div>
        </section>
      )}

      {current && current.state === 'failed' && (
        <section className="space-y-3 rounded-2xl border border-destructive/40 bg-destructive/10 p-5 text-sm">
          <p className="font-medium">Failed at {current.title}</p>
          <p>{current.error || 'The station could not finish.'}</p>
          {current.issues.map((issue, i) => (
            <p key={i} className="text-destructive">
              {issue.message}
            </p>
          ))}
          <button
            type="button"
            disabled={busy}
            onClick={() => void retry(current)}
            className="rounded-xl border px-4 py-2 text-sm font-medium disabled:opacity-50"
          >
            Retry station
          </button>
        </section>
      )}

      {run.status === 'done' && videoUrl && (
        <section className="space-y-3 rounded-2xl border bg-card/60 p-5">
          <h2 className="font-display text-lg font-semibold">Finished video</h2>
          <video src={videoUrl} controls className="w-full rounded-xl bg-black" />
          <div className="flex flex-wrap items-center gap-4">
            <a href={videoUrl} download className="text-sm underline underline-offset-4">
              Download MP4
            </a>
            <Link to="/runs" className="text-sm text-muted-foreground underline-offset-4 hover:underline">
              Start another run
            </Link>
            <Link to="/" className="text-sm text-muted-foreground underline-offset-4 hover:underline">
              Back to dashboard
            </Link>
          </div>
        </section>
      )}

      {run.status === 'failed' && !current && <p className="text-sm text-destructive">{run.error}</p>}
    </div>
  );
}
