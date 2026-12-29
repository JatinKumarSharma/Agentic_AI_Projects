import { useState } from 'react';
import { AlertCircle, Check, Download, KeyRound, Laptop, Loader2 } from 'lucide-react';
import { api, type SetupQuestion } from '../../lib/api';

function formatGigabytes(bytes: number) {
  if (!bytes) return '';
  return `${(bytes / (1024 ** 3)).toFixed(1)} GB`;
}

export function ModelQuestionCard({
  question,
  compact = false,
  onDone,
}: {
  question: SetupQuestion;
  compact?: boolean;
  onDone: () => void | Promise<void>;
}) {
  const [apiKey, setApiKey] = useState('');
  const [customModel, setCustomModel] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const run = async (action: () => Promise<unknown>, success: string) => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await action();
      setNotice(success);
      setApiKey('');
      await onDone();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'That did not work.');
    } finally {
      setBusy(false);
    }
  };

  const provider = question.provider;
  const modelOptions = compact ? question.options.slice(0, 2) : question.options;

  return (
    <article className="flex flex-col gap-3 rounded-xl border bg-card/70 p-4" data-question-kind={question.kind}>
      <div className="flex items-start gap-2">
        {question.kind === 'use_local' || question.kind === 'install_model' || question.kind === 'install_runtime' ? (
          <Laptop className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
        ) : (
          <KeyRound className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
        )}
        <div className="space-y-1">
          <h3 className="text-sm font-semibold leading-snug">{question.title}</h3>
          <p className="text-xs leading-relaxed text-muted-foreground">{question.detail}</p>
        </div>
      </div>

      {question.kind === 'use_local' && (
        <button
          type="button"
          disabled={busy}
          onClick={() =>
            run(
              () =>
                api.setupConnect({
                  provider: question.runtime ?? '',
                  model: question.model ?? '',
                  base_url: question.base_url ?? undefined,
                }),
              'This local model is now active.',
            )
          }
          className="inline-flex w-fit items-center gap-2 rounded-lg bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground disabled:opacity-50"
        >
          {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Check className="h-3.5 w-3.5" />}
          Use this model
        </button>
      )}

      {question.kind === 'enable_env' && provider && (
        <button
          type="button"
          disabled={busy}
          onClick={() =>
            run(
              () => api.setupConnect({ provider: provider.id, use_env: true }),
              `${provider.label} is now active.`,
            )
          }
          className="inline-flex w-fit items-center gap-2 rounded-lg bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground disabled:opacity-50"
        >
          {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Check className="h-3.5 w-3.5" />}
          Use {question.env_var}
        </button>
      )}

      {(question.kind === 'connect_router' || question.kind === 'connect_key') && provider && (
        <form
          className="flex flex-wrap items-center gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            if (!apiKey.trim() || busy) return;
            void run(
              () => api.setupConnect({ provider: provider.id, api_key: apiKey.trim() }),
              `${provider.label} is now active.`,
            );
          }}
        >
          <input
            type="password"
            autoComplete="off"
            value={apiKey}
            onChange={(event) => setApiKey(event.target.value)}
            placeholder={`Paste your ${provider.label} API key`}
            aria-label={`${provider.label} API key`}
            className="min-w-0 flex-1 rounded-lg border bg-background px-3 py-2 text-sm"
          />
          <button
            type="submit"
            disabled={busy || !apiKey.trim()}
            className="inline-flex items-center gap-2 rounded-lg bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground disabled:opacity-50"
          >
            {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : null}
            Connect
          </button>
          {provider.signup_url && (
            <a
              href={provider.signup_url}
              target="_blank"
              rel="noreferrer"
              className="text-xs text-primary underline underline-offset-4"
            >
              {provider.free ? 'Get a free key' : 'Get a key'}
            </a>
          )}
        </form>
      )}

      {question.kind === 'install_model' && (
        <div className="space-y-2">
          <div className="flex flex-wrap gap-2">
            {modelOptions.map((option) => (
              <button
                key={option.id}
                type="button"
                disabled={busy}
                title={option.note}
                onClick={() =>
                  run(
                    () => api.setupInstall(option.id, question.runtime ?? 'ollama'),
                    `Downloading ${option.id}. It will appear under local models when ready.`,
                  )
                }
                className="inline-flex items-center gap-1.5 rounded-lg border bg-background px-3 py-2 text-xs font-medium hover:border-primary/50 disabled:opacity-50"
              >
                <Download className="h-3.5 w-3.5" />
                {option.label} · {option.size_gb.toFixed(1)} GB
              </button>
            ))}
          </div>
          {!compact && (
            <form
              className="flex flex-wrap items-center gap-2"
              onSubmit={(event) => {
                event.preventDefault();
                const tag = customModel.trim();
                if (!tag || busy) return;
                void run(
                  () => api.setupInstall(tag, question.runtime ?? 'ollama'),
                  `Downloading ${tag}. It will appear under local models when ready.`,
                );
              }}
            >
              <input
                type="text"
                value={customModel}
                onChange={(event) => setCustomModel(event.target.value)}
                placeholder="Any Ollama model, e.g. deepseek-r1:7b"
                aria-label="Custom model to install"
                className="min-w-0 flex-1 rounded-lg border bg-background px-3 py-2 text-sm"
              />
              <button
                type="submit"
                disabled={busy || !customModel.trim()}
                className="inline-flex items-center gap-2 rounded-lg border bg-background px-3 py-2 text-xs font-semibold disabled:opacity-50"
              >
                {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />}
                Install model
              </button>
            </form>
          )}
        </div>
      )}

      {question.kind === 'install_runtime' && question.install && (
        <div className="space-y-2 text-xs">
          <ol className="list-decimal space-y-1 pl-4 text-muted-foreground">
            {question.install.steps.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ol>
          {question.install.command && (
            <code className="block overflow-x-auto rounded-lg border bg-background px-3 py-2 font-mono text-[11px]">
              {question.install.command}
            </code>
          )}
          <a
            href={question.install.url}
            target="_blank"
            rel="noreferrer"
            className="inline-block text-primary underline underline-offset-4"
          >
            Download Ollama for {question.install.os}
          </a>
        </div>
      )}

      {notice && (
        <p className="inline-flex items-center gap-1.5 text-xs text-emerald-500">
          <Check className="h-3.5 w-3.5" />
          {notice}
        </p>
      )}
      {error && (
        <p className="inline-flex items-start gap-1.5 text-xs text-destructive">
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          {error}
        </p>
      )}
    </article>
  );
}

export { formatGigabytes };
