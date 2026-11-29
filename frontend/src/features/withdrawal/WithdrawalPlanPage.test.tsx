import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

const month = (m: number, over: Record<string, unknown> = {}) => ({
  month: m,
  kind: "future",
  withdrawn: "0.00",
  amount: "2000.00",
  still_to_sell: "2000.00",
  planned_proceeds: "1968.00",
  sales: [],
  skipped: [],
  nothing_to_sell: null,
  ...over,
});

vi.mock("./BaselineChart", () => ({
  default: ({ years }: { years: { year: number }[] }) => (
    <div data-testid="baseline-chart" data-years={years.map((y) => y.year).join(",")} />
  ),
}));

const baselineSymbol = (over: Record<string, unknown> = {}) => ({
  symbol_id: "sym-1",
  status: "compared",
  shares_sold: "40",
  actual_average_price: "98.5000",
  actual_proceeds: "3940.00",
  baseline_average_price: "96.0000",
  baseline_proceeds: "3840.00",
  difference: "100.00",
  difference_percent: "2.60",
  baseline_months: [{ month: 1, close: "96.0000", amount: "3840.00" }],
  missing_months: [],
  ...over,
});

const baselineYear = (over: Record<string, unknown> = {}) => ({
  year: 2025,
  first_month: 1,
  last_month: 12,
  symbols: [baselineSymbol()],
  totals: {
    compared_symbol_ids: ["sym-1"],
    actual_proceeds: "3940.00",
    baseline_proceeds: "3840.00",
    difference: "100.00",
    difference_percent: "2.60",
  },
  ...over,
});

const sale = {
  symbol_id: "sym-1",
  shares: "20",
  limit_price: "98.4000",
  amount: "1968.00",
  label: "overpriced",
  score: 47,
  previous_shares: null,
};

const recordedSale = {
  transaction_id: "tx-1",
  symbol_id: "sym-3",
  trade_date: "2026-11-03",
  shares: "24",
  fill_price: "113.4900",
  net_proceeds: "2717.76",
};

function plan(over: Record<string, unknown> = {}) {
  const months = Array.from({ length: 12 }, (_, i) => {
    const m = i + 1;
    if (m < 11)
      return month(m, {
        kind: "past",
        withdrawn: "1200.00",
        withdrawn_sales: "1175.00",
        withdrawn_dividends: "25.00",
        amount: null,
        still_to_sell: null,
        planned_proceeds: "0.00",
        portfolio_label: "overpriced",
        multiplier: "1.50",
        base_amount: "800.00",
        recorded: [],
      });
    if (m === 11)
      return month(m, {
        kind: "current",
        portfolio_label: "on_price",
        multiplier: "0.75",
        base_amount: "6258.88",
        still_to_withdraw_at_start: "12517.76",
        months_left: 2,
        carried_in: "0.00",
        amount: "4694.16",
        withdrawn: "2717.76",
        withdrawn_sales: "2717.76",
        withdrawn_dividends: "0.00",
        still_to_sell: "1976.40",
        planned_proceeds: "1968.00",
        not_covered: "8.40",
        sales: [sale],
        skipped: [{ symbol_id: "sym-2", reason: "underpriced", label: "underpriced", score: -41 }],
        not_needed: [],
        recorded: [recordedSale],
      });
    if (m === 12)
      return month(m, {
        portfolio_label: "on_price",
        multiplier: "0.75",
        base_amount: "7823.60",
        still_to_withdraw_at_start: "7823.60",
        months_left: 1,
        carried_in: "0.00",
        amount: "5867.70",
        still_to_sell: "5867.70",
        planned_proceeds: "5866.80",
        not_covered: "0.90",
        sales: [{ ...sale, shares: "59", amount: "5805.60", limit_price: "98.4000" }],
        not_needed: [],
        recorded: [],
      });
    return month(m);
  });
  return {
    status: "ok",
    year: 2026,
    snapshot_id: "snap-1",
    plan_month: "2026-11",
    trigger: "first-view",
    created_at: "2026-11-21T10:00:00Z",
    portfolio_score: 18,
    portfolio_label: "on_price",
    multiplier: "0.75",
    prices_as_of: "2026-11-21T17:35:00Z",
    prices_stale: false,
    summary: {
      target: "24000.00",
      withdrawn_so_far: "14200.00",
      projected_year_end: "22043.20",
      shortfall: "1956.80",
      progress: "0.5917",
      dividends_included: "250.00",
      still_planned: "7843.20",
      planned_progress: "0.3268",
      projected_progress: "0.9185",
      past_months: 10,
      past_withdrawn_sales: "11232.24",
      past_withdrawn_dividends: "250.00",
    },
    months,
    ...over,
  };
}

const detail = (over: Record<string, unknown> = {}) => ({
  sale: null,
  previous_target: "24000.00",
  previous_portfolio_label: "on_price",
  previous_multiplier: "0.75",
  limit_prices: [],
  still_to_sell: "1976.40",
  share_changes: [],
  suggestion_unchanged: false,
  ...over,
});

const historyItem = (over: Record<string, unknown> = {}) => ({
  snapshot_id: "h-1",
  created_at: "2026-11-20T09:00:00Z",
  trigger: "sale-recorded",
  plan_month: "2026-11",
  target: "24000.00",
  withdrawn_so_far: "14200.00",
  projected_year_end: "22900.00",
  portfolio_label: "on_price",
  multiplier: "0.75",
  detail: detail(),
  ...over,
});

vi.mock("./LongevityChart", () => ({
  default: () => <div data-testid="longevity-chart" />,
}));

const lifetime = (years: string, over: Record<string, unknown> = {}) => ({
  years,
  months: Math.round(Number(years) * 12),
  beyond_horizon: false,
  ...over,
});

const longevity = (over: Record<string, unknown> = {}) => ({
  status: "ok",
  target: "24000.00",
  what_if: false,
  median: lifetime("30.5"),
  pessimistic: lifetime("21.0"),
  paths: 10000,
  pessimistic_percentile: 10,
  horizon_months: 600,
  history_start: "2005-03-14",
  last_price_date: "2026-11-25",
  drift_annual: "0.0612",
  volatility_annual: "0.1534",
  ...over,
});

const snapshot = (year: number, median: string, pessimistic: string, target = "24000.00") => ({
  year,
  target,
  horizon_months: 600,
  computed_at: "2026-11-01T10:00:00Z",
  median: lifetime(median),
  pessimistic: lifetime(pessimistic),
});

const scalingSettings = {
  scaling: { overpriced: "1.50", on_price: "0.75", underpriced: "0.00" },
  effects: {
    overpriced: { kind: "more", percent: 50 },
    on_price: { kind: "less", percent: 25 },
    underpriced: { kind: "never", percent: 100 },
  },
};

const snapshotOf = (id: string) => ({ ...plan(), snapshot_id: id, detail: detail() });

interface Outcomes {
  longevity?: (target: string | null) => unknown;
  snapshots?: unknown[];
  snapshotsOlder?: unknown[];
  snapshotsFail?: boolean;
  baselineProblem?: unknown;
}

function stubApi(
  body: unknown,
  history: unknown[] = [],
  older: unknown[] = [],
  onSale?: (request: Request) => Response | Promise<Response>,
  baseline: unknown[] = [],
  baselineOlder: unknown[] = [],
  outcomes: Outcomes = {},
) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const key = `${request.method} ${new URL(request.url).pathname}`;
      if (key === "GET /api/v1/auth/registration") return json({ open: false });
      if (key === "GET /api/v1/auth/session") return json({ identifier: "owner@example.com" });
      if (key === "GET /api/v1/notifications/unread-count") return json({ count: 0 });
      if (key === "GET /api/v1/system/status") return json({ status: "ok", database: "ready" });
      if (key === "GET /api/v1/withdrawal/plan") return json(body);
      if (key === "GET /api/v1/withdrawal/settings") return json(scalingSettings);
      if (key.startsWith("GET /api/v1/withdrawal/years/"))
        return json({
          year: 2026,
          target: "24000.00",
          dividends_count: true,
          previous_target: null,
        });
      if (key.startsWith("GET /api/v1/withdrawal/plan/history/"))
        return json(snapshotOf(key.split("/").pop() ?? ""));
      if (key === "POST /api/v1/withdrawal/sales" && onSale) return onSale(request);
      if (key === "GET /api/v1/withdrawal/baseline") {
        if (outcomes.baselineProblem) return json(outcomes.baselineProblem, 422);
        const cursor = new URL(request.url).searchParams.get("cursor");
        if (cursor === "2026") return json({ items: baselineOlder, next_cursor: null });
        return json({ items: baseline, next_cursor: baselineOlder.length ? "2026" : null });
      }
      if (key === "GET /api/v1/withdrawal/longevity") {
        const target = new URL(request.url).searchParams.get("target");
        return json((outcomes.longevity ?? (() => longevity()))(target));
      }
      if (key === "GET /api/v1/withdrawal/lifetime-snapshots") {
        if (outcomes.snapshotsFail) return json({ title: "boom" }, 500);
        const cursor = new URL(request.url).searchParams.get("cursor");
        if (cursor === "s2")
          return json({ items: outcomes.snapshotsOlder ?? [], next_cursor: null });
        return json({
          items: outcomes.snapshots ?? [],
          next_cursor: outcomes.snapshotsOlder ? "s2" : null,
        });
      }
      if (key === "GET /api/v1/withdrawal/plan/history") {
        if ((history as unknown) === "fail") return json({ title: "boom" }, 500);
        const cursor = new URL(request.url).searchParams.get("cursor");
        if (cursor === "c2") return json({ items: older, next_cursor: null });
        return json({ items: history, next_cursor: older.length ? "c2" : null });
      }
      // The sell sheet asks for its amount and the shares held.
      if (key === "POST /api/v1/transactions/preview") return json({ amount: "1962.00" });
      if (key.startsWith("GET /api/v1/holdings/")) return json({ shares: "120.000000" });
      if (key === "GET /api/v1/symbols")
        return json({
          items: [
            { id: "sym-1", ticker: "EXSP", name: "Example S&P 500", isin: "XS0000FAKE01" },
            { id: "sym-2", ticker: "EXBD", name: "Example Bond ETF", isin: "XS0000FAKE05" },
            { id: "sym-3", ticker: "EXHC", name: "Example Health Care", isin: "XS0000FAKE03" },
          ],
          next_cursor: null,
        });
      throw new Error(`unexpected request ${key}`);
    }),
  );
}

function renderPlan() {
  const router = createAppRouter(createMemoryHistory({ initialEntries: ["/withdrawal-plan"] }));
  return render(<App router={router} />);
}

const flat = (el: HTMLElement) => (el.textContent ?? "").replaceAll("\u00a0", " ");

describe("Withdrawal plan header", () => {
  it("shows the year meta line, the prices-as-of chip and the two header actions", async () => {
    stubApi(plan());
    renderPlan();

    const heading = await screen.findByRole("heading", { level: 1, name: "Withdrawal plan" });
    const header = heading.closest("header") as HTMLElement;
    expect(await within(header).findByText("2026 · rolling plan to December")).toBeVisible();
    expect(within(header).getByText("Prices as of 21 nov, 18:35")).toBeVisible();
    expect(within(header).getByRole("link", { name: "Plan history" })).toHaveAttribute(
      "href",
      "#history",
    );
    expect(within(header).getByRole("link", { name: "Withdrawal settings" })).toHaveAttribute(
      "href",
      "/settings?section=withdrawal",
    );
    expect(
      within(header).queryByText("What to sell each month to reach your yearly target."),
    ).toBeNull();
  });

  it("shows stale prices in the warning chip", async () => {
    stubApi(plan({ prices_stale: true }));
    renderPlan();
    expect(await screen.findByText("Stale: prices from 21 nov")).toBeVisible();
  });

  it("shows only the year and Withdrawal settings without a target", async () => {
    stubApi({ status: "no-target", year: 2026 });
    renderPlan();

    const heading = await screen.findByRole("heading", { level: 1, name: "Withdrawal plan" });
    const header = heading.closest("header") as HTMLElement;
    expect(await within(header).findByText("2026")).toBeVisible();
    expect(within(header).queryByText(/rolling plan/)).toBeNull();
    expect(within(header).queryByRole("link", { name: "Plan history" })).toBeNull();
    expect(within(header).getByRole("link", { name: "Withdrawal settings" })).toBeVisible();
  });
});

describe("Plan loading and errors", () => {
  it("shows skeleton cards while the plan loads", async () => {
    stubApi(plan());
    const pending = new Promise<Response>(() => {});
    const stubbed = vi.mocked(fetch).getMockImplementation();
    vi.mocked(fetch).mockImplementation(async (input, init) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      if (new URL(request.url).pathname === "/api/v1/withdrawal/plan") return pending;
      return stubbed!(input, init);
    });
    renderPlan();
    const loading = await screen.findByRole("status", { name: "Loading plan" });
    expect(loading).toHaveAttribute("aria-busy", "true");
    expect(screen.queryByRole("region", { name: "Month by month" })).toBeNull();
  });

  it("says when the plan cannot be loaded", async () => {
    stubApi({ title: "boom" });
    const stubbed = vi.mocked(fetch).getMockImplementation();
    vi.mocked(fetch).mockImplementation(async (input, init) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      if (new URL(request.url).pathname === "/api/v1/withdrawal/plan")
        return json({ title: "boom" }, 500);
      return stubbed!(input, init);
    });
    renderPlan();
    expect(await screen.findByRole("alert")).toHaveTextContent("Could not load the plan.");
  });
});

describe("Yearly progress", () => {
  const card = () => screen.findByRole("region", { name: "Yearly progress" });

  it("shows withdrawn of target, the bar and the four figures with their sub-lines", async () => {
    stubApi(plan());
    renderPlan();

    const progress = await card();
    expect(
      await within(progress).findByText(
        "Soft target — a shortfall is spread over the remaining months, never forced. Dividends count toward the target (setting).",
      ),
    ).toBeVisible();
    expect(flat(progress)).toContain("Withdrawn € 14.200,00 of € 24.000,00 (2026)");
    const bar = within(progress).getByRole("progressbar", { name: "Withdrawn this year" });
    // The API's shares (0 to 100), as the Dashboard tile draws them; never amounts.
    expect(bar).toHaveAttribute("aria-valuenow", "59.17");
    expect(bar).toHaveAttribute("aria-valuemax", "100");
    const figure = (caption: string) =>
      flat(within(progress).getByText(caption).parentElement as HTMLElement);
    expect(figure("Withdrawn")).toBe("Withdrawn€ 14.200,00incl. dividends € 250,00");
    expect(figure("Still planned")).toBe("Still planned€ 7.843,20nov + dec");
    expect(figure("Projected year-end")).toBe("Projected year-end€ 22.043,2092% of target");
    expect(figure("Short of target")).toBe("Short of target€ 1.956,80not carried into 2027");
  });

  it("draws the hatched segment up to the API's projected share", async () => {
    stubApi(plan());
    renderPlan();
    const progress = await card();
    const bar = within(progress).getByRole("progressbar", { name: "Withdrawn this year" });
    const segment = bar.querySelector('[data-segment="projected"]') as HTMLElement;
    expect(segment.style.left).toBe("59.17%");
    expect(segment.style.width).toBe("32.68%");
  });

  it("draws no bar when the API gives no share (target 0)", async () => {
    const summary = { ...plan().summary, progress: null, projected_progress: null };
    stubApi(plan({ summary }));
    renderPlan();
    const progress = await card();
    expect(within(progress).queryByRole("progressbar")).toBeNull();
  });

  it("says still planned is at today's labels when nothing is planned", async () => {
    const summary = { ...plan().summary, still_planned: "0.00", planned_progress: "0.0000" };
    stubApi(plan({ summary }));
    renderPlan();
    const progress = await card();
    expect(flat(within(progress).getByText("Still planned").parentElement as HTMLElement)).toBe(
      "Still planned€ 0,00at today's labels",
    );
  });
});

/** The current month of the default plan with some fields replaced. */
function withCurrent(over: Record<string, unknown>, planOver: Record<string, unknown> = {}) {
  const base = plan(planOver);
  return {
    ...base,
    months: base.months.map((m) => (m.kind === "current" ? { ...m, ...over } : m)),
  };
}

const nothingToSell = () =>
  withCurrent(
    {
      portfolio_label: "underpriced",
      multiplier: "0.00",
      amount: "0.00",
      still_to_sell: "0.00",
      planned_proceeds: "0.00",
      not_covered: "0.00",
      nothing_to_sell: "portfolio-underpriced",
      sales: [],
      skipped: [
        { symbol_id: "sym-1", reason: "underpriced", label: "underpriced", score: -22 },
        { symbol_id: "sym-2", reason: "underpriced", label: "underpriced", score: -58 },
      ],
    },
    { portfolio_label: "underpriced", portfolio_score: -36, multiplier: "0.00" },
  );

describe("Why this month's amount", () => {
  const value = (card: HTMLElement, term: string) =>
    flat(within(card).getByText(term).nextElementSibling as HTMLElement);

  it("works from what is left to withdraw to what is still to sell", async () => {
    stubApi(plan());
    renderPlan();

    const card = await screen.findByRole("region", { name: "Why November's amount" });
    expect(flat(card)).toContain("On price+18");
    expect(value(card, "Still to withdraw on 1 nov")).toBe("€ 12.517,76");
    expect(value(card, "÷ months left (nov, dec)")).toBe("÷ 2");
    expect(value(card, "Base amount")).toBe("€ 6.258,88");
    expect(value(card, "× scaling for On price")).toBe("× 0,75");
    expect(value(card, "November amount")).toBe("€ 4.694,16");
    expect(value(card, "− recorded on 3 nov")).toBe("−€ 2.717,76");
    expect(value(card, "Still to sell this month")).toBe("≈ € 1.976,40");
    await waitFor(() =>
      expect(flat(card)).toContain(
        "Portfolio score is the holdings-weighted score of your ETFs. Multipliers: Overpriced × 1,50 · On price × 0,75 · Underpriced × 0,00.",
      ),
    );
    expect(within(card).getByRole("link", { name: "Change" })).toHaveAttribute(
      "href",
      "/settings?section=withdrawal",
    );
  });

  it("explains what the current month carried in from the month before", async () => {
    stubApi(withCurrent({ carried_in: "512.30" }));
    renderPlan();

    const card = await screen.findByRole("region", { name: "Why November's amount" });
    expect(value(card, "Still to withdraw on 1 nov")).toBe("€ 12.517,76");
    expect(value(card, "incl. carried in from October")).toBe("€ 512,30");
  });

  it("has no carried-in line when nothing was carried in", async () => {
    stubApi(plan());
    renderPlan();
    const card = await screen.findByRole("region", { name: "Why November's amount" });
    expect(within(card).queryByText(/carried in/)).toBeNull();
  });

  it("takes the month's sales and its counted dividends off separately", async () => {
    stubApi(
      withCurrent({
        withdrawn: "2767.76",
        withdrawn_sales: "2717.76",
        withdrawn_dividends: "50.00",
        still_to_sell: "1926.40",
      }),
    );
    renderPlan();

    const card = await screen.findByRole("region", { name: "Why November's amount" });
    expect(value(card, "− recorded on 3 nov")).toBe("−€ 2.717,76");
    expect(value(card, "− dividends")).toBe("−€ 50,00");
    expect(value(card, "Still to sell this month")).toBe("≈ € 1.926,40");
  });

  it("names every recorded sale day of the month", async () => {
    stubApi(
      withCurrent({
        recorded: [
          recordedSale,
          { ...recordedSale, transaction_id: "tx-2", trade_date: "2026-11-21" },
        ],
      }),
    );
    renderPlan();
    const card = await screen.findByRole("region", { name: "Why November's amount" });
    expect(within(card).getByText("− recorded (3 and 21 nov)")).toBeVisible();
  });

  it("explains why nothing is sold when the portfolio is underpriced", async () => {
    stubApi(nothingToSell());
    renderPlan();

    const card = await screen.findByRole("region", { name: "Why nothing in November" });
    expect(flat(card)).toContain("Underpriced−36");
    expect(value(card, "× scaling for Underpriced")).toBe("× 0,00");
    expect(within(card).queryByText("November amount")).toBeNull();
    expect(value(card, "Still to sell this month")).toBe("€ 0,00");
    expect(
      within(card).getByText(
        "The holdings-weighted portfolio score is −36. Underpriced ETFs are never sold.",
      ),
    ).toBeVisible();
  });
});

describe("Month by month", () => {
  const tableOf = () =>
    screen.findByRole("table", { name: "Withdrawal plan per month for the rest of 2026" });
  const rowWith = (table: HTMLElement, text: string | RegExp) =>
    within(table)
      .getAllByRole("row")
      .find((r) => within(r).queryAllByText(text).length > 0) as HTMLElement;
  const cells = (row: HTMLElement) => within(row).getAllByRole("cell").map(flat);

  it("is a card with its help line and the designed columns", async () => {
    stubApi(plan());
    renderPlan();

    const card = await screen.findByRole("region", { name: "Month by month" });
    expect(
      within(card).getByText(
        "Most overpriced ETF first. Whole shares. The limit price is the high target for a 1-month sell window. Place the limit order at your broker, then record the sale.",
      ),
    ).toBeVisible();
    const table = await tableOf();
    expect(within(table).getAllByRole("columnheader").map(flat)).toEqual([
      "Month",
      "Portfolio label · scaling",
      "Suggested amount",
      "Sale",
      "Shares",
      "Limit price",
      "≈ Value",
      "Status",
      "Action",
    ]);
  });

  it("shows the current month with its label, amount lines, recorded and planned sales", async () => {
    stubApi(plan());
    renderPlan();
    const table = await tableOf();

    const recorded = await waitFor(() => rowWith(table, "Example Health Care"));
    expect(recorded).toHaveAttribute("aria-current", "date");
    expect(cells(recorded)).toEqual([
      "Nov 2026This month",
      "On price× 0,75base € 6.258,88",
      "€ 4.694,16€ 2.717,76 recorded≈ € 1.976,40 to sell€ 8,40 not covered(whole shares)",
      "Example Health CareXS0000FAKE03 · sold 3 nov",
      "24",
      "€ 113,49 fill",
      "€ 2.717,76 net",
      "Recorded",
      "View in wallet",
    ]);
    expect(within(recorded).getByRole("link", { name: "View in wallet" })).toHaveAttribute(
      "href",
      "/wallet",
    );

    const planned = rowWith(table, "XS0000FAKE01");
    expect(planned).toHaveAttribute("aria-current", "date");
    expect(cells(planned)).toEqual([
      "Example S&P 500XS0000FAKE01Overpriced+47",
      "20",
      "€ 98,40",
      "€ 1.968,00",
      "Planned",
      "Record sale",
    ]);
    const record = within(planned).getByRole("button", { name: "Record sale of Example S&P 500" });
    expect(record).toHaveAttribute("data-variant", "default");

    const skipped = rowWith(table, "Example Bond ETF");
    expect(cells(skipped)).toEqual([
      "Example Bond ETFXS0000FAKE05Underpriced−41",
      "—",
      "—",
      "—",
      "Skipped — underpriced",
    ]);
  });

  it("shows a later month with its own label, the amount not covered and quieter buttons", async () => {
    stubApi(plan());
    renderPlan();
    const table = await tableOf();

    const dec = rowWith(table, "Dec 2026");
    expect(dec).not.toHaveAttribute("aria-current");
    expect(cells(dec).slice(0, 3)).toEqual([
      "Dec 2026last month",
      "On price× 0,75base € 7.823,60",
      "€ 5.867,70€ 0,90 not covered(whole shares)",
    ]);
    expect(cells(dec).slice(4, 7)).toEqual(["59", "€ 98,40", "€ 5.805,60"]);
    expect(
      within(dec).getByRole("button", { name: "Record sale of Example S&P 500" }),
    ).toHaveAttribute("data-variant", "ghost");
  });

  it("marks a share count the last recalculation changed", async () => {
    stubApi(withCurrent({ sales: [{ ...sale, shares: "12", previous_shares: "13" }] }));
    renderPlan();
    const table = await tableOf();
    const planned = await waitFor(() => rowWith(table, "XS0000FAKE01"));
    expect(within(planned).getByText("was 13")).toHaveAttribute(
      "title",
      "Was 13 before the plan updated",
    );
  });

  it("folds the past months into one row and shows them on request", async () => {
    stubApi(plan());
    renderPlan();
    const table = await tableOf();

    const summary = rowWith(table, "Jan – Oct 2026");
    expect(flat(summary)).toContain(
      "Jan – Oct 2026 · 10 months · actual withdrawn € 11.232,24 in sales + € 250,00 dividends",
    );
    expect(within(table).queryByText("Jan 2026")).toBeNull();
    const toggle = within(summary).getByRole("button", { name: "Show past months" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");

    fireEvent.click(toggle);

    expect(within(summary).getByRole("button", { name: "Hide past months" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
    const jan = rowWith(table, "Jan 2026");
    expect(cells(jan)).toEqual([
      "Jan 2026",
      "Overpriced× 1,50base € 800,00",
      "€ 1.200,00withdrawn",
      "No sale recorded",
    ]);
  });

  it("explains a month with nothing to sell and says what is already recorded", async () => {
    stubApi(nothingToSell());
    renderPlan();
    const table = await tableOf();

    const nov = await waitFor(() => rowWith(table, "Nothing to sell this month"));
    expect(flat(nov)).toContain(
      "Nothing to sell this month— every ETF is underpriced. Already recorded: 24 × Example Health Care on 3 nov.",
    );
    expect(within(table).queryByText("View in wallet")).toBeNull();
    expect(cells(rowWith(table, "XS0000FAKE05"))).toEqual([
      "Example Bond ETFXS0000FAKE05Underpriced−58",
      "—",
      "—",
      "—",
      "Skipped — underpriced",
    ]);
    const alert = screen
      .getAllByRole("status")
      .find((el) => flat(el).startsWith("Skip this month")) as HTMLElement;
    expect(flat(alert)).toBe(
      "Skip this monthEvery ETF you hold is underpriced, so the plan suggests no sale in November. Nothing is forced: the amount not sold is spread over the months left, and anything still short on 31 December is not carried into 2027.",
    );
  });

  it.each([
    ["no-valuation", "— no valuation is available for the ETFs you hold yet."],
    ["target-reached", "— the yearly target is already reached."],
    ["scaled-to-zero", "— the multiplier is 0 for the portfolio label."],
    ["month-covered", "— sales recorded this month already cover its amount."],
    ["no-eligible-etf", "— no ETF is eligible to sell."],
    ["below-one-share", "— the amount is less than one share of any eligible ETF."],
  ])("has a clause for the reason %s and no skip alert", async (reason, clause) => {
    stubApi(withCurrent({ nothing_to_sell: reason, sales: [], recorded: [] }));
    renderPlan();
    const table = await tableOf();
    expect(within(table).getByText(clause)).toBeVisible();
    expect(screen.queryByText("Skip this month")).toBeNull();
  });

  it("keeps the recorded rows when the recorded sales cover the month", async () => {
    stubApi(withCurrent({ nothing_to_sell: "month-covered", sales: [] }));
    renderPlan();
    const table = await tableOf();
    const nothing = await waitFor(() => rowWith(table, "Nothing to sell this month"));
    expect(flat(nothing)).not.toContain("Already recorded");
    expect(within(table).getByText("XS0000FAKE03 · sold 3 nov")).toBeVisible();
  });

  it("explains a shortfall carried into the current month", async () => {
    stubApi(withCurrent({ carried_in: "512.30" }));
    renderPlan();
    const table = await tableOf();

    const shortfall = await waitFor(() => rowWith(table, "Shortfall spread into November"));
    expect(shortfall).toHaveAttribute("aria-current", "date");
    expect(flat(shortfall)).toContain(
      "October's unsold € 512,30 moves into November's base. If an ETF is On price or Overpriced in November",
    );
    // The month's planned sale stays.
    expect(rowWith(table, "XS0000FAKE01")).toHaveAttribute("aria-current", "date");
  });

  it("splits the current month's recorded amount into sales and dividends", async () => {
    stubApi(
      withCurrent({
        withdrawn: "2767.76",
        withdrawn_sales: "2717.76",
        withdrawn_dividends: "50.00",
        still_to_sell: "1926.40",
      }),
    );
    renderPlan();
    const table = await tableOf();
    const recorded = await waitFor(() => rowWith(table, "Example Health Care"));
    expect(cells(recorded)[2]).toBe(
      "€ 4.694,16€ 2.717,76 recorded€ 50,00 dividends≈ € 1.926,40 to sell€ 8,40 not covered(whole shares)",
    );
  });

  it("spreads an unsold month into the next one", async () => {
    const base = nothingToSell();
    base.months[11] = {
      ...base.months[11],
      portfolio_label: "underpriced",
      multiplier: "0.00",
      base_amount: "9800.00",
      still_to_withdraw_at_start: "9800.00",
      carried_in: "1976.40",
      amount: "0.00",
      still_to_sell: "0.00",
      planned_proceeds: "0.00",
      not_covered: "0.00",
      sales: [],
      skipped: [{ symbol_id: "sym-1", reason: "underpriced", label: "underpriced", score: -22 }],
      nothing_to_sell: "portfolio-underpriced",
    } as unknown as (typeof base.months)[number];
    stubApi(base);
    renderPlan();
    const table = await tableOf();

    const dec = rowWith(table, "Dec 2026");
    expect(cells(dec)).toEqual([
      "Dec 2026last month",
      "Underpriced× 0,00base € 9.800,00",
      "€ 0,00at today's labels",
      "Shortfall spread into DecemberNovember's unsold € 1.976,40 moves into December's base, which is now everything still to withdraw (€ 9.800,00). If an ETF is On price or Overpriced in December, the plan suggests a sale scaled to its label. If not, nothing is sold and the shortfall ends with the year.",
    ]);
    const card = screen.getByRole("region", { name: "Month by month" });
    expect(
      within(card).getByText(
        "December uses today's labels; it changes as prices, sales and settings change.",
      ),
    ).toBeVisible();
  });

  it("closes with the later months' note, the ETFs not needed and the advice notice", async () => {
    stubApi(withCurrent({ not_needed: [{ symbol_id: "sym-3", label: "on_price", score: 8 }] }));
    renderPlan();
    const card = await screen.findByRole("region", { name: "Month by month" });
    expect(
      await within(card).findByText(
        "December uses today's labels and limit prices; it changes as prices, sales and settings change. Example Health Care (On price, +8) isn't needed this month: the higher-scored ETFs cover the amount.",
      ),
    ).toBeVisible();
    expect(within(card).getByRole("note")).toHaveTextContent(
      "Estimates based on historical prices, not investment advice.",
    );
  });

  it("gives the first open sale of the month the filled button and the others outline", async () => {
    const second = { ...sale, symbol_id: "sym-2", label: "overpriced", score: 41 };
    stubApi(withCurrent({ sales: [sale, second], skipped: [] }));
    renderPlan();
    const table = await tableOf();
    await waitFor(() => rowWith(table, "XS0000FAKE05"));
    expect(
      within(rowWith(table, "XS0000FAKE01")).getByRole("button", { name: /Record sale/ }),
    ).toHaveAttribute("data-variant", "default");
    expect(
      within(rowWith(table, "XS0000FAKE05")).getByRole("button", { name: /Record sale/ }),
    ).toHaveAttribute("data-variant", "outline");
  });
});

describe("Plan history", () => {
  const card = () => screen.findByRole("region", { name: "Plan history" });

  it("says what each recalculation changed, latest first", async () => {
    stubApi(plan(), [
      historyItem({
        snapshot_id: "h-1",
        created_at: "2026-11-21T17:35:00Z",
        trigger: "daily",
        detail: detail({
          limit_prices: [
            { symbol_id: "sym-1", limit_price: "98.40" },
            { symbol_id: "sym-2", limit_price: "61.2051" },
          ],
        }),
      }),
      historyItem({
        snapshot_id: "h-2",
        created_at: "2026-11-20T17:35:00Z",
        trigger: "daily",
        detail: detail({ suggestion_unchanged: true }),
      }),
      historyItem({
        snapshot_id: "h-3",
        created_at: "2026-11-03T10:00:00Z",
        trigger: "sale-recorded",
        detail: detail({ sale: { symbol_id: "sym-3", shares: "24", price: "113.4900" } }),
      }),
      historyItem({
        snapshot_id: "h-4",
        created_at: "2026-11-01T08:00:00Z",
        trigger: "target-changed",
        detail: detail({ previous_target: "22000.00" }),
      }),
      historyItem({
        snapshot_id: "h-5",
        created_at: "2026-10-24T08:00:00Z",
        trigger: "scaling-changed",
        plan_month: "2026-10",
        detail: detail({ previous_multiplier: "0.50" }),
      }),
    ]);
    renderPlan();

    const history = await card();
    expect(history).toHaveAttribute("id", "history");
    expect(
      within(history).getByText("Each recalculation keeps a snapshot. Latest first."),
    ).toBeVisible();
    const items = await within(history).findAllByRole("listitem");
    await waitFor(() => expect(flat(items[0])).toContain("Example S&P 500"));
    expect(items.map(flat)).toEqual([
      "21 novPrices updated · plan recalculated. November limit prices € 98,40 (Example S&P 500) and € 61,2051 (Example Bond ETF). View snapshot",
      "20 novPrices updated · no change to the suggestion.",
      "3 novSale recorded: 24 × Example Health Care @ € 113,49 · plan recalculated, € 1.976,40 left for November. View snapshot",
      "1 novYearly target changed to € 24.000,00 (was € 22.000,00) · plan recalculated. View snapshot",
      "24 oktValuation scaling changed · On price × 0,50 → × 0,75 · plan recalculated. View snapshot",
    ]);
    expect(within(items[0]).getByText("21 nov")).toHaveAttribute(
      "datetime",
      "2026-11-21T17:35:00Z",
    );
  });

  it("names the share counts a sale changed and marks a new entry", async () => {
    stubApi(plan(), [
      historyItem({
        created_at: new Date().toISOString(),
        detail: detail({
          sale: { symbol_id: "sym-1", shares: "12", price: "98.5500" },
          share_changes: [
            { month: 11, symbol_id: "sym-2", previous_shares: "13", shares: "12" },
            { month: 12, symbol_id: "sym-1", previous_shares: "59", shares: "60" },
          ],
        }),
      }),
    ]);
    renderPlan();

    const history = await card();
    const [item] = await within(history).findAllByRole("listitem");
    await waitFor(() => expect(flat(item)).toContain("Example Bond ETF"));
    expect(flat(item)).toContain(
      "Sale recorded: 12 × Example S&P 500 @ € 98,55 · plan recalculated. Example Bond ETF 13 → 12 shares this month; December 59 → 60 shares of Example S&P 500. View snapshot",
    );
    expect(within(item).getByText("Just now")).toBeVisible();
  });

  it("loads older changes on request", async () => {
    stubApi(plan(), [historyItem()], [historyItem({ snapshot_id: "h-9", trigger: "first-view" })]);
    renderPlan();

    const history = await card();
    expect(await within(history).findAllByRole("listitem")).toHaveLength(1);
    fireEvent.click(within(history).getByRole("button", { name: "Show older changes" }));
    await waitFor(() => expect(within(history).getAllByRole("listitem")).toHaveLength(2));
    expect(within(history).getByText(/Plan calculated/)).toBeVisible();
    expect(within(history).queryByRole("button", { name: "Show older changes" })).toBeNull();
  });

  it("opens a stored snapshot read-only", async () => {
    stubApi(plan(), [historyItem({ snapshot_id: "h-7" })]);
    renderPlan();

    const history = await card();
    fireEvent.click(await within(history).findByRole("button", { name: "View snapshot" }));
    const sheet = await screen.findByRole("dialog", { name: "Plan snapshot of 20 nov" });
    const table = await within(sheet).findByRole("table", {
      name: "Withdrawal plan per month for the rest of 2026",
    });
    expect(within(table).getAllByText("Nov 2026").length).toBeGreaterThan(0);
    expect(within(sheet).queryByRole("button", { name: /Record sale/ })).toBeNull();
    expect(flat(sheet)).toContain("Withdrawn € 14.200,00 of € 24.000,00 (2026)");
  });

  it("says when the history cannot be loaded", async () => {
    stubApi(plan(), "fail" as unknown as unknown[]);
    renderPlan();
    const history = await card();
    expect(await within(history).findByRole("alert")).toHaveTextContent(
      "Could not load the plan history.",
    );
  });
});

describe("Record sale", () => {
  const recorded = (over: Record<string, unknown> = {}) => ({
    ...plan(),
    plan_pending: false,
    ...over,
  });

  async function openSheet() {
    renderPlan();
    const button = (
      await screen.findAllByRole("button", { name: "Record sale of Example S&P 500" })
    )[0];
    fireEvent.click(button);
    const sheet = await screen.findByRole("dialog");
    await waitFor(() =>
      expect(within(sheet).getByRole("combobox", { name: "Symbol" })).toHaveTextContent(
        "Example S&P 500",
      ),
    );
    return sheet;
  }

  it("opens a sell sheet prefilled from the suggestion", async () => {
    stubApi(plan());
    const sheet = await openSheet();

    expect(sheet).toHaveAccessibleName("Record sale");
    expect(sheet).toHaveAccessibleDescription(
      "Prefilled from the November plan. Change what differs from your broker's fill.",
    );
    expect(within(sheet).queryByRole("radio", { name: "Sell" })).toBeNull();
    expect(within(sheet).getByTestId("suggestion")).toHaveTextContent(
      "Suggested: sell 20 shares at limit € 98,40 ≈ € 1.968,00",
    );
    expect(within(sheet).getByRole("combobox", { name: "Symbol" })).toHaveTextContent(
      "Example S&P 500 · XS0000FAKE01",
    );
    expect(within(sheet).getByLabelText("Shares")).toHaveValue("20");
    expect(within(sheet).getByLabelText("Price per share")).toHaveValue("98,40");
    expect(within(sheet).getByLabelText("Fees")).toHaveValue("0,00");
  });

  it("prefills a month further on with that month's name", async () => {
    stubApi(plan());
    renderPlan();
    const december = (
      await screen.findAllByRole("button", { name: "Record sale of Example S&P 500" })
    )[1];
    fireEvent.click(december);

    const sheet = await screen.findByRole("dialog");
    expect(sheet).toHaveAccessibleDescription(
      "Prefilled from the December plan. Change what differs from your broker's fill.",
    );
  });

  it("sends the corrected values, says the plan is updated and refetches the plan", async () => {
    const sent: unknown[] = [];
    stubApi(plan(), [], [], async (request) => {
      sent.push(await request.json());
      return json(recorded(), 201);
    });
    const sheet = await openSheet();
    const baselineGets = () =>
      vi
        .mocked(fetch)
        .mock.calls.filter(
          ([r]) =>
            r instanceof Request && r.method === "GET" && r.url.includes("/withdrawal/baseline"),
        ).length;
    await waitFor(() => expect(baselineGets()).toBeGreaterThan(0));
    const baselineBefore = baselineGets();
    const longevityGets = () =>
      vi
        .mocked(fetch)
        .mock.calls.filter(
          ([r]) =>
            r instanceof Request && r.method === "GET" && r.url.includes("/withdrawal/longevity"),
        ).length;
    await waitFor(() => expect(longevityGets()).toBeGreaterThan(0));
    const longevityBefore = longevityGets();
    const planGets = () =>
      vi
        .mocked(fetch)
        .mock.calls.filter(
          ([r]) => r instanceof Request && r.method === "GET" && r.url.endsWith("/withdrawal/plan"),
        ).length;
    const before = planGets();

    fireEvent.change(within(sheet).getByLabelText("Date"), { target: { value: "2026-11-20" } });
    fireEvent.change(within(sheet).getByLabelText("Price per share"), {
      target: { value: "98,10" },
    });
    fireEvent.change(within(sheet).getByLabelText("Fees"), { target: { value: "2" } });
    fireEvent.click(within(sheet).getByRole("button", { name: "Record sale" }));

    expect(await screen.findByText("Sale recorded. Plan updated.")).toBeVisible();
    expect(sent).toEqual([
      { symbol_id: "sym-1", trade_date: "2026-11-20", quantity: "20", price: "98.10", fees: "2" },
    ]);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(planGets()).toBeGreaterThan(before));
    await waitFor(() => expect(baselineGets()).toBeGreaterThan(baselineBefore));
    await waitFor(() => expect(longevityGets()).toBeGreaterThan(longevityBefore));
  });

  describe("snapshot polling after a sale", () => {
    const POLL_MS = 1000;
    const MAX_MS = 10_000;
    const snapshotGets = () =>
      vi
        .mocked(fetch)
        .mock.calls.filter(
          ([r]) =>
            r instanceof Request &&
            r.method === "GET" &&
            r.url.includes("/withdrawal/lifetime-snapshots"),
        ).length;

    async function sell(outcomes: Outcomes) {
      stubApi(plan(), [], [], () => json(recorded({ plan_pending: true }), 201), [], [], outcomes);
      const rendered = renderPlan();
      fireEvent.click(
        (await screen.findAllByRole("button", { name: "Record sale of Example S&P 500" }))[0],
      );
      const sheet = await screen.findByRole("dialog");
      await waitFor(() =>
        expect(within(sheet).getByRole("combobox", { name: "Symbol" })).toHaveTextContent(
          "Example S&P 500",
        ),
      );
      vi.useFakeTimers({ shouldAdvanceTime: true });
      fireEvent.change(within(sheet).getByLabelText("Date"), { target: { value: "2026-11-20" } });
      fireEvent.click(within(sheet).getByRole("button", { name: "Record sale" }));
      await screen.findByText("Sale recorded. The plan will update shortly.");
      await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
      return rendered;
    }

    afterEach(() => vi.useRealTimers());

    it("polls about once a second and stops once a newer snapshot appears", async () => {
      const outcomes: Outcomes = { snapshots: [snapshot(2025, "30.5", "21.0")] };
      await sell(outcomes);
      await vi.advanceTimersByTimeAsync(POLL_MS * 2 + 100);
      const whileWaiting = snapshotGets();

      outcomes.snapshots = [snapshot(2026, "31.0", "22.0"), snapshot(2025, "30.5", "21.0")];
      await vi.advanceTimersByTimeAsync(POLL_MS + 100);
      const afterFound = snapshotGets();
      expect(afterFound).toBeGreaterThan(whileWaiting);

      await vi.advanceTimersByTimeAsync(MAX_MS);
      expect(snapshotGets()).toBe(afterFound);
    });

    it("gives up after 10 seconds without a new snapshot", async () => {
      await sell({ snapshots: [snapshot(2025, "30.5", "21.0")] });
      await vi.advanceTimersByTimeAsync(MAX_MS + 100);
      const atGiveUp = snapshotGets();
      await vi.advanceTimersByTimeAsync(MAX_MS);
      expect(snapshotGets()).toBe(atGiveUp);
    });

    it("stops polling when the page unmounts", async () => {
      const rendered = await sell({ snapshots: [snapshot(2025, "30.5", "21.0")] });
      await vi.advanceTimersByTimeAsync(POLL_MS * 2 + 100);
      rendered.unmount();
      await vi.advanceTimersByTimeAsync(100);
      const atUnmount = snapshotGets();
      await vi.advanceTimersByTimeAsync(MAX_MS);
      expect(snapshotGets()).toBe(atUnmount);
    });
  });

  it("says the plan will update shortly when it is pending", async () => {
    stubApi(plan(), [], [], () => json(recorded({ plan_pending: true }), 201));
    const sheet = await openSheet();

    fireEvent.change(within(sheet).getByLabelText("Date"), { target: { value: "2026-11-20" } });
    fireEvent.click(within(sheet).getByRole("button", { name: "Record sale" }));

    expect(await screen.findByText("Sale recorded. The plan will update shortly.")).toBeVisible();
  });

  it("toasts what was saved, with a link to the wallet and a way to dismiss it", async () => {
    stubApi(plan(), [], [], () => json(recorded(), 201));
    const sheet = await openSheet();

    fireEvent.click(within(sheet).getByRole("button", { name: "Record sale" }));

    const title = await screen.findByText("Sale recorded. Plan updated.");
    const toast = title.closest("[data-sonner-toast]") as HTMLElement;
    expect(flat(toast)).toContain(
      "20 × Example S&P 500 added to your wallet as a sell transaction.",
    );
    expect(within(toast).getByRole("link", { name: "View in wallet" })).toHaveAttribute(
      "href",
      "/wallet",
    );
    fireEvent.click(within(toast).getByRole("button", { name: "Close" }));
    await waitFor(() => expect(screen.queryByText("Sale recorded. Plan updated.")).toBeNull());
  });

  it("shows no inline status line on the page after a sale", async () => {
    stubApi(plan(), [], [], () => json(recorded(), 201));
    const sheet = await openSheet();

    fireEvent.click(within(sheet).getByRole("button", { name: "Record sale" }));
    await screen.findByText("Sale recorded. Plan updated.");

    expect(document.querySelector("main p[role='status']")).toBeNull();
  });

  it("shows the oversell sentence in the sheet and keeps it open", async () => {
    stubApi(plan(), [], [], () =>
      json(
        {
          type: "negative-holding",
          title: "Negative holding",
          status: 422,
          detail: "x",
          held: "40.000000",
          requested: "55.000000",
          trade_date: "2026-11-20",
        },
        422,
      ),
    );
    const sheet = await openSheet();

    fireEvent.click(within(sheet).getByRole("button", { name: "Record sale" }));

    await waitFor(() =>
      expect(within(sheet).getByLabelText("Shares")).toHaveAccessibleDescription(
        "You hold 40 shares; you can't sell 55.",
      ),
    );
    expect(within(sheet).getByLabelText("Shares")).toBeInvalid();
    expect(screen.queryByText("Sale recorded. Plan updated.")).toBeNull();
  });
});

describe("Plan outcomes", () => {
  it("heads the baseline and longevity cards with Plan outcomes and its question", async () => {
    stubApi(plan(), [], [], undefined, [baselineYear()]);
    renderPlan();

    const heading = await screen.findByRole("heading", { level: 2, name: "Plan outcomes" });
    expect(heading.nextElementSibling).toHaveTextContent(
      "Is the approach working, and how long will the money last?",
    );
    const baseline = await screen.findByRole("region", { name: "Baseline comparison" });
    const longevityCard = await screen.findByRole("region", { name: "Longevity" });
    expect(
      heading.compareDocumentPosition(baseline) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      baseline.compareDocumentPosition(longevityCard) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(await within(baseline).findByTestId("baseline-chart")).toHaveAttribute(
      "data-years",
      "2025",
    );
    expect(await within(longevityCard).findByTestId("longevity-result")).toBeVisible();
  });

  it("shows the empty baseline beside the longevity card when nothing was sold yet", async () => {
    stubApi(plan());
    renderPlan();

    const baseline = await screen.findByRole("region", { name: "Baseline comparison" });
    expect(await within(baseline).findByText("No sales yet")).toBeVisible();
    expect(await screen.findByTestId("longevity-result")).toBeVisible();
  });
});

describe("No yearly target", () => {
  it("shows the designed empty state and nothing else below the header", async () => {
    stubApi({ status: "no-target", year: 2026 });
    renderPlan();

    expect(
      await screen.findByRole("heading", {
        level: 2,
        name: "Set a yearly withdrawal target to get a plan",
      }),
    ).toBeVisible();
    expect(
      screen.getByText(
        "The plan spreads your yearly target over the months left in the year, scales each month by valuation and suggests which ETFs to sell, how many shares and at what limit price.",
      ),
    ).toBeVisible();
    expect(screen.getByRole("link", { name: "Set yearly target" })).toHaveAttribute(
      "href",
      "/settings?section=withdrawal",
    );
    expect(
      screen.getByText("Opens Settings › Withdrawal. You can change the target any time."),
    ).toBeVisible();
    expect(screen.queryByRole("heading", { name: "Plan outcomes" })).toBeNull();
    expect(screen.queryByRole("region", { name: "Baseline comparison" })).toBeNull();
    expect(screen.queryByRole("region", { name: "Longevity" })).toBeNull();
    expect(screen.queryByText(/not investment advice/i)).toBeNull();
  });
});
