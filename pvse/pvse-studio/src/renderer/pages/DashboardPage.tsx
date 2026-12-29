import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Clapperboard,
  Clock,
  Loader2,
  RefreshCw,
  Sparkles,
  XCircle,
} from 'lucide-react';
import {
  api,
  mediaUrl,
  runsApi,
  type AspectRatio,
  type ProductionSummary,
  type ProvidersResponse,
  type SceneKindOption,
  type SceneStyleRule,
  type VectorStylePreset,
  type VideoStyle,
} from '../lib/api';
import { useLanguage } from '../i18n/LanguageContext';
import { DemoGallery } from '../components/DemoGallery';

const LEGACY_MAX_SECONDS = 180;
const MIN_DURATION_SECONDS = 8;
const MAX_DURATION_SECONDS = 10800;

const DURATIONS = [
  { value: 15, label: '15s', hint: 'Quick' },
  { value: 20, label: '20s', hint: 'Standard' },
  { value: 30, label: '30s', hint: 'Detailed' },
  { value: 60, label: '60s', hint: 'One minute' },
  { value: 180, label: '3m', hint: 'Short film' },
  { value: 600, label: '10m', hint: 'Long form' },
  { value: 3600, label: '1h', hint: 'Hour' },
  { value: 10800, label: '3h', hint: 'Full film' },
];

const ASPECTS: { value: AspectRatio; label: string; hint: string; description: string }[] = [
  {
    value: '16:9',
    label: '16:9',
    hint: 'Wide',
    description: 'Landscape — best for YouTube, TV and presentations.',
  },
  {
    value: '9:16',
    label: '9:16',
    hint: 'Vertical',
    description: 'Portrait — best for Reels, Shorts and TikTok.',
  },
  {
    value: '1:1',
    label: '1:1',
    hint: 'Square',
    description: 'Square — best for Instagram and Facebook feed posts.',
  },
];

const STYLES: { value: VideoStyle; label: string; description: string }[] = [
  {
    value: 'cinematic',
    label: 'Cinematic',
    description: 'Moody light, slow camera moves and a deep, dramatic palette.',
  },
  {
    value: 'documentary',
    label: 'Documentary',
    description: 'Calm, factual and clear — like a short explainer film.',
  },
  {
    value: 'minimal',
    label: 'Minimal',
    description: 'Quiet and uncluttered, with plenty of space and one accent colour.',
  },
  {
    value: 'ad',
    label: 'Ad',
    description: 'Bold colours and punchy on-screen text, made to promote something.',
  },
];

const DEFAULT_SCENE_KINDS: SceneKindOption[] = [
  { id: 'any', label: 'Any scene', description: 'Scenes not claimed by another rule.' },
  { id: 'opening', label: 'Opening scene', description: 'The first scene of the video.' },
  { id: 'data', label: 'Data & numbers', description: 'Scenes with figures, percentages or data words.' },
  { id: 'climax', label: 'Action & turning points', description: 'Scenes with conflict, danger or a sudden turn.' },
  { id: 'explainer', label: 'Explainer scenes', description: 'Other middle scenes that explain the idea.' },
  { id: 'ending', label: 'Ending scene', description: 'The last scene of the video.' },
];

const EXAMPLES = [
  {
    label: 'Why tides follow the moon',
    idea: 'How tides work and why the moon matters. The moon pulls the ocean toward it, and the Earth rotates beneath that bulge, giving most coasts two tides a day.',
  },
  {
    label: 'The journey of rain',
    idea: 'How the water cycle works: the sun lifts water from the ocean into clouds, the wind carries the clouds inland, and the rain falls back down.',
  },
  {
    label: 'Why sleep matters',
    idea: 'What happens in the brain during sleep and why we need it. Each night the brain replays, sorts and stores the day, while the body repairs itself.',
  },
];

const STEPS = [
  { title: 'Describe it', text: 'Write what the video is about, in your own words.' },
  { title: 'Watch it take shape', text: 'The script comes first, then one frame per scene.' },
  { title: 'Download the MP4', text: 'A finished video file you can share anywhere.' },
];

function aspectStyle(aspect: string): { aspectRatio: string } {
  return { aspectRatio: aspect.replace(':', ' / ') };
}

function aspectLabel(aspect: string): string {
  return ASPECTS.find((item) => item.value === aspect)?.hint ?? aspect;
}

function styleLabel(style: string): string {
  return STYLES.find((item) => item.value === style)?.label ?? style;
}

function statusLine(item: ProductionSummary): string {
  if (item.status === 'completed') return 'Ready to watch';
  if (item.status === 'failed') return 'Failed';
  if (item.review) return `Waiting for your approval — ${item.review.title}`;
  if (item.status === 'queued') return 'Waiting to start';
  if (item.stage === 'script') return 'Writing the script';
  if (item.stage === 'storyboard') return 'Drawing the frames';
  if (item.stage === 'render') return `Rendering — ${item.progress}%`;
  return 'Getting ready';
}

export function DashboardPage() {
  const navigate = useNavigate();
  const [idea, setIdea] = useState('');
  const [duration, setDuration] = useState(20);
  const [customDuration, setCustomDuration] = useState('');
  const [aspect, setAspect] = useState<AspectRatio>('16:9');
  const [style, setStyle] = useState<VideoStyle>('cinematic');
  const [vectorStyles, setVectorStyles] = useState<VectorStylePreset[]>([]);
  const [vectorStylesError, setVectorStylesError] = useState<string | null>(null);
  const [vectorStylesLoading, setVectorStylesLoading] = useState(true);
  const { t, language: uiLanguage, videoLanguage, languages, setVideoLanguage } = useLanguage();
  const [sceneKinds, setSceneKinds] = useState<SceneKindOption[]>(DEFAULT_SCENE_KINDS);
  const [selectedStyles, setSelectedStyles] = useState<string[]>([]);
  const [styleRules, setStyleRules] = useState<Record<string, { scene_kind: string; keywords: string }>>({});
  const [resolution, setResolution] = useState('default');
  const [videoSettings, setVideoSettings] = useState<import('../lib/api').VideoSettings | null>(null);
  const [customWidth, setCustomWidth] = useState('');
  const [customHeight, setCustomHeight] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [engineOnline, setEngineOnline] = useState<boolean | null>(null);
  const [providers, setProviders] = useState<ProvidersResponse | null>(null);
  const [productions, setProductions] = useState<ProductionSummary[]>([]);
  const [loadingList, setLoadingList] = useState(true);

  const refresh = useCallback(async () => {
    try {
      const [providerResponse, listResponse] = await Promise.all([
        api.providers(),
        api.listProductions(),
      ]);
      setProviders(providerResponse);
      setProductions(listResponse.productions);
      setEngineOnline(true);
    } catch {
      setEngineOnline(false);
    } finally {
      setLoadingList(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  useEffect(() => {
    let cancelled = false;
    api
      .videoSettings()
      .then((data) => {
        if (cancelled) return;
        setVideoSettings(data);
        if (data.preset === 'custom') {
          setCustomWidth(String(data.width));
          setCustomHeight(String(data.height));
        }
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  const loadVectorStyles = useCallback(async () => {
    setVectorStylesLoading(true);
    setVectorStylesError(null);
    try {
      const data = await api.vectorStyles();
      setVectorStyles(data.styles);
      if (data.scene_kinds.length > 0) setSceneKinds(data.scene_kinds);
    } catch (err) {
      setVectorStylesError(
        err instanceof Error
          ? err.message
          : 'Could not load vector presets. Restart the engine and retry.',
      );
    } finally {
      setVectorStylesLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadVectorStyles();
  }, [loadVectorStyles, engineOnline]);

  useEffect(() => {
    if (engineOnline === false) return;
    const timer = window.setInterval(() => void refresh(), 4000);
    return () => window.clearInterval(timer);
  }, [engineOnline, refresh]);

  const toggleStyle = (styleId: string) => {
    setSelectedStyles((prev) =>
      prev.includes(styleId) ? prev.filter((item) => item !== styleId) : [...prev, styleId],
    );
  };

  const updateStyleRule = (styleId: string, patch: Partial<{ scene_kind: string; keywords: string }>) => {
    setStyleRules((prev) => {
      const current = prev[styleId] ?? { scene_kind: 'any', keywords: '' };
      return { ...prev, [styleId]: { ...current, ...patch } };
    });
  };

  const buildStyleRules = (): SceneStyleRule[] =>
    selectedStyles.map((styleId) => ({
      style: styleId,
      scene_kind: styleRules[styleId]?.scene_kind ?? 'any',
      keywords: (styleRules[styleId]?.keywords ?? '')
        .split(',')
        .map((word) => word.trim())
        .filter(Boolean),
    }));

  const parsedCustom = customDuration.trim() === '' ? null : Number(customDuration);
  const customIsValid =
    parsedCustom !== null &&
    Number.isFinite(parsedCustom) &&
    parsedCustom >= MIN_DURATION_SECONDS &&
    parsedCustom <= MAX_DURATION_SECONDS;
  const requestedSeconds =
    parsedCustom === null ? duration : customIsValid ? Math.round(parsedCustom) : null;

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (submitting) return;
    if (idea.trim().length < 3) {
      setError('Add a sentence about what the video should be about — even a few words is enough.');
      return;
    }
    if (parsedCustom !== null && !customIsValid) {
      setError(
        `Enter a length between ${MIN_DURATION_SECONDS} and ${MAX_DURATION_SECONDS} seconds (3 hours), or leave the box empty and pick a preset.`,
      );
      return;
    }
    const seconds = parsedCustom === null ? duration : Math.round(parsedCustom);
    if (resolution === 'custom') {
      const w = Number(customWidth);
      const h = Number(customHeight);
      if (
        !Number.isFinite(w) ||
        !Number.isFinite(h) ||
        w < 240 ||
        h < 240 ||
        w > 4320 ||
        h > 4320 ||
        w % 2 !== 0 ||
        h % 2 !== 0
      ) {
        setError('Enter an even custom width and height between 240 and 4320 pixels.');
        return;
      }
    }
    const resolutionPayload =
      resolution === 'default'
        ? {}
        : resolution === 'custom'
          ? { resolution: 'custom', width: Math.round(Number(customWidth)), height: Math.round(Number(customHeight)) }
          : { resolution };
    const stylePayload =
      selectedStyles.length > 0 ? { styles: selectedStyles, style_rules: buildStyleRules() } : {};
    setSubmitting(true);
    setError(null);
    try {
      if (seconds > LEGACY_MAX_SECONDS) {
        const run = await runsApi.create('vector', {
          idea: idea.trim(),
          duration_seconds: seconds,
          aspect,
          style,
          language: videoLanguage,
          ...stylePayload,
          platform: 'all',
          accept_platform_advice: false,
          ...resolutionPayload,
        });
        navigate(`/runs/${run.id}`);
        return;
      }
      const created = await api.createProduction({
        idea: idea.trim(),
        duration_seconds: seconds,
        aspect,
        style,
        language: videoLanguage,
        ...stylePayload,
        ...resolutionPayload,
      });
      navigate(`/production/${created.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not start the production.');
      setSubmitting(false);
    }
  };

  const selectedAspect = ASPECTS.find((item) => item.value === aspect) ?? ASPECTS[0];
  const selectedStyle = STYLES.find((item) => item.value === style) ?? STYLES[0];

  return (
    <div className="mx-auto w-full max-w-4xl space-y-10">
      <header className="space-y-4">
        <p className="flex items-center gap-2 text-xs font-medium uppercase tracking-[0.18em] text-muted-foreground">
          <span className="h-1.5 w-1.5 rounded-full bg-primary" aria-hidden="true" />
          {t('nav.produce')}
        </p>
        <h1 className="font-display text-3xl font-semibold leading-tight tracking-tight md:text-5xl">
          Describe the video. We&rsquo;ll make it.
        </h1>
        <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground md:text-base">
          Write your idea in your own words. The studio writes the script, draws a storyboard and
          renders a finished video — you can watch each step as it happens.
        </p>
        <ol className="grid gap-2 sm:grid-cols-3">
          {STEPS.map((step, index) => (
            <li key={step.title} className="flex gap-3 rounded-xl border bg-card/60 px-4 py-3">
              <span className="font-mono text-xs text-primary">0{index + 1}</span>
              <span>
                <span className="block text-sm font-medium">{step.title}</span>
                <span className="block text-xs leading-relaxed text-muted-foreground">{step.text}</span>
              </span>
            </li>
          ))}
        </ol>
      </header>

      <section className="rounded-2xl border bg-card/85 shadow-xl shadow-black/20">
        <form onSubmit={submit} noValidate className="space-y-7 p-5 md:p-7">
          <div className="space-y-2">
            <div className="flex items-baseline justify-between gap-3">
              <label htmlFor="idea" className="text-sm font-medium">
                Your idea
              </label>
              <span className="text-xs text-muted-foreground">{idea.length} / 4000</span>
            </div>
            <p className="text-sm leading-relaxed text-muted-foreground">
              What should this video be about? Write it the way you would explain it to a friend —
              one or two sentences is enough.
            </p>
            <textarea
              id="idea"
              value={idea}
              onChange={(event) => setIdea(event.target.value)}
              rows={4}
              maxLength={4000}
              placeholder="For example: How the water cycle works — the sun lifts water from the ocean into clouds, and it falls back as rain."
              className="w-full resize-none rounded-xl border border-input bg-background/60 px-4 py-3 text-base leading-relaxed text-foreground placeholder:text-muted-foreground/70 focus:border-primary/70 focus:outline-none focus:ring-2 focus:ring-primary/20"
            />
            <div className="flex flex-wrap items-center gap-2 pt-1">
              <span className="inline-flex items-center gap-1.5 text-xs text-muted-foreground">
                <Sparkles className="h-3.5 w-3.5 text-primary" />
                New here? Try an example:
              </span>
              {EXAMPLES.map((example) => (
                <button
                  key={example.label}
                  type="button"
                  onClick={() => setIdea(example.idea)}
                  className="rounded-full border px-3 py-1 text-xs text-muted-foreground transition-colors hover:border-primary/50 hover:text-foreground"
                >
                  {example.label}
                </button>
              ))}
            </div>
          </div>

          <fieldset className="space-y-2">
            <legend className="text-sm font-medium">{t('produce.language')}</legend>
            <p className="text-xs leading-relaxed text-muted-foreground">
              {t('settings.videoLanguageHelp')}{' '}
              {t('common.language')}: {languages.find((item) => item.code === uiLanguage)?.nativeName ?? uiLanguage}.
            </p>
            <select
              aria-label={t('produce.language')}
              value={videoLanguage}
              onChange={(event) => setVideoLanguage(event.target.value)}
              className="w-full max-w-md cursor-pointer rounded-lg border border-input bg-card px-3 py-2 text-sm text-foreground shadow-sm focus:border-primary/70 focus:outline-none focus:ring-2 focus:ring-primary/20"
            >
              <optgroup label={t('settings.requestedLanguages')}>
                {languages.filter((item) => item.requested).map((item) => (
                  <option key={item.code} value={item.code}>
                    {item.nativeName} — {item.name}
                  </option>
                ))}
              </optgroup>
              <optgroup label={t('settings.moreLanguages')}>
                {languages.filter((item) => !item.requested).map((item) => (
                  <option key={item.code} value={item.code}>
                    {item.nativeName} — {item.name}
                  </option>
                ))}
              </optgroup>
            </select>
          </fieldset>

          <div className="grid gap-6 md:grid-cols-3">
            <fieldset className="space-y-2">
              <legend className="text-sm font-medium">Length</legend>
              <p className="text-xs leading-relaxed text-muted-foreground">
                How long the finished video should be. Shorter clips render faster; 20s is a good
                place to start. Anything from 8 seconds up to 3 hours is accepted.
              </p>
              <div className="flex flex-wrap gap-2 pt-1">
                {DURATIONS.map((item) => {
                  const active = parsedCustom === null && duration === item.value;
                  return (
                    <button
                      key={item.value}
                      type="button"
                      aria-pressed={active}
                      onClick={() => {
                        setCustomDuration('');
                        setDuration(item.value);
                      }}
                      className={`flex flex-col items-start rounded-lg border px-3 py-1.5 text-left transition-colors ${
                        active
                          ? 'border-primary bg-primary/10 text-primary'
                          : 'border-border text-muted-foreground hover:border-primary/40 hover:text-foreground'
                      }`}
                    >
                      <span className="text-sm font-medium">{item.label}</span>
                      <span className="text-[11px] opacity-80">{item.hint}</span>
                    </button>
                  );
                })}
              </div>
              <label className="flex flex-wrap items-center gap-2 pt-1 text-xs text-muted-foreground">
                <span>Or type seconds</span>
                <input
                  type="number"
                  inputMode="numeric"
                  min={MIN_DURATION_SECONDS}
                  max={MAX_DURATION_SECONDS}
                  step={1}
                  value={customDuration}
                  onChange={(event) => setCustomDuration(event.target.value)}
                  placeholder="e.g. 300"
                  aria-label="Custom length in seconds"
                  aria-invalid={parsedCustom !== null && !customIsValid}
                  className="w-24 rounded-lg border border-input bg-background/60 px-2 py-1 text-sm text-foreground placeholder:text-muted-foreground/70 focus:border-primary/70 focus:outline-none focus:ring-2 focus:ring-primary/20"
                />
                <span>8 s to 10,800 s</span>
              </label>
              {requestedSeconds !== null && requestedSeconds > LEGACY_MAX_SECONDS && (
                <p className="rounded-lg border border-primary/30 bg-primary/5 px-3 py-2 text-xs leading-relaxed text-foreground">
                  {requestedSeconds >= 3600 ? `${Math.round((requestedSeconds / 3600) * 10) / 10} h` : `${Math.round(requestedSeconds / 6) / 10} min`}{' '}
                  videos use Review Runs: the vector line plans the scenes, pauses for your approval
                  at each checkpoint, and renders in 30-minute segments.
                </p>
              )}
            </fieldset>

            <fieldset className="space-y-2">
              <legend className="text-sm font-medium">Shape</legend>
              <p className="text-xs leading-relaxed text-muted-foreground">
                Where will you post it? Pick the frame that fits the screen.
              </p>
              <div className="flex flex-wrap gap-2 pt-1">
                {ASPECTS.map((item) => {
                  const active = aspect === item.value;
                  return (
                    <button
                      key={item.value}
                      type="button"
                      aria-pressed={active}
                      onClick={() => setAspect(item.value)}
                      className={`flex flex-col items-start rounded-lg border px-3 py-1.5 text-left transition-colors ${
                        active
                          ? 'border-primary bg-primary/10 text-primary'
                          : 'border-border text-muted-foreground hover:border-primary/40 hover:text-foreground'
                      }`}
                    >
                      <span className="text-sm font-medium">{item.label}</span>
                      <span className="text-[11px] opacity-80">{item.hint}</span>
                    </button>
                  );
                })}
              </div>
            </fieldset>

            <fieldset className="space-y-2">
              <legend className="text-sm font-medium">Look and feel</legend>
              <p className="text-xs leading-relaxed text-muted-foreground">
                The mood of the film. You can change it any time before you press Produce.
              </p>
              <div className="flex flex-wrap gap-2 pt-1">
                {STYLES.map((item) => {
                  const active = style === item.value;
                  return (
                    <button
                      key={item.value}
                      type="button"
                      aria-pressed={active}
                      onClick={() => setStyle(item.value)}
                      className={`rounded-lg border px-3 py-1.5 text-sm transition-colors ${
                        active
                          ? 'border-primary bg-primary/10 text-primary'
                          : 'border-border text-muted-foreground hover:border-primary/40 hover:text-foreground'
                      }`}
                    >
                      {item.label}
                    </button>
                  );
                })}
              </div>
            </fieldset>

            <fieldset className="space-y-2">
              <legend className="text-sm font-medium">{t('produce.styles')}</legend>
              <p className="text-xs leading-relaxed text-muted-foreground">
                Open the dropdown and tick one or more vector style presets. With two or more, say which style goes on
                which kind of scene; without rules they take turns scene by scene.
              </p>
              <details open className="rounded-lg border border-border bg-background/40">
                <summary className="flex cursor-pointer list-none items-center justify-between gap-2 rounded-lg px-3 py-2 text-sm text-foreground [&::-webkit-details-marker]:hidden">
                  <span>
                    {selectedStyles.length > 0
                      ? `${selectedStyles.length} style${selectedStyles.length === 1 ? '' : 's'} selected: ${selectedStyles
                          .map((id) => vectorStyles.find((item) => item.id === id)?.label ?? id)
                          .join(', ')}`
                      : vectorStyles.length > 0
                        ? `Choose vector styles (${vectorStyles.length} presets)`
                        : 'Choose vector styles'}
                  </span>
                  <span aria-hidden="true" className="text-xs text-muted-foreground">
                    ▾
                  </span>
                </summary>
                <div className="max-h-80 space-y-1 overflow-y-auto border-t border-border p-2">
                  {vectorStylesLoading && vectorStyles.length === 0 && (
                    <p className="px-2 py-1.5 text-xs text-muted-foreground">{t('common.loading')}</p>
                  )}
                  {vectorStylesError && (
                    <div className="space-y-2 rounded-md border border-destructive/40 bg-destructive/5 px-3 py-2 text-xs text-destructive">
                      <p>{vectorStylesError}</p>
                      <button
                        type="button"
                        onClick={() => void loadVectorStyles()}
                        className="rounded-md border border-destructive/40 px-2 py-1 font-medium text-foreground hover:bg-background"
                      >
                        {t('common.retry')}
                      </button>
                    </div>
                  )}
                  {vectorStyles.map((preset) => {
                    const checked = selectedStyles.includes(preset.id);
                    return (
                      <label
                        key={preset.id}
                        className={`flex cursor-pointer items-start gap-2 rounded-md px-2 py-1.5 transition-colors ${
                          checked ? 'bg-primary/10' : 'hover:bg-muted/40'
                        }`}
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleStyle(preset.id)}
                          className="mt-1 h-3.5 w-3.5 shrink-0 accent-[var(--primary)]"
                        />
                        <span className="min-w-0">
                          <span className="flex flex-wrap items-center gap-2">
                            <span
                              aria-hidden="true"
                              className="inline-block h-3 w-3 shrink-0 rounded-full border border-border"
                              style={{
                                background: `linear-gradient(135deg, ${preset.palette.bg_top}, ${preset.palette.accent})`,
                              }}
                            />
                            <span className="text-sm font-medium">{preset.label}</span>
                            <span className="text-[11px] text-muted-foreground">{preset.category}</span>
                          </span>
                          <span className="block text-xs leading-relaxed text-muted-foreground">
                            {preset.description}
                          </span>
                          {preset.effect_tags && preset.effect_tags.length > 0 && (
                            <span className="mt-1 flex flex-wrap gap-1">
                              {preset.effect_tags.map((tag) => (
                                <span
                                  key={tag}
                                  className="rounded-full border border-border/70 px-1.5 py-0.5 text-[10px] text-muted-foreground"
                                >
                                  {tag}
                                </span>
                              ))}
                            </span>
                          )}
                        </span>
                      </label>
                    );
                  })}
                  {!vectorStylesLoading && !vectorStylesError && vectorStyles.length === 0 && (
                    <p className="px-2 py-1.5 text-xs text-muted-foreground">
                      No vector presets were returned by the engine. Restart the engine and retry.
                    </p>
                  )}
                </div>
              </details>
              {selectedStyles.length > 0 && (
                <div className="space-y-2 pt-1">
                  <p className="text-xs leading-relaxed text-muted-foreground">
                    Scenes matched by a rule use that style; other scenes use the first selected
                    style. With no rules, styles take turns scene by scene.
                  </p>
                  {selectedStyles.map((styleId) => {
                    const preset = vectorStyles.find((item) => item.id === styleId);
                    const label = preset?.label ?? styleId;
                    const rule = styleRules[styleId] ?? { scene_kind: 'any', keywords: '' };
                    const kind = sceneKinds.find((item) => item.id === rule.scene_kind);
                    return (
                      <div
                        key={styleId}
                        className="space-y-1.5 rounded-lg border border-border/70 bg-background/30 p-2.5"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="flex min-w-0 items-center gap-2 text-sm font-medium">
                            {preset && (
                              <span
                                aria-hidden="true"
                                className="inline-block h-3 w-3 shrink-0 rounded-full border border-border"
                                style={{
                                  background: `linear-gradient(135deg, ${preset.palette.bg_top}, ${preset.palette.accent})`,
                                }}
                              />
                            )}
                            <span className="truncate">{label}</span>
                          </span>
                          <button
                            type="button"
                            onClick={() => toggleStyle(styleId)}
                            className="shrink-0 text-xs text-muted-foreground underline underline-offset-2 hover:text-foreground"
                          >
                            Remove
                          </button>
                        </div>
                        <div className="flex flex-col gap-2">
                          <select
                            aria-label={`Scene kind for ${label}`}
                            value={rule.scene_kind}
                            onChange={(event) =>
                              updateStyleRule(styleId, { scene_kind: event.target.value })
                            }
                            className="w-full rounded-lg border border-input bg-background/60 px-2 py-1.5 text-sm text-foreground"
                          >
                            {sceneKinds.map((item) => (
                              <option key={item.id} value={item.id}>
                                {item.label}
                              </option>
                            ))}
                          </select>
                          <input
                            aria-label={`Scene keywords for ${label}`}
                            value={rule.keywords}
                            onChange={(event) =>
                              updateStyleRule(styleId, { keywords: event.target.value })
                            }
                            placeholder="or scenes mentioning… (comma separated)"
                            className="w-full rounded-lg border border-input bg-background/60 px-2 py-1.5 text-sm text-foreground"
                          />
                        </div>
                        {kind && rule.scene_kind !== 'any' && (
                          <p className="text-[11px] leading-relaxed text-muted-foreground">
                            {kind.description}
                          </p>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </fieldset>

            <fieldset className="space-y-2">
              <legend className="text-sm font-medium">Resolution</legend>
              <p className="text-xs leading-relaxed text-muted-foreground">
                Output size for the finished video. The Settings page sets your default.
              </p>
              <div className="flex flex-wrap items-end gap-2 pt-1">
                <select
                  aria-label="Video resolution"
                  value={resolution}
                  onChange={(event) => setResolution(event.target.value)}
                  className="rounded-lg border border-input bg-background/60 px-3 py-1.5 text-sm text-foreground"
                >
                  <option value="default">
                    Use settings default
                    {videoSettings ? ` (${videoSettings.width}×${videoSettings.height})` : ''}
                  </option>
                  {(videoSettings?.presets ?? [
                    { id: '480p', label: '480p (SD)', width: 854, height: 480 },
                    { id: '720p', label: '720p (HD)', width: 1280, height: 720 },
                    { id: '1080p', label: '1080p (Full HD)', width: 1920, height: 1080 },
                    { id: '1440p', label: '1440p (QHD)', width: 2560, height: 1440 },
                    { id: '2160p', label: '2160p (4K)', width: 3840, height: 2160 },
                  ]).map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.label} — {item.width}×{item.height}
                    </option>
                  ))}
                  <option value="custom">Custom size…</option>
                </select>
                {resolution === 'custom' && (
                  <>
                    <input
                      type="number"
                      aria-label="Custom width"
                      value={customWidth}
                      min={240}
                      max={4320}
                      step={2}
                      placeholder="Width"
                      onChange={(event) => setCustomWidth(event.target.value)}
                      className="w-24 rounded-lg border border-input bg-background/60 px-2 py-1.5 text-sm text-foreground"
                    />
                    <span className="pb-1.5 text-xs text-muted-foreground">×</span>
                    <input
                      type="number"
                      aria-label="Custom height"
                      value={customHeight}
                      min={240}
                      max={4320}
                      step={2}
                      placeholder="Height"
                      onChange={(event) => setCustomHeight(event.target.value)}
                      className="w-24 rounded-lg border border-input bg-background/60 px-2 py-1.5 text-sm text-foreground"
                    />
                  </>
                )}
              </div>
            </fieldset>
          </div>

          <div className="rounded-xl border border-dashed bg-background/40 px-4 py-3 text-xs leading-relaxed text-muted-foreground">
            <span className="text-foreground">
              {selectedAspect.hint} · {selectedStyle.label} ·{' '}
              {resolution === 'custom'
                ? `${customWidth || '?'}×${customHeight || '?'}`
                : resolution === 'default'
                  ? videoSettings
                    ? `${videoSettings.aspects[aspect].width}×${videoSettings.aspects[aspect].height}`
                    : 'default resolution'
                  : resolution}{' '}
              · {duration}s
            </span>
            {selectedStyles.length > 0 && (
              <span className="block text-foreground">
                Styles:{' '}
                {selectedStyles
                  .map((id) => vectorStyles.find((item) => item.id === id)?.label ?? id)
                  .join(' → ')}
              </span>
            )}
            <span className="block">
              {selectedAspect.description} {selectedStyle.description}
            </span>
          </div>

          {engineOnline === false && (
            <div className="flex items-start gap-3 rounded-xl border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-destructive" />
              <div className="min-w-0 space-y-1.5">
                <p className="font-medium">The studio engine is offline.</p>
                <p className="text-xs leading-relaxed text-muted-foreground">
                  Start it in a terminal inside the project folder, then refresh this page:
                </p>
                <code className="block break-words rounded-md bg-background/60 px-2 py-1 font-mono text-[11px] text-muted-foreground">
                  PYTHONPATH=src .venv/Scripts/python.exe -m uvicorn pvse.api.main:app --host 127.0.0.1 --port 8000
                </code>
                <button
                  type="button"
                  onClick={() => void refresh()}
                  className="inline-flex items-center gap-1.5 text-xs font-medium text-foreground underline underline-offset-4 hover:text-primary"
                >
                  <RefreshCw className="h-3 w-3" />
                  Check again
                </button>
              </div>
            </div>
          )}

          {error && (
            <div className="flex items-start gap-3 rounded-xl border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-destructive" />
              <span className="break-words">{error}</span>
            </div>
          )}

          <div className="flex flex-col gap-4 border-t pt-5 sm:flex-row sm:items-center sm:justify-between">
            <ProviderNote engineOnline={engineOnline} providers={providers} />
            <button
              type="submit"
              disabled={submitting || engineOnline === false}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-primary px-5 py-3 text-sm font-semibold text-primary-foreground transition-all hover:brightness-105 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {submitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Starting…
                </>
              ) : (
                <>
                  Produce
                  <ArrowRight className="h-4 w-4" />
                </>
              )}
            </button>
          </div>
        </form>
      </section>

      <section className="space-y-4">
        <div className="flex items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-xl font-semibold tracking-tight">Your videos</h2>
            <p className="text-sm text-muted-foreground">
              Every video you produce is saved here and stays on this computer.
            </p>
          </div>
          <button
            type="button"
            onClick={() => void refresh()}
            className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs text-muted-foreground transition-colors hover:border-primary/40 hover:text-foreground"
          >
            <RefreshCw className="h-3 w-3" />
            Refresh
          </button>
        </div>

        {loadingList ? (
          <div className="flex items-center gap-2 text-sm text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" />
            Loading your videos…
          </div>
        ) : productions.length === 0 ? (
          <div className="flex flex-col items-center gap-2 rounded-2xl border border-dashed px-6 py-10 text-center">
            <Clapperboard className="h-5 w-5 text-muted-foreground" />
            <p className="text-sm font-medium">No videos yet</p>
            <p className="max-w-sm text-xs leading-relaxed text-muted-foreground">
              Write an idea above and press Produce. Your finished clips will appear here as soon as
              the first one is ready.
            </p>
          </div>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {productions.map((item) => (
              <ProductionCard
                key={item.id}
                item={item}
                onOpen={() => navigate(item.review ? `/runs/${item.id}` : `/production/${item.id}`)}
              />
            ))}
          </div>
        )}
      </section>

      <DemoGallery />
    </div>
  );
}

function ProviderNote({
  engineOnline,
  providers,
}: {
  engineOnline: boolean | null;
  providers: ProvidersResponse | null;
}) {
  if (engineOnline === null) {
    return (
      <span className="inline-flex items-center gap-2 text-xs text-muted-foreground">
        <Loader2 className="h-3.5 w-3.5 animate-spin" />
        Checking the studio engine…
      </span>
    );
  }
  if (engineOnline === false || !providers) {
    return <span className="text-xs text-muted-foreground">Waiting for the studio engine.</span>;
  }
  const active = providers.providers.find((provider) => provider.id === providers.active);
  if (!active) {
    return (
      <div className="space-y-0.5 text-xs leading-relaxed text-muted-foreground">
        <p className="font-medium text-foreground">Scriptwriter: built-in template</p>
        <p>No AI model was found, so the script comes from a simple template. A model makes it richer.</p>
      </div>
    );
  }
  return (
    <div className="space-y-0.5 text-xs leading-relaxed text-muted-foreground">
      <p className="inline-flex items-center gap-1.5 font-medium text-foreground">
        <CheckCircle2 className="h-3.5 w-3.5 text-primary" />
        Scriptwriter: {active.label} · {active.model}
      </p>
      <p>
        {active.kind === 'local'
          ? 'A model running on this computer writes the script. Nothing is sent online.'
          : 'A cloud model writes the script using your saved key.'}
      </p>
    </div>
  );
}

function ProductionCard({ item, onOpen }: { item: ProductionSummary; onOpen: () => void }) {
  const poster = mediaUrl(item.poster_url);
  const failed = item.status === 'failed';
  const waiting = Boolean(item.review);
  const busy = item.status !== 'completed' && !failed && !waiting;

  return (
    <button
      type="button"
      onClick={onOpen}
      className="group overflow-hidden rounded-2xl border bg-card/85 text-left transition-all hover:border-primary/40 hover:shadow-lg hover:shadow-black/20"
    >
      <div className="relative w-full overflow-hidden bg-black/40" style={aspectStyle(item.aspect)}>
        {poster ? (
          <img
            src={poster}
            alt=""
            className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.02]"
          />
        ) : (
          <div className="flex h-full w-full items-center justify-center">
            <Clapperboard className="h-6 w-6 text-muted-foreground" />
          </div>
        )}
        {busy && (
          <div className="absolute inset-x-0 bottom-0 h-0.5 bg-black/40">
            <div
              className="h-full bg-primary transition-all duration-500"
              style={{ width: `${Math.max(4, Math.min(100, item.progress))}%` }}
            />
          </div>
        )}
      </div>
      <div className="space-y-1.5 p-4">
        <p className="line-clamp-2 font-display text-base font-semibold leading-snug tracking-tight">
          {item.title || 'Untitled video'}
        </p>
        <p className="text-xs text-muted-foreground">
          {item.duration_seconds}s · {aspectLabel(item.aspect)} · {styleLabel(item.style)}
        </p>
        <p
          className={`inline-flex items-center gap-1.5 text-xs ${
            failed ? 'text-destructive' : waiting ? 'text-amber-500' : busy ? 'text-primary' : 'text-emerald-500'
          }`}
        >
          {failed ? (
            <XCircle className="h-3 w-3" />
          ) : waiting ? (
            <Clock className="h-3 w-3" />
          ) : busy ? (
            <Loader2 className="h-3 w-3 animate-spin" />
          ) : (
            <CheckCircle2 className="h-3 w-3" />
          )}
          {statusLine(item)}
        </p>
        {waiting && (
          <span className="inline-flex items-center gap-1 rounded-lg bg-primary px-3 py-1.5 text-xs font-semibold text-primary-foreground">
            Review now
            <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5" />
          </span>
        )}
        {failed && item.error && (
          <p className="line-clamp-2 break-words text-[11px] leading-snug text-muted-foreground">
            {item.error}
          </p>
        )}
      </div>
    </button>
  );
}
