import { parseIntegerInput, parseSignedIntegerInput } from "./integer";

describe("parseIntegerInput", () => {
  it.each([
    ["12", 12],
    ["2025", 2025],
    ["  30  ", 30],
    ["0", 0],
    ["-5", -5],
    ["007", 7],
  ])("reads %j as %j", (text, expected) => {
    expect(parseIntegerInput(text)).toBe(expected);
  });

  it.each([
    ["empty", ""],
    ["spaces only", "   "],
    ["a dot decimal", "1.5"],
    ["a comma decimal", "1,5"],
    ["a trailing dot", "5."],
    ["letters", "abc"],
    ["digits then letters", "12abc"],
    ["a lone minus", "-"],
    ["a double minus", "--5"],
    ["a plus sign", "+5"],
    ["an exponent", "1e3"],
    ["inner spaces", "1 000"],
    ["beyond safe integers", "99999999999999999999"],
  ])("refuses %s", (_name, text) => {
    expect(parseIntegerInput(text)).toBeNull();
  });
});

describe("parseSignedIntegerInput", () => {
  it("reads a score as the app writes it: a plus sign or the true minus sign", () => {
    expect(parseSignedIntegerInput("+33")).toBe(33);
    expect(parseSignedIntegerInput("\u221233")).toBe(-33);
    expect(parseSignedIntegerInput("-33")).toBe(-33);
    expect(parseSignedIntegerInput(" 0 ")).toBe(0);
  });

  it("refuses what parseIntegerInput refuses", () => {
    expect(parseSignedIntegerInput("+-3")).toBeNull();
    expect(parseSignedIntegerInput("3,5")).toBeNull();
    expect(parseSignedIntegerInput("")).toBeNull();
  });
});
