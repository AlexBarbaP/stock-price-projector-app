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
          selector: "CallExpression[callee.property.name='parseFloat']",
          message: `Number.parseFloat, window.parseFloat and globalThis.parseFloat are banned in feature code. ${USE_PARSERS}`,
        },
        {
          selector:
            "CallExpression[callee.property.name=/^replace(All)?$/][arguments.0.value=','][arguments.1.value='.'], CallExpression[callee.property.name=/^replace(All)?$/][arguments.0.regex.pattern=','][arguments.1.value='.']",
          message: `Replacing the comma by a dot is banned in feature code. ${USE_PARSERS}`,
        },
        {
          selector: "CallExpression[callee.name='Number']",
          message: `Number( is banned in feature code. ${USE_PARSERS}`,
        },
        {
          selector:
            "CallExpression[callee.object.name=/^(globalThis|window|self)$/][callee.property.name='Number']",
          message: `globalThis.Number( and window.Number( are banned in feature code. ${USE_PARSERS}`,
        },
        {
          selector: "NewExpression[callee.name='Number']",
          message: `new Number( is banned in feature code. ${USE_PARSERS}`,
        },
        {
          selector:
            "CallExpression[callee.name='toPlainNumber'] > MemberExpression.arguments[property.name='value'][object.name=/^(input|target|event|e)$/], CallExpression[callee.name='toPlainNumber'] > MemberExpression.arguments[property.name='value'][object.property.name='target']",
          message:
            "toPlainNumber is for API strings and parser output only, never for typed input (.value). Use parseDecimalInput or parseIntegerInput.",
        },
      ],
    },
  },
);
