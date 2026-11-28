import { cssToken } from "./tokens";

describe("cssToken", () => {
  afterEach(() => document.documentElement.style.removeProperty("--chart-price"));

  it("reads a token from the document's CSS variables, without whitespace", () => {
    document.documentElement.style.setProperty("--chart-price", " #17212b ");
    expect(cssToken("chart-price")).toBe("#17212b");
  });

  it("is empty for a token that is not defined", () => {
    expect(cssToken("no-such-token")).toBe("");
  });
});
