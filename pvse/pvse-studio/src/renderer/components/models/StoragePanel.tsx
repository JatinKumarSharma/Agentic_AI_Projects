import { useCallback, useEffect, useState } from 'react';
import { AlertCircle, Check, FolderOpen, HardDrive, Loader2 } from 'lucide-react';
import { api, type StorageBrowse, type StorageInfo } from '../../lib/api';

interface StoragePanelProps {
  onChanged?: () => void;
}

export function StoragePanel({ onChanged }: StoragePanelProps) {
  const [info, setInfo] = useState<StorageInfo | null>(null);
  const [draft, setDraft] = useState('');
  const [copyExisting, setCopyExisting] = useState(false);
  const [busy, setBusy] = useState(false);
  const [browsing, setBrowsing] = useState(false);
  const [browse, setBrowse] = useState<StorageBrowse | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const next = await api.storage();
      setInfo(next);
      setDraft(next.current);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not read the storage setting.');
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const openBrowser = async (path?: string) => {
    setBrowsing(true);
    setError(null);
    try {
      const next = await api.browseStorage(path);
      setBrowse(next);
      setDraft(next.path);
      setBrowsing(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not list folders.');
      setBrowsing(false);
    }
  };

  const save = async (path: string | null) => {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const result = await api.setStorage(path, path ? copyExisting : false);
      setInfo(result);
      setDraft(result.current);
      setBrowse(null);
      setMessage(
        path === null
          ? `Storage is back at the default folder: ${result.current}`
          : result.copied > 0
            ? `Storage moved to ${result.current} · copied ${result.copied} file${result.copied === 1 ? '' : 's'}`
            : `Storage moved to ${result.current}. New runs and projects are saved there.`,
      );
      onChanged?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not change the storage folder.');
    } finally {
      setBusy(false);
    }
  };

  if (!info) {
    return (
      <p className="flex items-center gap-2 text-xs text-muted-foreground">
        <Loader2 className="h-3.5 w-3.5 animate-spin" />
        Checking the storage folder…
      </p>
    );
  }

  const locked = info.locked_by_env;
  const dirty = draft.trim() !== info.current;
  const sourceLabel =
    info.source === 'environment'
      ? `overridden by PVSE_DATA_DIR`
      : info.source === 'settings'
        ? 'chosen by you'
        : 'default location';

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <HardDrive className="h-3.5 w-3.5 text-muted-foreground" />
        <span className="break-all font-mono text-foreground">{info.current}</span>
        <span className="rounded-full bg-muted px-2 py-0.5 text-[10px] text-muted-foreground">{sourceLabel}</span>
      </div>

      {locked ? (
        <p className="rounded-md border border-amber-500/40 bg-amber-500/10 p-2 text-[11px] text-amber-700 dark:text-amber-400">
          PVSE_DATA_DIR is set in the environment, so it decides the storage folder. Remove it from your start
          script or environment to choose a folder here.
        </p>
      ) : (
        <>
          {info.locations.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {info.locations.map((location) => (
                <button
                  key={location.path}
                  type="button"
                  disabled={busy}
                  onClick={() => {
                    setDraft(location.path);
                    setMessage(null);
                    setError(null);
                  }}
                  title={location.path}
                  className="rounded-full border px-2.5 py-1 text-[11px] hover:border-primary/50 disabled:opacity-50"
                >
                  {location.label}
                </button>
              ))}
            </div>
          )}

          <div className="flex flex-wrap items-center gap-2">
            <label className="flex min-w-0 flex-1 flex-col gap-1 text-[11px] text-muted-foreground">
              Storage folder (for example C:\PVSE, D:\PVSE\data or any folder you choose)
              <input
                aria-label="Storage folder"
                value={draft}
                disabled={busy}
                onChange={(event) => {
                  setDraft(event.target.value);
                  setMessage(null);
                }}
                placeholder="D:\PVSE\data"
                className="w-full rounded-md border bg-background px-2 py-1.5 font-mono text-xs text-foreground disabled:opacity-50"
              />
            </label>
            <button
              type="button"
              disabled={busy || browsing}
              onClick={() => void openBrowser(draft.trim() || undefined)}
              className="mt-4 inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-[11px] font-medium hover:border-primary/50 disabled:opacity-50"
            >
              {browsing ? <Loader2 className="h-3 w-3 animate-spin" /> : <FolderOpen className="h-3 w-3" />}
              Browse folders
            </button>
          </div>

          {browse && (
            <div className="rounded-lg border bg-background/60 p-2.5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="break-all font-mono text-[11px]">{browse.path}</span>
                <span className="flex gap-1.5">
                  {browse.parent && (
                    <button
                      type="button"
                      onClick={() => void openBrowser(browse.parent ?? undefined)}
                      className="rounded-md border px-2 py-1 text-[11px] hover:border-primary/50"
                    >
                      Up
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => {
                      setBrowse(null);
                      setMessage(null);
                    }}
                    className="rounded-md border px-2 py-1 text-[11px] hover:border-primary/50"
                  >
                    Done
                  </button>
                </span>
              </div>
              {browse.folders.length === 0 ? (
                <p className="mt-2 text-[11px] text-muted-foreground">No subfolders here. Use this folder as is.</p>
              ) : (
                <ul className="mt-2 max-h-44 space-y-1 overflow-y-auto">
                  {browse.folders.map((folder) => {
                    const name = folder.split(browse.separator).filter(Boolean).pop() ?? folder;
                    return (
                      <li key={folder}>
                        <button
                          type="button"
                          onClick={() => void openBrowser(folder)}
                          className="flex w-full items-center gap-1.5 rounded-md px-1.5 py-1 text-left hover:bg-accent"
                        >
                          <FolderOpen className="h-3 w-3 shrink-0 text-muted-foreground" />
                          <span className="truncate">{name}</span>
                        </button>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          )}

          <label className="flex items-center gap-2 text-[11px] text-muted-foreground">
            <input
              type="checkbox"
              checked={copyExisting}
              disabled={busy}
              onChange={(event) => setCopyExisting(event.target.checked)}
            />
            Copy existing runs and projects to the new folder (the old folder is kept)
          </label>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={busy || !dirty}
              onClick={() => void save(draft.trim())}
              className="inline-flex items-center gap-1.5 rounded-md bg-primary px-3 py-1.5 text-xs font-semibold text-primary-foreground disabled:opacity-50"
            >
              {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Check className="h-3.5 w-3.5" />}
              Save storage folder
            </button>
            {info.source === 'settings' && (
              <button
                type="button"
                disabled={busy}
                onClick={() => void save(null)}
                className="rounded-md border px-2.5 py-1.5 text-[11px] font-medium hover:border-primary/50 disabled:opacity-50"
              >
                Use default folder
              </button>
            )}
          </div>
        </>
      )}

      {message && (
        <p className="flex items-start gap-1.5 text-xs text-emerald-600 dark:text-emerald-400">
          <Check className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          {message}
        </p>
      )}
      {error && (
        <p className="flex items-start gap-1.5 text-xs text-destructive">
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          {error}
        </p>
      )}
    </div>
  );
}
