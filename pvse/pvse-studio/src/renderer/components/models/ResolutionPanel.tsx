import { useCallback, useEffect, useState } from 'react';
import { AlertCircle, Check, Loader2, MonitorPlay } from 'lucide-react';
import { api, type VideoSettings } from '../../lib/api';

export function ResolutionPanel() {
  const [settings, setSettings] = useState<VideoSettings | null>(null);
  const [preset, setPreset] = useState('1080p');
  const [width, setWidth] = useState('1920');
  const [height, setHeight] = useState('1080');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const apply = useCallback((data: VideoSettings) => {
    setSettings(data);
    setPreset(data.preset);
    setWidth(String(data.preset === 'custom' ? data.width : data.aspects['16:9'].width));
    setHeight(String(data.preset === 'custom' ? data.height : data.aspects['16:9'].height));
  }, []);

  useEffect(() => {
    let cancelled = false;
    api
      .videoSettings()
      .then((data) => {
        if (!cancelled) apply(data);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Could not read the video resolution.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [apply]);

  const selectPreset = (value: string) => {
    setPreset(value);
    setSaved(false);
    if (settings && value !== 'custom') {
      const match = settings.presets.find((item) => item.id === value);
      if (match) {
        setWidth(String(match.width));
        setHeight(String(match.height));
      }
    }
  };

  const save = async () => {
    setSaving(true);
    setSaved(false);
    setError(null);
    try {
      const parsedWidth = Number(width);
      const parsedHeight = Number(height);
      const data = await api.saveVideoSettings(
        preset === 'custom'
          ? { preset, width: parsedWidth, height: parsedHeight }
          : { preset },
      );
      apply(data);
      setSaved(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save the video resolution.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="rounded-xl border bg-card/70 p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <MonitorPlay className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
          <div>
            <h2 className="text-sm font-semibold">Video resolution</h2>
            <p className="text-xs text-muted-foreground">
              Default output size for new videos, across landscape, portrait and square formats.
            </p>
          </div>
        </div>
        {settings && (
          <span className="rounded-full border px-2 py-0.5 text-[11px] font-medium text-muted-foreground">
            {settings.width} × {settings.height}
          </span>
        )}
      </div>

      {loading ? (
        <p className="mt-3 flex items-center gap-2 text-xs text-muted-foreground">
          <Loader2 className="h-3 w-3 animate-spin" /> Reading resolution setting…
        </p>
      ) : (
        <div className="mt-4 space-y-3">
          <div className="flex flex-wrap items-end gap-3">
            <label className="flex flex-col gap-1 text-xs text-muted-foreground">
              Resolution
              <select
                aria-label="Video resolution"
                value={preset}
                onChange={(event) => selectPreset(event.target.value)}
                className="rounded-lg border bg-background px-3 py-2 text-sm text-foreground"
              >
                {(settings?.presets ?? []).map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.label} — {item.width}×{item.height}
                  </option>
                ))}
                <option value="custom">Custom size…</option>
              </select>
            </label>
            {preset === 'custom' && (
              <>
                <label className="flex flex-col gap-1 text-xs text-muted-foreground">
                  Width (px)
                  <input
                    type="number"
                    aria-label="Custom width"
                    value={width}
                    min={settings?.custom.min ?? 240}
                    max={settings?.custom.max ?? 4320}
                    step={settings?.custom.step ?? 2}
                    onChange={(event) => {
                      setWidth(event.target.value);
                      setSaved(false);
                    }}
                    className="w-28 rounded-lg border bg-background px-3 py-2 text-sm text-foreground"
                  />
                </label>
                <label className="flex flex-col gap-1 text-xs text-muted-foreground">
                  Height (px)
                  <input
                    type="number"
                    aria-label="Custom height"
                    value={height}
                    min={settings?.custom.min ?? 240}
                    max={settings?.custom.max ?? 4320}
                    step={settings?.custom.step ?? 2}
                    onChange={(event) => {
                      setHeight(event.target.value);
                      setSaved(false);
                    }}
                    className="w-28 rounded-lg border bg-background px-3 py-2 text-sm text-foreground"
                  />
                </label>
              </>
            )}
            <button
              type="button"
              onClick={() => void save()}
              disabled={saving}
              className="inline-flex items-center gap-1.5 rounded-lg bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground disabled:opacity-50"
            >
              {saving ? <Loader2 className="h-3 w-3 animate-spin" /> : saved ? <Check className="h-3 w-3" /> : null}
              {saved ? 'Saved' : 'Save resolution'}
            </button>
          </div>

          {settings && (
            <div className="grid gap-2 sm:grid-cols-3">
              {(['16:9', '9:16', '1:1'] as const).map((aspect) => (
                <div
                  key={aspect}
                  className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5 rounded-lg border border-dashed px-3 py-2 text-xs"
                >
                  <span className="font-medium text-foreground">{aspect}</span>
                  <span className="text-muted-foreground">
                    {settings.aspects[aspect].width} × {settings.aspects[aspect].height}
                  </span>
                </div>
              ))}
            </div>
          )}

          {error && (
            <p className="flex items-start gap-1.5 text-xs text-destructive">
              <AlertCircle className="mt-0.5 h-3 w-3 shrink-0" />
              {error}
            </p>
          )}
        </div>
      )}
    </section>
  );
}
