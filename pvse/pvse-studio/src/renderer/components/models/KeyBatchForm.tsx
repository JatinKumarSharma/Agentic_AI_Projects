import { useState } from 'react';
import { AlertCircle, Check, KeyRound, Loader2, Unplug } from 'lucide-react';
import { api, type BatchKeyResult, type ProviderSetupResponse } from '../../lib/api';

interface KeyBatchFormProps {
  setup: ProviderSetupResponse;
  onUpdated: (state: ProviderSetupResponse) => void;
  onRefresh: () => void;
  compact?: boolean;
}

export function KeyBatchForm({ setup, onUpdated, onRefresh, compact = false }: KeyBatchFormProps) {
  const [values, setValues] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [envBusy, setEnvBusy] = useState<string | null>(null);
  const [results, setResults] = useState<BatchKeyResult[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [disconnecting, setDisconnecting] = useState<string | null>(null);
  const [customBase, setCustomBase] = useState('');
  const [customModel, setCustomModel] = useState('');
  const [customKey, setCustomKey] = useState('');
  const [customBusy, setCustomBusy] = useState(false);
  const [customMessage, setCustomMessage] = useState<string | null>(null);
  const [showCustom, setShowCustom] = useState(false);

  const presets = setup.presets;
  const entered = presets.filter((preset) => (values[preset.id] ?? '').trim().length > 0);

  const applyResponse = (response: Awaited<ReturnType<typeof api.connectBatch>>) => {
    setResults(response.results);
    const failed = new Set(response.results.filter((item) => !item.ok).map((item) => item.provider));
    setValues((previous) =>
      Object.fromEntries(Object.entries(previous).filter(([provider]) => failed.has(provider))),
    );
    onUpdated(response.state);
  };

  const submit = async () => {
    const keys = entered.map((preset) => ({ provider: preset.id, api_key: (values[preset.id] ?? '').trim() }));
    if (keys.length === 0) return;
    setBusy(true);
    setError(null);
    setResults(null);
    try {
      applyResponse(await api.connectBatch(keys));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not connect those keys.');
    } finally {
      setBusy(false);
    }
  };

  const useEnvKey = async (provider: string) => {
    setEnvBusy(provider);
    setError(null);
    setResults(null);
    try {
      applyResponse(await api.connectBatch([{ provider, api_key: '', use_env: true }]));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not use that environment key.');
    } finally {
      setEnvBusy(null);
    }
  };

  const disconnectProvider = async (provider: string) => {
    setDisconnecting(provider);
    setError(null);
    try {
      await api.setupDisconnect(provider);
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not disconnect that provider.');
    } finally {
      setDisconnecting(null);
    }
  };

  const connectCustom = async () => {
    if (!customBase.trim() || !customModel.trim()) return;
    setCustomBusy(true);
    setError(null);
    setCustomMessage(null);
    try {
      await api.setupConnect({
        provider: 'custom',
        base_url: customBase.trim(),
        model: customModel.trim(),
        api_key: customKey.trim() || undefined,
      });
      setCustomBase('');
      setCustomModel('');
      setCustomKey('');
      setCustomMessage('Custom endpoint connected.');
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not connect the custom endpoint.');
    } finally {
      setCustomBusy(false);
    }
  };

  const succeeded = results?.filter((item) => item.ok) ?? [];
  const failed = results?.filter((item) => !item.ok) ?? [];

  return (
    <div className="space-y-3">
      {setup.connections.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {setup.connections.map((connection) => (
            <span
              key={connection.provider}
              className="inline-flex items-center gap-2 rounded-full border bg-background/60 px-2.5 py-1 text-[11px]"
            >
              <span className="font-medium">{connection.label}</span>
              <span className="font-mono text-muted-foreground">{connection.model}</span>
              <button
                type="button"
                aria-label={`Disconnect ${connection.provider}`}
                disabled={disconnecting === connection.provider}
                onClick={() => void disconnectProvider(connection.provider)}
                className="text-muted-foreground hover:text-destructive disabled:opacity-50"
              >
                {disconnecting === connection.provider ? (
                  <Loader2 className="h-3 w-3 animate-spin" />
                ) : (
                  <Unplug className="h-3 w-3" />
                )}
              </button>
            </span>
          ))}
        </div>
      )}

      {setup.other_env_keys.length > 0 && (
        <p className="text-[11px] text-muted-foreground">
          Other key-like variables found in your environment (not linked to a known provider):{' '}
          <span className="font-mono">{setup.other_env_keys.join(', ')}</span>. Connect one through the custom
          endpoint below if it belongs to an OpenAI-compatible service.
        </p>
      )}

      <div
        className={`grid gap-2 ${compact ? 'max-h-72 overflow-y-auto pr-1' : 'max-h-[28rem] overflow-y-auto pr-1 md:grid-cols-2'}`}
      >
        {presets.map((preset) => {
          const envName = preset.env_name ?? preset.env_vars[0] ?? 'environment';
          return (
            <div key={preset.id} className="rounded-lg border bg-background/60 p-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="flex items-center gap-1.5 text-xs font-medium">
                  <KeyRound className="h-3.5 w-3.5 text-muted-foreground" />
                  {preset.label}
                </span>
                <span className="flex flex-wrap items-center gap-1">
                  {preset.connected && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-800 dark:text-emerald-400">
                      <Check className="h-2.5 w-2.5" />
                      connected
                    </span>
                  )}
                  {preset.env_present && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-800 dark:text-emerald-400">
                      <Check className="h-2.5 w-2.5" />
                      {envName} detected
                    </span>
                  )}
                  <span
                    className={`rounded-full px-1.5 py-0.5 text-[10px] font-semibold ${
                      preset.free
                        ? 'bg-emerald-100 text-emerald-900 dark:bg-emerald-900 dark:text-emerald-50'
                        : 'bg-muted text-muted-foreground'
                    }`}
                  >
                    {preset.free ? 'free' : 'paid'}
                  </span>
                  <span className="rounded-full bg-muted px-1.5 py-0.5 text-[10px] text-muted-foreground">
                    {preset.kind}
                  </span>
                </span>
              </div>
              <input
                type="password"
                autoComplete="off"
                aria-label={`${preset.label} API key`}
                placeholder={
                  preset.connected
                    ? `Add another ${preset.label} key`
                    : preset.env_present
                      ? `${preset.label} key (or use ${envName})`
                      : `Paste ${preset.label} API key`
                }
                value={values[preset.id] ?? ''}
                disabled={busy || envBusy === preset.id}
                onChange={(event) => setValues((previous) => ({ ...previous, [preset.id]: event.target.value }))}
                className="mt-2 w-full rounded-md border bg-background px-2 py-1.5 font-mono text-xs disabled:opacity-50"
              />
              <div className="mt-1 flex flex-col gap-1 text-[11px] text-muted-foreground sm:flex-row sm:items-start sm:justify-between sm:gap-2">
                <span className="flex min-w-0 flex-1 flex-wrap items-center gap-1.5 break-words">
                  <span className="min-w-0 break-words">{preset.note ?? preset.default_model}</span>
                  {preset.env_present && !preset.connected && (
                    <button
                      type="button"
                      disabled={envBusy === preset.id || busy}
                      onClick={() => void useEnvKey(preset.id)}
                      className="inline-flex shrink-0 items-center gap-1 rounded-md border px-1.5 py-0.5 font-sans text-[10px] font-medium text-foreground hover:border-primary/50 disabled:opacity-50"
                    >
                      {envBusy === preset.id ? (
                        <Loader2 className="h-2.5 w-2.5 animate-spin" />
                      ) : (
                        <Check className="h-2.5 w-2.5" />
                      )}
                      Use {envName}
                    </button>
                  )}
                </span>
                {preset.signup_url && (
                  <a
                    href={preset.signup_url}
                    target="_blank"
                    rel="noreferrer"
                    className="shrink-0 self-start font-medium text-primary hover:underline"
                  >
                    Get key
                  </a>
                )}
              </div>
            </div>
          );
        })}
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          disabled={busy || entered.length === 0}
          onClick={() => void submit()}
          className="inline-flex items-center gap-1.5 rounded-md bg-primary px-3 py-1.5 text-xs font-semibold text-primary-foreground disabled:opacity-50"
        >
          {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <KeyRound className="h-3.5 w-3.5" />}
          Connect {entered.length > 0 ? `${entered.length} key${entered.length === 1 ? '' : 's'}` : 'keys'}
        </button>
        <span className="text-[11px] text-muted-foreground">
          Paste every key you have; leave the others blank. Each key is checked with its provider and stored on
          this computer. Providers already detected in your environment are marked above.
        </span>
      </div>

      {succeeded.length > 0 && (
        <p className="flex items-center gap-1.5 text-xs text-emerald-600 dark:text-emerald-400">
          <Check className="h-3.5 w-3.5" />
          Connected {succeeded.map((item) => item.label ?? item.provider).join(', ')}.
        </p>
      )}
      {failed.length > 0 && (
        <ul className="space-y-1">
          {failed.map((item) => (
            <li key={item.provider} className="flex items-start gap-1.5 text-xs text-destructive">
              <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              {item.label ?? item.provider}: {item.error}
            </li>
          ))}
        </ul>
      )}
      {error && (
        <p className="flex items-start gap-1.5 text-xs text-destructive">
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          {error}
        </p>
      )}

      {!compact && (
        <div className="rounded-lg border bg-background/60 p-2.5 text-xs">
          <button
            type="button"
            aria-expanded={showCustom}
            onClick={() => setShowCustom((previous) => !previous)}
            className="font-medium"
          >
            Custom OpenAI-compatible endpoint
          </button>
          {showCustom && (
            <>
              <div className="mt-2 grid gap-2 md:grid-cols-3">
                <input
                  aria-label="Custom base URL"
                  placeholder="https://example.com/v1"
                  value={customBase}
                  onChange={(event) => setCustomBase(event.target.value)}
                  className="rounded-md border bg-background px-2 py-1.5 font-mono text-xs"
                />
                <input
                  aria-label="Custom model id"
                  placeholder="model id"
                  value={customModel}
                  onChange={(event) => setCustomModel(event.target.value)}
                  className="rounded-md border bg-background px-2 py-1.5 font-mono text-xs"
                />
                <input
                  type="password"
                  autoComplete="off"
                  aria-label="Custom endpoint API key"
                  placeholder="API key (optional)"
                  value={customKey}
                  onChange={(event) => setCustomKey(event.target.value)}
                  className="rounded-md border bg-background px-2 py-1.5 font-mono text-xs"
                />
              </div>
              <div className="mt-2 flex items-center gap-2">
                <button
                  type="button"
                  disabled={customBusy || !customBase.trim() || !customModel.trim()}
                  onClick={() => void connectCustom()}
                  className="inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-[11px] font-medium hover:border-primary/50 disabled:opacity-50"
                >
                  {customBusy ? <Loader2 className="h-3 w-3 animate-spin" /> : <Check className="h-3 w-3" />}
                  Connect endpoint
                </button>
                {customMessage && (
                  <span className="text-[11px] text-emerald-600 dark:text-emerald-400">{customMessage}</span>
                )}
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}
