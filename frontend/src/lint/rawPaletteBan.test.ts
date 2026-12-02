import { ESLint } from "eslint";
import fixture from "./fixtures/raw-palette.fixture.tsx?raw";

const RULE = "no-restricted-syntax";
const FEATURE_PATH = "src/features/demo/Fixture.tsx";

async function lintAll(filePath: string, code: string) {
  const [result] = await new ESLint().lintText(code, { filePath });
  return result?.messages ?? [];
}

async function lintAs(filePath: string, code: string) {
  return (await lintAll(filePath, code)).filter((m) => m.ruleId === RULE);
}

describe("raw-palette ban in feature and route code", () => {
  it.each([
    ["a palette class", 4],
    ["a palette class among others", 5],
    ["a variant-prefixed palette class", 6],
    ["bg-black with an opacity", 7],
    ["a palette class in a template literal", 8],
    ["text-white in a template literal", 9],
    ["a side-specific border colour", 10],
    ["ring-offset colour", 11],
    ["a gradient stop on a raw palette colour", 12],
    ["an arbitrary hex class", 13],
    ["a six-digit hex literal", 14],
    ["a three-digit hex literal", 15],
    ["rgb()", 16],
    ["oklch()", 17],
    ["hsl()", 18],
    ["a palette class in JSX className", 20],
    ["a hex colour in a style prop", 20],
    ["an inset-shadow palette class", 22],
    ["a drop-shadow palette class", 23],
    ["a class split over a concatenation (prefix and colour)", 24],
    ["a class split over a concatenation (colour and shade)", 25],
    ["a colour and shade after a template expression", 26],
    ["named CSS colours in a style prop", 27],
    ["a raw 13px size beside the text-small token", 28],
    ["a raw 14px size beside the text-body token", 29],
  ])("reports %s", async (_form, line) => {
    const messages = await lintAs(FEATURE_PATH, fixture);
    const hit = messages.find((m) => m.line === line);
    expect(hit?.message).toMatch(/design token/i);
  });

  it("parses the fixture cleanly and reports every planted violation once", async () => {
    const all = await lintAll(FEATURE_PATH, fixture);
    expect(all.filter((m) => m.fatal)).toEqual([]);
    // Line 12 holds a token class and a raw one; lines 20 and 27 hold two violations each.
    expect(all.filter((m) => m.ruleId === RULE)).toHaveLength(26);
  });

  it("applies to route code too", async () => {
    expect(await lintAs("src/routes/Demo.tsx", fixture)).toHaveLength(26);
  });

  it("does not report shared components, the lib or tests", async () => {
    for (const filePath of [
      "src/components/ui/Fixture.tsx",
      "src/lib/fixture.tsx",
      "src/features/demo/Fixture.test.tsx",
    ]) {
      const all = await lintAll(filePath, fixture);
      expect(all.filter((m) => m.fatal)).toEqual([]);
      expect(all.filter((m) => m.ruleId === RULE)).toEqual([]);
    }
    // The same source in feature code does report, so the empty results are not a parse failure.
    expect(await lintAs(FEATURE_PATH, fixture)).not.toHaveLength(0);
  });

  it.each(["hovered", "required", "covered", "tiered", "bluest", "redo", "greenish"])(
    "does not mistake the word %s for a colour name",
    async (word) => {
      const code = `export const a = <div style={{ color: "${word}", background: "${word}" }} />;`;
      expect(await lintAs(FEATURE_PATH, code)).toEqual([]);
    },
  );

  it.each([
    "darkblue",
    "IndianRed",
    "orangered",
    "lightgray",
    "deepskyblue",
    "hotpink",
    "seagreen",
    "darkolivegreen",
    "lightskyblue",
    "lightsteelblue",
    "mediumslateblue",
    "mediumspringgreen",
  ])("still reports the compound colour name %s", async (name) => {
    const code = `export const a = <div style={{ color: "${name}" }} />;`;
    expect(await lintAs(FEATURE_PATH, code)).toHaveLength(1);
  });

  it("lets design tokens through", async () => {
    const tokens = [
      'export const a = "bg-sidebar text-gain border-border bg-status-warning-subtle text-status-warning-text";',
      'export const b = "text-model-monte-carlo bg-valuation-underpriced-subtle hover:bg-accent/50";',
      'export const c = "bg-transparent text-current fill-none stroke-chart-1 shadow-md text-kpi";',
      'export const d = "#section-title #main-content";',
    ].join("\n");
    expect(await lintAs(FEATURE_PATH, tokens)).toEqual([]);
  });

  it.each([
    "// eslint-disable-next-line no-restricted-syntax",
    "// eslint-disable-next-line react-hooks/exhaustive-deps, no-restricted-syntax",
    "// eslint-disable-next-line",
    "// eslint-disable-next-line -- reason",
    "/* eslint-disable no-restricted-syntax */",
    "/* eslint-disable */",
    "/* eslint-disable -- reason */",
    "/* eslint no-restricted-syntax: off */",
    '/* eslint no-restricted-syntax: "off" */',
    '/* eslint no-restricted-syntax: ["off"] */',
    "/* eslint no-restricted-syntax: 0 */",
  ])("keeps the ban on under the directive %s", async (directive) => {
    const code = `${directive}\nexport const a = "bg-red-500";\n`;
    for (const filePath of [FEATURE_PATH, "src/routes/Demo.tsx"]) {
      expect(await lintAs(filePath, code), filePath).toHaveLength(1);
    }
  });

  it("keeps the ban on under a same-line directive", async () => {
    const code = 'export const a = "bg-red-500"; // eslint-disable-line -- reason\n';
    expect(await lintAs(FEATURE_PATH, code)).toHaveLength(1);
  });

  it("keeps the fixture out of the normal lint run", async () => {
    expect(await new ESLint().isPathIgnored("src/lint/fixtures/raw-palette.fixture.tsx")).toBe(
      true,
    );
  });

  it("keeps number parsing banned in feature code beside it", async () => {
    const messages = await lintAs(FEATURE_PATH, "export const n = Number('1');");
    expect(messages).toHaveLength(1);
    expect(messages[0]?.message).toMatch(/Number\(/);
  });
});
