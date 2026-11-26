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

function stubApi(
  body: unknown,
  history: unknown[] = [],
  older: unknown[] = [],
  onSale?: (request: Request) => Response | Promise<Response>,
  baseline: unknown[] = [],
  baselineOlder: unknown[] = [],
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
        const cursor = new URL(request.url).searchParams.get("cursor");
        if (cursor === "2026") return json({ items: baselineOlder, next_cursor: null });
        return json({ items: baseline, next_cursor: baselineOlder.length ? "2026" : null });
      }
      if (key === "GET /api/v1/withdrawal/plan/history") {
        const cursor = new URL(request.url).searchParams.get("cursor");
        if (cursor === "c2") return json({ items: older, next_cursor: null });
        return json({ items: history, next_cursor: older.length ? "c2" : null });
      }
      if (key === "GET /api/v1/symbols")
        return json({
          items: [
            { id: "sym-1", ticker: "EXSP", name: "Example S&P 500" },
            { id: "sym-2", ticker: "EXBD", name: "Example Bond ETF" },
          ],
          next_cursor: null,
        });
      throw new Error(`unexpected request ${key}`);
    }),
  );
}

function renderPlan() {
  const router = createAppRouter(createMemoryHistory({ initialEntries: ["/withdrawal-plan"] }));
  render(<App router={router} />);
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
    expect(within(current).getByText("×1,5")).toBeVisible();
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
    expect(items[0]).toHaveTextContent("×0,75");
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
    await within(sheet).findByRole("option", { name: "Example S&P 500" });
    return sheet;
  }

  it("opens a sell sheet prefilled from the suggestion", async () => {
    stubApi(plan());
    const sheet = await openSheet();

    expect(within(sheet).getByLabelText("Type")).toBeDisabled();
    expect(within(sheet).getByLabelText("Type")).toHaveValue("sell");
    expect(within(sheet).getByLabelText("Symbol")).toHaveValue("sym-1");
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
    fireEvent.click(within(sheet).getByRole("button", { name: "Save" }));

    expect(await screen.findByRole("status")).toHaveTextContent("Sale recorded. Plan updated.");
    expect(sent).toEqual([
      { symbol_id: "sym-1", trade_date: "2026-11-20", quantity: "20", price: "98.10", fees: "2" },
    ]);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(planGets()).toBeGreaterThan(before));
    await waitFor(() => expect(baselineGets()).toBeGreaterThan(baselineBefore));
  });

  it("says the plan will update shortly when it is pending", async () => {
    stubApi(plan(), [], [], () => json(recorded({ plan_pending: true }), 201));
    const sheet = await openSheet();

    fireEvent.change(within(sheet).getByLabelText("Date"), { target: { value: "2026-11-20" } });
    fireEvent.click(within(sheet).getByRole("button", { name: "Save" }));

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

    fireEvent.click(within(sheet).getByRole("button", { name: "Save" }));

    expect(await within(sheet).findByRole("alert")).toHaveTextContent(
      "You hold 40 shares on 20 nov 2026; you can't sell 55.",
    );
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("clears the status message when the next sale is opened", async () => {
    stubApi(plan(), [], [], () => json(recorded(), 201));
    const sheet = await openSheet();
    fireEvent.click(within(sheet).getByRole("button", { name: "Save" }));
    expect(await screen.findByRole("status")).toBeVisible();

    fireEvent.click(await screen.findByRole("button", { name: "Record sale of Example S&P 500" }));

    expect(screen.queryByRole("status")).toBeNull();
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
      expect(within(row).getByText("€ +100,00")).toBeVisible();
      expect(within(row).getByText("+2,60%")).toBeVisible();
      const totals = within(year).getByRole("row", { name: /total/i });
      expect(within(totals).getByText("€ 3.940,00")).toBeVisible();
      expect(within(totals).getByText("€ +100,00")).toBeVisible();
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
      expect(await within(panel).findByRole("table", { name: /baseline 2025/i })).toBeVisible();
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
      expect(within(summary).getByText("2026")).toBeVisible();
      fireEvent.click(within(panel).getByRole("button", { name: /show as chart/i }));
      expect(await within(panel).findByTestId("baseline-chart")).toBeInTheDocument();

      fireEvent.click(within(panel).getByRole("button", { name: /earlier years/i }));
      expect(await within(panel).findByRole("table", { name: /baseline 2025/i })).toBeVisible();
    });
  });
});
