import { useCallback, useEffect, useMemo, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { Check, KeyRound, Laptop, Sparkles, X } from 'lucide-react';
import { api, type ProviderSetupResponse, type SetupQuestion } from '../../lib/api';
import { ModelQuestionCard } from './ModelQuestionCard';
import { KeyBatchForm } from './KeyBatchForm';
import { ModelCatalogPanel } from './ModelCatalogPanel';

const DISMISS_KEY = 'pvse.models.promptDismissed';

function pickQuestions(setup: ProviderSetupResponse): SetupQuestion[] {
  const ordered: SetupQuestion[] = [];
  const useLocal = setup.questions.find((q) => q.kind === 'use_local');
  if (useLocal) ordered.push(useLocal);
  for (const question of setup.questions.filter((q) => q.kind === 'enable_env')) {
    ordered.push(question);
  }
  const routers = setup.questions.filter((q) => q.kind === 'connect_router');
  const preferred = ['unorouter', 'omnirouter', 'openrouter'];
  routers.sort((a, b) => {
    const ai = preferred.indexOf(a.provider?.id ?? '');
    const bi = preferred.indexOf(b.provider?.id ?? '');
    return (ai === -1 ? 99 : ai) - (bi === -1 ? 99 : bi);
  });
  ordered.push(...routers.slice(0, 3));
  const runtime = setup.questions.find((q) => q.kind === 'install_runtime');
  if (runtime) ordered.push(runtime);
  const installs = setup.questions.filter(
    (q) => q.kind === 'install_model' && q.id.startsWith('install_recommended:'),
  );
  const generic = setup.questions.find((q) => q.kind === 'install_model' && !q.id.startsWith('install_recommended:'));
  if (generic) ordered.push(generic);
  ordered.push(...installs.slice(0, 6));
  return ordered;
}

export function ModelSetupModal({ onOpenChange }: { onOpenChange?: (open: boolean) => void } = {}) {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [setup, setSetup] = useState<ProviderSetupResponse | null>(null);
  const [open, setOpen] = useState(false);
  const [connected, setConnected] = useState(false);
  const [finished, setFinished] = useState(false);
  const [moreOpen, setMoreOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    try {
      const response = await api.providerSetup();
      setSetup(response);
      return response;
    } catch {
      return null;
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    const onSettingsRoute =
      pathname === '/models' || pathname.startsWith('/models/') || pathname === '/settings' || pathname.startsWith('/settings/');
    const onHome = pathname === '/';
    void load().then((response) => {
      if (cancelled || !response) return;
      const firstRun = !response.onboarded;
      if (!firstRun && (onSettingsRoute || window.sessionStorage.getItem(DISMISS_KEY))) return;
      if (!onHome) return;
      if (firstRun || response.needs_setup) setOpen(true);
    });
    return () => {
      cancelled = true;
    };
  }, [load, pathname]);

  const reloadAfterRefresh = useCallback(async () => {
    const response = await load();
    if (response && !response.needs_setup) setConnected(true);
    window.setTimeout(() => {
      void load();
    }, 2500);
  }, [load]);

  const dismiss = () => {
    window.sessionStorage.setItem(DISMISS_KEY, '1');
    setOpen(false);
  };

  const finish = async () => {
    setSaving(true);
    try {
      const response = await api.completeOnboarding();
      setSetup(response);
      setFinished(true);
      window.sessionStorage.removeItem(DISMISS_KEY);
      setOpen(false);
    } catch {
      dismiss();
    } finally {
      setSaving(false);
    }
  };

  const onDone = async () => {
    const response = await load();
    if (response && !response.needs_setup) setConnected(true);
  };

  const onBatchUpdated = (state: ProviderSetupResponse) => {
    setSetup(state);
    if (!state.needs_setup) setConnected(true);
  };

  const questions = useMemo(() => (setup ? pickQuestions(setup) : []), [setup]);
  const [recommended, ...moreQuestions] = questions;
  const onboarding = Boolean(setup && !setup.onboarded && !finished);
  const visible = open && pathname === '/';
  const activeSummary = useMemo(() => {
    if (!setup) return null;
    const connection = setup.connections[0];
    if (connection) return `${connection.label} · ${connection.model}`;
    return setup.active && setup.active !== 'template' ? setup.active : null;
  }, [setup]);

  useEffect(() => {
    onOpenChange?.(visible);
  }, [visible, onOpenChange]);

  if (!visible || !setup) return null;

  const ollamaReady = Boolean(setup.local.runtimes.some((runtime) => runtime.id === 'ollama' && (runtime.running || runtime.binary)));
  const envDetected = setup.env_keys.filter((item) => item.set);
  const localModels = setup.local.runtimes.flatMap((runtime) =>
    runtime.models.map((model) => `${model.name} (${runtime.label})`),
  );

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-sm">
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Set up AI models"
        className="flex max-h-[92vh] w-full max-w-3xl flex-col overflow-hidden rounded-2xl border bg-background shadow-2xl"
      >
        <div className="flex items-start justify-between gap-3 border-b p-5">
          <div className="space-y-1">
            <p className="inline-flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-[0.14em] text-primary">
              <Sparkles className="h-3.5 w-3.5" />
              {onboarding ? 'First-run setup' : 'Model setup'}
            </p>
            <h2 className="font-display text-lg font-semibold tracking-tight">
              {onboarding ? 'Set up your AI models' : 'Connect an AI model'}
            </h2>
            <p className="text-xs leading-relaxed text-muted-foreground">
              {onboarding
                ? 'One key or one free local model is enough to start. Pick the option below — the agent routes each task to the best model you have. You can add more later in Settings.'
                : 'No model is active yet, so scripts use the built-in template. Use a model on this computer, a key already set in your environment, or paste every API key you have.'}
            </p>
          </div>
          <button
            type="button"
            onClick={onboarding ? () => void finish() : dismiss}
            aria-label="Close model setup"
            className="rounded-md p-1.5 text-muted-foreground hover:bg-accent hover:text-accent-foreground"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-4 overflow-y-auto p-5">
          {onboarding && (
            <section className="grid gap-2 rounded-xl border bg-card/60 p-3 text-xs md:grid-cols-2" aria-label="Detected on this computer">
              <div>
                <p className="inline-flex items-center gap-1.5 font-semibold">
                  <KeyRound className="h-3.5 w-3.5 text-primary" /> API keys in environment
                </p>
                {envDetected.length > 0 ? (
                  <p className="mt-1 text-muted-foreground">
                    {envDetected.map((item) => `${item.label} (${item.env_var})`).join(', ')}
                  </p>
                ) : (
                  <p className="mt-1 text-muted-foreground">No provider API keys found in environment variables.</p>
                )}
              </div>
              <div>
                <p className="inline-flex items-center gap-1.5 font-semibold">
                  <Laptop className="h-3.5 w-3.5 text-primary" /> Local models found
                </p>
                {localModels.length > 0 ? (
                  <p className="mt-1 text-muted-foreground">{localModels.join(', ')}</p>
                ) : (
                  <p className="mt-1 text-muted-foreground">
                    {ollamaReady
                      ? 'Ollama is installed but has no models yet. Install a recommended one below.'
                      : 'No local model runtime found yet. Install Ollama to run free models offline.'}
                  </p>
                )}
                {setup.local.model_files.length > 0 && (
                  <p className="mt-1 text-muted-foreground">
                    Model files: {setup.local.model_files.slice(0, 5).map((file) => file.name).join(', ')}
                  </p>
                )}
              </div>
            </section>
          )}

          {connected ? (
            <div className="flex items-start gap-2 rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-4 text-sm text-emerald-800 dark:text-emerald-300">
              <Check className="mt-0.5 h-4 w-4 shrink-0" />
              <div>
                <p className="font-medium">A model is active now{activeSummary ? `: ${activeSummary}` : ''}.</p>
                <p className="mt-1 text-xs opacity-80">New runs will use it. You can change it any time under Settings.</p>
              </div>
            </div>
          ) : (
            <>
              {recommended && (
                <section className="space-y-2" aria-label="Recommended first step">
                  <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-muted-foreground">
                    Start here
                  </p>
                  <ModelQuestionCard question={recommended} compact onDone={reloadAfterRefresh} />
                </section>
              )}
              {(moreQuestions.length > 0 || setup.presets.length > 0) && (
                <details
                  className="rounded-xl border bg-card/60 p-3"
                  onToggle={(event) => setMoreOpen(event.currentTarget.open)}
                >
                  <summary className="cursor-pointer text-xs font-semibold">
                    More ways to connect — other providers, all API keys, local models
                  </summary>
                  {moreOpen && (
                    <div className="mt-3 space-y-4">
                      {moreQuestions.map((question) => (
                        <ModelQuestionCard key={question.id} question={question} compact onDone={reloadAfterRefresh} />
                      ))}
                      {setup.presets.length > 0 && (
                        <div className="rounded-xl border bg-background/60 p-3">
                          <p className="text-xs font-semibold">Enter all your API keys at once</p>
                          <p className="mt-1 text-[11px] text-muted-foreground">
                            Paste every key you have; leave the rest blank. Each key is checked with its provider and
                            stored on this computer.
                          </p>
                          <div className="mt-2">
                            <KeyBatchForm compact setup={setup} onUpdated={onBatchUpdated} onRefresh={() => void onDone()} />
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </details>
              )}
            </>
          )}

          {setup.catalog && (
            <ModelCatalogPanel catalog={setup.catalog} ollamaReady={ollamaReady} compact onInstalled={reloadAfterRefresh} />
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 border-t p-4">
          <button
            type="button"
            onClick={() => {
              dismiss();
              navigate('/settings');
            }}
            className="text-xs font-medium text-primary underline underline-offset-4"
          >
            Open Settings
          </button>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={dismiss}
              className="rounded-lg border bg-background px-3 py-2 text-xs font-semibold hover:bg-accent"
            >
              Not now
            </button>
            <button
              type="button"
              disabled={saving}
              onClick={() => void finish()}
              className="rounded-lg bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground disabled:opacity-50"
            >
              {saving ? 'Saving…' : 'Finish setup'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
