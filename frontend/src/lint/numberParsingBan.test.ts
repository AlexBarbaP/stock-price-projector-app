import { ESLint } from "eslint";
import fixture from "./fixtures/banned-parsing.fixture.ts?raw";

const RULE = "no-restricted-syntax";

async function lintAs(filePath: string, code: string) {
  const [result] = await new ESLint().lintText(code, { filePath });
  return (result?.messages ?? []).filter((m) => m.ruleId === RULE);
}

describe("number-parsing ban in feature code", () => {
  it.each([
    ["parseFloat", 5],
    ["Number.parseFloat", 6],
    [".replace(',', '.')", 7],
    [".replaceAll(',', '.')", 8],
    ["Number(", 9],
  ])("reports %s", async (_form, line) => {
    const messages = await lintAs("src/features/demo/Fixture.ts", fixture);
    const hit = messages.find((m) => m.line === line);
    expect(hit?.message).toMatch(/parseDecimalInput|parseIntegerInput/);
  });

  it("reports nothing in the fixture outside feature code", async () => {
    expect(await lintAs("src/lib/fixture.ts", fixture)).toEqual([]);
  });

  it("lets feature tests parse by hand", async () => {
    expect(await lintAs("src/features/demo/Fixture.test.ts", fixture)).toEqual([]);
  });

  it("keeps the fixture out of the normal lint run", async () => {
    expect(await new ESLint().isPathIgnored("src/lint/fixtures/banned-parsing.fixture.ts")).toBe(
      true,
    );
  });
});
