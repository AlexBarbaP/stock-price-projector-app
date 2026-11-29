import { compareDecimal, trimDecimal, parseDecimalInput } from "./decimal";

describe("parseDecimalInput", () => {
  it.each([
    ["12", "12"],
    ["1,5", "1.5"],
    ["1,50", "1.50"],
    ["1.5", "1.5"],
    ["0.25", "0.25"],
    [",5", "0.5"],
    ["5,", "5"],
    ["12.000", "12000"],
    ["1.500", "1500"],
    ["12.000,50", "12000.50"],
    ["1.234.567,89", "1234567.89"],
    ["  12000,00  ", "12000.00"],
    ["-10", "-10"],
    ["-33,5", "-33.5"],
    ["0", "0"],
    ["0.125", "0.125"],
    ["0.500", "0.500"],
    ["-0.250", "-0.250"],
    ["-1.500", "-1500"],
  ])("reads %j as %j", (text, expected) => {
    expect(parseDecimalInput(text)).toBe(expected);
  });

  it.each([
    "",
    " ",
    "abc",
    "1.23.4",
    "1,2,3",
    "12.00,5",
    "1.2345.678",
    ".",
    ",",
    "-",
    "1,5.5",
    "1e3",
  ])("refuses %j", (text) => {
    expect(parseDecimalInput(text)).toBeNull();
  });
});

describe("compareDecimal", () => {
  it.each([
    ["900.00", "250.00", 1],
    ["250.00", "900.00", -1],
    ["10.00", "9.99", 1],
    ["0.50", "0.5", 0],
    ["-5.00", "50.00", -1],
    ["-5.00", "-50.00", 1],
    ["-0.00", "0.00", 0],
    ["1234567.89", "999999.99", 1],
  ])("compares %s with %s exactly", (a, b, expected) => {
    expect(Math.sign(compareDecimal(a, b))).toBe(expected);
  });
});

describe("trimDecimal", () => {
  it.each([
    ["200.000000", 0, "200"],
    ["12.500000", 0, "12.5"],
    ["98.4000", 2, "98.40"],
    ["61.2051", 2, "61.2051"],
    ["100", 2, "100.00"],
    ["0.00", 2, "0.00"],
  ])(
    "writes %s with at least %i decimals and no trailing zeros beyond them",
    (value, min, shown) => {
      expect(trimDecimal(value, min)).toBe(shown);
    },
  );
});
