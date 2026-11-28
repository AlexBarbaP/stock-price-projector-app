import { ESLint } from "eslint";
import fixture from "./fixtures/banned-parsing.fixture.ts?raw";

const RULE = "no-restricted-syntax";
const FEATURE_PATH = "src/features/demo/Fixture.ts";

async function lintAll(filePath: string, code: string) {
  const [result] = await new ESLint().lintText(code, { filePath });
  return result?.messages ?? [];
}

async function lintAs(filePath: string, code: string) {
  return (await lintAll(filePath, code)).filter((m) => m.ruleId === RULE);
}

describe("number-parsing ban in feature code", () => {
  it.each([
    ["parseFloat", 8],
    ["Number.parseFloat", 9],
    [".replace(',', '.')", 10],
    [".replaceAll(',', '.')", 11],
    ["Number(", 12],
    ["globalThis.Number(", 13],
    ["window.Number(", 14],
    ["window.parseFloat(", 15],
    ["globalThis.parseFloat(", 16],
    [".replace(/,/g, '.')", 17],
    [".replaceAll(/,/g, '.')", 18],
    ["new Number(", 19],
    ["toPlainNumber(input.value)", 20],
    ["toPlainNumber(e.target.value)", 21],
  ])("reports %s", async (_form, line) => {
    const messages = await lintAs(FEATURE_PATH, fixture);
    const hit = messages.find((m) => m.line === line);
    expect(hit?.message).toMatch(/parseDecimalInput|parseIntegerInput|toPlainNumber/);
  });

  it("parses the fixture cleanly and reports every banned form in feature code", async () => {
    const all = await lintAll(FEATURE_PATH, fixture);
    expect(all.filter((m) => m.fatal)).toEqual([]);
    expect(all.filter((m) => m.ruleId === RULE)).toHaveLength(14);
  });

  it("reports nothing in the fixture outside feature code", async () => {
    const all = await lintAll("src/lib/fixture.ts", fixture);
    expect(all.filter((m) => m.fatal)).toEqual([]);
    expect(all.filter((m) => m.ruleId === RULE)).toEqual([]);
    // Same source under a features path does report, so the empty result is not a parse failure.
    expect(await lintAs(FEATURE_PATH, fixture)).not.toHaveLength(0);
  });

  it("lets feature tests parse by hand", async () => {
    const all = await lintAll("src/features/demo/Fixture.test.ts", fixture);
    expect(all.filter((m) => m.fatal)).toEqual([]);
    expect(all.filter((m) => m.ruleId === RULE)).toEqual([]);
    expect(await lintAs(FEATURE_PATH, fixture)).not.toHaveLength(0);
  });

  it("keeps the fixture out of the normal lint run", async () => {
    expect(await new ESLint().isPathIgnored("src/lint/fixtures/banned-parsing.fixture.ts")).toBe(
      true,
    );
  });
});
