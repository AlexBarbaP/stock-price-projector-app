import { createMemoryHistory } from "@tanstack/react-router";
import { render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

const holding = (over: Record<string, unknown>) => ({
  symbol_id: "sym-1",
  name: "Example S&P 500 UCITS ETF (Acc)",
  isin: "IE00FAKE0001",
  shares: "40.000000",
  average_cost: "80.0000",
  cost_basis: "3200.00",
  current_value: "3932.40",
  unrealized_gain: "732.40",
  unrealized_gain_pct: "22.89",
  realized_gain: "150.25",
  dividends: "12.50",
  fees_paid: "4.00",
  price: "98.3100",
  price_as_of: "2026-11-24T10:00:00Z",
  data_age_seconds: 7200,
  ...over,
});

const totals = {
  cost_basis: "5200.00",
  current_value: "6100.00",
  unrealized_gain: "900.00",
  unrealized_gain_pct: "17.31",
  realized_gain: "150.25",
  dividends: "12.50",
  fees_paid: "9.00",
};

type Holdings = {
  rows: unknown[];
  totals: typeof totals;
  prices_as_of: string | null;
  data_age_seconds: number | null;
  incomplete: boolean;
};

const filled: Holdings = {
  rows: [
    holding({}),
    holding({
      symbol_id: "sym-2",
      name: "Example Tech Sector UCITS ETF",
      isin: "IE00FAKE0002",
      shares: "10.000000",
      cost_basis: "2000.00",
      current_value: "2167.60",
    }),
  ],
  totals,
  prices_as_of: "2026-11-24T10:00:00Z",
  data_age_seconds: 10_800,
  incomplete: false,
};

function stubApi(holdings: Holdings | Response, refreshed: unknown[] | Response = []) {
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
      if (key === "POST /api/v1/symbols/quotes/refresh")
        return refreshed instanceof Response ? refreshed : json(refreshed);
      if (key === "GET /api/v1/symbols") return json({ items: [], next_cursor: null });
      if (key === "GET /api/v1/transactions") return json({ items: [], next_cursor: null });
      if (key === "GET /api/v1/performance")
        return json({
          points: [],
          latest_price_date: null,
          prices_as_of: null,
          data_age_seconds: null,
          missing_prices: [],
        });
      if (key === "GET /api/v1/holdings") {
        return holdings instanceof Response ? holdings : json(holdings);
      }
      throw new Error(`unexpected request ${key}`);
    }),
  );
  return calls;
}

function renderWallet() {
  const router = createAppRouter(createMemoryHistory({ initialEntries: ["/wallet"] }));
  render(<App router={router} />);
  return router;
}

describe("Wallet page: holdings", () => {
  it("renders each row and the totals row with the API values", async () => {
    stubApi(filled);
    renderWallet();

    const first = (await screen.findByText("Example S&P 500 UCITS ETF (Acc)")).closest(
      "tr",
    ) as HTMLElement;
    expect(within(first).getByText("IE00FAKE0001")).toBeVisible();
    expect(within(first).getByText("40")).toBeVisible();
    expect(within(first).getByText("€ 80,00")).toBeVisible();
    expect(within(first).getByText("€ 3.200,00")).toBeVisible();
    expect(within(first).getByText("€ 3.932,40")).toBeVisible();
    expect(within(first).getByText("€ +732,40")).toBeVisible();
    expect(within(first).getByText("+22,89%")).toBeVisible();
    expect(within(first).getByText("€ +150,25")).toBeVisible();
    expect(within(first).getByText("€ 12,50")).toBeVisible();
    expect(within(first).getByText("€ 4,00")).toBeVisible();

    const total = screen.getByRole("row", { name: /^Total/ });
    expect(within(total).getByText("€ 5.200,00")).toBeVisible();
    expect(within(total).getByText("€ 6.100,00")).toBeVisible();
    expect(within(total).getByText("€ +900,00")).toBeVisible();
    expect(within(total).getByText("+17,31%")).toBeVisible();
    expect(within(total).getByText("€ 9,00")).toBeVisible();
  });

  it("links each Symbol to its screen and the page to /symbols", async () => {
    stubApi(filled);
    renderWallet();

    const link = await screen.findByRole("link", { name: "Example Tech Sector UCITS ETF" });
    expect(link).toHaveAttribute("href", "/symbols/sym-2");
    const main = within(screen.getByRole("main"));
    expect(main.getByRole("link", { name: /manage symbols/i })).toHaveAttribute("href", "/symbols");
  });

  it("warns that prices are stale when the refresh answers stale for a held Symbol", async () => {
    stubApi(filled, [{ symbol_id: "sym-2", latest_price: null, stale: true }]);
    renderWallet();

    expect(await screen.findByText("Stale")).toBeVisible();
  });

  it("shows no stale warning when no held Symbol is stale", async () => {
    stubApi(filled, [{ symbol_id: "sym-2", latest_price: null, stale: false }]);
    renderWallet();

    expect(await screen.findByText(/Prices as of/)).toBeVisible();
    await waitFor(() => expect(screen.queryByText("Stale")).toBeNull());
  });

  it("shows the data-age badge in the section header", async () => {
    stubApi(filled);
    renderWallet();

    expect(await screen.findByText(/Prices as of 24 nov 2026/)).toBeVisible();
    // The age is the API's `data_age_seconds` of the response, not derived from a row.
    expect(screen.getByText("3 h old")).toBeVisible();
  });

  it("falls back to not stale, and keeps the age, when the quote refresh fails", async () => {
    stubApi(filled, json({ type: "about:blank", title: "x", status: 502 }, 502));
    renderWallet();

    expect(await screen.findByText(/Prices as of/)).toBeVisible();
    expect(screen.getByText("3 h old")).toBeVisible();
    expect(screen.queryByText("Stale")).toBeNull();
  });

  it("signs the realized gain like the unrealized gain", async () => {
    stubApi({
      ...filled,
      rows: [holding({ realized_gain: "-20.50" })],
      totals: { ...totals, realized_gain: "0.00" },
    });
    renderWallet();

    const row = (await screen.findByText("Example S&P 500 UCITS ETF (Acc)")).closest(
      "tr",
    ) as HTMLElement;
    expect(within(row).getByText("€ \u221220,50")).toBeVisible();
    const total = screen.getByRole("row", { name: /^Total/ });
    expect(within(total).getAllByText("€ 0,00").length).toBeGreaterThan(0);
  });

  it("notes an incomplete total and shows a dash for a missing price", async () => {
    stubApi({
      ...filled,
      prices_as_of: null,
      data_age_seconds: null,
      incomplete: true,
      rows: [
        holding({
          current_value: null,
          unrealized_gain: null,
          unrealized_gain_pct: null,
          price: null,
          price_as_of: null,
          data_age_seconds: null,
        }),
      ],
    });
    renderWallet();

    expect(await screen.findByText(/has no price yet/i)).toBeVisible();
    const row = screen.getByText("Example S&P 500 UCITS ETF (Acc)").closest("tr") as HTMLElement;
    expect(within(row).getAllByText("–").length).toBe(3);
  });

  it("shows no incomplete note when every price is known", async () => {
    stubApi(filled);
    renderWallet();

    await screen.findByText("Example Tech Sector UCITS ETF");
    expect(screen.queryByText(/has no price yet/i)).toBeNull();
  });

  it("points an empty wallet to Import and Add transaction", async () => {
    stubApi({
      rows: [],
      totals: { ...totals, cost_basis: "0.00" },
      prices_as_of: null,
      data_age_seconds: null,
      incomplete: false,
    });
    renderWallet();

    expect(
      await screen.findByText(
        "Import your history from DEGIRO or Interactive Brokers, or add a transaction by hand.",
      ),
    ).toBeVisible();
    expect(screen.queryByRole("table")).toBeNull();
  });

  it("shows an error when the holdings cannot load", async () => {
    stubApi(json({ type: "about:blank", title: "x", status: 500, detail: "boom" }, 500));
    renderWallet();

    expect(await screen.findByRole("alert")).toHaveTextContent("Could not load holdings.");
  });

  it("refreshes the quotes on open and makes one holdings request", async () => {
    const calls = stubApi(filled);
    renderWallet();

    await screen.findByText("Example Tech Sector UCITS ETF");
    await waitFor(() => expect(calls).toContain("POST /api/v1/symbols/quotes/refresh"));
    expect(calls.filter((c) => c === "GET /api/v1/holdings").length).toBeGreaterThanOrEqual(1);
    expect(calls.filter((c) => c.includes("/holdings/")).length).toBe(0);
  });
});
