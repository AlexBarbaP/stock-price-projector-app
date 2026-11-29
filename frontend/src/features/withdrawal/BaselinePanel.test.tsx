import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { vi } from "vitest";
import { BaselinePanel } from "./BaselinePanel";

vi.mock("./BaselineChart", () => ({
  default: ({ years }: { years: { year: number }[] }) => (
    <div data-testid="baseline-chart" data-years={years.map((y) => y.year).join(",")} />
  ),
}));

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

const symbol = (over: Record<string, unknown> = {}) => ({
  symbol_id: "sym-1",
  status: "compared",
  shares_sold: "40",
  actual_average_price: "98.5000",
  actual_proceeds: "3940.00",
  baseline_average_price: "96.0577",
  baseline_proceeds: "3840.00",
  difference: "100.00",
  difference_percent: "2.60",
  baseline_months: [{ month: 1, close: "96.0000", amount: "3840.00" }],
  missing_months: [],
  ...over,
});

const noCloses = (over: Record<string, unknown> = {}) =>
  symbol({
    symbol_id: "sym-2",
    status: "no-closes",
    baseline_average_price: null,
    baseline_proceeds: null,
    difference: null,
    difference_percent: null,
    actual_proceeds: "500.00",
    ...over,
  });

const year = (over: Record<string, unknown> = {}) => ({
  year: 2025,
  first_month: 1,
  last_month: 12,
  status: "compared",
  symbols: [symbol()],
  totals: {
    compared_symbol_ids: ["sym-1"],
    actual_proceeds: "3940.00",
    baseline_proceeds: "3840.00",
    difference: "100.00",
    difference_percent: "2.60",
  },
  ...over,
});

const noComparison = (over: Record<string, unknown> = {}) =>
  year({
    year: 2023,
    status: "no-comparison",
    symbols: [noCloses()],
    totals: {
      compared_symbol_ids: [],
      actual_proceeds: null,
      baseline_proceeds: null,
      difference: null,
      difference_percent: null,
    },
    ...over,
  });

const NAMES: Record<string, string> = { "sym-1": "Example S&P 500", "sym-2": "Example Bond ETF" };

function stub(items: unknown[], older: unknown[] = [], failure?: unknown) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const url = new URL(request.url);
      if (url.pathname !== "/api/v1/withdrawal/baseline") throw new Error(`unexpected ${url}`);
      if (failure) return json(failure, 422);
      if (url.searchParams.get("cursor") === "older")
        return json({ items: older, next_cursor: null });
      return json({ items, next_cursor: older.length ? "older" : null });
    }),
  );
}

function renderPanel(currentYear = 2026) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={queryClient}>
      <BaselinePanel names={(id) => NAMES[id] ?? id} year={currentYear} />
    </QueryClientProvider>,
  );
}

const KPI = '[data-slot="kpi-tile"]';
const panel = () => screen.findByRole("region", { name: "Baseline comparison" });
const flat = (el: HTMLElement) => (el.textContent ?? "").replaceAll(" ", " ");

describe("BaselinePanel", () => {
  it("has an h3 title, the Chart and Show as table segments and the design's help text", async () => {
    stub([year()]);
    renderPanel();

    const card = await panel();
    expect(
      within(card).getByRole("heading", { level: 3, name: "Baseline comparison" }),
    ).toBeVisible();
    const seg = within(card).getByRole("radio", { name: "Chart" });
    expect(seg).toHaveAttribute("aria-checked", "true");
    expect(within(card).getByRole("radio", { name: "Show as table" })).toBeVisible();
    expect(
      within(card).getByText(
        "Your actual sales against selling the same total in equal monthly amounts, at each month's first trading-day close, from the same ETFs in the same proportions.",
      ),
    ).toBeVisible();
  });

  it("names a one-month range by its month, not as 'Nov–Nov'", async () => {
    stub([year({ year: 2026, first_month: 11, last_month: 11 })]);
    renderPanel();
    const card = await panel();
    expect(await within(card).findByText("2026 · Nov so far")).toBeVisible();
    expect(card).not.toHaveTextContent("Nov–Nov");
  });

  it("still reads the plan year as in progress in December, and an earlier short year as done", async () => {
    stub([
      year({ year: 2026, first_month: 1, last_month: 12 }),
      year({ year: 2025, first_month: 1, last_month: 10 }),
    ]);
    renderPanel();
    const card = await panel();

    expect(await within(card).findByText("2026 · Jan–Dec so far")).toBeVisible();
    expect(within(card).getByText("2025 · Jan–Oct")).toBeVisible();
    expect(within(card).queryByText("2025 · Jan–Oct so far")).toBeNull();
  });

  it("sits at seven of twelve columns beside the Longevity panel", async () => {
    stub([year()]);
    renderPanel();
    expect(await panel()).toHaveClass("lg:col-span-7");
  });

  it("shows one figure per year: caption, signed difference in gain colour, percent and sub-line", async () => {
    stub([
      year({
        year: 2026,
        first_month: 1,
        last_month: 11,
        totals: {
          compared_symbol_ids: ["sym-1"],
          actual_proceeds: "13950.00",
          baseline_proceeds: "13831.30",
          difference: "118.70",
          difference_percent: "0.86",
        },
      }),
      year({
        totals: {
          compared_symbol_ids: ["sym-1"],
          actual_proceeds: "22861.00",
          baseline_proceeds: "22449.00",
          difference: "412.00",
          difference_percent: "1.84",
        },
      }),
    ]);
    renderPanel();

    const card = await panel();
    const full = (await within(card).findByText("2025 · full year")).closest<HTMLElement>(KPI)!;
    expect(flat(full)).toBe("2025 · full year+€ 412,00 +1,8%more than the baseline");
    expect(within(full).getByText("+€ 412,00")).toHaveClass("text-gain");
    const partial = within(card).getByText("2026 · Jan–Nov so far").closest<HTMLElement>(KPI)!;
    expect(flat(partial)).toBe("2026 · Jan–Nov so far+€ 118,70 +0,9%partial year");
  });

  it("colours a loss and says less than the baseline", async () => {
    stub([
      year({
        totals: {
          compared_symbol_ids: ["sym-1"],
          actual_proceeds: "3700.00",
          baseline_proceeds: "3840.00",
          difference: "-140.00",
          difference_percent: "-3.65",
        },
      }),
    ]);
    renderPanel();

    const card = await panel();
    const tile = (await within(card).findByText("2025 · full year")).closest<HTMLElement>(KPI)!;
    expect(within(tile).getByText("−€ 140,00")).toHaveClass("text-loss");
    expect(within(tile).getByText("less than the baseline")).toBeVisible();
  });

  it("lists a year per row with proceeds actual and baseline, the difference and a partial badge", async () => {
    stub([
      year({
        year: 2026,
        first_month: 1,
        last_month: 11,
        totals: {
          compared_symbol_ids: ["sym-1"],
          actual_proceeds: "13950.00",
          baseline_proceeds: "13831.30",
          difference: "118.70",
          difference_percent: "0.86",
        },
      }),
      year(),
    ]);
    renderPanel();

    const card = await panel();
    const table = await within(card).findByRole("table", { name: "Baseline by year" });
    const heads = within(table)
      .getAllByRole("columnheader")
      .map((h) => flat(h));
    expect(heads).toEqual(["Year", "Proceedsactual · baseline", "Difference"]);
    const rows = within(table).getAllByRole("row").slice(1);
    expect(flat(rows[0])).toBe("2026Jan–Nov€ 13.950,00 · € 13.831,30+€ 118,70 +0,9%");
    expect(within(rows[0]).getByText("Jan–Nov")).toHaveAttribute("data-variant", "secondary");
    expect(flat(rows[1])).toBe("2025€ 3.940,00 · € 3.840,00+€ 100,00 +2,6%");
    expect(within(rows[1]).getByText("+€ 100,00 +2,6%")).toHaveClass("text-gain");
  });

  it("shows a year with sales but no comparison as such, never as € 0,00", async () => {
    stub([year(), noComparison()]);
    renderPanel();

    const card = await panel();
    const table = await within(card).findByRole("table", { name: "Baseline by year" });
    const row = within(table).getByText("2023").closest("tr")!;
    expect(flat(row)).not.toContain("0,00");
    expect(flat(row)).toBe("2023No comparison—");
    const tile = within(card).getByText("2023 · full year").closest<HTMLElement>(KPI)!;
    expect(flat(tile)).toBe("2023 · full year—no ETF had closes to compare");
    expect(flat(card)).not.toContain("€ 0,00");
  });

  it("draws the chart and its caption with the table under it, and the table view drops the chart", async () => {
    stub([year()]);
    renderPanel();

    const card = await panel();
    expect(await within(card).findByTestId("baseline-chart")).toHaveAttribute("data-years", "2025");
    expect(
      within(card).getByText(
        "Difference in proceeds against the baseline. Hatched: year in progress.",
      ),
    ).toBeVisible();
    expect(within(card).getByRole("table", { name: "Baseline by year" })).toBeVisible();

    fireEvent.click(within(card).getByRole("radio", { name: "Show as table" }));
    expect(within(card).queryByTestId("baseline-chart")).toBeNull();
    expect(within(card).getByRole("table", { name: "Baseline by year" })).toBeVisible();
    fireEvent.click(within(card).getByRole("radio", { name: "Chart" }));
    expect(await within(card).findByTestId("baseline-chart")).toBeInTheDocument();
  });

  it("says where the sales come from and keeps the advice notice", async () => {
    stub([year()]);
    renderPanel();

    const card = await panel();
    expect(
      await within(card).findByText(
        "Sales come from the wallet: recorded here, added by hand or imported. Dividends are left out of both sides.",
      ),
    ).toBeVisible();
    expect(within(card).getByText(/not investment advice/i)).toBeVisible();
  });

  it("shows a single dash in the Total of a year with no comparison, as the years table does", async () => {
    stub([noComparison()]);
    renderPanel();

    const card = await panel();
    const table = await within(card).findByRole("table", { name: "2023 by ETF" });
    const total = within(table).getByRole("row", { name: /total/i });
    expect(
      within(total)
        .getAllByRole("cell")
        .map((c) => flat(c)),
    ).toEqual(["", "—", "—"]);
  });

  it("keeps the per-ETF block of each year in four columns that fit the card", async () => {
    stub([year()]);
    renderPanel();

    const card = await panel();
    const table = await within(card).findByRole("table", { name: "2025 by ETF" });
    expect(
      within(table)
        .getAllByRole("columnheader")
        .map((h) => flat(h)),
    ).toEqual([
      "ETF",
      "Avg sale priceactual · baseline",
      "Proceedsactual · baseline",
      "Difference",
    ]);
    const row = within(table).getByText("Example S&P 500").closest("tr")!;
    expect(flat(row)).toBe(
      "Example S&P 500€ 98,50 · € 96,06€ 3.940,00 · € 3.840,00+€ 100,00 +2,6%",
    );
    expect(within(row).getByText("+€ 100,00 +2,6%")).toHaveClass("text-gain");
    const total = within(table).getByRole("row", { name: /total/i });
    expect(flat(total)).toBe("Total€ 3.940,00 · € 3.840,00+€ 100,00 +2,6%");
  });

  it("marks months without a close and an ETF without closes, and says the totals leave it out", async () => {
    stub([
      year({
        year: 2026,
        first_month: 3,
        last_month: 11,
        symbols: [
          symbol({
            missing_months: [
              { month: 6, reason: "no-close" },
              { month: 11, reason: "not-yet" },
            ],
          }),
          noCloses(),
        ],
      }),
    ]);
    renderPanel();

    const card = await panel();
    expect(await within(card).findByText(/Jun: no close stored/)).toBeVisible();
    expect(within(card).getByText(/Nov: first trading day not reached yet/)).toBeVisible();
    expect(within(card).getByText(/totals cover compared ETFs only/i)).toBeVisible();
    const bond = within(card).getByText("Example Bond ETF").closest("tr")!;
    expect(within(bond).getByText(/no closes/i)).toBeVisible();
    const cells = within(bond)
      .getAllByRole("cell")
      .map((c) => flat(c));
    expect(cells).toEqual(["€ 98,50 · —", "€ 500,00 · —", "—"]);
  });

  it("shows the designed empty state with both segments off when no year has sales", async () => {
    stub([]);
    renderPanel();

    const card = await panel();
    expect(
      await within(card).findByRole("heading", { level: 3, name: "No sales yet" }),
    ).toBeVisible();
    expect(
      within(card).getByText(
        "After your first recorded sale, this compares your average sale price and proceeds with selling the same total in equal monthly amounts at each month's first trading-day close. One row per year; the current year shows the months so far.",
      ),
    ).toBeVisible();
    expect(within(card).getByRole("radio", { name: "Chart" })).toBeDisabled();
    expect(within(card).getByRole("radio", { name: "Show as table" })).toBeDisabled();
    expect(within(card).getByRole("link", { name: "Go to this month's plan" })).toHaveAttribute(
      "href",
      "#months-heading",
    );
    expect(within(card).queryByTestId("baseline-chart")).toBeNull();
    expect(within(card).getByText(/not investment advice/i)).toBeVisible();
  });

  it("says the current year has no sales yet when only earlier years do", async () => {
    stub([year()]);
    renderPanel();

    const card = await panel();
    expect(
      await within(card).findByText("2026: no sales yet, so there is nothing to compare."),
    ).toBeVisible();
  });

  it("shows a loading skeleton and then the figures", async () => {
    stub([year()]);
    renderPanel();

    const card = await panel();
    expect(within(card).getByRole("status", { name: "Loading baseline comparison" })).toBeVisible();
    expect(await within(card).findByText("2025 · full year")).toBeVisible();
  });

  it("shows the problem's detail when the comparison cannot be made", async () => {
    stub([], [], {
      type: "currency-not-supported",
      title: "Unprocessable Entity",
      status: 422,
      detail: "EXUS is quoted in USD; the app handles EUR only.",
    });
    renderPanel();

    const card = await panel();
    expect(await within(card).findByRole("alert")).toHaveTextContent(
      "EXUS is quoted in USD; the app handles EUR only.",
    );
  });

  it("loads earlier years on request", async () => {
    stub([year({ year: 2026 })], [year()]);
    renderPanel();

    const card = await panel();
    fireEvent.click(await within(card).findByRole("button", { name: "Earlier years" }));
    expect(await within(card).findByText("2025 · full year")).toBeVisible();
  });
});
