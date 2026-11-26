import { parseDecimalInput } from "./decimal";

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
