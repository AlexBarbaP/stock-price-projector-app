import js from "@eslint/js";
import queryPlugin from "@tanstack/eslint-plugin-query";
import reactHooks from "eslint-plugin-react-hooks";
import globals from "globals";
import tseslint from "typescript-eslint";

const USE_PARSERS =
  "Parse typed numbers with parseDecimalInput (@/lib/decimal) or parseIntegerInput (@/lib/integer); chart values from API strings go through toPlainNumber (@/lib/plainNumber).";

const PALETTE_MESSAGE =
  "Use a design token (bg-primary, text-gain, bg-status-warning-subtle, text-model-monte-carlo, ...; docs/designs/source/design-system/tokens.json), not a raw Tailwind palette class or a colour literal. For a chart, read the token with cssToken from @/lib/tokens. Font sizes with a token use it (text-small for 13px, text-body for 14px).";

// A Tailwind colour utility on a palette colour (bg-red-500, hover:text-amber-900, to-zinc-50, bg-black/40).
const PALETTE_CLASS =
  "(^|[\\s:!(])-?(bg|text|border|border-[xytblrse]|ring|ring-offset|fill|stroke|from|via|to|outline|divide|decoration|shadow|inset-shadow|drop-shadow|inset-ring|accent|caret|placeholder)-((slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose)-[0-9]{2,3}|white|black)(?![\\w-])";
// #rgb, #rgba, #rrggbb and #rrggbbaa (not an HTML anchor such as #main-content or an entity such as &#x27;).
// A class split over a string concatenation or a template: "bg-" + "red-500", "bg-red-" + "500", `${x} red-500`.
const PALETTE_FRAGMENT =
  "^(\\s*(slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose)-[0-9]{2,3}(?![\\w-])|.*(^|[\\s:!(])-?(bg|text|border|ring|fill|stroke|from|via|to|outline|divide|decoration|shadow|inset-shadow|drop-shadow|accent|caret|placeholder)-(slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose)-$)";
// A CSS colour name as the value of a colour style property: style={{ color: "red" }}. Compound names (darkblue, indianred)
// list their prefixes, so ordinary words ending in red or green ("hovered", "required") do not match.
const NAMED_COLOURS =
  "^(aliceblue|aqua|beige|black|blue|brown|coral|crimson|cyan|fuchsia|gold|gray|grey|green|indigo|ivory|khaki|lavender|lime|magenta|maroon|navy|olive|orange|orchid|pink|plum|purple|red|salmon|silver|tan|teal|tomato|turquoise|violet|white|yellow|(dark|light|medium|midnight|sky|steel|royal|deepsky|dodger|cadet|cornflower|slate|powder|alice|sea|lime|forest|spring|yellow|lawn|pale|darksea|lightsea|mediumsea|indian|orange|mediumviolet|paleviolet|dim|lightslate|darkslate|hot|deep|darkolive|lightsky|lightsteel|mediumslate|mediumspring)(blue|green|red|gray|grey|pink|orange))$";
const COLOUR_PROPERTY =
  "^(color|background|backgroundColor|borderColor|borderTopColor|borderBottomColor|borderLeftColor|borderRightColor|outlineColor|fill|stroke|stopColor|caretColor|accentColor|textDecorationColor)$";
// A raw font size where the type scale has a token: text-[13px] is text-small, text-[14px] is text-body.
const RAW_TYPE_SIZE = "(^|[\\s:!(])text-\\[(13|14)px\\](?![\\w-])";
const HEX_COLOUR = "(^|[^\\w&])#([0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})(?![\\w-])";
const COLOUR_FUNCTION = "(^|[^\\w])(rgb|rgba|hsl|hsla|oklch|oklab|lab|lch|hwb)\\(";

/** Raw palette classes and colour literals are banned in feature and route code (spec 14). */
const paletteSelectors = [PALETTE_CLASS, HEX_COLOUR, COLOUR_FUNCTION, RAW_TYPE_SIZE]
  .flatMap((pattern) => [
    { selector: `Literal[value=/${pattern}/]`, message: PALETTE_MESSAGE },
    { selector: `TemplateElement[value.raw=/${pattern}/]`, message: PALETTE_MESSAGE },
  ])
  .concat([
    {
      selector: `BinaryExpression[operator='+'] > Literal[value=/${PALETTE_FRAGMENT}/]`,
      message: PALETTE_MESSAGE,
    },
    { selector: `TemplateElement[value.raw=/${PALETTE_FRAGMENT}/]`, message: PALETTE_MESSAGE },
    {
      selector: `Property[key.name=/${COLOUR_PROPERTY}/] > Literal[value=/${NAMED_COLOURS}/i]`,
      message: PALETTE_MESSAGE,
    },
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
  {
    // No inline directive can switch the bans off in feature or route code, in any of ESLint's
    // comment forms (eslint-disable with or without rules or a "-- reason", /* eslint rule: "off" */).
    files: ["src/features/**/*.{ts,tsx}", "src/routes/**/*.{ts,tsx}"],
    ignores: ["src/features/**/*.test.{ts,tsx}", "src/routes/**/*.test.{ts,tsx}"],
    linterOptions: { noInlineConfig: true },
  },
);
