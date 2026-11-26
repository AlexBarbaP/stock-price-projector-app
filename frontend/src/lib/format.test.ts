import {
  formatDate,
  formatFraction,
  formatInstantDate,
  formatMoney,
  formatPercent,
  formatPrice,
  formatRatio,
  formatShares,
  formatYears,
  formatSignedMoney,
  formatSignedPercent,
  formatSignedRatio,
} from "./format";

// Intl uses a no-break space between the symbol and the amount; compare with plain spaces.
const plain = (text: string) => text.replace(/\u00a0/g, " ");

describe("formatMoney", () => {
  it("shows euro with two decimals and Dutch separators", () => {
    expect(plain(formatMoney("1234.5"))).toBe("€ 1.234,50");
  });

  it("rounds to two decimals", () => {
    expect(plain(formatMoney("0.126"))).toBe("€ 0,13");
  });

  it("rounds a half to the even cent (ADR 0004)", () => {
    expect(plain(formatMoney("0.125"))).toBe("€ 0,12");
    expect(plain(formatMoney("0.135"))).toBe("€ 0,14");
    expect(plain(formatSignedMoney("-0.125"))).toBe("€ \u22120,12");
  });

  it("uses the given currency", () => {
    expect(plain(formatMoney("10", "USD"))).toBe("US$ 10,00");
  });
});

describe("true minus sign (D00)", () => {
  it("writes a negative amount with the minus sign, not a hyphen", () => {
    expect(plain(formatMoney("-1234.5"))).toBe("€ \u22121.234,50");
    expect(plain(formatPrice("-0.5"))).toBe("€ \u22120,50");
  });

  it("signs gains: plus, minus, and nothing at zero", () => {
    expect(plain(formatSignedMoney("900"))).toBe("€ +900,00");
    expect(plain(formatSignedMoney("-12.5"))).toBe("€ \u221212,50");
    expect(plain(formatSignedMoney("0"))).toBe("€ 0,00");
    expect(formatSignedPercent("17.31")).toBe("+17,31%");
    expect(formatSignedPercent("-2.5")).toBe("\u22122,50%");
    expect(formatSignedPercent("0")).toBe("0,00%");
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

describe("formatShares", () => {
  it("drops trailing zeros and keeps up to six decimals", () => {
    expect(formatShares("40.000000")).toBe("40");
    expect(formatShares("12.345600")).toBe("12,3456");
    expect(formatShares("1234.5")).toBe("1.234,5");
  });
});

describe("formatPercent", () => {
  it("shows the API percentage with two decimals and a percent sign", () => {
    expect(formatPercent("22.89")).toBe("22,89%");
    expect(formatPercent("-3.5")).toBe("\u22123,50%");
  });
});

describe("formatInstantDate", () => {
  it("shows the Amsterdam date of an instant, not the UTC date", () => {
    expect(formatInstantDate("2026-11-24T23:30:00Z")).toBe("25 nov 2026");
  });
});

describe("formatFraction", () => {
  it.each([
    ["0.0604", "6,04%"],
    ["0.36", "36%"],
    ["1", "100%"],
    ["0.5", "50%"],
    ["0.060450", "6,045%"],
    ["0.123456", "12,3456%"],
  ])("shows %s exactly as %s", (value, shown) => {
    expect(formatFraction(value)).toBe(shown);
  });
});

describe("formatRatio and formatSignedRatio", () => {
  it.each([
    ["0.6667", "66,7%", "+66,7%"],
    ["-0.0280", "−2,8%", "−2,8%"],
    ["0.0415", "4,2%", "+4,2%"],
    ["-0.0004", "0,0%", "0,0%"],
  ])("shows %s as %s, signed %s, with no space before the percent sign", (v, plain, signed) => {
    expect(formatRatio(v)).toBe(plain);
    expect(formatSignedRatio(v)).toBe(signed);
  });
});

describe("formatYears", () => {
  it("shows the API years with one decimal in Dutch", () => {
    expect(formatYears("12.3")).toBe("12,3");
    expect(formatYears("10")).toBe("10,0");
  });
});
