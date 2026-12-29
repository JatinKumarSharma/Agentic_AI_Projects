import { useMemo, useState } from 'react';
import { Check, Download, Loader2 } from 'lucide-react';
import { api, type CatalogModel, type ModelCatalog } from '../../lib/api';

function ModelRow({
  model,
  ollamaReady,
  onInstall,
  installing,
}: {
  model: CatalogModel;
  ollamaReady: boolean;
  onInstall: (tag: string) => void;
  installing: string | null;
}) {
  const busy = installing === model.ollama_tag;
  return (
    <li className="rounded-xl border bg-card/60 p-3" data-model-id={model.id}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0 space-y-0.5">
          <p className="text-sm font-semibold">
            {model.name}
            <span className="ml-2 text-[11px] font-normal text-muted-foreground">
              {model.params} · {model.context} ctx · {model.license}
            </span>
          </p>
          <p className="text-xs leading-relaxed text-muted-foreground">{model.best_for}</p>
          <p className="text-[11px] text-muted-foreground">
            {model.pricing}
            {model.size_gb ? ` · ~${model.size_gb} GB download` : ''}
          </p>
          {model.alternative_names.length > 0 && (
            <p className="text-[11px] text-muted-foreground">
              Alternatives: {model.alternative_names.join(', ')}
            </p>
          )}
        </div>
        <div className="flex shrink-0 items-center gap-2">
          {model.installed && (
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2 py-1 text-[11px] font-medium text-emerald-600 dark:text-emerald-300">
              <Check className="h-3 w-3" /> Installed
            </span>
          )}
          {model.provider_connected && !model.ollama_tag && (
            <span className="rounded-full bg-primary/15 px-2 py-1 text-[11px] font-medium text-primary">
              Key connected
            </span>
          )}
          {model.ollama_tag && !model.installed && (
            <button
              type="button"
              disabled={!ollamaReady || busy}
              title={ollamaReady ? 'Download and run locally with Ollama' : 'Install Ollama first (see above)'}
              onClick={() => onInstall(model.ollama_tag as string)}
              className="inline-flex items-center gap-1.5 rounded-lg border bg-background px-2.5 py-1.5 text-[11px] font-semibold hover:border-primary/50 disabled:opacity-50"
            >
              {busy ? <Loader2 className="h-3 w-3 animate-spin" /> : <Download className="h-3 w-3" />}
              Install locally
            </button>
          )}
        </div>
      </div>
    </li>
  );
}

export function ModelCatalogPanel({
  catalog,
  ollamaReady,
  compact = false,
  onInstalled,
}: {
  catalog: ModelCatalog;
  ollamaReady: boolean;
  compact?: boolean;
  onInstalled?: () => void | Promise<void>;
}) {
  const [installing, setInstalling] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [showAll, setShowAll] = useState(false);

  const freeModels = useMemo(() => catalog.models.filter((m) => m.category === 'open_source_free'), [catalog]);
  const paidModels = useMemo(() => catalog.models.filter((m) => m.category === 'paid'), [catalog]);

  const install = async (tag: string) => {
    setInstalling(tag);
    setError(null);
    setMessage(null);
    try {
      const status = await api.setupInstall(tag, 'ollama');
      setMessage(`Downloading ${status.model} in the background. It appears as installed when the pull finishes.`);
      await onInstalled?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Install did not start.');
    } finally {
      setInstalling(null);
    }
  };

  return (
    <section className="space-y-3" aria-label="Recommended models by task">
      <div className="space-y-1">
        <h3 className="text-sm font-semibold">Best models for each task</h3>
        <p className="text-xs text-muted-foreground">
          Free open-source picks run on this PC with Ollama (no key). Paid picks need a provider key; each lists
          its alternatives.
        </p>
      </div>
      {error && <p className="text-xs text-amber-700 dark:text-amber-400">{error}</p>}
      {message && <p className="text-xs text-emerald-600 dark:text-emerald-300">{message}</p>}
      <div className="space-y-2">
        {catalog.recommendations.map((task) => (
          <article key={task.id} className="rounded-xl border bg-background/60 p-3">
            <div className="mb-2">
              <p className="text-xs font-semibold">{task.label}</p>
              <p className="text-[11px] text-muted-foreground">{task.description}</p>
            </div>
            <div className="grid gap-2 md:grid-cols-3">
              {task.picks.map((pick) => {
                const model = catalog.models.find((item) => item.id === pick.model_id);
                const canInstall = Boolean(model?.ollama_tag && !model.installed && ollamaReady);
                return (
                  <div key={pick.role} className="rounded-lg border bg-card/50 p-2.5">
                    <p className="text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
                      {pick.role_label}
                    </p>
                    <p className="text-xs font-semibold">{pick.name}</p>
                    <p className="mt-0.5 text-[11px] leading-snug text-muted-foreground">{pick.best_for}</p>
                    <p className="mt-1 text-[11px] text-muted-foreground">{pick.pricing}</p>
                    {pick.alternative_names.length > 0 && (
                      <p className="mt-1 text-[10px] text-muted-foreground">
                        Alt: {pick.alternative_names.join(', ')}
                      </p>
                    )}
                    {model?.installed && (
                      <p className="mt-1 text-[10px] font-medium text-emerald-600 dark:text-emerald-300">Installed</p>
                    )}
                    {canInstall && model?.ollama_tag && (
                      <button
                        type="button"
                        disabled={installing === model.ollama_tag}
                        onClick={() => void install(model.ollama_tag as string)}
                        className="mt-1.5 inline-flex items-center gap-1 rounded-md border bg-background px-2 py-1 text-[10px] font-semibold hover:border-primary/50 disabled:opacity-50"
                      >
                        {installing === model.ollama_tag ? (
                          <Loader2 className="h-3 w-3 animate-spin" />
                        ) : (
                          <Download className="h-3 w-3" />
                        )}
                        Install {model.size_gb ? `(${model.size_gb} GB)` : ''}
                      </button>
                    )}
                  </div>
                );
              })}
            </div>
          </article>
        ))}
      </div>

      <details
        className="rounded-xl border bg-card/40 p-3"
        open={!compact || showAll}
        onToggle={(event) => setShowAll((event.target as HTMLDetailsElement).open)}
      >
        <summary className="cursor-pointer text-xs font-semibold">
          Full catalogue: {freeModels.length} free open-source · {paidModels.length} paid models
        </summary>
        <div className="mt-3 space-y-4">
          <div className="space-y-2">
            <h4 className="text-xs font-semibold">Free open-source (small–medium, local)</h4>
            {!ollamaReady && (
              <p className="text-[11px] text-muted-foreground">
                Install Ollama first to download and run these models on this computer.
              </p>
            )}
            <ul className="space-y-2">
              {freeModels.map((model) => (
                <ModelRow
                  key={model.id}
                  model={model}
                  ollamaReady={ollamaReady}
                  installing={installing}
                  onInstall={(tag) => void install(tag)}
                />
              ))}
            </ul>
          </div>
          <div className="space-y-2">
            <h4 className="text-xs font-semibold">Paid models (hosted open-weight &amp; flagship)</h4>
            <ul className="space-y-2">
              {paidModels.map((model) => (
                <ModelRow
                  key={model.id}
                  model={model}
                  ollamaReady={ollamaReady}
                  installing={installing}
                  onInstall={(tag) => void install(tag)}
                />
              ))}
            </ul>
          </div>
        </div>
      </details>
    </section>
  );
}
