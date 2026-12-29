import { useState } from 'react';
import { AlertCircle, Check, Loader2, RotateCcw, Shuffle } from 'lucide-react';
import { api, type RoutingState } from '../../lib/api';

interface RoutingPanelProps {
  routing: RoutingState;
  onRouting: (routing: RoutingState) => void;
}

const TIER_LABEL: Record<string, string> = {
  strong: 'strong',
  balanced: 'balanced',
  light: 'light / fast',
};

const SOURCE_LABEL: Record<string, string> = {
  env: 'from environment',
  key: 'saved key',
  local: 'local runtime',
};

function splitValue(value: string): { provider: string; model: string | null } | null {
  const index = value.indexOf('::');
  if (index < 0) return null;
  return { provider: value.slice(0, index), model: value.slice(index + 2) || null };
}

export function RoutingPanel({ routing, onRouting }: RoutingPanelProps) {
  const [busyTask, setBusyTask] = useState<string | null>(null);
  const [resetting, setResetting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const models = routing.models;
  const hasModel = models.length > 0;
  const taskLabel = (id: string) => routing.tasks.find((task) => task.task === id)?.label ?? id;

  const changeRoute = async (task: string, value: string) => {
    setBusyTask(task);
    setError(null);
    try {
      let next: RoutingState;
      if (value === 'auto') {
        next = await api.setRoute(task, null);
      } else {
        const parsed = splitValue(value);
        if (!parsed) return;
        next = await api.setRoute(task, parsed.provider, parsed.model);
      }
      onRouting(next);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not change that route.');
    } finally {
      setBusyTask(null);
    }
  };

  const resetAll = async () => {
    setResetting(true);
    setError(null);
    try {
      let next = routing;
      for (const task of routing.manual_tasks) {
        next = await api.setRoute(task, null);
      }
      onRouting(next);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not reset the routes.');
    } finally {
      setResetting(false);
    }
  };

  return (
    <div className="space-y-4">
      <p className="text-sm text-muted-foreground">
        Each task is routed to the best connected model by quality, structured-output reliability, speed and cost.
        Leave a task on <span className="font-medium text-foreground">Auto</span>, or pick a model yourself. If the
        chosen model fails or is not connected, the run tries the next best model automatically.
      </p>
      {error && (
        <p className="flex items-start gap-1.5 text-xs text-destructive">
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          {error}
        </p>
      )}
      {!hasModel && (
        <p className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-amber-700 dark:text-amber-400">
          No model is available to route yet. Add an API key above, set a provider key in your environment, or start
          a local model on this computer.
        </p>
      )}

      <div className="space-y-2">
        {routing.tasks.map((task) => {
          const value = task.source === 'manual' && task.provider ? `${task.provider}::${task.model}` : 'auto';
          const knownOption = models.some((item) => `${item.provider}::${item.model}` === value);
          return (
            <div key={task.task} className="rounded-xl border bg-card/70 p-3">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0 flex-1 space-y-0.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-medium">{task.label}</span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                        task.source === 'manual'
                          ? 'bg-primary/15 text-primary'
                          : 'bg-muted text-muted-foreground'
                      }`}
                    >
                      {task.source === 'manual' ? 'chosen by you' : 'auto'}
                    </span>
                    {task.used_by && <span className="text-[11px] text-muted-foreground">{task.used_by}</span>}
                  </div>
                  <p className="text-xs text-muted-foreground">{task.detail}</p>
                </div>
                <label className="flex shrink-0 items-center gap-1.5 text-xs">
                  <span className="sr-only">{`Model for ${task.label}`}</span>
                  <select
                    aria-label={`Model for ${task.label}`}
                    value={value}
                    disabled={busyTask === task.task || resetting}
                    onChange={(event) => void changeRoute(task.task, event.target.value)}
                    className="w-72 max-w-full rounded-md border bg-background px-2 py-1.5 text-xs disabled:opacity-50"
                  >
                    <option value="auto">
                      Auto —{' '}
                      {task.auto_provider_label ? `${task.auto_provider_label} · ${task.auto_model}` : 'no model available'}
                    </option>
                    {task.source === 'manual' && task.provider && !knownOption && (
                      <option value={value}>
                        {task.provider_label ?? task.provider} · {task.model} (not connected)
                      </option>
                    )}
                    {models.map((item) => (
                      <option key={`${item.provider}::${item.model}`} value={`${item.provider}::${item.model}`}>
                        {item.provider_label} · {item.model} ({TIER_LABEL[item.tier] ?? item.tier},{' '}
                        {item.local ? 'local' : item.free ? 'free' : 'paid'})
                      </option>
                    ))}
                  </select>
                  {busyTask === task.task && <Loader2 className="h-3.5 w-3.5 animate-spin text-muted-foreground" />}
                </label>
              </div>
              {(task.reason || task.note) && (
                <p className={`mt-2 text-[11px] ${task.note ? 'text-amber-600 dark:text-amber-400' : 'text-muted-foreground'}`}>
                  {task.note ?? task.reason}
                </p>
              )}
            </div>
          );
        })}
      </div>

      {routing.any_manual && (
        <button
          type="button"
          disabled={resetting}
          onClick={() => void resetAll()}
          className="inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-xs font-medium hover:border-primary/50 disabled:opacity-50"
        >
          {resetting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RotateCcw className="h-3.5 w-3.5" />}
          Reset all tasks to Auto
        </button>
      )}

      {models.length > 0 && (
        <div className="space-y-2">
          <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-[0.12em] text-muted-foreground">
            <Shuffle className="h-3.5 w-3.5" />
            Models the router can use
          </div>
          <ul className="grid gap-2 md:grid-cols-2">
            {models.map((model) => (
              <li key={`${model.provider}::${model.model}`} className="rounded-lg border bg-background/60 p-2.5 text-xs">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="font-medium">{model.provider_label}</span>
                  <span className="font-mono text-[11px] text-muted-foreground">{model.model}</span>
                  <span className="rounded-full bg-muted px-1.5 py-0.5 text-[10px]">{TIER_LABEL[model.tier] ?? model.tier}</span>
                  <span
                    className={`rounded-full px-1.5 py-0.5 text-[10px] font-semibold ${
                      model.free
                        ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-400'
                        : 'bg-muted text-muted-foreground'
                    }`}
                  >
                    {model.local ? 'local' : model.free ? 'free' : 'paid'}
                  </span>
                  <span className="rounded-full bg-muted px-1.5 py-0.5 text-[10px] text-muted-foreground">
                    {SOURCE_LABEL[model.source] ?? model.source}
                  </span>
                </div>
                {model.preferred_for.length > 0 && (
                  <p className="mt-1 flex items-center gap-1 text-[11px] text-emerald-700 dark:text-emerald-400">
                    <Check className="h-3 w-3" />
                    Auto choice for {model.preferred_for.map(taskLabel).join(', ')}
                  </p>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
