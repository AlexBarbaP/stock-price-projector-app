import { QueryClient } from "@tanstack/react-query";
import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";
import { refreshLedgerViews } from "./ledgerViews";

vi.mock("./PerformanceChart", () => ({
  default: ({ points }: { points: { date: string }[] }) => (
    <div data-testid="chart" data-dates={points.map((p) => p.date).join(",")} />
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

function stubApi(perf: unknown | Response, refreshed: unknown[] = [], held: unknown = holdings) {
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
      if (key === "GET /api/v1/performance") return perf instanceof Response ? perf : json(perf);
      throw new Error(`unexpected request ${key}`);
    }),
  );
  return calls;
}

function renderWallet() {
  const router = createAppRouter(createMemoryHistory({ initialEntries: ["/wallet"] }));
  render(<App router={router} />);
}

describe("Wallet performance section", () => {
  it("gives the chart the whole series and the table the same points, paged on the client", async () => {
    stubApi(performance());
    renderWallet();

    const chart = await screen.findByTestId("chart");
    const chartDates = (chart.getAttribute("data-dates") ?? "").split(",");
    expect(chartDates).toEqual(points.map((p) => p.date));

    fireEvent.click(screen.getByRole("button", { name: "Table view" }));
    const table = screen.getByRole("table", { name: /performance/i });
    const bodyRows = () => within(table).getAllByRole("row").slice(1);
    expect(bodyRows()).toHaveLength(30);
    // Newest first, API values as sent.
    expect(within(bodyRows()[0]).getByText("€ 1.044,50")).toBeVisible();
    expect(within(bodyRows()[0]).getAllByText("€ 1.000,00")[0]).toBeVisible();

    fireEvent.click(screen.getByRole("button", { name: "Show more" }));
    expect(bodyRows()).toHaveLength(45);
    expect(screen.queryByRole("button", { name: "Show more" })).toBeNull();
    expect(bodyRows().map((r) => r.querySelectorAll("td").length)).toEqual(Array(45).fill(3));
  });

  it("shows the stale badge and names Symbols with missing prices", async () => {
    stubApi(performance({ missing_prices: ["sym-9"] }));
    renderWallet();
    await screen.findByTestId("chart");
    expect(screen.getByText(/Prices as of/)).toBeVisible();
    expect(await screen.findByText(/No price for Example Bond ETF/)).toBeVisible();
  });

  it("does not flag a day-old price as stale when the refresh reported no failure", async () => {
    stubApi(performance({ data_age_seconds: 200_000 }));
    renderWallet();
    await screen.findByTestId("chart");
    await waitFor(() => expect(screen.getByText(/Prices as of/)).toBeVisible());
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
    await waitFor(() => expect(screen.getByText(/Prices as of/)).toBeVisible());
    expect(screen.queryByText(/^Stale: prices from/)).toBeNull();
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

  it("shows the empty state with links to add a transaction and to Import", async () => {
    stubApi(performance({ points: [], latest_price_date: null, prices_as_of: null }));
    renderWallet();
    expect(await screen.findByText("No transactions yet")).toBeVisible();
    expect(screen.queryByTestId("chart")).toBeNull();
    expect(
      within(screen.getByRole("region", { name: "Performance" })).getByRole("link", {
        name: "Import",
      }),
    ).toHaveAttribute("href", "/import");
    fireEvent.click(screen.getByRole("button", { name: "Add a transaction" }));
    expect(await screen.findByRole("dialog")).toBeVisible();
  });

  it("is refetched by a ledger change", async () => {
    const client = new QueryClient();
    const spy = vi.spyOn(client, "invalidateQueries");
    await refreshLedgerViews(client);
    const predicate = spy.mock.calls[0]?.[0]?.predicate;
    expect(predicate?.({ queryKey: [{ _id: "getPerformance" }] } as never)).toBe(true);
  });
});
