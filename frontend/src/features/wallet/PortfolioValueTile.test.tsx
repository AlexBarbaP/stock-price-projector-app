import { createMemoryHistory } from "@tanstack/react-router";
import { render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";
import { dashboardTiles } from "@/features/dashboard/tiles";
import { PortfolioValueTile } from "./PortfolioValueTile";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

const totals = {
  cost_basis: "5200.00",
  current_value: "6100.00",
  unrealized_gain: "900.00",
  unrealized_gain_pct: "17.31",
  realized_gain: "0.00",
  dividends: "0.00",
  fees_paid: "0.00",
};

const row = {
  symbol_id: "sym-1",
  name: "Example ETF",
  isin: "IE00FAKE0001",
  shares: "40.000000",
  average_cost: "80.0000",
  cost_basis: "3200.00",
  current_value: "3932.40",
  unrealized_gain: "732.40",
  unrealized_gain_pct: "22.89",
  realized_gain: "0.00",
  dividends: "0.00",
  fees_paid: "0.00",
  price: "98.3100",
  price_as_of: "2026-11-24T10:00:00Z",
  data_age_seconds: 7200,
};

const filled = {
  rows: [row],
  totals,
  prices_as_of: "2026-11-24T10:00:00Z",
  data_age_seconds: 7200,
  incomplete: false,
};

const empty = {
  rows: [],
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

function stubApi(holdings: unknown | "never", refreshed: unknown[] = []) {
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
      if (key === "GET /api/v1/holdings") {
        if (holdings === "never") return new Promise<Response>(() => {});
        return json(holdings);
      }
      throw new Error(`unexpected request ${key}`);
    }),
  );
  return calls;
}

function renderDashboard() {
  const router = createAppRouter(createMemoryHistory({ initialEntries: ["/"] }));
  render(<App router={router} />);
}

beforeEach(() => {
  dashboardTiles.length = 0;
  dashboardTiles.push({
    id: "portfolio-value",
    order: 10,
    title: "Portfolio value",
    component: PortfolioValueTile,
  });
});

describe("PortfolioValueTile", () => {
  it("shows the total value, the unrealized gain and its percentage, and links to the Wallet", async () => {
    stubApi(filled);
    renderDashboard();

    expect(await screen.findByText("€ 6.100,00")).toBeVisible();
    expect(screen.getByText("€ +900,00")).toBeVisible();
    expect(screen.getByText("+17,31%")).toBeVisible();
    expect(screen.getByText(/Prices as of/)).toBeVisible();
    expect(screen.getByText("2 h old")).toBeVisible();
    expect(screen.getByRole("link", { name: "Open Wallet" })).toHaveAttribute("href", "/wallet");
    expect(screen.queryByText("Nothing to show yet")).toBeNull();
  });

  it("warns that prices are stale when the refresh answers stale for a held Symbol", async () => {
    stubApi(filled, [
      { symbol_id: "sym-1", latest_price: null, stale: true },
      { symbol_id: "sym-other", latest_price: null, stale: false },
    ]);
    renderDashboard();

    expect(await screen.findByText("Stale")).toBeVisible();
  });

  it("shows no stale warning when only a Symbol that is not held is stale, or none is", async () => {
    stubApi(filled, [
      { symbol_id: "sym-1", latest_price: null, stale: false },
      { symbol_id: "sym-other", latest_price: null, stale: true },
    ]);
    renderDashboard();

    expect(await screen.findByText(/Prices as of/)).toBeVisible();
    await waitFor(() => expect(screen.queryByText("Stale")).toBeNull());
  });

  it("shows a skeleton while the holdings load", async () => {
    stubApi("never");
    renderDashboard();

    expect(await screen.findByLabelText("Loading Portfolio value")).toBeVisible();
  });

  it("shows the Import and Add links once on a first run, and the tile only says no holdings", async () => {
    stubApi(empty);
    renderDashboard();

    expect(await screen.findByText("No holdings yet.")).toBeVisible();
    const main = within(screen.getByRole("main"));
    expect(await main.findAllByRole("link", { name: /^Import/ })).toHaveLength(1);
    expect(main.getAllByRole("link", { name: "Add a transaction" })).toHaveLength(1);
    expect(screen.queryByText("€ 0,00")).toBeNull();
  });

  it("says no holdings yet for a wallet with only fees", async () => {
    stubApi({ ...empty, totals: { ...empty.totals, fees_paid: "3.00" } });
    renderDashboard();

    expect(await screen.findByText("No holdings yet.")).toBeVisible();
    expect(screen.queryByText("No transactions yet.")).toBeNull();
  });

  it("flags a total that leaves out Symbols without a price", async () => {
    stubApi({ ...filled, incomplete: true });
    renderDashboard();

    expect(await screen.findByText("€ 6.100,00")).toBeVisible();
    expect(screen.getByText(/does not include Symbols without a price/)).toBeVisible();
  });

  it("shows an old price age and no percentage when the API has none", async () => {
    stubApi({
      ...filled,
      data_age_seconds: 172_800,
      totals: { ...totals, unrealized_gain_pct: null },
    });
    renderDashboard();

    expect(await screen.findByText("2 d old")).toBeVisible();
    expect(screen.queryByText("+17,31%")).toBeNull();
  });

  it("refreshes the quotes once when the Dashboard opens and then reloads the holdings", async () => {
    const calls = stubApi(filled);
    renderDashboard();

    await waitFor(() => expect(calls).toContain("POST /api/v1/symbols/quotes/refresh"));
    await waitFor(() => expect(calls.filter((c) => c === "GET /api/v1/holdings")).toHaveLength(2));
    expect(calls.filter((c) => c === "POST /api/v1/symbols/quotes/refresh")).toHaveLength(1);
  });

  it("is contained by the tile error boundary with a retry", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const request = input instanceof Request ? input : new Request(String(input), init);
        const key = `${request.method} ${new URL(request.url).pathname}`;
        if (key === "GET /api/v1/auth/registration") return json({ open: false });
        if (key === "GET /api/v1/auth/session") return json({ identifier: "owner@example.com" });
        if (key === "GET /api/v1/holdings") return json({ title: "boom", status: 500 }, 500);
        return json({ count: 0, status: "ok", database: "ready" });
      }),
    );
    renderDashboard();

    expect(await screen.findByText("Portfolio value could not be loaded.")).toBeVisible();
    expect(screen.getByRole("button", { name: "Retry" })).toBeVisible();
  });
});
