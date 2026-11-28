import js from "@eslint/js";
import queryPlugin from "@tanstack/eslint-plugin-query";
import reactHooks from "eslint-plugin-react-hooks";
import globals from "globals";
import tseslint from "typescript-eslint";

const USE_PARSERS =
  "Parse typed numbers with parseDecimalInput (@/lib/decimal) or parseIntegerInput (@/lib/integer); chart values from API strings go through toPlainNumber (@/lib/plainNumber).";

export default tseslint.config(
  {
    ignores: [
      "dist",
      "src/api/generated",
      "coverage",
      "test-results",
      "playwright-report",
      "**/.worktrees",
      "src/lint/fixtures",
    ],
  },
  js.configs.recommended,
  tseslint.configs.recommended,
  ...queryPlugin.configs["flat/recommended"],
  reactHooks.configs.flat.recommended,
  {
    languageOptions: { globals: { ...globals.browser, ...globals.node } },
  },
  {
    // Hand-rolled number parsing is banned in feature code (feature tests may still build data).
    files: ["src/features/**/*.{ts,tsx}"],
    ignores: ["src/features/**/*.test.{ts,tsx}"],
    rules: {
      "no-restricted-syntax": [
        "error",
        {
          selector: "CallExpression[callee.name='parseFloat']",
          message: `parseFloat is banned in feature code. ${USE_PARSERS}`,
        },
        {
          selector:
            "CallExpression[callee.object.name='Number'][callee.property.name='parseFloat']",
          message: `Number.parseFloat is banned in feature code. ${USE_PARSERS}`,
        },
        {
          selector:
            "CallExpression[callee.property.name=/^replace(All)?$/][arguments.0.value=','][arguments.1.value='.']",
          message: `Replacing the comma by a dot is banned in feature code. ${USE_PARSERS}`,
        },
        {
          selector: "CallExpression[callee.name='Number']",
          message: `Number( is banned in feature code. ${USE_PARSERS}`,
        },
      ],
    },
  },
);
