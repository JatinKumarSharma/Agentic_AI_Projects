import { useEffect, useMemo, useState } from 'react';
import { AlertCircle, Check, Languages as LanguagesIcon, Loader2 } from 'lucide-react';
import { useLanguage } from '../../i18n/LanguageContext';

export function LanguagePanel() {
  const { language, videoLanguage, languages, savePreferences, t } = useLanguage();
  const [ui, setUi] = useState(language);
  const [video, setVideo] = useState(videoLanguage);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setUi(language);
  }, [language]);

  useEffect(() => {
    setVideo(videoLanguage);
  }, [videoLanguage]);

  const { requested, others } = useMemo(() => {
    const sorted = [...languages].sort((a, b) => a.name.localeCompare(b.name));
    return {
      requested: sorted.filter((item) => item.requested),
      others: sorted.filter((item) => !item.requested),
    };
  }, [languages]);

  const optionLabel = (item: { name: string; nativeName: string; code: string }) =>
    item.nativeName && item.nativeName !== item.name
      ? `${item.nativeName} — ${item.name} (${item.code})`
      : `${item.name} (${item.code})`;

  const save = async () => {
    setSaving(true);
    setSaved(false);
    setError(null);
    try {
      await savePreferences(ui, video);
      setSaved(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : t('settings.languageSaveError'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="space-y-3">
      <div className="flex items-center gap-2">
        <LanguagesIcon className="h-4 w-4 text-primary" />
        <h2 className="font-display text-lg font-semibold tracking-tight">{t('settings.language')}</h2>
      </div>
      <div className="space-y-4 rounded-xl border bg-card/70 p-4">
        <p className="text-sm text-muted-foreground">{t('settings.languageHelp')}</p>
        <div className="grid gap-3 md:grid-cols-2">
          <label className="flex flex-col gap-1 text-xs text-muted-foreground">
            {t('settings.uiLanguage')}
            <select
              aria-label={t('settings.uiLanguage')}
              value={ui}
              onChange={(event) => {
                setUi(event.target.value);
                setSaved(false);
              }}
              className="cursor-pointer rounded-lg border border-input bg-card px-3 py-2 text-sm text-foreground shadow-sm focus:border-primary/70 focus:outline-none focus:ring-2 focus:ring-primary/20"
            >
              <optgroup label={t('settings.requestedLanguages')}>
                {requested.map((item) => (
                  <option key={item.code} value={item.code}>
                    {optionLabel(item)}
                  </option>
                ))}
              </optgroup>
              <optgroup label={t('settings.moreLanguages')}>
                {others.map((item) => (
                  <option key={item.code} value={item.code}>
                    {optionLabel(item)}
                  </option>
                ))}
              </optgroup>
            </select>
          </label>
          <label className="flex flex-col gap-1 text-xs text-muted-foreground">
            {t('settings.videoLanguage')}
            <select
              aria-label={t('settings.videoLanguage')}
              value={video}
              onChange={(event) => {
                setVideo(event.target.value);
                setSaved(false);
              }}
              className="cursor-pointer rounded-lg border border-input bg-card px-3 py-2 text-sm text-foreground shadow-sm focus:border-primary/70 focus:outline-none focus:ring-2 focus:ring-primary/20"
            >
              <optgroup label={t('settings.requestedLanguages')}>
                {requested.map((item) => (
                  <option key={item.code} value={item.code}>
                    {optionLabel(item)}
                  </option>
                ))}
              </optgroup>
              <optgroup label={t('settings.moreLanguages')}>
                {others.map((item) => (
                  <option key={item.code} value={item.code}>
                    {optionLabel(item)}
                  </option>
                ))}
              </optgroup>
            </select>
          </label>
        </div>
        <p className="text-xs text-muted-foreground">{t('settings.videoLanguageHelp')}</p>
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={() => void save()}
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-lg bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground disabled:opacity-50"
          >
            {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Check className="h-3.5 w-3.5" />}
            {t('settings.saveLanguage')}
          </button>
          {saved && (
            <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-600 dark:text-emerald-400">
              <Check className="h-3.5 w-3.5" />
              {t('settings.languageSaved')}
            </span>
          )}
          {error && (
            <span className="inline-flex items-center gap-1 text-xs text-destructive">
              <AlertCircle className="h-3.5 w-3.5" />
              {error}
            </span>
          )}
        </div>
      </div>
    </section>
  );
}
