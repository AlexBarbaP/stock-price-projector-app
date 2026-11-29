import { QueryClient } from "@tanstack/react-query";
import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";
import { refreshLedgerViews } from "./ledgerViews";

vi.mock("./PerformanceChart", () => ({
  default: ({
    points,
    period,
    zoomKey,
  }: {
    points: { date: string }[];
    period: string;
    zoomKey: number;
  }) => (
    <div
      data-testid="chart"
      data-period={period}
      data-zoom-key={zoomKey}
      data-dates={points.map((p) => p.date).join(",")}
    />
  ),
}));

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

const points = Array.from({ length: 45 }, (_, i) => ({
  date: new Date(Date.UTC(2026, 0, 1 + i)).toISOString().slice(0, 10),
  value: `${1000 + i}.50`,
  net_invested: "1000.00",
  difference: `${i}.50`,
  difference_pct: `${i}.05`,
  // Day 5 and day 12 use a carried-forward close; the last day is a real one.
  carried_forward: i === 5 || i === 12,
}));

const performance = (over: Record<string, unknown> = {}) => ({
  points,
  latest_price_date: "2026-02-14",
  prices_as_of: "2026-02-14T10:00:00Z",
  data_age_seconds: 7200,
  missing_prices: [],
  ...over,
});

const heldRow = {
  symbol_id: "sym-9",
  name: "Example Bond ETF",
  isin: "IE00FAKE0009",
  shares: "10.000000",
  average_cost: "100.0000",
  cost_basis: "1000.00",
  current_value: "1000.00",
  unrealized_gain: "0.00",
  unrealized_gain_pct: "0.00",
  realized_gain: "0.00",
  dividends: "0.00",
  fees_paid: "0.00",
  price: "100.0000",
  price_as_of: "2026-02-14T10:00:00Z",
  data_age_seconds: 200_000,
};

const holdings = {
  rows: [heldRow],
  totals: {
    cost_basis: "0.00",
    current_value: "0.00",
    unrealized_gain: "0.00",
    unrealized_gain_pct: null,
    realized_gain: "0.00",
    dividends: "0.00",
    fees_paid: "0.00",
  },
  prices_as_of: null,
  data_age_seconds: null,
  incomplete: false,
};

function stubApi(perf: unknown, refreshed: unknown[] = [], held: unknown = holdings) {
  const calls: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const key = `${request.method} ${new URL(request.url).pathname}`;
      calls.push(key);
      if (key === "GET /api/v1/auth/registration") return json({ open: false });
      if (key === "GET /api/v1/auth/session") return json({ identifier: "owner@example.com" });
      if (key === "GET /api/v1/notifications/unread-count") return json({ count: 0 });
      if (key === "GET /api/v1/system/status") return json({ status: "ok", database: "ready" });
      if (key === "POST /api/v1/symbols/quotes/refresh") return json(refreshed);
      if (key === "GET /api/v1/symbols")
        return json({
          items: [{ id: "sym-9", name: "Example Bond ETF", isin: "IE00FAKE0009" }],
          next_cursor: null,
        });
      if (key === "GET /api/v1/transactions") return json({ items: [], next_cursor: null });
      if (key === "GET /api/v1/holdings") return json(held);
      if (key === "GET /api/v1/performance")
        return perf instanceof Response ? perf : json(await perf);
      throw new Error(`unexpected request ${key}`);
    }),
  );
  return calls;
}

function renderWallet() {
  const router = createAppRouter(createMemoryHistory({ initialEntries: ["/wallet"] }));
  render(<App router={router} />);
}

const nbsp = (text: string | null) => (text ?? "").replace(/\u00a0/g, " ");

describe("Wallet performance section", () => {
  it("is a card with its title, the date range and the three figures from the last day", async () => {
    stubApi(performance());
    renderWallet();

    const card = await screen.findByRole("region", { name: "Performance" });
    expect(within(card).getByRole("heading", { level: 2, name: "Performance" })).toBeVisible();
    expect(
      within(card).getByText("Daily, 1 jan 2026 to 14 feb 2026. Net invested is buys minus sales."),
    ).toBeVisible();
    const value = within(card).getByRole("region", { name: "Portfolio value" });
    expect(nbsp(value.textContent)).toContain("€ 1.044,50");
    expect(value).toHaveTextContent("on 14 feb 2026");
    const net = within(card).getByRole("region", { name: "Net invested" });
    expect(nbsp(net.textContent)).toContain("€ 1.000,00");
    expect(net).toHaveTextContent("Buys minus sales, fees included");
    const gap = within(card).getByRole("region", { name: "Difference" });
    expect(nbsp(gap.textContent)).toContain("+€ 44,50");
    expect(gap).toHaveTextContent("+44,05% on net invested");
    expect(within(gap).getByText(/\+€ 44,50/)).toHaveClass("text-gain");
  });

  it("colours a negative Difference as a loss and says nothing about a percentage the API leaves out", async () => {
    const last = { ...points[44], difference: "-12.30", difference_pct: null };
    stubApi(performance({ points: [...points.slice(0, 44), last] }));
    renderWallet();

    const gap = await screen.findByRole("region", { name: "Difference" });
    expect(within(gap).getByText(/−€ 12,30/)).toHaveClass("text-loss");
    expect(gap).not.toHaveTextContent("on net invested");
  });

  it("leaves a zero Difference uncoloured, neither gain nor loss", async () => {
    const last = { ...points[44], difference: "0.00", difference_pct: "0.00" };
    stubApi(performance({ points: [...points.slice(0, 44), last] }));
    renderWallet();

    const gap = await screen.findByRole("region", { name: "Difference" });
    const value = within(gap).getByText(/€ 0,00/);
    expect(value).not.toHaveClass("text-gain");
    expect(value).not.toHaveClass("text-loss");
  });

  it("gives the chart the whole series and the period the buttons pick", async () => {
    stubApi(performance());
    renderWallet();

    const chart = await screen.findByTestId("chart");
    expect((chart.getAttribute("data-dates") ?? "").split(",")).toEqual(points.map((p) => p.date));
    expect(chart).toHaveAttribute("data-period", "max");
    const period = screen.getByRole("radiogroup", { name: "Period" });
    expect(
      within(period)
        .getAllByRole("radio")
        .map((r) => r.textContent),
    ).toEqual(["6M", "1Y", "3Y", "Max"]);
    expect(within(period).getByRole("radio", { name: "Max" })).toBeChecked();
    fireEvent.click(within(period).getByRole("radio", { name: "1Y" }));
    expect(screen.getByTestId("chart")).toHaveAttribute("data-period", "1Y");
  });

  it("lets the pressed period button be pressed again to restore its zoom", async () => {
    stubApi(performance());
    renderWallet();

    const chart = await screen.findByTestId("chart");
    const before = chart.getAttribute("data-zoom-key");
    fireEvent.click(screen.getByRole("radio", { name: "Max" }));
    expect(screen.getByTestId("chart").getAttribute("data-zoom-key")).not.toBe(before);
    expect(screen.getByTestId("chart")).toHaveAttribute("data-period", "max");
  });

  it("switches between the chart and the table with a ghost button that names the other view", async () => {
    stubApi(performance());
    renderWallet();

    const toggle = await screen.findByRole("button", { name: "Show as table" });
    expect(toggle).toHaveAttribute("aria-pressed", "false");
    expect(toggle).toHaveAttribute("data-variant", "ghost");
    fireEvent.click(toggle);

    expect(screen.queryByTestId("chart")).toBeNull();
    expect(screen.getByRole("button", { name: "Show as chart" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    // The figures and the period stay in the table view.
    expect(screen.getByRole("region", { name: "Net invested" })).toBeVisible();
    expect(screen.getByRole("radiogroup", { name: "Period" })).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Show as chart" }));
    expect(screen.getByTestId("chart")).toBeVisible();
  });

  it("lists the days newest first, ten at a time with Load more, marks carried-forward closes and shows API values", async () => {
    stubApi(performance());
    renderWallet();
    fireEvent.click(await screen.findByRole("button", { name: "Show as table" }));

    const table = screen.getByRole("table", {
      name: /Portfolio value and net invested per day in euro, newest first/,
    });
    expect(
      within(table)
        .getAllByRole("columnheader")
        .map((h) => h.textContent),
    ).toEqual(["Date", "Portfolio value", "Net invested"]);
    const bodyRows = () => within(table).getAllByRole("row").slice(1);
    expect(bodyRows()).toHaveLength(10);
    expect(within(bodyRows()[0]!).getByText("14 feb 2026")).toBeVisible();
    expect(within(bodyRows()[0]!).getByText("€ 1.044,50")).toBeVisible();
    expect(within(table).queryByText("carried forward")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Load more" }));
    expect(bodyRows()).toHaveLength(20);
    // 14 feb is day index 44; index 12 (13 jan) is the 33rd newest, so it is not listed yet.
    expect(within(table).queryByText("carried forward")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Load more" }));
    fireEvent.click(screen.getByRole("button", { name: "Load more" }));
    fireEvent.click(screen.getByRole("button", { name: "Load more" }));
    expect(bodyRows()).toHaveLength(45);
    expect(within(table).getAllByText("carried forward")).toHaveLength(2);
    // Day index 12 (13 jan) and 5 (6 jan) are the 33rd and the 40th newest.
    expect(within(bodyRows()[32]!).getByText("carried forward")).toBeVisible();
    expect(within(bodyRows()[39]!).getByText("carried forward")).toBeVisible();
    expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
    expect(bodyRows().map((r) => r.querySelectorAll("td").length)).toEqual(Array(45).fill(3));
  });

  it("sorts by Date, newest first until the header is pressed", async () => {
    stubApi(performance());
    renderWallet();
    fireEvent.click(await screen.findByRole("button", { name: "Show as table" }));

    const perf = screen.getByRole("table", { name: /newest first/ });
    const head = within(perf).getByRole("columnheader", { name: "Date" });
    expect(head).toHaveAttribute("aria-sort", "descending");
    fireEvent.click(within(head).getByRole("button", { name: /Date/ }));
    expect(head).toHaveAttribute("aria-sort", "ascending");
    const table = screen.getByRole("table", { name: /oldest first/ });
    expect(within(within(table).getAllByRole("row")[1]!).getByText("1 jan 2026")).toBeVisible();
  });

  it("shows the stale badge and names Symbols with missing prices", async () => {
    stubApi(performance({ missing_prices: ["sym-9"] }));
    renderWallet();
    await screen.findByTestId("chart");
    expect(screen.getAllByText(/Prices as of/)[0]).toBeVisible();
    expect(await screen.findByText(/No price for Example Bond ETF/)).toBeVisible();
  });

  it("does not flag a day-old price as stale when the refresh reported no failure", async () => {
    stubApi(performance({ data_age_seconds: 200_000 }));
    renderWallet();
    await screen.findByTestId("chart");
    await waitFor(() => expect(screen.getAllByText(/Prices as of/)[0]).toBeVisible());
    expect(screen.queryByText(/^Stale: prices from/)).toBeNull();
  });

  it("flags the prices as stale when the refresh failed for a held Symbol", async () => {
    stubApi(performance(), [{ symbol_id: "sym-9", stale: true }]);
    renderWallet();
    expect(await screen.findByText(/^Stale: prices from/)).toBeVisible();
  });

  it("does not flag Stale when the only failed refresh is for a Symbol already sold", async () => {
    const soldRow = { ...heldRow, symbol_id: "sym-sold", shares: "0.000000" };
    stubApi(performance(), [{ symbol_id: "sym-sold", stale: true }], {
      ...holdings,
      rows: [heldRow, soldRow],
    });
    renderWallet();
    await screen.findByTestId("chart");
    await waitFor(() => expect(screen.getAllByText(/Prices as of/)[0]).toBeVisible());
    expect(screen.queryByText(/^Stale: prices from/)).toBeNull();
  });

  it("shows the missing-price note as a warning alert inside the card", async () => {
    stubApi(performance({ missing_prices: ["sym-9"] }));
    renderWallet();
    const note = (await screen.findByText(/No price for Example Bond ETF/)).closest(
      "[data-slot=alert]",
    );
    expect(note).toHaveAttribute("data-tone", "warning");
    expect(
      within(screen.getByRole("region", { name: "Performance" })).getByText(/No price for/),
    ).toBeVisible();
  });

  it("uses 'it' for one Symbol without a price and 'they' for several", async () => {
    stubApi(performance({ missing_prices: ["sym-9"] }));
    renderWallet();
    expect(await screen.findByText(/so it adds nothing/)).toBeVisible();
  });

  it("says 'they' when several Symbols have no price", async () => {
    stubApi(performance({ missing_prices: ["sym-9", "sym-x"] }));
    renderWallet();
    expect(await screen.findByText(/so they add nothing/)).toBeVisible();
  });

  it("refetches the performance after the quote refresh on open", async () => {
    const calls = stubApi(performance());
    renderWallet();
    await screen.findByTestId("chart");
    await waitFor(() =>
      expect(calls.filter((c) => c === "GET /api/v1/performance").length).toBeGreaterThanOrEqual(2),
    );
  });

  it("shows a short note instead of the chart when the API has no points for a wallet that has holdings", async () => {
    stubApi(performance({ points: [], latest_price_date: null, prices_as_of: null }));
    renderWallet();

    const card = await screen.findByRole("region", { name: "Performance" });
    expect(within(card).getByText("Nothing to chart yet")).toBeVisible();
    expect(screen.queryByTestId("chart")).toBeNull();
    expect(screen.queryByRole("button", { name: "Show as table" })).toBeNull();
  });

  it("shows the card's skeleton in its final shape while the series loads", async () => {
    stubApi(new Promise<never>(() => {}) as never);
    renderWallet();

    await screen.findByText("Example Bond ETF");
    const loading = await screen.findByRole("region", { name: "Performance loading" });
    expect(loading).toHaveAttribute("aria-busy", "true");
    expect(within(loading).getByRole("heading", { name: "Performance" })).toBeVisible();
    expect(screen.queryByText("Loading performance…")).toBeNull();
  });

  it("says in the card that the series could not load", async () => {
    stubApi(json({}, 500));
    renderWallet();

    const card = await screen.findByRole("region", { name: "Performance" });
    expect(await within(card).findByText("Could not load performance.")).toBeVisible();
  });

  it("is refetched by a ledger change", async () => {
    const client = new QueryClient();
    const spy = vi.spyOn(client, "invalidateQueries");
    await refreshLedgerViews(client);
    const predicate = spy.mock.calls[0]?.[0]?.predicate;
    expect(predicate?.({ queryKey: [{ _id: "getPerformance" }] } as never)).toBe(true);
  });
});
