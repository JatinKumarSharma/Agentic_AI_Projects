"""Language registry shared by the Studio UI and every video pipeline.

The registry covers the languages offered in the Studio plus a broad set of
global languages.  Unknown BCP-47 codes are accepted too so a caller can pass
any language tag; they fall back to a Latin font stack and left-to-right text.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

LATIN_FONTS = "'Segoe UI', 'Noto Sans', 'DejaVu Sans', Arial, sans-serif"
DEVANAGARI_FONTS = "'Noto Sans Devanagari', 'Nirmala UI', Mangal, 'Segoe UI', sans-serif"
BENGALI_FONTS = "'Noto Sans Bengali', 'Nirmala UI', Vrinda, 'Segoe UI', sans-serif"
ARABIC_FONTS = "'Noto Sans Arabic', 'Segoe UI', Tahoma, 'DejaVu Sans', sans-serif"
JAPANESE_FONTS = "'Noto Sans JP', 'Yu Gothic', Meiryo, 'Hiragino Sans', 'Microsoft YaHei', sans-serif"
CHINESE_FONTS = "'Noto Sans SC', 'Microsoft YaHei', 'PingFang SC', SimHei, sans-serif"
KOREAN_FONTS = "'Noto Sans KR', 'Malgun Gothic', 'Apple SD Gothic Neo', sans-serif"
TELUGU_FONTS = "'Noto Sans Telugu', 'Nirmala UI', Gautami, 'Segoe UI', sans-serif"
TAMIL_FONTS = "'Noto Sans Tamil', 'Nirmala UI', Latha, 'Segoe UI', sans-serif"
GUJARATI_FONTS = "'Noto Sans Gujarati', 'Nirmala UI', Shruti, 'Segoe UI', sans-serif"
GURMUKHI_FONTS = "'Noto Sans Gurmukhi', 'Nirmala UI', Raavi, 'Segoe UI', sans-serif"
KANNADA_FONTS = "'Noto Sans Kannada', 'Nirmala UI', Tunga, 'Segoe UI', sans-serif"
MALAYALAM_FONTS = "'Noto Sans Malayalam', 'Nirmala UI', Kartika, 'Segoe UI', sans-serif"
THAI_FONTS = "'Noto Sans Thai', 'Segoe UI', Tahoma, 'DejaVu Sans', sans-serif"
HEBREW_FONTS = "'Noto Sans Hebrew', 'Segoe UI', Arial, 'DejaVu Sans', sans-serif"
ODIA_FONTS = "'Noto Sans Oriya', 'Nirmala UI', Kalinga, 'Segoe UI', sans-serif"
SINHALA_FONTS = "'Noto Sans Sinhala', 'Nirmala UI', 'Iskoola Pota', 'Segoe UI', sans-serif"
ETHIOPIC_FONTS = "'Noto Sans Ethiopic', 'Nyala', 'Segoe UI', sans-serif"
CYRILLIC_FONTS = "'Segoe UI', 'Noto Sans', 'DejaVu Sans', Arial, sans-serif"


@dataclass(frozen=True)
class Language:
    code: str
    name: str
    native_name: str
    script: str
    direction: str
    font_stack: str
    requested: bool = False


LANGUAGES: tuple[Language, ...] = (
    Language("en", "English", "English", "Latin", "ltr", LATIN_FONTS, True),
    Language("fr", "French", "Français", "Latin", "ltr", LATIN_FONTS, True),
    Language("es", "Spanish", "Español", "Latin", "ltr", LATIN_FONTS, True),
    Language("hi", "Hindi", "हिन्दी", "Devanagari", "ltr", DEVANAGARI_FONTS, True),
    Language("de", "German", "Deutsch", "Latin", "ltr", LATIN_FONTS, True),
    Language("ja", "Japanese", "日本語", "Japanese", "ltr", JAPANESE_FONTS, True),
    Language("zh", "Chinese", "中文", "Han", "ltr", CHINESE_FONTS, True),
    Language("ru", "Russian", "Русский", "Cyrillic", "ltr", CYRILLIC_FONTS, True),
    Language("pl", "Polish", "Polski", "Latin", "ltr", LATIN_FONTS, True),
    Language("sv", "Swedish", "Svenska", "Latin", "ltr", LATIN_FONTS, True),
    Language("bn", "Bengali", "বাংলা", "Bengali", "ltr", BENGALI_FONTS, True),
    Language("te", "Telugu", "తెలుగు", "Telugu", "ltr", TELUGU_FONTS, True),
    Language("ta", "Tamil", "தமிழ்", "Tamil", "ltr", TAMIL_FONTS, True),
    Language("gu", "Gujarati", "ગુજરાતી", "Gujarati", "ltr", GUJARATI_FONTS, True),
    Language("mr", "Marathi", "मराठी", "Devanagari", "ltr", DEVANAGARI_FONTS, True),
    Language("pa", "Punjabi", "ਪੰਜਾਬੀ", "Gurmukhi", "ltr", GURMUKHI_FONTS, True),
    Language("as", "Assamese", "অসমীয়া", "Bengali", "ltr", BENGALI_FONTS, True),
    Language("kn", "Kannada", "ಕನ್ನಡ", "Kannada", "ltr", KANNADA_FONTS, True),
    Language("ml", "Malayalam", "മലയാളം", "Malayalam", "ltr", MALAYALAM_FONTS, True),
    Language("ar", "Arabic", "العربية", "Arabic", "rtl", ARABIC_FONTS, True),
    Language("lus", "Mizo", "Mizo ṭawng", "Latin", "ltr", LATIN_FONTS, True),
    Language("nag", "Naga", "Naga", "Latin", "ltr", LATIN_FONTS, True),
    Language("bho", "Bhojpuri", "भोजपुरी", "Devanagari", "ltr", DEVANAGARI_FONTS, True),
    Language("pt", "Portuguese", "Português", "Latin", "ltr", LATIN_FONTS),
    Language("it", "Italian", "Italiano", "Latin", "ltr", LATIN_FONTS),
    Language("nl", "Dutch", "Nederlands", "Latin", "ltr", LATIN_FONTS),
    Language("da", "Danish", "Dansk", "Latin", "ltr", LATIN_FONTS),
    Language("no", "Norwegian", "Norsk", "Latin", "ltr", LATIN_FONTS),
    Language("fi", "Finnish", "Suomi", "Latin", "ltr", LATIN_FONTS),
    Language("tr", "Turkish", "Türkçe", "Latin", "ltr", LATIN_FONTS),
    Language("el", "Greek", "Ελληνικά", "Greek", "ltr", LATIN_FONTS),
    Language("hu", "Hungarian", "Magyar", "Latin", "ltr", LATIN_FONTS),
    Language("cs", "Czech", "Čeština", "Latin", "ltr", LATIN_FONTS),
    Language("sk", "Slovak", "Slovenčina", "Latin", "ltr", LATIN_FONTS),
    Language("ro", "Romanian", "Română", "Latin", "ltr", LATIN_FONTS),
    Language("bg", "Bulgarian", "Български", "Cyrillic", "ltr", CYRILLIC_FONTS),
    Language("uk", "Ukrainian", "Українська", "Cyrillic", "ltr", CYRILLIC_FONTS),
    Language("sr", "Serbian", "Српски", "Cyrillic", "ltr", CYRILLIC_FONTS),
    Language("hr", "Croatian", "Hrvatski", "Latin", "ltr", LATIN_FONTS),
    Language("lt", "Lithuanian", "Lietuvių", "Latin", "ltr", LATIN_FONTS),
    Language("lv", "Latvian", "Latviešu", "Latin", "ltr", LATIN_FONTS),
    Language("et", "Estonian", "Eesti", "Latin", "ltr", LATIN_FONTS),
    Language("id", "Indonesian", "Bahasa Indonesia", "Latin", "ltr", LATIN_FONTS),
    Language("ms", "Malay", "Bahasa Melayu", "Latin", "ltr", LATIN_FONTS),
    Language("fil", "Filipino", "Filipino", "Latin", "ltr", LATIN_FONTS),
    Language("vi", "Vietnamese", "Tiếng Việt", "Latin", "ltr", LATIN_FONTS),
    Language("ko", "Korean", "한국어", "Hangul", "ltr", KOREAN_FONTS),
    Language("th", "Thai", "ไทย", "Thai", "ltr", THAI_FONTS),
    Language("ur", "Urdu", "اردو", "Arabic", "rtl", ARABIC_FONTS),
    Language("fa", "Persian", "فارسی", "Arabic", "rtl", ARABIC_FONTS),
    Language("he", "Hebrew", "עברית", "Hebrew", "rtl", HEBREW_FONTS),
    Language("or", "Odia", "ଓଡ଼ିଆ", "Odia", "ltr", ODIA_FONTS),
    Language("ne", "Nepali", "नेपाली", "Devanagari", "ltr", DEVANAGARI_FONTS),
    Language("si", "Sinhala", "සිංහල", "Sinhala", "ltr", SINHALA_FONTS),
    Language("am", "Amharic", "አማርኛ", "Ethiopic", "ltr", ETHIOPIC_FONTS),
    Language("sw", "Swahili", "Kiswahili", "Latin", "ltr", LATIN_FONTS),
    Language("ha", "Hausa", "Hausa", "Latin", "ltr", LATIN_FONTS),
    Language("yo", "Yoruba", "Yorùbá", "Latin", "ltr", LATIN_FONTS),
    Language("ig", "Igbo", "Igbo", "Latin", "ltr", LATIN_FONTS),
    Language("af", "Afrikaans", "Afrikaans", "Latin", "ltr", LATIN_FONTS),
    Language("ca", "Catalan", "Català", "Latin", "ltr", LATIN_FONTS),
    Language("km", "Khmer", "ភាសាខ្មែរ", "Khmer", "ltr", LATIN_FONTS),
    Language("my", "Burmese", "မြန်မာ", "Myanmar", "ltr", LATIN_FONTS),
    Language("kk", "Kazakh", "Қазақша", "Cyrillic", "ltr", CYRILLIC_FONTS),
    Language("uz", "Uzbek", "Oʻzbekcha", "Latin", "ltr", LATIN_FONTS),
)

_BY_CODE: dict[str, Language] = {item.code: item for item in LANGUAGES}
_ALIASES = {
    "zh-cn": "zh",
    "zh-hans": "zh",
    "zh-sg": "zh",
    "zh-tw": "zh",
    "zh-hant": "zh",
    "zh-hk": "zh",
    "pt-br": "pt",
    "pt-pt": "pt",
    "en-us": "en",
    "en-gb": "en",
    "fr-fr": "fr",
    "es-es": "es",
    "de-de": "de",
    "ja-jp": "ja",
    "ko-kr": "ko",
    "mzo": "lus",
    "lus": "lus",
    "naga": "nag",
    "bhojpuri": "bho",
    "fil": "fil",
    "tl": "fil",
    "nb": "no",
    "nn": "no",
}
_CODE_RE = re.compile(r"^[a-z]{2,3}(?:-[a-z0-9]{2,8})*$")
_CJK_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uac00-\ud7af]")
_THAI_RE = re.compile(r"[\u0e00-\u0e7f]")
_WORD_RE = re.compile(r"[^\W_]+(?:['’.-][^\W_]+)*", re.UNICODE)


def normalise_code(value: str | None) -> str:
    raw = str(value or "").strip().replace("_", "-").lower()
    if not raw:
        return "en"
    if raw in _ALIASES:
        return _ALIASES[raw]
    if raw in _BY_CODE:
        return raw
    base = raw.split("-")[0]
    if base in _BY_CODE:
        return base
    if _CODE_RE.match(raw):
        return raw
    return "en"


def is_valid_language_tag(value: str | None) -> bool:
    raw = str(value or "").strip().replace("_", "-").lower()
    return bool(raw) and (raw in _ALIASES or raw in _BY_CODE or bool(_CODE_RE.match(raw)) or raw.split("-")[0] in _BY_CODE)


def resolve_language(value: str | None) -> Language:
    code = normalise_code(value)
    known = _BY_CODE.get(code)
    if known is not None:
        return known
    return Language(code, code, code, "Latin", "ltr", LATIN_FONTS)


def is_rtl(value: str | None) -> bool:
    return resolve_language(value).direction == "rtl"


def is_cjk(value: str | None) -> bool:
    return resolve_language(value).script in {"Han", "Japanese", "Hangul"}


def font_stack_for(value: str | None) -> str:
    return resolve_language(value).font_stack


def language_catalog() -> list[dict[str, str | bool]]:
    return [
        {
            "code": item.code,
            "name": item.name,
            "native_name": item.native_name,
            "script": item.script,
            "direction": item.direction,
            "font_stack": item.font_stack,
            "requested": item.requested,
        }
        for item in LANGUAGES
    ]


def language_prompt(value: str | None) -> str:
    lang = resolve_language(value)
    direction = "right-to-left" if lang.direction == "rtl" else "left-to-right"
    return (
        f"Write every title, on-screen text and narration in {lang.name} ({lang.native_name}), "
        f"using the {lang.script} script ({direction}). Do not write English copy or romanise "
        "words unless the brief itself asks for it. Keep names, numbers and facts exact."
    )


def clip_text(text: str, max_units: int, value: str | None = None) -> str:
    """Trim text to a word-equivalent budget in a script-aware way."""
    raw = " ".join((text or "").split())
    if max_units <= 0 or not raw:
        return ""
    lang = resolve_language(value) if value else None
    if lang is not None and lang.script in {"Han", "Japanese"}:
        chars = [ch for ch in raw if not ch.isspace()]
        return "".join(chars[: max_units * 2]).strip()
    tokens = _WORD_RE.findall(raw)
    if not tokens:
        return raw[: max_units * 2].strip()
    return " ".join(tokens[:max_units]).strip()


def unicode_words(text: str) -> list[str]:
    """Words for any script: whitespace words keep Indic/Arabic marks; CJK splits per character."""
    out: list[str] = []
    buf: list[str] = []

    def flush() -> None:
        if buf:
            out.append("".join(buf))
            buf.clear()

    for ch in text or "":
        if ch.isspace():
            flush()
            continue
        category = unicodedata.category(ch)
        if category[0] in {"P", "S", "Z", "C"}:
            flush()
            continue
        if _CJK_RE.match(ch):
            flush()
            out.append(ch)
            continue
        if ch.isalnum() or category.startswith("M"):
            buf.append(ch)
    flush()
    return out


def text_units(text: str, value: str | None = None) -> int:
    """Word-equivalent count that works for spaced, Indic and CJK/Thai scripts."""
    raw = (text or "").strip()
    if not raw:
        return 0
    lang = resolve_language(value) if value else None
    cjk_heavy = lang is not None and lang.script in {"Han", "Japanese"}
    thai_heavy = lang is not None and lang.script == "Thai"
    if lang is None:
        cjk_heavy = bool(_CJK_RE.search(raw)) and not bool(_WORD_RE.search(raw.replace("\u200b", "")))
        thai_heavy = bool(_THAI_RE.search(raw))
    if cjk_heavy:
        tokens = unicode_words(raw)
        cjk_chars = sum(1 for token in tokens if len(token) == 1 and _CJK_RE.match(token))
        other = len(tokens) - cjk_chars
        return max(1, (cjk_chars + 1) // 2 + other)
    if thai_heavy:
        thai_chars = len(_THAI_RE.findall(raw))
        other = len(unicode_words(_THAI_RE.sub(" ", raw)))
        return max(1, (thai_chars + 3) // 4 + other)
    return len(unicode_words(raw))
