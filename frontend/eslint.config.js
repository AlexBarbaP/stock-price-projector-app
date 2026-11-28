import js from "@eslint/js";
import queryPlugin from "@tanstack/eslint-plugin-query";
import reactHooks from "eslint-plugin-react-hooks";
import globals from "globals";
import tseslint from "typescript-eslint";

const USE_PARSERS =
  "Parse typed numbers with parseDecimalInput (@/lib/decimal) or parseIntegerInput (@/lib/integer); chart values from API strings go through toPlainNumber (@/lib/plainNumber).";

const PALETTE_MESSAGE =
  "Use a design token (bg-primary, text-gain, bg-status-warning-subtle, text-model-monte-carlo, ...; docs/designs/source/design-system/tokens.json), not a raw Tailwind palette class or a colour literal. For a chart, read the token with cssToken from @/lib/tokens.";

// A Tailwind colour utility on a palette colour (bg-red-500, hover:text-amber-900, to-zinc-50, bg-black/40).
const PALETTE_CLASS =
  "(^|[\\s:!(])-?(bg|text|border|border-[xytblrse]|ring|ring-offset|fill|stroke|from|via|to|outline|divide|decoration|shadow|accent|caret|placeholder)-((slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose)-[0-9]{2,3}|white|black)(?![\\w-])";
// #rgb, #rgba, #rrggbb and #rrggbbaa (not an HTML anchor such as #main-content or an entity such as &#x27;).
const HEX_COLOUR = "(^|[^\\w&])#([0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})(?![\\w-])";
const COLOUR_FUNCTION = "(^|[^\\w])(rgb|rgba|hsl|hsla|oklch|oklab|lab|lch|hwb)\\(";

/** Raw palette classes and colour literals are banned in feature and route code (spec 14). */
const paletteSelectors = [PALETTE_CLASS, HEX_COLOUR, COLOUR_FUNCTION].flatMap((pattern) => [
  { selector: `Literal[value=/${pattern}/]`, message: PALETTE_MESSAGE },
  { selector: `TemplateElement[value.raw=/${pattern}/]`, message: PALETTE_MESSAGE },
]);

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
        ...paletteSelectors,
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
  {
    files: ["src/routes/**/*.{ts,tsx}"],
    ignores: ["src/routes/**/*.test.{ts,tsx}"],
    rules: { "no-restricted-syntax": ["error", ...paletteSelectors] },
  },
);
