import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { api, type LanguageRecord } from '../lib/api';
import { FALLBACK_LANGUAGES, findLanguage, type UiLanguage } from './languages';
import { translate } from './translations';

const UI_KEY = 'pvse.uiLanguage';
const VIDEO_KEY = 'pvse.videoLanguage';

interface LanguageContextValue {
  language: string;
  videoLanguage: string;
  languages: UiLanguage[];
  direction: 'ltr' | 'rtl';
  setLanguage: (code: string) => void;
  setVideoLanguage: (code: string) => void;
  savePreferences: (ui: string, video: string) => Promise<void>;
  t: (key: string, params?: Record<string, string | number>) => string;
}

const LanguageContext = createContext<LanguageContextValue | null>(null);

function fromRecord(item: LanguageRecord): UiLanguage {
  return {
    code: item.code,
    name: item.name,
    nativeName: item.native_name,
    script: item.script,
    direction: item.direction,
    fontStack: item.font_stack,
    requested: item.requested,
  };
}

function initialCode(key: string): string {
  try {
    return localStorage.getItem(key) || 'en';
  } catch {
    return 'en';
  }
}

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [language, setLanguageState] = useState<string>(() => initialCode(UI_KEY));
  const [videoLanguage, setVideoLanguageState] = useState<string>(() => initialCode(VIDEO_KEY));
  const [languages, setLanguages] = useState<UiLanguage[]>(FALLBACK_LANGUAGES);

  useEffect(() => {
    let cancelled = false;
    Promise.all([api.preferences(), api.languages()])
      .then(([prefs, listed]) => {
        if (cancelled) return;
        if (prefs.ui_language) {
          setLanguageState(prefs.ui_language);
          try {
            localStorage.setItem(UI_KEY, prefs.ui_language);
          } catch {
            // storage can be disabled
          }
        }
        if (prefs.video_language) {
          setVideoLanguageState(prefs.video_language);
          try {
            localStorage.setItem(VIDEO_KEY, prefs.video_language);
          } catch {
            // storage can be disabled
          }
        }
        if (listed.languages?.length) {
          const merged = listed.languages.map(fromRecord);
          if (!merged.some((item) => item.code === 'en')) merged.unshift(FALLBACK_LANGUAGES[0]);
          setLanguages(merged);
        }
      })
      .catch(() => {
        // Offline or old engine: keep local choice and the built-in fallback list.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const active = useMemo(() => findLanguage(language, languages), [language, languages]);

  useEffect(() => {
    document.documentElement.lang = active.code;
    document.documentElement.dir = active.direction;
    document.documentElement.style.setProperty('--locale-font', active.fontStack);
  }, [active]);

  const setLanguage = useCallback((code: string) => {
    setLanguageState(code);
    try {
      localStorage.setItem(UI_KEY, code);
    } catch {
      // storage can be disabled
    }
    void api.savePreferences({ ui_language: code, video_language: initialCode(VIDEO_KEY) }).catch(() => {
      // keep the local change when the engine is offline
    });
  }, []);

  const setVideoLanguage = useCallback((code: string) => {
    setVideoLanguageState(code);
    try {
      localStorage.setItem(VIDEO_KEY, code);
    } catch {
      // storage can be disabled
    }
  }, []);

  const savePreferences = useCallback(async (ui: string, video: string) => {
    setLanguageState(ui);
    setVideoLanguageState(video);
    try {
      localStorage.setItem(UI_KEY, ui);
      localStorage.setItem(VIDEO_KEY, video);
    } catch {
      // storage can be disabled
    }
    await api.savePreferences({ ui_language: ui, video_language: video });
  }, []);

  const value = useMemo<LanguageContextValue>(
    () => ({
      language: active.code,
      videoLanguage,
      languages,
      direction: active.direction,
      setLanguage,
      setVideoLanguage,
      savePreferences,
      t: (key, params) => translate(active.code, key, params),
    }),
    [active, languages, savePreferences, setLanguage, setVideoLanguage, videoLanguage],
  );

  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
}

export function useLanguage(): LanguageContextValue {
  const ctx = useContext(LanguageContext);
  if (!ctx) throw new Error('useLanguage must be used inside LanguageProvider');
  return ctx;
}
