import {
  formatInstantShortDate,
  formatScore,
  formatDate,
  formatDateTime,
  formatDateTimeWithYear,
  formatFileSize,
  formatAmount,
  formatFraction,
  formatInstantDate,
  formatMoney,
  formatMoneyCompact,
  formatMoneyWhole,
  formatWholeYears,
  formatYearOf,
  formatMonth,
  formatMonthName,
  formatMultiplier,
  formatNumber,
  formatPercent,
  formatPrice,
  formatRate,
  formatRatio,
  formatRelative,
  isJustNow,
  formatShares,
  formatShortDate,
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
    expect(plain(formatSignedMoney("-0.125"))).toBe("\u2212€ 0,12");
  });

  it("writes a non-euro amount with its currency code", () => {
    expect(plain(formatMoney("10", "USD"))).toBe("USD 10,00");
    expect(plain(formatSignedMoney("-3.5", "GBP"))).toBe("\u2212GBP 3,50");
  });

  it("puts a no-break space between the symbol and the amount", () => {
    expect(formatMoney("1")).toBe("€\u00a01,00");
  });
});

describe("true minus sign before the currency (D00)", () => {
  it("writes a negative amount with U+2212 before the euro sign", () => {
    expect(plain(formatMoney("-412"))).toBe("\u2212€ 412,00");
    expect(plain(formatMoney("-1234.5"))).toBe("\u2212€ 1.234,50");
    expect(plain(formatPrice("-0.5"))).toBe("\u2212€ 0,50");
  });

  it("signs gains: plus, minus, and nothing at zero", () => {
    expect(plain(formatSignedMoney("412"))).toBe("+€ 412,00");
    expect(plain(formatSignedMoney("-87.15"))).toBe("\u2212€ 87,15");
    expect(plain(formatSignedMoney("0"))).toBe("€ 0,00");
  });

  it("shows no sign when a tiny amount rounds to zero", () => {
    expect(plain(formatMoney("-0.001"))).toBe("€ 0,00");
    expect(plain(formatSignedMoney("0.004"))).toBe("€ 0,00");
  });
});

describe("formatPrice", () => {
  it("shows two decimals, and up to four when the price has them (ADR 0004)", () => {
    expect(plain(formatPrice("98.4"))).toBe("€ 98,40");
    expect(plain(formatPrice("61.2050"))).toBe("€ 61,205");
    expect(plain(formatPrice("61.2051"))).toBe("€ 61,2051");
    expect(plain(formatPrice("1234.5"))).toBe("€ 1.234,50");
  });

  it("rounds beyond four decimals half to even", () => {
    expect(plain(formatPrice("0.12345"))).toBe("€ 0,1234");
  });
});

describe("formatPercent and formatSignedPercent", () => {
  it("shows one decimal by default and takes the decimals", () => {
    expect(formatPercent("22.89")).toBe("22,9%");
    expect(formatPercent("6.04", 2)).toBe("6,04%");
    expect(formatPercent("-3.5")).toBe("\u22123,5%");
    expect(formatPercent("36", 0)).toBe("36%");
  });

  it("signs a change, with no sign at zero", () => {
    expect(formatSignedPercent("1.83")).toBe("+1,8%");
    expect(formatSignedPercent("-0.4")).toBe("\u22120,4%");
    expect(formatSignedPercent("17.31", 2)).toBe("+17,31%");
    expect(formatSignedPercent("0")).toBe("0,0%");
    expect(formatSignedPercent("-0.01")).toBe("0,0%");
  });
});

describe("formatMultiplier", () => {
  it("always shows two decimals (glossary: Valuation scaling)", () => {
    expect(formatMultiplier("1.5")).toBe("1,50");
    expect(formatMultiplier("0.75")).toBe("0,75");
    expect(formatMultiplier("0")).toBe("0,00");
    expect(formatMultiplier("1.500")).toBe("1,50");
  });
});

describe("formatRate", () => {
  it.each([
    ["0.0600", "6,00%"],
    ["0.0604", "6,04%"],
    ["0.36", "36,00%"],
    ["1", "100,00%"],
    ["0.060450", "6,045%"],
    ["-0.0604", "\u22126,04%"],
    ["-0.5", "\u221250,00%"],
  ])("shows the fraction %s as %s, never fewer than two decimals", (value, shown) => {
    expect(formatRate(value)).toBe(shown);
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
    ["-0.0604", "\u22126,04%"],
    ["-1", "\u2212100%"],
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

  it("takes the decimals each design shows: a whole hit rate, a two-decimal gap to the close", () => {
    expect(formatRatio("0.4100", 0)).toBe("41%");
    expect(formatRatio("0.1923", 0)).toBe("19%");
    expect(formatSignedRatio("0.0660", 2)).toBe("+6,60%");
    expect(formatSignedRatio("-0.0125", 2)).toBe("\u22121,25%");
  });
});

describe("dates and times", () => {
  it("writes the Dutch lowercase month abbreviation", () => {
    expect(formatDate("2026-03-05")).toBe("5 mrt 2026");
    expect(formatDate("2026-05-05")).toBe("5 mei 2026");
    expect(formatDate("2026-10-05")).toBe("5 okt 2026");
    expect(formatShortDate("2026-11-21")).toBe("21 nov");
    expect(formatMonth("2026-12-01")).toBe("dec 2026");
    expect(formatMonthName("2026-12-01")).toBe("dec");
    expect(formatMonthName("2026-03-01")).toBe("mrt");
  });

  it("shows a data age as day, month and Amsterdam time, without the year", () => {
    expect(formatDateTime("2026-11-21T17:35:00Z")).toBe("21 nov, 18:35");
    expect(formatDateTime("2026-07-01T10:05:00Z")).toBe("1 jul, 12:05");
  });

  it("can show the year too", () => {
    expect(formatDateTimeWithYear("2026-11-22T10:04:00Z")).toBe("22 nov 2026, 11:04");
  });
});

describe("formatRelative", () => {
  const now = new Date("2026-11-28T12:00:00Z");
  const ago = (ms: number) => new Date(now.getTime() - ms).toISOString();
  const MIN = 60_000;
  const HOUR = 60 * MIN;
  const DAY = 24 * HOUR;

  it.each([
    [20_000, "just now"],
    [10 * MIN, "10 min ago"],
    [2 * HOUR, "2 h ago"],
    [5 * HOUR, "5 h ago"],
    [1 * DAY + HOUR, "Yesterday"],
    [3 * DAY, "3 days ago"],
    [7 * DAY, "1 week ago"],
    [21 * DAY, "3 weeks ago"],
  ])("writes %s ms ago as %s", (elapsed, shown) => {
    expect(formatRelative(ago(elapsed), now)).toBe(shown);
  });

  it("is just now for the first minute only, the same threshold formatRelative uses", () => {
    expect(isJustNow(ago(0), now)).toBe(true);
    expect(isJustNow(ago(MIN - 1), now)).toBe(true);
    expect(isJustNow(ago(MIN), now)).toBe(false);
    expect(isJustNow(ago(10 * MIN), now)).toBe(false);
  });

  it("falls back to the short date after a month", () => {
    expect(formatRelative(ago(60 * DAY), now)).toBe("29 sep 2026");
  });

  it("counts Amsterdam calendar days near midnight, in any machine time zone", () => {
    // 28 nov 00:30 Amsterdam against 26 nov 23:00 Amsterdam: 25.5 h, two calendar days.
    const justAfterMidnight = new Date("2026-11-27T23:30:00Z");
    expect(formatRelative("2026-11-26T22:00:00Z", justAfterMidnight)).toBe("2 days ago");
    // 28 nov 23:30 Amsterdam against 26 nov 23:30 Amsterdam: 48 h, two calendar days.
    expect(formatRelative("2026-11-26T22:30:00Z", new Date("2026-11-28T22:30:00Z"))).toBe(
      "2 days ago",
    );
    // 28 nov 00:10 Amsterdam against 27 nov 23:50 Amsterdam: 20 min, "min ago" not a day count.
    expect(formatRelative("2026-11-27T22:50:00Z", new Date("2026-11-27T23:10:00Z"))).toBe(
      "20 min ago",
    );
  });
});

describe("formatInstantShortDate", () => {
  it('shows the Amsterdam day and month of an instant, without the year ("Stale: prices from 20 nov")', () => {
    expect(formatInstantShortDate("2026-11-20T17:35:00Z")).toBe("20 nov");
    expect(formatInstantShortDate("2026-11-24T23:30:00Z")).toBe("25 nov");
  });
});

describe("formatScore", () => {
  it.each([
    [47, "+47"],
    [-12, "−12"],
    [0, "0"],
  ])("writes a valuation score %s with its sign as %s", (score, text) => {
    expect(formatScore(score)).toBe(text);
  });
});

describe("formatMoneyWhole", () => {
  it("groups thousands the Dutch way, with no decimals, for chart axes", () => {
    expect(plain(formatMoneyWhole("12000"))).toBe("€ 12.000");
    expect(plain(formatMoneyWhole("1234567.4"))).toBe("€ 1.234.567");
  });

  it("writes a negative amount with the true minus sign", () => {
    expect(plain(formatMoneyWhole("-1500"))).toBe("\u2212€ 1.500");
  });
});

describe("formatNumber", () => {
  it("groups thousands and keeps at least the asked decimals, more when the value has them", () => {
    expect(formatNumber(10000)).toBe("10.000");
    expect(formatNumber(1, 1)).toBe("1,0");
    expect(formatNumber(1.25, 1)).toBe("1,25");
    expect(formatNumber(0.5)).toBe("0,5");
  });

  it("writes a negative number with the true minus sign", () => {
    expect(formatNumber(-2.5)).toBe("\u22122,5");
  });
});

describe("formatAmount", () => {
  it("writes an amount for a field with a € prefix: grouped, two decimals, no symbol", () => {
    expect(formatAmount("24000")).toBe("24.000,00");
    expect(formatAmount("57684.5")).toBe("57.684,50");
    expect(formatAmount("-2400")).toBe("\u22122.400,00");
  });
});

describe("formatFileSize", () => {
  it("shows bytes under a kilobyte, whole kilobytes, then megabytes with one decimal", () => {
    expect(plain(formatFileSize(512))).toBe("512 B");
    expect(plain(formatFileSize(54 * 1024 + 100))).toBe("54 KB");
    expect(plain(formatFileSize(1536 * 1024))).toBe("1,5 MB");
  });
});

describe("formatMoneyCompact", () => {
  it("writes chart ticks in thousands: € 0, € 200k, € 1.500k", () => {
    expect(plain(formatMoneyCompact("0"))).toBe("€ 0");
    expect(plain(formatMoneyCompact("200000"))).toBe("€ 200k");
    expect(plain(formatMoneyCompact("1500000"))).toBe("€ 1.500k");
    expect(plain(formatMoneyCompact("750"))).toBe("€ 750");
    expect(plain(formatMoneyCompact("-200000"))).toBe("\u2212€ 200k");
  });
});

describe("formatWholeYears", () => {
  it("cuts the API's years down to whole years, like the horizon, never rounding up", () => {
    expect(formatWholeYears("19.3")).toBe("19");
    expect(formatWholeYears("19.6")).toBe("19");
    expect(formatWholeYears("49.9")).toBe("49");
    expect(formatWholeYears("0.0")).toBe("0");
  });
});

describe("formatYearOf", () => {
  it("gives the year of an ISO calendar date", () => {
    expect(formatYearOf("2006-03-14")).toBe("2006");
  });
});
