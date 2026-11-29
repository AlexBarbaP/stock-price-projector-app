import { readFileSync } from "node:fs";
import path from "node:path";

/** The design system's tokens.json is the source of truth; index.css must carry every token. */
const DESIGN = path.resolve(import.meta.dirname, "../../../docs/designs/source/design-system");
const tokens = JSON.parse(readFileSync(path.join(DESIGN, "tokens.json"), "utf8")) as DesignTokens;
const css = readFileSync(path.resolve(import.meta.dirname, "../index.css"), "utf8");

type Token = { name: string; value: string | { light: string } };
type Style = {
  name: string;
  fontSize: string;
  lineHeight: string;
  fontWeight?: number;
  letterSpacing?: string;
};
type DesignTokens = {
  color: { tokens: Token[] };
  spacing: { tokens: Token[] };
  radius: { tokens: Token[] };
  shadow: { tokens: Token[] };
  size: { tokens: Token[] };
  type: { families: Record<string, string>; groups: { styles: Style[] }[] };
};

const declarations = new Map<string, string>();
for (const match of css.replace(/\/\*[\s\S]*?\*\//g, "").matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)) {
  declarations.set(match[1], match[2]);
}

/** Whitespace and trailing zeros of decimals do not matter ("0.40" is "0.4"); Prettier rewrites them. */
const normal = (value: string) =>
  value
    .replace(/\s+/g, "")
    .toLowerCase()
    .replace(/(\.\d*[1-9])0+(?!\d)/g, "$1")
    .replace(/\.0+(?!\d)/g, "");

/** A CSS value with every var(--x) replaced by that variable's own value. */
function resolveCss(value: string): string {
  return value.replace(/var\((--[\w-]+)\)/g, (_all, name: string) => {
    const inner = declarations.get(name);
    if (inner === undefined) throw new Error(`index.css has no ${name}`);
    return resolveCss(inner);
  });
}

const colours = new Map(
  tokens.color.tokens.map((t) => [t.name, (t.value as { light: string }).light]),
);
/** A tokens.json colour with {other-token} references replaced. */
function resolveDesign(value: string): string {
  return value.replace(/\{([\w-]+)\}/g, (_all, name: string) =>
    resolveDesign(colours.get(name) ?? ""),
  );
}

const cssValue = (name: string) => {
  const raw = declarations.get(name);
  if (raw === undefined) throw new Error(`index.css declares no ${name}`);
  return normal(resolveCss(raw));
};

describe("design tokens in index.css", () => {
  it("has every colour token as a CSS variable and a Tailwind theme colour with its design value", () => {
    expect(tokens.color.tokens.length).toBeGreaterThan(70);
    for (const [name, value] of colours) {
      const expected = normal(resolveDesign(value));
      expect(cssValue(`--${name}`), `--${name}`).toBe(expected);
      expect(cssValue(`--color-${name}`), `--color-${name}`).toBe(expected);
    }
  });

  it("names the valuation labels with Underpriced in blue", () => {
    expect(cssValue("--valuation-underpriced")).toBe("#3b6694");
    expect(cssValue("--color-valuation-underpriced-text")).toBe("#2c4f75");
  });

  it.each(["spacing", "radius", "shadow", "size"] as const)("has every %s token", (group) => {
    for (const token of tokens[group].tokens) {
      expect(cssValue(`--${token.name}`), `--${token.name}`).toBe(normal(token.value as string));
    }
  });

  it("has every size token as a Tailwind spacing theme value", () => {
    for (const token of tokens.size.tokens) {
      expect(cssValue(`--spacing-${token.name}`), `--spacing-${token.name}`).toBe(
        normal(token.value as string),
      );
    }
  });

  it("derives the Tailwind spacing scale from the 4px space token", () => {
    // p-N is calc(var(--spacing) * N): every design space-N token must equal N steps of it.
    const step = Number.parseFloat(cssValue("--spacing"));
    expect(cssValue("--spacing")).toBe(normal(tokens.spacing.tokens[0]?.value as string));
    for (const token of tokens.spacing.tokens) {
      const steps = Number(token.name.replace("space-", ""));
      expect(step * steps, token.name).toBe(Number.parseFloat(token.value as string));
    }
  });

  it("has the type scale and font families", () => {
    const styles = tokens.type.groups.flatMap((g) => g.styles);
    expect(styles.map((s) => s.name)).toEqual(
      expect.arrayContaining(["kpi", "page-title", "section-title", "card-title", "body", "small"]),
    );
    for (const s of styles) {
      expect(cssValue(`--text-${s.name}`), s.name).toBe(normal(s.fontSize));
      expect(cssValue(`--text-${s.name}--line-height`), s.name).toBe(normal(s.lineHeight));
      if (s.fontWeight)
        expect(cssValue(`--text-${s.name}--font-weight`), s.name).toBe(String(s.fontWeight));
      if (s.letterSpacing)
        expect(cssValue(`--text-${s.name}--letter-spacing`), s.name).toBe(normal(s.letterSpacing));
    }
    expect(cssValue("--font-sans")).toBe(normal(tokens.type.families.sans));
    expect(cssValue("--font-mono")).toBe(normal(tokens.type.families.mono));
  });

  it("drops the app's own palette and Inter", () => {
    const names = [...declarations.keys()];
    expect(
      names.filter((n) => /^--(color-)?(label|series|info|success|warning)\b/.test(n)),
    ).toEqual([]);
    expect(css).not.toMatch(/Inter/);
    expect(css).not.toMatch(/oklch/);
  });
});
