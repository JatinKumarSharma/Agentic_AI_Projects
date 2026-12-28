import eslint from "@eslint/js";
import tseslint from "typescript-eslint";

export default tseslint.config(
  eslint.configs.recommended,
  ...tseslint.configs.recommended,
  {
    ignores: ["dist/", "node_modules/", "vite.config.ts"],
  },
  {
    files: ["public/**/*.js"],
    languageOptions: {
      globals: { localStorage: "readonly", window: "readonly", document: "readonly" },
    },
  }
);
