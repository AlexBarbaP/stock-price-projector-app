import { dashboardTiles } from "./tiles";

describe("dashboardTiles", () => {
  it("puts Yearly progress before This month's plan, both before the valuation labels", () => {
    const ids = [...dashboardTiles].sort((a, b) => a.order - b.order).map((t) => t.id);
    expect(ids.indexOf("yearly-progress")).toBeLessThan(ids.indexOf("month-plan"));
    expect(ids.indexOf("month-plan")).toBeLessThan(ids.indexOf("valuation-labels"));
    expect(ids.indexOf("portfolio-value")).toBeLessThan(ids.indexOf("yearly-progress"));
  });
});
