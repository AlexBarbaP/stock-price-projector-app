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

const sale = { symbol_id: "sym-1", shares: "20", limit_price: "98.4000", amount: "1968.00" };

function plan(over: Record<string, unknown> = {}) {
  const months = Array.from({ length: 12 }, (_, i) => {
    const m = i + 1;
    if (m < 11) return month(m, { kind: "past", withdrawn: "1200.00", amount: null });
    if (m === 11)
      return month(m, {
        kind: "current",
        sales: [sale],
        skipped: [{ symbol_id: "sym-2", reason: "underpriced" }],
      });
    if (m === 12) return month(m, { nothing_to_sell: "scaled-to-zero" });
    return month(m);
  });
  return {
    status: "ok",
    year: 2026,
    snapshot_id: "snap-1",
    plan_month: "2026-11",
    trigger: "first-view",
    created_at: "2026-11-21T10:00:00Z",
    portfolio_score: 40,
    portfolio_label: "overpriced",
    multiplier: "1.50",
    summary: {
      target: "24000.00",
      withdrawn_so_far: "14200.00",
      projected_year_end: "22900.00",
      shortfall: "1100.00",
      progress: "0.5917",
    },
    months,
    ...over,
  };
}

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

describe("Withdrawal plan screen", () => {
  it("shows the summary, the label with its multiplier, the sales and skipped ETFs", async () => {
    stubApi(plan());
    renderPlan();

    expect(await screen.findByRole("heading", { level: 1, name: "Withdrawal plan" })).toBeVisible();
    const summary = await screen.findByRole("region", { name: /progress/i });
    expect(within(summary).getByText(/€ 14\.200,00 of € 24\.000,00 \(2026\)/)).toBeVisible();
    expect(within(summary).getByText("€ 22.900,00")).toBeVisible();
    expect(within(summary).getByText(/soft target/i)).toBeVisible();
    expect(within(summary).getByText("€ 1.100,00")).toBeVisible();
    expect(within(summary).getByRole("progressbar", { name: /progress towards/i })).toHaveAttribute(
      "value",
      "0.5917",
    );

    const table = await screen.findByRole("table", { name: /monthly plan/i });
    const current = within(table).getByRole("row", { name: /nov/i });
    expect(current).toHaveAttribute("aria-current", "date");
    expect(within(current).getByText("Overpriced")).toBeVisible();
    expect(within(current).getByText("× 1,50")).toBeVisible();
    expect(within(current).getByText("€ 2.000,00")).toBeVisible();
    expect(within(current).getByText("Withdrawn € 0,00, still to sell € 2.000,00")).toBeVisible();
    expect(await within(current).findByText("Example S&P 500")).toBeVisible();
    expect(within(current).getByText(/20 shares/)).toBeVisible();
    expect(within(current).getByText(/limit € 98,40 \(≈ € 1\.968,00\)/)).toBeVisible();
    expect(within(current).getByText("Example Bond ETF")).toBeVisible();
    expect(within(current).getByText("Skipped: underpriced")).toBeVisible();

    const past = within(table).getByRole("row", { name: /jan/i });
    expect(within(past).getByText("€ 1.200,00")).toBeVisible();
  });

  it("explains a month with nothing to sell in words", async () => {
    stubApi(plan());
    renderPlan();

    const table = await screen.findByRole("table", { name: /monthly plan/i });
    const dec = within(table).getByRole("row", { name: /dec/i });
    expect(within(dec).getByText(/nothing to sell this month/i)).toBeVisible();
    expect(within(dec).getByText(/multiplier is 0/i)).toBeVisible();
  });

  it.each([
    ["no-valuation", /no valuation/i],
    ["target-reached", /target is already reached/i],
    ["portfolio-underpriced", /underpriced/i],
    ["scaled-to-zero", /multiplier is 0/i],
    ["month-covered", /already cover its amount/i],
    ["no-eligible-etf", /no ETF/i],
    ["below-one-share", /less than one share/i],
  ])("has a sentence for the reason %s", async (reason, sentence) => {
    stubApi(
      plan({
        months: [month(11, { kind: "current", nothing_to_sell: reason, amount: "0.00" })],
      }),
    );
    renderPlan();
    const table = await screen.findByRole("table", { name: /monthly plan/i });
    expect(within(table).getByText(sentence)).toBeVisible();
  });

  it("shows the no-target empty state with a link to Settings", async () => {
    stubApi({ status: "no-target", year: 2026 });
    renderPlan();

    expect(await screen.findByText(/set a yearly withdrawal target/i)).toBeVisible();
    const link = screen.getByRole("link", { name: "Set a target in Settings" });
    expect(link).toHaveAttribute("href", "/settings?section=withdrawal");
    expect(screen.queryByRole("table", { name: /monthly plan/i })).toBeNull();
    expect(screen.getAllByText(/not investment advice/i).length).toBeGreaterThan(0);
  });

  it("lists the plan history with what triggered each entry", async () => {
    stubApi(plan(), [
      historyItem(),
      historyItem({
        snapshot_id: "h-2",
        created_at: "2026-11-01T08:00:00Z",
        trigger: "target-changed",
      }),
    ]);
    renderPlan();

    const history = await screen.findByRole("region", { name: /plan history/i });
    const items = await within(history).findAllByRole("listitem");
    expect(items).toHaveLength(2);
    expect(items[0]).toHaveTextContent("20 nov 2026");
    expect(items[0]).toHaveTextContent("Sale recorded");
    expect(items[0]).toHaveTextContent("target € 24.000,00");
    expect(items[0]).toHaveTextContent("€ 22.900,00");
    expect(items[0]).toHaveTextContent("× 0,75");
    expect(items[1]).toHaveTextContent("Target changed");
  });

  it("loads older history entries on request", async () => {
    stubApi(plan(), [historyItem()], [historyItem({ snapshot_id: "h-9", trigger: "first-view" })]);
    renderPlan();

    const history = await screen.findByRole("region", { name: /plan history/i });
    expect(await within(history).findAllByRole("listitem")).toHaveLength(1);
    fireEvent.click(within(history).getByRole("button", { name: "Load more" }));
    await waitFor(() => expect(within(history).getAllByRole("listitem")).toHaveLength(2));
    expect(within(history).getByText(/Plan calculated/)).toBeVisible();
    expect(within(history).queryByRole("button", { name: "Load more" })).toBeNull();
  });

  it("always shows the advice notice", async () => {
    stubApi(plan());
    renderPlan();
    expect(await screen.findByText(/not investment advice/i)).toBeVisible();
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
    const button = await screen.findByRole("button", { name: "Record sale of Example S&P 500" });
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
        await screen.findByRole("button", { name: "Record sale of Example S&P 500" }),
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

    fireEvent.click(await screen.findByRole("button", { name: "Record sale of Example S&P 500" }));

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
