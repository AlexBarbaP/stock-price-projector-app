import { formatDate, formatMoney } from "./format";

// Intl uses a no-break space between the symbol and the amount; compare with plain spaces.
const plain = (text: string) => text.replace(/\u00a0/g, " ");

describe("formatMoney", () => {
  it("shows euro with two decimals and Dutch separators", () => {
    expect(plain(formatMoney("1234.5"))).toBe("€ 1.234,50");
  });

  it("rounds to two decimals", () => {
    expect(plain(formatMoney("0.126"))).toBe("€ 0,13");
  });

  it("uses the given currency", () => {
    expect(plain(formatMoney("10", "USD"))).toBe("US$ 10,00");
  });
});

describe("formatDate", () => {
  it("shows a date only, Dutch short month", () => {
    expect(formatDate("2026-11-21")).toBe("21 nov 2026");
  });

  it("treats the date as a calendar date, not a UTC instant", () => {
    expect(formatDate("2026-01-01")).toBe("1 jan 2026");
  });
});
