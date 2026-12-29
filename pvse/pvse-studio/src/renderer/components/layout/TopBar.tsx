import { Menu, Sun, Moon, Languages } from 'lucide-react';
import { useTheme } from '@/theme/ThemeContext';
import { useLanguage } from '../../i18n/LanguageContext';

interface TopBarProps {
  onMenuToggle: () => void;
}

export function TopBar({ onMenuToggle }: TopBarProps) {
  const { theme, toggleTheme } = useTheme();
  const { language, languages, setLanguage, t } = useLanguage();
  const requested = languages.filter((item) => item.requested);
  const others = languages.filter((item) => !item.requested);

  return (
    <header className="sticky top-0 z-20 h-16 border-b bg-background/80 backdrop-blur supports-[backdrop-filter]:bg-background/70">
      <div className="flex h-full w-full items-center justify-between px-4 md:px-8">
        <div className="flex items-center gap-2 md:gap-4">
          <button
            onClick={onMenuToggle}
            className="inline-flex items-center justify-center rounded-md p-2 text-muted-foreground hover:bg-accent hover:text-accent-foreground md:hidden"
            aria-label={t('common.openMenu')}
          >
            <Menu className="h-5 w-5" />
          </button>
          <div className="flex items-center gap-2 md:hidden">
            <img src="/icon.svg" alt="" className="h-6 w-6 rounded" />
            <span className="font-display text-sm font-semibold tracking-tight">PVSE Studio</span>
          </div>
          <span className="hidden text-xs text-muted-foreground md:inline">
            {t('shell.tagline')}
          </span>
        </div>

        <div className="flex items-center gap-1.5">
          <label className="inline-flex items-center gap-1.5 rounded-md border border-input bg-card px-2 py-1.5 text-muted-foreground shadow-sm transition-colors hover:bg-accent focus-within:ring-2 focus-within:ring-ring/70">
            <Languages className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span className="sr-only">{t('common.language')}</span>
            <select
              aria-label={t('common.language')}
              title={t('common.language')}
              value={language}
              onChange={(event) => setLanguage(event.target.value)}
              className="max-w-[9.5rem] cursor-pointer rounded-sm border-0 bg-card px-0 py-0 text-xs text-foreground outline-none"
            >
              <optgroup label={t('settings.requestedLanguages')}>
                {requested.map((item) => (
                  <option key={item.code} value={item.code}>
                    {item.nativeName} ({item.name})
                  </option>
                ))}
              </optgroup>
              {others.length > 0 && (
                <optgroup label={t('settings.moreLanguages')}>
                  {others.map((item) => (
                    <option key={item.code} value={item.code}>
                      {item.nativeName} ({item.name})
                    </option>
                  ))}
                </optgroup>
              )}
            </select>
          </label>
          <button
            onClick={toggleTheme}
            className="inline-flex items-center justify-center rounded-md border border-input bg-card p-2 text-muted-foreground shadow-sm transition-colors hover:bg-accent hover:text-accent-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/70"
            aria-label={theme === 'dark' ? t('common.switchLight') : t('common.switchDark')}
            title={theme === 'dark' ? t('common.switchLight') : t('common.switchDark')}
          >
            {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
        </div>
      </div>
    </header>
  );
}
