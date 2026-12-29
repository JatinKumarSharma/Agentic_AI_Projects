import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, Check, Cpu, HardDrive, KeyRound, ListChecks, Loader2, RefreshCw, Unplug } from 'lucide-react';
import { api, type GpuMode, type GpuStatus, type ProviderModelList, type ProviderSetupResponse } from '../lib/api';
import { ModelQuestionCard, formatGigabytes } from '../components/models/ModelQuestionCard';
import { KeyBatchForm } from '../components/models/KeyBatchForm';
import { RoutingPanel } from '../components/models/RoutingPanel';
import { StoragePanel } from '../components/models/StoragePanel';
import { ModelCatalogPanel } from '../components/models/ModelCatalogPanel';
import { SetupGuidePanel } from '../components/models/SetupGuidePanel';
import { ResolutionPanel } from '../components/models/ResolutionPanel';
import { LanguagePanel } from '../components/models/LanguagePanel';
import { useLanguage } from '../i18n/LanguageContext';

const TABS = [
  { id: 'everyday', label: 'settings.tab.everyday' },
  { id: 'models', label: 'settings.tab.models' },
  { id: 'routing', label: 'settings.tab.routing' },
  { id: 'gpu', label: 'settings.tab.gpu' },
  { id: 'advanced', label: 'settings.tab.advanced' },
] as const;

type SettingsTab = (typeof TABS)[number]['id'];

export function ModelsPage() {
  const { t } = useLanguage();
  const [tab, setTab] = useState<SettingsTab>('everyday');
  const [setup, setSetup] = useState<ProviderSetupResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [disconnecting, setDisconnecting] = useState(false);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [modelList, setModelList] = useState<ProviderModelList | null>(null);
  const [modelChoice, setModelChoice] = useState('');
  const [loadingModels, setLoadingModels] = useState(false);
  const [savingModel, setSavingModel] = useState(false);
  const [gpu, setGpu] = useState<GpuStatus | null>(null);
  const [gpuError, setGpuError] = useState<string | null>(null);
  const [gpuBusy, setGpuBusy] = useState(false);
  const [gpuCheck, setGpuCheck] = useState<{ ok: boolean; text: string } | null>(null);
  const [kaggleUser, setKaggleUser] = useState('');
  const [kaggleSecret, setKaggleSecret] = useState('');
  const [kaggleKind, setKaggleKind] = useState<'key' | 'token'>('token');
  const [accountCheck, setAccountCheck] = useState<{ username: string; ok: boolean; text: string } | null>(null);

  const loadGpu = useCallback(async () => {
    try {
      setGpu(await api.gpuStatus());
      setGpuError(null);
    } catch (err) {
      setGpuError(err instanceof Error ? err.message : 'Could not read the GPU render status.');
    }
  }, []);

  useEffect(() => {
    void loadGpu();
  }, [loadGpu]);

  const saveGpu = async (patch: { mode?: GpuMode; kernel_slug?: string }) => {
    setGpuBusy(true);
    setGpuCheck(null);
    try {
      setGpu(await api.saveGpuSettings(patch));
      setGpuError(null);
    } catch (err) {
      setGpuError(err instanceof Error ? err.message : 'Could not save the GPU render setting.');
    } finally {
      setGpuBusy(false);
    }
  };

  const checkGpu = async () => {
    setGpuBusy(true);
    setGpuCheck(null);
    try {
      const result = await api.verifyGpu();
      setGpuCheck(
        result.ok
          ? { ok: true, text: `Connected as ${result.username ?? 'your Kaggle account'}.` }
          : { ok: false, text: result.error ?? 'Kaggle rejected the credentials.' },
      );
    } catch (err) {
      setGpuCheck({ ok: false, text: err instanceof Error ? err.message : 'Could not reach Kaggle.' });
    } finally {
      setGpuBusy(false);
    }
  };

  const addGpuAccount = async () => {
    const username = kaggleUser.trim();
    const secret = kaggleSecret.trim();
    if (!username || !secret) {
      setGpuError('Enter the Kaggle username and its API key or token.');
      return;
    }
    setGpuBusy(true);
    setGpuCheck(null);
    setAccountCheck(null);
    try {
      setGpu(await api.addGpuAccount(kaggleKind === 'token' ? { username, token: secret } : { username, key: secret }));
      setKaggleUser('');
      setKaggleSecret('');
      setGpuError(null);
    } catch (err) {
      setGpuError(err instanceof Error ? err.message : 'Could not save the Kaggle account.');
    } finally {
      setGpuBusy(false);
    }
  };

  const removeGpuAccount = async (username: string) => {
    setGpuBusy(true);
    setAccountCheck(null);
    try {
      setGpu(await api.removeGpuAccount(username));
      setGpuError(null);
    } catch (err) {
      setGpuError(err instanceof Error ? err.message : 'Could not remove the Kaggle account.');
    } finally {
      setGpuBusy(false);
    }
  };

  const checkGpuAccount = async (username: string) => {
    setGpuBusy(true);
    setAccountCheck(null);
    try {
      const result = await api.verifyGpuAccount(username);
      setAccountCheck(
        result.ok
          ? { username, ok: true, text: `Connected as ${result.username ?? username}.` }
          : { username, ok: false, text: result.error ?? 'Kaggle rejected the credentials.' },
      );
    } catch (err) {
      setAccountCheck({
        username,
        ok: false,
        text: err instanceof Error ? err.message : 'Could not reach Kaggle.',
      });
    } finally {
      setGpuBusy(false);
    }
  };

  const load = useCallback(async () => {
    try {
      const response = await api.providerSetup();
      setSetup(response);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not inspect models on this computer.');
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const hasRunningInstall = Boolean(setup?.installs.some((item) => item.status === 'running'));
  useEffect(() => {
    if (!hasRunningInstall) return;
    const timer = window.setInterval(() => void load(), 2500);
    return () => window.clearInterval(timer);
  }, [hasRunningInstall, load]);

  const refresh = useCallback(async () => {
    setBusy(true);
    try {
      await load();
    } finally {
      setBusy(false);
    }
  }, [load]);

  const disconnect = async () => {
    setDisconnecting(true);
    try {
      await api.setupDisconnect(setup?.providers[0]?.id);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not disconnect the provider.');
    } finally {
      setDisconnecting(false);
    }
  };

  const useLocal = async (runtimeId: string, baseUrl: string, model: string) => {
    setBusy(true);
    setError(null);
    try {
      await api.setupConnect({ provider: runtimeId, base_url: baseUrl, model });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not use that local model.');
    } finally {
      setBusy(false);
    }
  };

  const localQuestions = setup?.questions.filter((q) => ['use_local', 'install_model', 'install_runtime'].includes(q.kind)) ?? [];
  const keyQuestions = setup?.questions.filter((q) => ['enable_env', 'connect_router', 'connect_key'].includes(q.kind)) ?? [];
  const activeProvider = setup?.providers[0];

  const openPicker = async (providerId: string, label: string, currentModel: string) => {
    setPickerOpen(true);
    setModelList(null);
    setModelChoice(currentModel);
    setLoadingModels(true);
    setError(null);
    try {
      const list = await api.providerModels(providerId);
      setModelList(list);
      const preferred = list.models.some((item) => item.id === list.current) ? list.current : (list.models[0]?.id ?? list.current);
      setModelChoice(preferred || currentModel);
    } catch (err) {
      setModelList({ provider: providerId, label, current: currentModel, models: [] });
      setError(err instanceof Error ? err.message : 'Could not list models; type a model id instead.');
    } finally {
      setLoadingModels(false);
    }
  };

  const saveModel = async (providerId: string, model: string | null) => {
    setSavingModel(true);
    setError(null);
    try {
      const next = await api.selectProviderModel(providerId, model);
      setSetup(next);
      setPickerOpen(false);
      setModelList(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not change the model.');
    } finally {
      setSavingModel(false);
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-8">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1.5">
          <p className="text-[11px] font-medium uppercase tracking-[0.14em] text-primary">{t('nav.settings')}</p>
          <h1 className="font-display text-2xl font-semibold tracking-tight">{t('nav.settings')}</h1>
          <p className="max-w-2xl text-sm text-muted-foreground">{t('settings.subtitle')}</p>
        </div>
        <button
          type="button"
          onClick={() => void refresh()}
          disabled={busy}
          className="inline-flex items-center gap-2 rounded-lg border bg-background px-3 py-2 text-xs font-semibold disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${busy ? 'animate-spin' : ''}`} />
          Re-scan
        </button>
      </header>

      {error && (
        <div className="flex items-start gap-2 rounded-xl border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          {error}
        </div>
      )}

      <nav className="flex flex-wrap gap-1 rounded-xl border bg-card/60 p-1" aria-label="Settings sections">
        {TABS.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setTab(item.id)}
            aria-pressed={tab === item.id}
            className={`rounded-lg px-3 py-2 text-xs font-semibold transition-colors ${
              tab === item.id
                ? 'bg-primary text-primary-foreground'
                : 'text-muted-foreground hover:text-foreground'
            }`}
          >
            {t(item.label)}
          </button>
        ))}
      </nav>

      <div className={tab === 'everyday' ? 'space-y-8' : 'hidden'}>
        <ResolutionPanel />
        <LanguagePanel />

        <section className="space-y-3">
          <div className="flex items-center gap-2">
            <HardDrive className="h-4 w-4 text-primary" />
            <h2 className="font-display text-lg font-semibold tracking-tight">Storage location</h2>
          </div>
          <div className="rounded-xl border bg-card/70 p-4">
            <StoragePanel onChanged={() => void load()} />
          </div>
        </section>
      </div>

      {!setup && tab !== 'everyday' && (
        <div className="space-y-3 rounded-xl border bg-card/70 p-4">
          {error ? (
            <>
              <p className="text-sm text-destructive">{error}</p>
              <p className="text-xs text-muted-foreground">
                These settings could not be loaded from the engine. Make sure the engine is running, then retry.
              </p>
              <button
                type="button"
                onClick={() => void refresh()}
                className="inline-flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs font-medium hover:border-primary/50"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Retry
              </button>
            </>
          ) : (
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" />
              Inspecting local models and environment keys…
            </div>
          )}
        </div>
      )}

      {setup && (
        <>
          <div className={tab === 'everyday' ? 'space-y-8' : 'hidden'}>
          <section className="grid gap-3 md:grid-cols-3">
            <div className="rounded-xl border bg-card/70 p-4 md:col-span-2">
              <p className="text-[11px] font-medium uppercase tracking-[0.14em] text-muted-foreground">Active model</p>
              {activeProvider ? (
                <div className="mt-2 flex flex-wrap items-center gap-2">
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/15 px-2.5 py-1 text-xs font-semibold text-emerald-600 dark:text-emerald-400">
                    <Check className="h-3.5 w-3.5" />
                    {activeProvider.label}
                  </span>
                  <span className="font-mono text-xs text-muted-foreground">{activeProvider.model}</span>
                  <button
                    type="button"
                    onClick={() => void openPicker(activeProvider.id, activeProvider.label, activeProvider.model)}
                    className="inline-flex items-center gap-1.5 rounded-md border px-2 py-1 text-[11px] font-medium hover:border-primary/50"
                  >
                    Change model
                  </button>
                </div>
              ) : (
                <div className="mt-2 space-y-1">
                  <p className="text-sm font-medium text-amber-600 dark:text-amber-400">No AI model connected — scripts use the built-in template.</p>
                  <p className="text-xs text-muted-foreground">Answer any question below to use a real model.</p>
                </div>
              )}
              {pickerOpen && activeProvider && (
                <div className="mt-3 space-y-2 rounded-lg border bg-background/60 p-3">
                  {loadingModels ? (
                    <div className="flex items-center gap-2 text-xs text-muted-foreground">
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      Loading models from {activeProvider.label}…
                    </div>
                  ) : modelList ? (
                    <>
                      {modelList.models.length > 0 ? (
                        <label className="block space-y-1 text-xs">
                          <span className="text-muted-foreground">Model from {modelList.label}</span>
                          <select
                            aria-label="Model"
                            value={modelChoice}
                            onChange={(event) => setModelChoice(event.target.value)}
                            className="w-full rounded-md border bg-background px-2 py-1.5 font-mono text-xs"
                          >
                            {!modelList.models.some((item) => item.id === modelChoice) && modelChoice && (
                              <option value={modelChoice}>{modelChoice}</option>
                            )}
                            {modelList.models.map((item) => (
                              <option key={item.id} value={item.id}>
                                {item.id}
                                {item.free ? ' (free)' : ''}
                              </option>
                            ))}
                          </select>
                        </label>
                      ) : (
                        <p className="text-xs text-muted-foreground">No model list returned; type a model id.</p>
                      )}
                      <label className="block space-y-1 text-xs">
                        <span className="text-muted-foreground">Or type a model id</span>
                        <input
                          aria-label="Model id"
                          value={modelChoice}
                          onChange={(event) => setModelChoice(event.target.value)}
                          className="w-full rounded-md border bg-background px-2 py-1.5 font-mono text-xs"
                        />
                      </label>
                      <div className="flex flex-wrap gap-2">
                        <button
                          type="button"
                          disabled={savingModel || !modelChoice.trim()}
                          onClick={() => void saveModel(activeProvider.id, modelChoice.trim())}
                          className="inline-flex items-center gap-1.5 rounded-md bg-primary px-2.5 py-1.5 text-[11px] font-medium text-primary-foreground disabled:opacity-50"
                        >
                          {savingModel ? <Loader2 className="h-3 w-3 animate-spin" /> : <Check className="h-3 w-3" />}
                          Use this model
                        </button>
                        <button
                          type="button"
                          disabled={savingModel}
                          onClick={() => void saveModel(activeProvider.id, null)}
                          className="inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-[11px] font-medium hover:border-primary/50 disabled:opacity-50"
                        >
                          Reset to default
                        </button>
                        <button
                          type="button"
                          disabled={savingModel}
                          onClick={() => {
                            setPickerOpen(false);
                            setModelList(null);
                          }}
                          className="inline-flex items-center rounded-md border px-2.5 py-1.5 text-[11px] font-medium hover:border-primary/50 disabled:opacity-50"
                        >
                          Cancel
                        </button>
                      </div>
                    </>
                  ) : null}
                </div>
              )}
              {setup.connection.connected && (
                <div className="mt-3 flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
                  <span>
                    Connected: {setup.connection.label} ({setup.connection.model})
                  </span>
                  <button
                    type="button"
                    onClick={() => void disconnect()}
                    disabled={disconnecting}
                    className="inline-flex items-center gap-1.5 rounded-md border px-2 py-1 text-[11px] font-medium hover:border-destructive/50 hover:text-destructive disabled:opacity-50"
                  >
                    {disconnecting ? <Loader2 className="h-3 w-3 animate-spin" /> : <Unplug className="h-3 w-3" />}
                    Disconnect
                  </button>
                </div>
              )}
            </div>
            <div className="rounded-xl border bg-card/70 p-4">
              <p className="text-[11px] font-medium uppercase tracking-[0.14em] text-muted-foreground">Access</p>
              <p className="mt-2 text-sm font-medium">
                {setup.local_mode ? 'Local mode — no PVSE key needed' : setup.authenticated ? 'Owner API key verified' : 'Restricted'}
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                {setup.local_mode
                  ? 'Requests from this computer are trusted. Environment keys (for example OMNIROUTER_API_KEY) and local models are used automatically; keys you connect stay on this computer.'
                  : setup.authenticated
                    ? 'Environment keys are used automatically and connected keys are stored for this server.'
                    : 'Set PVSE_API_KEY on the server to allow access from this computer or others.'}
              </p>
            </div>
          </section>
          </div>

          <div className={tab === 'models' ? 'space-y-8' : 'hidden'}>
          {localQuestions.length > 0 && (
            <section className="space-y-3">
              <div className="flex items-center gap-2">
                <Cpu className="h-4 w-4 text-primary" />
                <h2 className="font-display text-lg font-semibold tracking-tight">Models on this computer</h2>
              </div>
              <div className="grid gap-3 md:grid-cols-2">
                {localQuestions.map((question) => (
                  <ModelQuestionCard key={question.id} question={question} onDone={load} />
                ))}
              </div>
            </section>
          )}

          <section className="space-y-3">
            <div className="flex items-center gap-2">
              <KeyRound className="h-4 w-4 text-primary" />
              <h2 className="font-display text-lg font-semibold tracking-tight">All your API keys</h2>
            </div>
            <div className="rounded-xl border bg-card/70 p-4">
              <KeyBatchForm setup={setup} onUpdated={setSetup} onRefresh={() => void load()} />
            </div>
          </section>

          {setup.catalog && (
            <section className="space-y-3">
              <div className="rounded-xl border bg-card/70 p-4">
                <ModelCatalogPanel
                  catalog={setup.catalog}
                  ollamaReady={setup.local.runtimes.some((runtime) => runtime.id === 'ollama' && (runtime.running || runtime.binary))}
                  onInstalled={() => load()}
                />
              </div>
            </section>
          )}
          </div>

          <div className={tab === 'routing' ? 'space-y-8' : 'hidden'}>
          <section className="space-y-3">
            <div className="flex items-center gap-2">
              <ListChecks className="h-4 w-4 text-primary" />
              <h2 className="font-display text-lg font-semibold tracking-tight">Model routing</h2>
            </div>
            <div className="rounded-xl border bg-card/70 p-4">
              <RoutingPanel
                routing={setup.routing}
                onRouting={(routing) => setSetup((previous) => (previous ? { ...previous, routing } : previous))}
              />
            </div>
          </section>
          </div>

          <div className={tab === 'models' ? 'space-y-8' : 'hidden'}>
          {keyQuestions.length > 0 && (
            <section className="space-y-3">
              <div className="flex items-center gap-2">
                <KeyRound className="h-4 w-4 text-primary" />
                <h2 className="font-display text-lg font-semibold tracking-tight">Routers &amp; API keys</h2>
              </div>
              <div className="grid gap-3 md:grid-cols-2">
                {keyQuestions.map((question) => (
                  <ModelQuestionCard key={question.id} question={question} onDone={load} />
                ))}
              </div>
            </section>
          )}

          {setup.installs.length > 0 && (
            <section className="space-y-3">
              <div className="flex items-center gap-2">
                <HardDrive className="h-4 w-4 text-primary" />
                <h2 className="font-display text-lg font-semibold tracking-tight">Model downloads</h2>
              </div>
              <div className="space-y-2">
                {setup.installs.map((install) => (
                  <div key={install.id} className="rounded-xl border bg-card/70 p-3 text-xs">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono font-medium">{install.model}</span>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                          install.status === 'done'
                            ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400'
                            : install.status === 'failed'
                              ? 'bg-destructive/15 text-destructive'
                              : 'bg-primary/10 text-primary'
                        }`}
                      >
                        {install.status}
                      </span>
                      {install.status === 'running' && <Loader2 className="h-3 w-3 animate-spin text-primary" />}
                    </div>
                    {install.output_tail && (
                      <pre className="mt-2 max-h-24 overflow-auto whitespace-pre-wrap rounded-lg bg-background p-2 font-mono text-[11px] text-muted-foreground">
                        {install.output_tail}
                      </pre>
                    )}
                  </div>
                ))}
              </div>
            </section>
          )}

          <section className="space-y-3">
            <SetupGuidePanel />
          </section>
          </div>

          <div className={tab === 'gpu' ? 'space-y-8' : 'hidden'}>
          <section className="space-y-3">
            <h2 className="font-display text-lg font-semibold tracking-tight">GPU render offload</h2>
            {gpuError && <p className="text-xs text-destructive">{gpuError}</p>}
            {gpu && (
              <div className="space-y-4 rounded-xl border bg-card/70 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-medium">
                    {gpu.usable
                      ? 'Videos render on Kaggle GPU'
                      : gpu.mode === 'off'
                        ? 'Videos render on this computer only'
                        : 'Videos render on this computer (Kaggle not ready)'}
                  </p>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                      gpu.usable
                        ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400'
                        : 'bg-muted text-muted-foreground'
                    }`}
                  >
                    {gpu.usable ? 'Kaggle GPU' : 'Local CPU'}
                  </span>
                </div>
                <p className="text-xs text-muted-foreground">{gpu.reason}</p>
                <div className="flex flex-wrap items-end gap-3">
                  <label className="flex flex-col gap-1 text-xs text-muted-foreground">
                    Render mode
                    <select
                      aria-label="GPU render mode"
                      disabled={gpuBusy}
                      value={gpu.mode}
                      onChange={(event) => void saveGpu({ mode: event.target.value as GpuMode })}
                      className="rounded-md border bg-background px-2 py-1.5 text-xs text-foreground disabled:opacity-50"
                    >
                      <option value="auto">Auto — Kaggle when connected</option>
                      <option value="kaggle">Kaggle only — never fall back locally</option>
                      <option value="off">This computer only</option>
                    </select>
                  </label>
                  <label className="flex flex-col gap-1 text-xs text-muted-foreground">
                    Kaggle kernel name
                    <input
                      key={gpu.kernel_slug}
                      aria-label="Kaggle kernel slug"
                      defaultValue={gpu.kernel_slug}
                      disabled={gpuBusy}
                      onBlur={(event) => {
                        const value = event.target.value.trim();
                        if (value && value !== gpu.kernel_slug) void saveGpu({ kernel_slug: value });
                      }}
                      className="w-48 rounded-md border bg-background px-2 py-1.5 font-mono text-xs text-foreground disabled:opacity-50"
                    />
                  </label>
                  <button
                    type="button"
                    disabled={gpuBusy || !gpu.configured}
                    onClick={() => void checkGpu()}
                    className="inline-flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs font-medium hover:border-primary/50 disabled:opacity-50"
                  >
                    {gpuBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
                    Check connection
                  </button>
                </div>
                {gpuCheck && (
                  <p className={`flex items-center gap-1.5 text-xs ${gpuCheck.ok ? 'text-emerald-600 dark:text-emerald-400' : 'text-destructive'}`}>
                    {gpuCheck.ok ? <Check className="h-3.5 w-3.5" /> : <AlertCircle className="h-3.5 w-3.5" />}
                    {gpuCheck.text}
                  </p>
                )}
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <span>Weekly Kaggle GPU quota ({gpu.weekly.week})</span>
                    <span className="text-muted-foreground">
                      {gpu.weekly.used_hours.toFixed(1)} of {gpu.weekly.limit_hours} h used · {gpu.weekly.remaining_hours.toFixed(1)} h left
                    </span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
                    <div
                      className={`h-full rounded-full ${gpu.weekly.exhausted ? 'bg-destructive' : 'bg-primary'}`}
                      style={{ width: `${Math.min(100, Math.max(0, gpu.weekly.percent))}%` }}
                    />
                  </div>
                </div>
                <div className="space-y-2">
                  <p className="text-xs font-medium">Kaggle accounts</p>
                  {gpu.accounts.length > 0 ? (
                    <ul className="space-y-2">
                      {gpu.accounts.map((account) => (
                        <li key={account.username} className="rounded-lg border p-2.5 text-xs">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="flex flex-wrap items-center gap-2">
                              <span className="font-mono font-medium">{account.username}</span>
                              <span className="rounded-full bg-muted px-2 py-0.5 text-[11px] text-muted-foreground">
                                {account.source} · {account.method}
                              </span>
                              {account.available ? (
                                gpu.active_account?.username === account.username && (
                                  <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[11px] font-semibold text-emerald-600 dark:text-emerald-400">
                                    In use
                                  </span>
                                )
                              ) : (
                                <span className="rounded-full bg-destructive/15 px-2 py-0.5 text-[11px] font-semibold text-destructive">
                                  {account.marked_exhausted ? 'Quota used up (Kaggle)' : 'Quota used up'}
                                </span>
                              )}
                            </span>
                            <span className="flex items-center gap-2">
                              <button
                                type="button"
                                disabled={gpuBusy}
                                onClick={() => void checkGpuAccount(account.username)}
                                className="rounded-md border px-2 py-1 text-[11px] hover:border-primary/50 disabled:opacity-50"
                              >
                                Test
                              </button>
                              {account.saved && (
                                <button
                                  type="button"
                                  disabled={gpuBusy}
                                  onClick={() => void removeGpuAccount(account.username)}
                                  className="rounded-md border px-2 py-1 text-[11px] text-destructive hover:border-destructive/50 disabled:opacity-50"
                                >
                                  Remove
                                </button>
                              )}
                            </span>
                          </div>
                          <p className="mt-1 text-muted-foreground">
                            This week: {account.quota.used_hours.toFixed(1)} of {account.quota.limit_hours} h used ·{' '}
                            {account.quota.remaining_hours.toFixed(1)} h left
                          </p>
                          {accountCheck?.username === account.username && (
                            <p
                              className={`mt-1 flex items-center gap-1.5 ${
                                accountCheck.ok ? 'text-emerald-600 dark:text-emerald-400' : 'text-destructive'
                              }`}
                            >
                              {accountCheck.ok ? <Check className="h-3.5 w-3.5" /> : <AlertCircle className="h-3.5 w-3.5" />}
                              {accountCheck.text}
                            </p>
                          )}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-xs text-muted-foreground">No Kaggle accounts yet.</p>
                  )}
                  <div className="flex flex-wrap items-end gap-2 rounded-lg border border-dashed p-2.5">
                    <label className="flex flex-col gap-1 text-xs text-muted-foreground">
                      Kaggle username
                      <input
                        aria-label="Kaggle username"
                        value={kaggleUser}
                        disabled={gpuBusy}
                        onChange={(event) => setKaggleUser(event.target.value)}
                        placeholder="your-kaggle-name"
                        className="w-40 rounded-md border bg-background px-2 py-1.5 text-xs text-foreground disabled:opacity-50"
                      />
                    </label>
                    <label className="flex flex-col gap-1 text-xs text-muted-foreground">
                      Credential type
                      <select
                        aria-label="Kaggle credential type"
                        value={kaggleKind}
                        disabled={gpuBusy}
                        onChange={(event) => setKaggleKind(event.target.value as 'key' | 'token')}
                        className="rounded-md border bg-background px-2 py-1.5 text-xs text-foreground disabled:opacity-50"
                      >
                        <option value="token">API token</option>
                        <option value="key">Legacy API key</option>
                      </select>
                    </label>
                    <label className="flex min-w-[220px] flex-1 flex-col gap-1 text-xs text-muted-foreground">
                      {kaggleKind === 'token' ? 'Kaggle API token' : 'Kaggle API key'}
                      <input
                        aria-label={kaggleKind === 'token' ? 'Kaggle API token' : 'Kaggle API key'}
                        type="password"
                        value={kaggleSecret}
                        disabled={gpuBusy}
                        onChange={(event) => setKaggleSecret(event.target.value)}
                        autoComplete="off"
                        className="rounded-md border bg-background px-2 py-1.5 font-mono text-xs text-foreground disabled:opacity-50"
                      />
                    </label>
                    <button
                      type="button"
                      disabled={gpuBusy}
                      onClick={() => void addGpuAccount()}
                      className="inline-flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs font-medium hover:border-primary/50 disabled:opacity-50"
                    >
                      {gpuBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <KeyRound className="h-3.5 w-3.5" />}
                      Add Kaggle account
                    </button>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    Add several Kaggle accounts (each has about 30 GPU hours a week). Renders use the account with the
                    most hours left and move to the next account when one runs out. Kernel{' '}
                    <span className="font-mono">{gpu.kernel}</span>
                  </p>
                </div>
                {!gpu.configured && gpu.setup && (
                    <div className="space-y-1.5 rounded-lg border border-dashed p-3 text-xs">
                      <p className="font-medium">{gpu.setup.title}</p>
                      <p className="text-muted-foreground">{gpu.setup.message}</p>
                      <ol className="list-decimal space-y-1 pl-4 text-muted-foreground">
                        {gpu.setup.steps.map((step) => (
                          <li key={step}>{step}</li>
                        ))}
                      </ol>
                      <p className="font-mono text-[11px] text-muted-foreground">
                        {gpu.setup.env.join(' + ')} or {gpu.setup.file}
                      </p>
                      <a
                        href={gpu.setup.url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-block text-primary underline underline-offset-4"
                      >
                        Open Kaggle API settings
                      </a>
                    </div>
                )}
                {gpu.last_job && (
                  <p className="text-xs text-muted-foreground">
                    Last Kaggle job <span className="font-mono">{gpu.last_job.id}</span>: {gpu.last_job.status}
                    {gpu.last_job.seconds ? ` · ${gpu.last_job.seconds.toFixed(0)} s` : ''}
                    {gpu.last_job.device ? ` · ${gpu.last_job.device}` : ''}
                  </p>
                )}
              </div>
            )}
          </section>

          <section className="space-y-3">
            <SetupGuidePanel focus="kaggle" />
          </section>
          </div>

          <div className={tab === 'advanced' ? 'space-y-8' : 'hidden'}>
          <section className="space-y-3">
            <h2 className="font-display text-lg font-semibold tracking-tight">Local runtimes</h2>
            <div className="grid gap-3 md:grid-cols-2">
              {setup.local.runtimes.map((runtime) => (
                <article key={runtime.id} className="rounded-xl border bg-card/70 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-sm font-semibold">{runtime.label}</h3>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                        runtime.running
                          ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400'
                          : 'bg-muted text-muted-foreground'
                      }`}
                    >
                      {runtime.running ? 'Running' : 'Not running'}
                    </span>
                  </div>
                  <p className="mt-1 font-mono text-[11px] text-muted-foreground">{runtime.base_url}</p>
                  {runtime.binary && (
                    <p className="mt-1 truncate font-mono text-[11px] text-muted-foreground">Binary: {runtime.binary}</p>
                  )}
                  {runtime.models.length > 0 ? (
                    <ul className="mt-3 space-y-1.5">
                      {runtime.models.map((model) => (
                        <li key={model.name} className="flex flex-wrap items-center justify-between gap-2 text-xs">
                          <span className="min-w-0 break-all font-mono">
                            {model.name}
                            {model.size_bytes > 0 && (
                              <span className="ml-2 text-muted-foreground">{formatGigabytes(model.size_bytes)}</span>
                            )}
                            {!model.usable && <span className="ml-2 text-muted-foreground">(not a chat model)</span>}
                          </span>
                          {model.usable && runtime.running && (
                            <button
                              type="button"
                              disabled={busy}
                              onClick={() => void useLocal(runtime.id, runtime.base_url, model.name)}
                              className="rounded-md border px-2 py-1 text-[11px] font-medium hover:border-primary/50 disabled:opacity-50"
                            >
                              Use
                            </button>
                          )}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="mt-3 text-xs text-muted-foreground">
                      {runtime.running ? 'Running, but no model is loaded yet.' : 'Start this app to use its models here.'}
                    </p>
                  )}
                  {runtime.models.length > 0 && !runtime.running && (
                    <p className="mt-2 text-xs text-muted-foreground">Start this app to use these models here.</p>
                  )}
                  {runtime.install_url && (
                    <a
                      href={runtime.install_url}
                      target="_blank"
                      rel="noreferrer"
                      className="mt-3 inline-block text-xs text-primary underline underline-offset-4"
                    >
                      {runtime.running ? 'Get more models' : 'Install or download'}
                    </a>
                  )}
                </article>
              ))}
            </div>
          </section>

          {setup.local.model_files.length > 0 && (
            <section className="space-y-3">
              <h2 className="font-display text-lg font-semibold tracking-tight">Model files on disk</h2>
              <ul className="space-y-1.5 rounded-xl border bg-card/70 p-4 text-xs">
                {setup.local.model_files.slice(0, 12).map((file) => (
                  <li key={file.path} className="flex flex-wrap items-center justify-between gap-2">
                    <span className="min-w-0 break-all font-mono">{file.path}</span>
                    <span className="text-muted-foreground">
                      {file.format.toUpperCase()} · {formatGigabytes(file.size_bytes)}
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          )}

          <section className="space-y-3">
            <h2 className="font-display text-lg font-semibold tracking-tight">Environment variables</h2>
            <div className="flex flex-wrap gap-2">
              {setup.env_keys.map((item) => (
                <span
                  key={`${item.provider}:${item.env_var}`}
                  title={`${item.label} — ${item.set ? 'set in environment' : 'not set'}`}
                  className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 font-mono text-[11px] ${
                    item.set ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400' : 'text-muted-foreground'
                  }`}
                >
                  {item.env_var}
                  <span className="font-sans">{item.set ? 'detected' : 'not set'}</span>
                </span>
              ))}
            </div>
            <p className="text-xs text-muted-foreground">
              Values are never shown or sent to the browser. Set a variable before starting the server to use it.
            </p>
          </section>

          <section className="space-y-3">
            <h2 className="font-display text-lg font-semibold tracking-tight">All providers</h2>
            <div className="overflow-x-auto rounded-xl border">
              <table className="w-full text-left text-xs">
                <thead className="border-b bg-muted/40 text-muted-foreground">
                  <tr>
                    <th className="px-3 py-2 font-medium">Provider</th>
                    <th className="px-3 py-2 font-medium">Type</th>
                    <th className="px-3 py-2 font-medium">Default model</th>
                    <th className="px-3 py-2 font-medium">Key</th>
                    <th className="px-3 py-2 font-medium"></th>
                  </tr>
                </thead>
                <tbody>
                  {setup.presets.map((preset) => (
                    <tr key={preset.id} className="border-b last:border-0">
                      <td className="px-3 py-2 font-medium">
                        {preset.label}
                        {preset.connected && (
                          <span className="ml-2 rounded-full bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-600 dark:text-emerald-400">
                            connected
                          </span>
                        )}
                      </td>
                      <td className="px-3 py-2 text-muted-foreground">
                        {preset.kind === 'router' ? 'router' : 'provider'} · {preset.free ? 'free' : 'paid'}
                      </td>
                      <td className="px-3 py-2 font-mono text-[11px] text-muted-foreground">{preset.default_model}</td>
                      <td className="px-3 py-2 font-mono text-[11px] text-muted-foreground">
                        {preset.env_present ? `${preset.env_name} detected` : preset.env_vars.join(' / ')}
                      </td>
                      <td className="px-3 py-2">
                        {preset.signup_url && (
                          <a
                            href={preset.signup_url}
                            target="_blank"
                            rel="noreferrer"
                            className="text-primary underline underline-offset-4"
                          >
                            Keys
                          </a>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          </div>

          <p className="text-xs text-muted-foreground">
            Runs: <Link to="/runs" className="text-primary underline underline-offset-4">Review Runs</Link>
          </p>
        </>
      )}
    </div>
  );
}
