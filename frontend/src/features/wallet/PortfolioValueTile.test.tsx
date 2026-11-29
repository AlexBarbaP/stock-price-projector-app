import { createMemoryHistory } from "@tanstack/react-router";
import { render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";
import { showTiles } from "@/test/dashboardTiles";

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
  held_count: 1,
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
  held_count: 0,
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

beforeEach(() => showTiles("portfolio-value"));

describe("PortfolioValueTile", () => {
  it("shows the value, the unrealized gain in green with one-decimal percent, the ETF count and View wallet", async () => {
    stubApi(filled);
    renderDashboard();

    const tile = within(await screen.findByRole("region", { name: "Portfolio value" }));
    expect(await tile.findByText("€ 6.100,00")).toBeVisible();
    expect(tile.getByText("+€ 900,00")).toHaveClass("text-gain");
    expect(tile.getByText("+17,3%")).toHaveClass("text-gain");
    expect(tile.getByText("unrealized")).toBeVisible();
    expect(tile.getByText("1 ETF")).toBeVisible();
    expect(tile.getByRole("link", { name: "View wallet" })).toHaveAttribute("href", "/wallet");
  });

  it("sets View wallet beside the ETF count, not at the far edge", async () => {
    stubApi(filled);
    renderDashboard();

    const tile = within(await screen.findByRole("region", { name: "Portfolio value" }));
    const footer = (await tile.findByText("1 ETF")).parentElement as HTMLElement;
    expect(footer).toContainElement(tile.getByRole("link", { name: "View wallet" }));
    expect(footer).not.toHaveClass("justify-between");
  });

  it("puts the Prices as of badge in the title row, not below the figures", async () => {
    stubApi(filled);
    renderDashboard();

    const tile = within(await screen.findByRole("region", { name: "Portfolio value" }));
    const badge = await tile.findByText(/^Prices as of 24 nov, 11:00$/);
    const title = tile.getByRole("heading", { name: "Portfolio value" });
    expect(badge.closest("div")).toBe(title.parentElement);
  });

  it("shows a loss in red with its minus sign and the ETF count as the API sent it", async () => {
    stubApi({
      ...filled,
      held_count: 4,
      totals: { ...totals, unrealized_gain: "-90.00", unrealized_gain_pct: "-1.5" },
    });
    renderDashboard();

    expect(await screen.findByText("−€ 90,00")).toHaveClass("text-loss");
    expect(screen.getByText("−1,5%")).toHaveClass("text-loss");
    expect(screen.getByText("4 ETFs")).toBeVisible();
  });

  it("leaves a zero gain uncoloured: neither green nor red", async () => {
    stubApi({
      ...filled,
      totals: { ...totals, unrealized_gain: "0.00", unrealized_gain_pct: "0.00" },
    });
    renderDashboard();

    const tile = within(await screen.findByRole("region", { name: "Portfolio value" }));
    const gain = await tile.findByText(/€ 0,00$/);
    expect(gain).not.toHaveClass("text-gain");
    expect(gain).not.toHaveClass("text-loss");
    expect(tile.getByText(/^[+−]?0,0%$/)).not.toHaveClass("text-gain");
  });

  it("warns that prices are stale when the refresh answers stale for a held Symbol", async () => {
    stubApi(filled, [
      { symbol_id: "sym-1", latest_price: null, stale: true },
      { symbol_id: "sym-other", latest_price: null, stale: false },
    ]);
    renderDashboard();

    expect(await screen.findByText(/^Stale: prices from/)).toBeVisible();
  });

  it("shows no stale warning when only a Symbol that is not held is stale, or none is", async () => {
    stubApi(filled, [
      { symbol_id: "sym-1", latest_price: null, stale: false },
      { symbol_id: "sym-other", latest_price: null, stale: true },
    ]);
    renderDashboard();

    expect(await screen.findByText(/Prices as of/)).toBeVisible();
    await waitFor(() => expect(screen.queryByText(/^Stale: prices from/)).toBeNull());
  });

  it("shows a skeleton while the holdings load", async () => {
    stubApi("never");
    renderDashboard();

    const loading = await screen.findByLabelText("Loading Portfolio value");
    expect(loading).toBeVisible();
    const title = within(loading).getByRole("heading", { name: "Portfolio value" });
    // The price-age badge's place in the title row is held by a skeleton.
    expect(title.parentElement?.querySelector("[data-slot=skeleton]")).not.toBeNull();
  });

  it("shows a muted zero and No holdings yet on a first run, with no badge or footer", async () => {
    stubApi(empty);
    renderDashboard();

    const tile = within(await screen.findByRole("region", { name: "Portfolio value" }));
    expect(await tile.findByText("No holdings yet.")).toBeVisible();
    expect(tile.getByText("€ 0,00")).toHaveClass("text-muted-foreground");
    expect(tile.queryByText(/Prices as of/)).toBeNull();
    expect(tile.queryByRole("link", { name: "View wallet" })).toBeNull();
  });

  it("flags a total that leaves out Symbols without a price", async () => {
    stubApi({ ...filled, incomplete: true });
    renderDashboard();

    expect(await screen.findByText("€ 6.100,00")).toBeVisible();
    expect(screen.getByText(/does not include Symbols without a price/)).toBeVisible();
  });

  it("shows no percentage when the API has none", async () => {
    stubApi({ ...filled, totals: { ...totals, unrealized_gain_pct: null } });
    renderDashboard();

    expect(await screen.findByText(/Prices as of/)).toBeVisible();
    expect(screen.queryByText("+17,3%")).toBeNull();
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
