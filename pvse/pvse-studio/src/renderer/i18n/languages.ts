export interface UiLanguage {
  code: string;
  name: string;
  nativeName: string;
  script: string;
  direction: 'ltr' | 'rtl';
  fontStack: string;
  requested?: boolean;
}

export const LATIN_FONTS = "'Segoe UI', 'Noto Sans', 'DejaVu Sans', Arial, sans-serif";
export const DEVANAGARI_FONTS = "'Noto Sans Devanagari', 'Nirmala UI', Mangal, 'Segoe UI', sans-serif";
export const BENGALI_FONTS = "'Noto Sans Bengali', 'Nirmala UI', Vrinda, 'Segoe UI', sans-serif";
export const ARABIC_FONTS = "'Noto Sans Arabic', 'Segoe UI', Tahoma, 'DejaVu Sans', sans-serif";
export const JAPANESE_FONTS = "'Noto Sans JP', 'Yu Gothic', Meiryo, 'Hiragino Sans', 'Microsoft YaHei', sans-serif";
export const CHINESE_FONTS = "'Noto Sans SC', 'Microsoft YaHei', 'PingFang SC', SimHei, sans-serif";
export const TELUGU_FONTS = "'Noto Sans Telugu', 'Nirmala UI', Gautami, 'Segoe UI', sans-serif";
export const TAMIL_FONTS = "'Noto Sans Tamil', 'Nirmala UI', Latha, 'Segoe UI', sans-serif";
export const GUJARATI_FONTS = "'Noto Sans Gujarati', 'Nirmala UI', Shruti, 'Segoe UI', sans-serif";
export const GURMUKHI_FONTS = "'Noto Sans Gurmukhi', 'Nirmala UI', Raavi, 'Segoe UI', sans-serif";
export const KANNADA_FONTS = "'Noto Sans Kannada', 'Nirmala UI', Tunga, 'Segoe UI', sans-serif";
export const MALAYALAM_FONTS = "'Noto Sans Malayalam', 'Nirmala UI', Kartika, 'Segoe UI', sans-serif";

export const FALLBACK_LANGUAGES: UiLanguage[] = [
  { code: 'en', name: 'English', nativeName: 'English', script: 'Latin', direction: 'ltr', fontStack: LATIN_FONTS, requested: true },
  { code: 'fr', name: 'French', nativeName: 'Français', script: 'Latin', direction: 'ltr', fontStack: LATIN_FONTS, requested: true },
  { code: 'es', name: 'Spanish', nativeName: 'Español', script: 'Latin', direction: 'ltr', fontStack: LATIN_FONTS, requested: true },
  { code: 'hi', name: 'Hindi', nativeName: 'हिन्दी', script: 'Devanagari', direction: 'ltr', fontStack: DEVANAGARI_FONTS, requested: true },
  { code: 'de', name: 'German', nativeName: 'Deutsch', script: 'Latin', direction: 'ltr', fontStack: LATIN_FONTS, requested: true },
  { code: 'ja', name: 'Japanese', nativeName: '日本語', script: 'Japanese', direction: 'ltr', fontStack: JAPANESE_FONTS, requested: true },
  { code: 'zh', name: 'Chinese', nativeName: '中文', script: 'Han', direction: 'ltr', fontStack: CHINESE_FONTS, requested: true },
  { code: 'ru', name: 'Russian', nativeName: 'Русский', script: 'Cyrillic', direction: 'ltr', fontStack: LATIN_FONTS, requested: true },
  { code: 'pl', name: 'Polish', nativeName: 'Polski', script: 'Latin', direction: 'ltr', fontStack: LATIN_FONTS, requested: true },
  { code: 'sv', name: 'Swedish', nativeName: 'Svenska', script: 'Latin', direction: 'ltr', fontStack: LATIN_FONTS, requested: true },
  { code: 'bn', name: 'Bengali', nativeName: 'বাংলা', script: 'Bengali', direction: 'ltr', fontStack: BENGALI_FONTS, requested: true },
  { code: 'te', name: 'Telugu', nativeName: 'తెలుగు', script: 'Telugu', direction: 'ltr', fontStack: TELUGU_FONTS, requested: true },
  { code: 'ta', name: 'Tamil', nativeName: 'தமிழ்', script: 'Tamil', direction: 'ltr', fontStack: TAMIL_FONTS, requested: true },
  { code: 'gu', name: 'Gujarati', nativeName: 'ગુજરાતી', script: 'Gujarati', direction: 'ltr', fontStack: GUJARATI_FONTS, requested: true },
  { code: 'mr', name: 'Marathi', nativeName: 'मराठी', script: 'Devanagari', direction: 'ltr', fontStack: DEVANAGARI_FONTS, requested: true },
  { code: 'pa', name: 'Punjabi', nativeName: 'ਪੰਜਾਬੀ', script: 'Gurmukhi', direction: 'ltr', fontStack: GURMUKHI_FONTS, requested: true },
  { code: 'as', name: 'Assamese', nativeName: 'অসমীয়া', script: 'Bengali', direction: 'ltr', fontStack: BENGALI_FONTS, requested: true },
  { code: 'kn', name: 'Kannada', nativeName: 'ಕನ್ನಡ', script: 'Kannada', direction: 'ltr', fontStack: KANNADA_FONTS, requested: true },
  { code: 'ml', name: 'Malayalam', nativeName: 'മലയാളം', script: 'Malayalam', direction: 'ltr', fontStack: MALAYALAM_FONTS, requested: true },
  { code: 'ar', name: 'Arabic', nativeName: 'العربية', script: 'Arabic', direction: 'rtl', fontStack: ARABIC_FONTS, requested: true },
  { code: 'lus', name: 'Mizo', nativeName: 'Mizo ṭawng', script: 'Latin', direction: 'ltr', fontStack: LATIN_FONTS, requested: true },
  { code: 'nag', name: 'Naga', nativeName: 'Naga', script: 'Latin', direction: 'ltr', fontStack: LATIN_FONTS, requested: true },
  { code: 'bho', name: 'Bhojpuri', nativeName: 'भोजपुरी', script: 'Devanagari', direction: 'ltr', fontStack: DEVANAGARI_FONTS, requested: true },
  { code: 'pt', name: 'Portuguese', nativeName: 'Português', script: 'Latin', direction: 'ltr', fontStack: LATIN_FONTS },
  { code: 'it', name: 'Italian', nativeName: 'Italiano', script: 'Latin', direction: 'ltr', fontStack: LATIN_FONTS },
  { code: 'nl', name: 'Dutch', nativeName: 'Nederlands', script: 'Latin', direction: 'ltr', fontStack: LATIN_FONTS },
  { code: 'tr', name: 'Turkish', nativeName: 'Türkçe', script: 'Latin', direction: 'ltr', fontStack: LATIN_FONTS },
  { code: 'ko', name: 'Korean', nativeName: '한국어', script: 'Hangul', direction: 'ltr', fontStack: LATIN_FONTS },
  { code: 'vi', name: 'Vietnamese', nativeName: 'Tiếng Việt', script: 'Latin', direction: 'ltr', fontStack: LATIN_FONTS },
  { code: 'id', name: 'Indonesian', nativeName: 'Bahasa Indonesia', script: 'Latin', direction: 'ltr', fontStack: LATIN_FONTS },
  { code: 'ur', name: 'Urdu', nativeName: 'اردو', script: 'Arabic', direction: 'rtl', fontStack: ARABIC_FONTS },
  { code: 'fa', name: 'Persian', nativeName: 'فارسی', script: 'Arabic', direction: 'rtl', fontStack: ARABIC_FONTS },
  { code: 'he', name: 'Hebrew', nativeName: 'עברית', script: 'Hebrew', direction: 'rtl', fontStack: ARABIC_FONTS },
  { code: 'th', name: 'Thai', nativeName: 'ไทย', script: 'Thai', direction: 'ltr', fontStack: LATIN_FONTS },
  { code: 'or', name: 'Odia', nativeName: 'ଓଡ଼ିଆ', script: 'Odia', direction: 'ltr', fontStack: DEVANAGARI_FONTS },
  { code: 'ne', name: 'Nepali', nativeName: 'नेपाली', script: 'Devanagari', direction: 'ltr', fontStack: DEVANAGARI_FONTS },
  { code: 'si', name: 'Sinhala', nativeName: 'සිංහල', script: 'Sinhala', direction: 'ltr', fontStack: LATIN_FONTS },
  { code: 'uk', name: 'Ukrainian', nativeName: 'Українська', script: 'Cyrillic', direction: 'ltr', fontStack: LATIN_FONTS },
  { code: 'sw', name: 'Swahili', nativeName: 'Kiswahili', script: 'Latin', direction: 'ltr', fontStack: LATIN_FONTS },
  { code: 'el', name: 'Greek', nativeName: 'Ελληνικά', script: 'Greek', direction: 'ltr', fontStack: LATIN_FONTS },
  { code: 'am', name: 'Amharic', nativeName: 'አማርኛ', script: 'Ethiopic', direction: 'ltr', fontStack: LATIN_FONTS },
  { code: 'fil', name: 'Filipino', nativeName: 'Filipino', script: 'Latin', direction: 'ltr', fontStack: LATIN_FONTS },
  { code: 'ms', name: 'Malay', nativeName: 'Bahasa Melayu', script: 'Latin', direction: 'ltr', fontStack: LATIN_FONTS },
  { code: 'hu', name: 'Hungarian', nativeName: 'Magyar', script: 'Latin', direction: 'ltr', fontStack: LATIN_FONTS },
  { code: 'cs', name: 'Czech', nativeName: 'Čeština', script: 'Latin', direction: 'ltr', fontStack: LATIN_FONTS },
  { code: 'ro', name: 'Romanian', nativeName: 'Română', script: 'Latin', direction: 'ltr', fontStack: LATIN_FONTS },
];

export function findLanguage(code: string, languages: UiLanguage[] = FALLBACK_LANGUAGES): UiLanguage {
  const wanted = (code || 'en').toLowerCase();
  const base = wanted.split('-')[0];
  return (
    languages.find((item) => item.code.toLowerCase() === wanted || item.code.toLowerCase() === base) ??
    FALLBACK_LANGUAGES[0]
  );
}
