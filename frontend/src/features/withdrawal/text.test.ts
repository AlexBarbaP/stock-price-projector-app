import { isoMonthLongName } from "./text";

describe("isoMonthLongName", () => {
  it("names the month of an API year-month", () => {
    expect(isoMonthLongName("2027-01")).toBe("January");
    expect(isoMonthLongName("2027-12")).toBe("December");
  });

  it("refuses a month the API should never send instead of showing a made-up one", () => {
    expect(() => isoMonthLongName("2027-13")).toThrow();
    expect(() => isoMonthLongName("2027-xx")).toThrow();
  });
});
