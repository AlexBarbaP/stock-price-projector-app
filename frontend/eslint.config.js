import js from "@eslint/js";
import queryPlugin from "@tanstack/eslint-plugin-query";
import reactHooks from "eslint-plugin-react-hooks";
import globals from "globals";
import tseslint from "typescript-eslint";

export default tseslint.config(
  {
    ignores: [
      "dist",
      "src/api/generated",
      "coverage",
      "test-results",
      "playwright-report",
      "**/.worktrees",
    ],
  },
  js.configs.recommended,
  tseslint.configs.recommended,
  ...queryPlugin.configs["flat/recommended"],
  reactHooks.configs.flat.recommended,
  {
    languageOptions: { globals: { ...globals.browser, ...globals.node } },
  },
);
