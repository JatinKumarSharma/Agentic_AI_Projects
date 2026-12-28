/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        paper: "var(--paper)",
        surface: "var(--surface)",
        ink: {
          DEFAULT: "var(--ink)",
          2: "var(--ink-2)",
          3: "var(--ink-3)",
        },
        rule: "var(--rule)",
        accent: {
          DEFAULT: "var(--accent)",
          down: "var(--accent-down)",
          on: "var(--on-accent)",
        },
        ok: "var(--bucket-matched)",
        warn: "var(--bucket-diff)",
        bad: "var(--bucket-open)",
        missing: "var(--bucket-missing)",
        ambiguous: "var(--bucket-ambiguous)",
      },
      fontFamily: {
        sans: "var(--font-sans)",
        mono: "var(--font-mono)",
      },
      borderRadius: {
        card: "var(--radius-card)",
        control: "var(--radius-control)",
      },
    },
  },
  plugins: [],
};
