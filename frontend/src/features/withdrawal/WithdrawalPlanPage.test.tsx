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
  default: ({ snapshots }: { snapshots: { year: number }[] }) => (
    <div data-testid="longevity-chart" data-years={snapshots.map((x) => x.year).join(",")} />
  ),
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

    expect(within(sheet).getByRole("radio", { name: "Sell" })).toBeDisabled();
    expect(within(sheet).getByRole("radio", { name: "Sell" })).toHaveAttribute(
      "aria-checked",
      "true",
    );
    expect(within(sheet).getByRole("combobox", { name: "Symbol" })).toHaveTextContent(
      "Example S&P 500 · XS0000FAKE01",
    );
    expect(within(sheet).getByLabelText("Quantity")).toHaveValue("20");
    expect(within(sheet).getByLabelText("Price")).toHaveValue("98,4000");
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
            r instanceof Request &&
            r.method === "GET" &&
            (r.url.includes("/withdrawal/longevity") ||
              r.url.includes("/withdrawal/lifetime-snapshots")),
        ).length;
    await waitFor(() => expect(longevityGets()).toBeGreaterThan(1));
    const longevityBefore = longevityGets();
    const planGets = () =>
      vi
        .mocked(fetch)
        .mock.calls.filter(
          ([r]) => r instanceof Request && r.method === "GET" && r.url.endsWith("/withdrawal/plan"),
        ).length;
    const before = planGets();

    fireEvent.change(within(sheet).getByLabelText("Date"), { target: { value: "2026-11-20" } });
    fireEvent.change(within(sheet).getByLabelText("Price"), { target: { value: "98,10" } });
    fireEvent.change(within(sheet).getByLabelText("Fees"), { target: { value: "2" } });
    fireEvent.click(within(sheet).getByRole("button", { name: "Record sale" }));

    expect(await screen.findByRole("status")).toHaveTextContent("Sale recorded. Plan updated.");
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
      await waitFor(() => expect(snapshotGets()).toBeGreaterThan(0));
      vi.useFakeTimers({ shouldAdvanceTime: true });
      fireEvent.change(within(sheet).getByLabelText("Date"), { target: { value: "2026-11-20" } });
      fireEvent.click(within(sheet).getByRole("button", { name: "Record sale" }));
      await screen.findByRole("status");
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

    expect(await screen.findByRole("status")).toHaveTextContent(
      "Sale recorded. The plan will update shortly.",
    );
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
      expect(within(sheet).getByLabelText("Quantity")).toHaveAccessibleDescription(
        "You hold 40 shares; you can't sell 55.",
      ),
    );
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("clears the status message when the next sale is opened", async () => {
    stubApi(plan(), [], [], () => json(recorded(), 201));
    const sheet = await openSheet();
    fireEvent.click(within(sheet).getByRole("button", { name: "Record sale" }));
    expect(await screen.findByRole("status")).toBeVisible();

    fireEvent.click(
      (await screen.findAllByRole("button", { name: "Record sale of Example S&P 500" }))[0],
    );

    expect(screen.queryByRole("status")).toBeNull();
  });

  describe("longevity panel", () => {
    const panelOf = () => screen.findByRole("region", { name: /portfolio longevity/i });
    const flat = (el: HTMLElement) => (el.textContent ?? "").replaceAll("\u00a0", " ");

    it("says how long the portfolio lasts at the target, with the assumptions and the notice", async () => {
      stubApi(plan(), [], [], undefined, [], [], { longevity: () => longevity() });
      renderPlan();

      const panel = await panelOf();
      const result = await within(panel).findByTestId("longevity-result");
      expect(flat(result)).toBe(
        "At € 24.000,00 a year, the portfolio is projected to last about 30,5 years (median), 21,0 years (pessimistic, 10th percentile).",
      );
      const assumptions = within(panel).getByTestId("longevity-assumptions");
      expect(flat(assumptions)).toBe(
        "10.000 simulated paths over the Max period of price history, from 14 mrt 2005 to 25 nov 2026, with a 50-year horizon. Annual drift 6,12%, volatility 15,34%.",
      );
      expect(within(panel).getByText(/not investment advice/i)).toBeVisible();
      expect(within(panel).queryByText(/totals cover compared ETFs only/i)).toBeNull();
    });

    it("shows 50+ years for a result beyond the horizon", async () => {
      stubApi(plan(), [], [], undefined, [], [], {
        longevity: () =>
          longevity({
            median: lifetime("50.0", { beyond_horizon: true }),
            pessimistic: lifetime("42.5"),
          }),
      });
      renderPlan();

      const result = await within(await panelOf()).findByTestId("longevity-result");
      expect(flat(result)).toBe(
        "At € 24.000,00 a year, the portfolio is projected to last about 50+ years (median), 42,5 years (pessimistic, 10th percentile).",
      );
    });

    it("rounds a horizon that is not whole years down, never printing 50.5+", async () => {
      stubApi(plan(), [], [], undefined, [], [], {
        longevity: () =>
          longevity({
            horizon_months: 606,
            median: lifetime("50.5", { beyond_horizon: true }),
            pessimistic: lifetime("42.5"),
          }),
      });
      renderPlan();

      const panel = await panelOf();
      const result = await within(panel).findByTestId("longevity-result");
      expect(flat(result)).toContain("about 50+ years (median)");
      expect(flat(within(panel).getByTestId("longevity-assumptions"))).toContain(
        "with a 50-year horizon.",
      );
    });

    it("asks for a target when none is set", async () => {
      stubApi(plan(), [], [], undefined, [], [], {
        longevity: () =>
          longevity({
            status: "no-target",
            target: null,
            median: null,
            pessimistic: null,
            history_start: null,
            last_price_date: null,
            drift_annual: null,
            volatility_annual: null,
          }),
      });
      renderPlan();

      const panel = await panelOf();
      expect(await within(panel).findByRole("link", { name: "Set a yearly target" })).toBeVisible();
      expect(flat(panel)).toContain("Set a yearly target to see how long the portfolio lasts.");
      expect(within(panel).queryByTestId("longevity-result")).toBeNull();
      expect(within(panel).getByText(/not investment advice/i)).toBeVisible();
    });

    it("says when there is not enough price history", async () => {
      stubApi(plan(), [], [], undefined, [], [], {
        longevity: () =>
          longevity({
            status: "no-history",
            median: null,
            pessimistic: null,
            history_start: null,
            last_price_date: null,
            drift_annual: null,
            volatility_annual: null,
          }),
      });
      renderPlan();

      const panel = await panelOf();
      expect(await within(panel).findByText(/not enough price history/i)).toBeVisible();
      expect(within(panel).queryByTestId("longevity-result")).toBeNull();
    });

    it("shows 0,0 years without assumptions when nothing is held", async () => {
      stubApi(plan(), [], [], undefined, [], [], {
        longevity: () =>
          longevity({
            median: lifetime("0.0"),
            pessimistic: lifetime("0.0"),
            history_start: null,
            last_price_date: null,
            drift_annual: null,
            volatility_annual: null,
          }),
      });
      renderPlan();

      const panel = await panelOf();
      const result = await within(panel).findByTestId("longevity-result");
      expect(flat(result)).toContain("last about 0,0 years (median), 0,0 years (pessimistic");
      expect(within(panel).queryByTestId("longevity-assumptions")).toBeNull();
    });

    it("tries a what-if target through the query only, and clears it again", async () => {
      const targets: (string | null)[] = [];
      stubApi(plan(), [], [], undefined, [], [], {
        longevity: (target) => {
          targets.push(target);
          return target === null
            ? longevity()
            : longevity({
                target: "30000.00",
                what_if: true,
                median: lifetime("22.0"),
                pessimistic: lifetime("15.5"),
              });
        },
      });
      renderPlan();

      const panel = await panelOf();
      await within(panel).findByTestId("longevity-result");
      fireEvent.change(within(panel).getByLabelText(/what-if yearly target/i), {
        target: { value: "30000" },
      });
      fireEvent.click(within(panel).getByRole("button", { name: "Try target" }));

      await waitFor(() =>
        expect(flat(within(panel).getByTestId("longevity-result"))).toContain(
          "At € 30.000,00 a year, the portfolio is projected to last about 22,0 years (median), 15,5 years",
        ),
      );
      expect(targets).toEqual([null, "30000"]);
      expect(within(panel).getByText(/what-if, not saved/i)).toBeVisible();
      const writes = vi
        .mocked(fetch)
        .mock.calls.filter(([r]) => r instanceof Request && r.method !== "GET");
      expect(writes).toEqual([]);

      fireEvent.click(within(panel).getByRole("button", { name: "Use saved target" }));
      await waitFor(() =>
        expect(flat(within(panel).getByTestId("longevity-result"))).toContain("€ 24.000,00"),
      );
      expect(within(panel).queryByText(/what-if, not saved/i)).toBeNull();
    });

    it("accepts a decimal comma and refuses text without asking the API", async () => {
      const targets: (string | null)[] = [];
      stubApi(plan(), [], [], undefined, [], [], {
        longevity: (target) => {
          targets.push(target);
          return longevity();
        },
      });
      renderPlan();

      const panel = await panelOf();
      await within(panel).findByTestId("longevity-result");
      const field = within(panel).getByLabelText(/what-if yearly target/i);
      fireEvent.change(field, { target: { value: "abc" } });
      fireEvent.click(within(panel).getByRole("button", { name: "Try target" }));
      expect(await within(panel).findByRole("alert")).toHaveTextContent(/valid amount/i);
      expect(targets).toEqual([null]);

      fireEvent.change(field, { target: { value: "30000,50" } });
      fireEvent.click(within(panel).getByRole("button", { name: "Try target" }));
      await waitFor(() => expect(targets).toEqual([null, "30000.50"]));
    });

    it.each([
      ["30.000", "30000"],
      ["1.234,56", "1234.56"],
      ["12,5", "12.5"],
    ])("reads %s as %s the Dutch way", async (typed, expected) => {
      const targets: (string | null)[] = [];
      stubApi(plan(), [], [], undefined, [], [], {
        longevity: (target) => {
          targets.push(target);
          return longevity();
        },
      });
      renderPlan();

      const panel = await panelOf();
      await within(panel).findByTestId("longevity-result");
      fireEvent.change(within(panel).getByLabelText(/what-if yearly target/i), {
        target: { value: typed },
      });
      fireEvent.click(within(panel).getByRole("button", { name: "Try target" }));
      await waitFor(() => expect(targets).toEqual([null, expected]));
    });

    it("links the invalid amount message to the field", async () => {
      stubApi(plan());
      renderPlan();

      const panel = await panelOf();
      await within(panel).findByTestId("longevity-result");
      const field = within(panel).getByLabelText(/what-if yearly target/i);
      expect(field).not.toHaveAttribute("aria-invalid", "true");
      fireEvent.change(field, { target: { value: "abc" } });
      fireEvent.click(within(panel).getByRole("button", { name: "Try target" }));
      const alert = await within(panel).findByRole("alert");
      expect(field).toHaveAttribute("aria-invalid", "true");
      expect(field).toHaveAttribute("aria-describedby", alert.id);
    });

    it("says it could not load the yearly snapshots", async () => {
      stubApi(plan(), [], [], undefined, [], [], { snapshotsFail: true });
      renderPlan();

      expect(
        await within(await panelOf()).findByText(/could not load the yearly snapshots/i),
      ).toBeVisible();
    });

    it("loads earlier years on request", async () => {
      stubApi(plan(), [], [], undefined, [], [], {
        snapshots: [snapshot(2026, "30.5", "21.0")],
        snapshotsOlder: [snapshot(2025, "28.0", "19.0")],
      });
      renderPlan();

      const panel = await panelOf();
      const chart = await within(panel).findByTestId("longevity-chart");
      expect(chart).toHaveAttribute("data-years", "2026");
      fireEvent.click(within(panel).getByRole("button", { name: "Earlier years" }));
      await waitFor(() =>
        expect(within(panel).getByTestId("longevity-chart")).toHaveAttribute(
          "data-years",
          "2026,2025",
        ),
      );
      expect(within(panel).queryByRole("button", { name: "Earlier years" })).toBeNull();
    });

    it("lists the yearly snapshots in a table, with a chart and a table switch", async () => {
      stubApi(plan(), [], [], undefined, [], [], {
        snapshots: [snapshot(2026, "30.5", "21.0"), snapshot(2025, "50.0", "18.0", "20000.00")],
      });
      renderPlan();

      const panel = await panelOf();
      expect(await within(panel).findByTestId("longevity-chart")).toHaveAttribute(
        "data-years",
        "2026,2025",
      );
      fireEvent.click(within(panel).getByRole("button", { name: "Show as table" }));
      const table = await within(panel).findByRole("table", { name: /lifetime by year/i });
      const rows = within(table).getAllByRole("row");
      const cells = (row: HTMLElement) =>
        within(row)
          .getAllByRole("cell")
          .map((c) => flat(c));
      expect(
        within(rows[0])
          .getAllByRole("columnheader")
          .map((h) => h.textContent),
      ).toEqual(["Year", "Target", "Median", "Pessimistic"]);
      expect(within(rows[1]).getByRole("rowheader")).toHaveTextContent("2026");
      expect(cells(rows[1])).toEqual(["€ 24.000,00", "30,5 years", "21,0 years"]);
      expect(within(rows[2]).getByRole("rowheader")).toHaveTextContent("2025");
      expect(cells(rows[2])).toEqual(["€ 20.000,00", "50,0 years", "18,0 years"]);
    });

    it("marks a snapshot beyond the horizon as 50+ years", async () => {
      const beyond = snapshot(2026, "50.0", "30.0");
      beyond.median.beyond_horizon = true;
      stubApi(plan(), [], [], undefined, [], [], { snapshots: [beyond] });
      renderPlan();

      const panel = await panelOf();
      fireEvent.click(await within(panel).findByRole("button", { name: "Show as table" }));
      const table = await within(panel).findByRole("table", { name: /lifetime by year/i });
      expect(flat(within(table).getAllByRole("row")[1])).toContain("50+ years");
    });

    it("says there are no snapshots yet when none are stored", async () => {
      stubApi(plan(), [], [], undefined, [], [], { snapshots: [] });
      renderPlan();

      const panel = await panelOf();
      expect(await within(panel).findByText(/no yearly snapshots yet/i)).toBeVisible();
      expect(within(panel).queryByRole("button", { name: /show as/i })).toBeNull();
      expect(within(panel).queryByTestId("longevity-chart")).toBeNull();
    });

    it("says it could not load the longevity", async () => {
      stubApi(plan(), [], [], undefined, [], [], {
        longevity: () => {
          throw new Error("boom");
        },
      });
      renderPlan();

      expect(await within(await panelOf()).findByRole("alert")).toHaveTextContent(
        /could not load the longevity projection/i,
      );
    });
  });

  describe("baseline panel", () => {
    it("shows each year per symbol: actual vs baseline, the difference and the totals", async () => {
      stubApi(plan(), [], [], undefined, [baselineYear()]);
      renderPlan();

      const panel = await screen.findByRole("region", { name: /baseline comparison/i });
      const year = await within(panel).findByRole("table", { name: /baseline 2025/i });
      const row = (await within(year).findByText("Example S&P 500")).closest("tr")!;
      expect(within(row).getByText("€ 98,50")).toBeVisible();
      expect(within(row).getByText("€ 96,00")).toBeVisible();
      expect(within(row).getByText("€ 3.940,00")).toBeVisible();
      expect(within(row).getByText("€ 3.840,00")).toBeVisible();
      expect(within(row).getByText("+€ 100,00")).toBeVisible();
      expect(within(row).getByText("+2,6%")).toBeVisible();
      const totals = within(year).getByRole("row", { name: /total/i });
      expect(within(totals).getByText("€ 3.940,00")).toBeVisible();
      expect(within(totals).getByText("+€ 100,00")).toBeVisible();
      expect(await within(panel).findByTestId("baseline-chart")).toHaveAttribute(
        "data-years",
        "2025",
      );
      expect(within(panel).getByText(/not investment advice/i)).toBeVisible();
    });

    it("marks a partial current year and flags months without a close", async () => {
      stubApi(plan(), [], [], undefined, [
        baselineYear({
          year: 2026,
          first_month: 3,
          last_month: 11,
          symbols: [
            baselineSymbol({
              missing_months: [
                { month: 6, reason: "no-close" },
                { month: 11, reason: "not-yet" },
              ],
            }),
            baselineSymbol({
              symbol_id: "sym-2",
              status: "no-closes",
              baseline_average_price: null,
              baseline_proceeds: null,
              difference: null,
              difference_percent: null,
              actual_proceeds: "500.00",
            }),
          ],
        }),
      ]);
      renderPlan();

      const panel = await screen.findByRole("region", { name: /baseline comparison/i });
      expect(await within(panel).findByText(/Mar to Nov 2026/)).toBeVisible();
      expect(within(panel).getByText(/so far/i)).toBeVisible();
      expect(within(panel).getByText(/Jun: no close stored/)).toBeVisible();
      expect(within(panel).getByText(/Nov: first trading day not reached yet/)).toBeVisible();
      const bond = (await within(panel).findByText("Example Bond ETF")).closest("tr")!;
      expect(within(bond).getByText("€ 500,00")).toBeVisible();
      expect(within(bond).getByText(/no closes/i)).toBeVisible();
      const cells = within(bond)
        .getAllByRole("cell")
        .map((c) => c.textContent?.replace(/\u00a0/g, " "));
      expect(cells).toEqual(["€ 98,50", "—", "€ 500,00", "—", "—", "—"]);
    });

    it("labels the totals as covering compared ETFs only when one has no closes", async () => {
      stubApi(plan(), [], [], undefined, [
        baselineYear({
          symbols: [
            baselineSymbol(),
            baselineSymbol({
              symbol_id: "sym-2",
              status: "no-closes",
              baseline_average_price: null,
              baseline_proceeds: null,
              difference: null,
              difference_percent: null,
              actual_proceeds: "500.00",
            }),
          ],
        }),
      ]);
      renderPlan();

      const panel = await screen.findByRole("region", { name: /baseline comparison/i });
      expect(await within(panel).findByText(/totals cover compared ETFs only/i)).toBeVisible();
    });

    it("says there are no sales yet when no year has sales", async () => {
      stubApi(plan());
      renderPlan();

      const panel = await screen.findByRole("region", { name: /baseline comparison/i });
      expect(await within(panel).findByText(/no sales yet/i)).toBeVisible();
      expect(within(panel).queryByTestId("baseline-chart")).toBeNull();
      expect(within(panel).getByText(/not investment advice/i)).toBeVisible();
    });

    it("says the current year has no sales yet when only earlier years do", async () => {
      stubApi(plan(), [], [], undefined, [baselineYear()]);
      renderPlan();

      const panel = await screen.findByRole("region", { name: /baseline comparison/i });
      expect(await within(panel).findByText(/2026: no sales yet/i)).toBeVisible();
      const table = await within(panel).findByRole("table", { name: /baseline 2025/i });
      expect(table).toBeVisible();
      expect(table.querySelector("caption")).toHaveTextContent("Baseline 2025");
      expect(table).not.toHaveAttribute("aria-label");
    });

    it("shows the problem's detail when a Symbol is not quoted in EUR", async () => {
      stubApi(plan(), [], [], undefined, [], [], {
        baselineProblem: {
          type: "currency-not-supported",
          title: "Unprocessable Entity",
          status: 422,
          detail: "EXUS is quoted in USD; the app handles EUR only.",
        },
      });
      renderPlan();

      const panel = await screen.findByRole("region", { name: /baseline comparison/i });
      expect(await within(panel).findByRole("alert")).toHaveTextContent(
        "EXUS is quoted in USD; the app handles EUR only.",
      );
    });

    it("shows the panel when no yearly target is set", async () => {
      stubApi({ status: "no-target", year: 2026 }, [], [], undefined, [baselineYear()]);
      renderPlan();

      const panel = await screen.findByRole("region", { name: /baseline comparison/i });
      expect(await within(panel).findByRole("table", { name: /baseline 2025/i })).toBeVisible();
    });

    it("offers the chart as a table and loads earlier years", async () => {
      stubApi(plan(), [], [], undefined, [baselineYear({ year: 2026 })], [baselineYear()]);
      renderPlan();

      const panel = await screen.findByRole("region", { name: /baseline comparison/i });
      expect(await within(panel).findByTestId("baseline-chart")).toBeInTheDocument();
      fireEvent.click(within(panel).getByRole("button", { name: /show as table/i }));
      expect(within(panel).queryByTestId("baseline-chart")).toBeNull();
      const summary = within(panel).getByRole("table", { name: /baseline by year/i });
      expect(summary.querySelector("caption")).toHaveTextContent("Baseline by year");
      expect(summary).not.toHaveAttribute("aria-label");
      expect(within(summary).getByText("2026")).toBeVisible();
      fireEvent.click(within(panel).getByRole("button", { name: /show as chart/i }));
      expect(await within(panel).findByTestId("baseline-chart")).toBeInTheDocument();

      fireEvent.click(within(panel).getByRole("button", { name: /earlier years/i }));
      expect(await within(panel).findByRole("table", { name: /baseline 2025/i })).toBeVisible();
    });
  });
});
