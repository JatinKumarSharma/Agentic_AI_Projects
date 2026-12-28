import { useEffect, useState } from "react";
import {
  applyTheme,
  saveTheme,
  storedTheme,
  systemTheme,
  type Theme,
} from "../lib/theme";
function SunIcon() {
  return (
    <svg
      aria-hidden="true"
      width="14"
      height="14"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
    >
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32 1.41 1.41M2 12h2m16 0h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" />
    </svg>
  );
}

function MoonIcon() {
  return (
    <svg
      aria-hidden="true"
      width="14"
      height="14"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
    </svg>
  );
}

export default function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>(() => {
    const fromDom = document.documentElement.dataset.theme;
    if (fromDom === "dark" || fromDom === "light") return fromDom;
    return storedTheme() ?? systemTheme();
  });

  // Follow OS changes until the visitor makes an explicit choice.
  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const onSystemChange = (event: MediaQueryListEvent) => {
      if (storedTheme() !== null) return;
      const next: Theme = event.matches ? "dark" : "light";
      setTheme(next);
      applyTheme(next);
    };
    media.addEventListener("change", onSystemChange);
    return () => media.removeEventListener("change", onSystemChange);
  }, []);

  function toggle() {
    const next: Theme = theme === "dark" ? "light" : "dark";
    setTheme(next);
    applyTheme(next);
    saveTheme(next);
  }

  const nextIsLight = theme === "dark";
  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={
        nextIsLight ? "Switch to light theme" : "Switch to dark theme"
      }
      title={nextIsLight ? "Switch to light theme" : "Switch to dark theme"}
      className="inline-flex h-8 items-center gap-1.5 rounded-control border border-rule bg-surface px-2 text-ink-2 hover:border-ink-3 hover:text-ink"
    >
      {nextIsLight ? <SunIcon /> : <MoonIcon />}
      <span className="hidden sm:inline">
        {nextIsLight ? "Light" : "Dark"}
      </span>
    </button>
  );
}
