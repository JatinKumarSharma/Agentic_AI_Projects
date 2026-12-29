import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { BookOpen, ExternalLink, HardDrive, KeyRound, Monitor, Cpu, RefreshCw } from 'lucide-react';
import { api, type ModelGuide } from '../../lib/api';

interface SetupGuidePanelProps {
  focus?: 'models' | 'kaggle';
}

export function SetupGuidePanel({ focus = 'models' }: SetupGuidePanelProps) {
  const [guide, setGuide] = useState<ModelGuide | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setGuide(await api.modelGuide());
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load the setup guide.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (loading && !guide) {
    return (
      <div className="flex items-center gap-2 rounded-xl border bg-card/70 p-4 text-xs text-muted-foreground">
        <RefreshCw className="h-3.5 w-3.5 animate-spin" />
        Loading the model and Kaggle guide…
      </div>
    );
  }

  if (!guide) {
    return (
      <div className="space-y-2 rounded-xl border bg-card/70 p-4 text-xs">
        <p className="text-destructive">{error ?? 'Could not load the setup guide.'}</p>
        <button
          type="button"
          onClick={() => void load()}
          className="inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-[11px] font-medium hover:border-primary/50"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Retry
        </button>
      </div>
    );
  }

  if (focus === 'kaggle') {
    const kaggle = guide.kaggle;
    return (
      <div className="space-y-4 rounded-xl border bg-card/70 p-4 text-xs">
        <div>
          <h3 className="text-sm font-semibold">Make a free Kaggle GPU key</h3>
          <p className="mt-1 text-muted-foreground">
            Rendering a long video on this computer is slow. Kaggle gives every account about {kaggle.weekly_gpu_hours}{' '}
            free GPU hours each week ({kaggle.gpu}), and PVSE runs the render there when connected.
          </p>
        </div>
        <ol className="list-decimal space-y-1.5 pl-4 text-muted-foreground">
          {kaggle.steps.map((step) => (
            <li key={step}>{step}</li>
          ))}
        </ol>
        <p className="text-muted-foreground">{kaggle.note}</p>
        <div className="flex flex-wrap gap-3">
          <Link
            to="/setup-guide#kaggle"
            className="inline-flex items-center gap-1.5 text-primary underline underline-offset-4"
          >
            <BookOpen className="h-3.5 w-3.5" />
            Full guide with troubleshooting
          </Link>
          <a
            href={kaggle.settings_url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 text-primary underline underline-offset-4"
          >
            <ExternalLink className="h-3.5 w-3.5" />
            Open Kaggle API settings
          </a>
        </div>
      </div>
    );
  }

  const apiMin = guide.api_minimum;
  const dvs = guide.dense_vs_sparse;
  const two = guide.two_models;

  return (
    <div className="space-y-5 rounded-xl border bg-card/70 p-4 text-xs">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold">Model &amp; computer guide</h3>
          <p className="mt-1 text-muted-foreground">
            PVSE works with a cloud API model (needs internet, no GPU) or a local model (needs enough RAM / VRAM).
            {guide.one_model_enough ? ' One model is enough for every task.' : ''}
          </p>
        </div>
        <Link
          to="/setup-guide"
          className="inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-[11px] font-medium hover:border-primary/50"
        >
          <BookOpen className="h-3.5 w-3.5" />
          Open the full setup guide
        </Link>
      </div>

      <div className="grid gap-3 md:grid-cols-2">
        <div className="space-y-1.5 rounded-lg border bg-background/50 p-3">
          <p className="flex items-center gap-1.5 font-semibold">
            <KeyRound className="h-3.5 w-3.5 text-primary" />
            Option A — Cloud model through an API key
          </p>
          <p className="text-muted-foreground">
            {apiMin.os}. {apiMin.ram_gb} GB RAM, {apiMin.disk_gb} GB free disk and internet. No GPU is needed;
            rendering uses the CPU (or Kaggle). Paste a key below or in “Routers &amp; API keys”.
          </p>
          <p className="text-muted-foreground">
            One cloud model can run plan, storyboard and text tasks. A second model is optional: use a small fast
            model for planning and a stronger one for scripts in <span className="font-medium text-foreground">Routing</span>.
          </p>
          <p className="text-muted-foreground">Free keys: {apiMin.free_providers.join(', ')}.</p>
          <p className="text-muted-foreground">Paid keys: {apiMin.paid_providers.join(', ')}.</p>
        </div>

        <div className="space-y-1.5 rounded-lg border bg-background/50 p-3">
          <p className="flex items-center gap-1.5 font-semibold">
            <Cpu className="h-3.5 w-3.5 text-primary" />
            Dense or sparse (MoE) — which one?
          </p>
          <p className="text-muted-foreground">{dvs.dense}</p>
          <p className="text-muted-foreground">{dvs.sparse}</p>
          <p className="text-muted-foreground">Rule of thumb: {dvs.rule_of_thumb}</p>
        </div>
      </div>

      <div className="overflow-x-auto rounded-lg border">
        <table className="w-full text-left">
          <thead className="border-b bg-muted/40 text-muted-foreground">
            <tr>
              <th className="px-3 py-2 font-medium">Local model ({guide.local_models[0]?.quantization ?? 'Q4'} GGUF)</th>
              <th className="px-3 py-2 font-medium">RAM</th>
              <th className="px-3 py-2 font-medium">GPU</th>
              <th className="px-3 py-2 font-medium">Disk</th>
              <th className="px-3 py-2 font-medium">Best for</th>
            </tr>
          </thead>
          <tbody>
            {guide.local_models.map((row) => (
              <tr key={row.id} className="border-b last:border-0">
                <td className="px-3 py-2 font-medium">
                  {row.label}
                  {row.recommended && (
                    <span className="ml-1.5 rounded-full bg-primary/15 px-1.5 py-0.5 text-[10px] font-semibold text-primary">
                      recommended
                    </span>
                  )}
                </td>
                <td className="px-3 py-2 text-muted-foreground">
                  {row.min_ram_gb} GB RAM{row.cpu_friendly ? ', CPU ok' : ''}
                </td>
                <td className="px-3 py-2 text-muted-foreground">
                  {row.recommended_vram_gb} GB VRAM{row.vram_required ? '' : ' optional'}
                </td>
                <td className="px-3 py-2 text-muted-foreground">~{row.disk_gb} GB</td>
                <td className="px-3 py-2 text-muted-foreground">{row.note}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="grid gap-3 md:grid-cols-2">
        <div className="space-y-1.5 rounded-lg border bg-background/50 p-3">
          <p className="flex items-center gap-1.5 font-semibold">
            <HardDrive className="h-3.5 w-3.5 text-primary" />
            One model or two?
          </p>
          <p className="text-muted-foreground">{two.summary}</p>
          <p className="text-muted-foreground">{two.can_mix}</p>
        </div>
        <div className="space-y-1.5 rounded-lg border bg-background/50 p-3">
          <p className="flex items-center gap-1.5 font-semibold">
            <Monitor className="h-3.5 w-3.5 text-primary" />
            Video rendering needs
          </p>
          <p className="text-muted-foreground">
            Rendering is CPU work by default (about 4 GB RAM free, a few GB disk for a 30 s clip; longer films pause
            and resume). Kaggle GPU offload is free, optional and needs a Kaggle account — see the GPU &amp; offload tab.
          </p>
        </div>
      </div>
    </div>
  );
}
