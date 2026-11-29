import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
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
  held_count?: number;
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
  held_count: 2,
  prices_as_of: "2026-11-24T10:00:00Z",
  data_age_seconds: 10_800,
  incomplete: false,
};

const empty: Holdings = {
  rows: [],
  held_count: 0,
  totals: { ...totals, cost_basis: "0.00" },
  prices_as_of: null,
  data_age_seconds: null,
  incomplete: false,
};

const fee = {
  id: "tx-1",
  type: "fee",
  trade_date: "2026-10-31",
  symbol_id: null,
  symbol_name: null,
  ticker: null,
  quantity: null,
  price: null,
  amount: "4.50",
  fees: "0.00",
  source: "degiro_import",
  external_reference: null,
};

function stubApi(
  holdings: Holdings | Response | "never",
  refreshed: unknown[] | Response = [],
  transactions: unknown[] = [],
) {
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
      if (key === "GET /api/v1/transactions") {
        if (holdings === "never") return new Promise<Response>(() => {});
        return json({ items: transactions, next_cursor: null });
      }
      if (key === "GET /api/v1/performance")
        return json({
          points: [],
          latest_price_date: null,
          prices_as_of: null,
          data_age_seconds: null,
          missing_prices: [],
        });
      if (key === "GET /api/v1/holdings") {
        if (holdings === "never") return new Promise<Response>(() => {});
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

const main = () => within(screen.getByRole("main"));
const holdingsTable = async () => within(await screen.findByRole("table", { name: "Holdings" }));

describe("Wallet page: header", () => {
  it("counts the held Symbols from the API and offers Box 3, Import CSV and Add transaction", async () => {
    stubApi({ ...filled, held_count: 3 });
    renderWallet();
    await screen.findByRole("main");

    expect(await main().findByText("3 symbols")).toBeVisible();
    expect(main().getByRole("link", { name: "Box 3 estimate" })).toHaveAttribute("href", "/box3");
    expect(main().getByRole("link", { name: "Import CSV" })).toHaveAttribute("href", "/import");
    expect(main().getByRole("button", { name: "Add transaction" })).toBeVisible();
    expect(main().queryByRole("link", { name: /manage symbols/i })).toBeNull();
  });

  it("says 1 symbol for one held Symbol", async () => {
    stubApi({ ...filled, held_count: 1 });
    renderWallet();
    await screen.findByRole("main");

    expect(await main().findByText("1 symbol")).toBeVisible();
  });
});

describe("Wallet page: holdings", () => {
  it("renders each row and the totals row with the API values", async () => {
    stubApi(filled);
    renderWallet();

    const table = await holdingsTable();
    const first = table.getByRole("row", { name: /Example S&P 500/ });
    expect(within(first).getByText("IE00FAKE0001")).toBeVisible();
    expect(within(first).getByText("40")).toBeVisible();
    expect(within(first).getByText("€ 80,00")).toBeVisible();
    expect(within(first).getByText("€ 3.200,00")).toBeVisible();
    expect(within(first).getByText("€ 3.932,40")).toBeVisible();
    expect(within(first).getByText("+€ 732,40")).toBeVisible();
    expect(within(first).getByText("+22,9%")).toBeVisible();
    expect(within(first).getByText("+€ 150,25")).toBeVisible();
    expect(within(first).getByText("€ 12,50")).toBeVisible();
    expect(within(first).getByText("€ 4,00")).toBeVisible();

    const total = table.getByRole("row", { name: /^Total/ });
    expect(within(total).getByText("€ 5.200,00")).toBeVisible();
    expect(within(total).getByText("€ 6.100,00")).toBeVisible();
    expect(within(total).getByText("+€ 900,00")).toBeVisible();
    expect(within(total).getByText("+17,3%")).toBeVisible();
    expect(within(total).getByText("€ 9,00")).toBeVisible();
  });

  it("colours gains green and losses red, in the rows and the totals", async () => {
    stubApi({
      ...filled,
      rows: [holding({ unrealized_gain: "-431.60", unrealized_gain_pct: "-2.09" })],
    });
    renderWallet();

    const table = await holdingsTable();
    const row = table.getByRole("row", { name: /Example S&P 500/ });
    expect(within(row).getByText("\u2212€ 431,60")).toHaveClass("text-loss");
    expect(within(row).getByText("\u22122,1%")).toHaveClass("text-loss");
    expect(within(row).getByText("+€ 150,25")).toHaveClass("text-gain");
    const total = table.getByRole("row", { name: /^Total/ });
    expect(within(total).getByText("+€ 900,00")).toHaveClass("text-gain");
  });

  it("shows a dash for no dividends", async () => {
    stubApi({ ...filled, rows: [holding({ dividends: "0.00" })] });
    renderWallet();

    const row = (await holdingsTable()).getByRole("row", { name: /Example S&P 500/ });
    const cells = within(row).getAllByRole("cell");
    expect(cells[8]).toHaveTextContent("\u2014");
  });

  it("sorts by Value, highest first, and re-sorts by Symbol or Unrealized € on request", async () => {
    stubApi({
      ...filled,
      rows: [
        holding({
          symbol_id: "a",
          name: "Alpha ETF",
          current_value: "100.00",
          unrealized_gain: "50.00",
        }),
        holding({
          symbol_id: "c",
          name: "Charlie ETF",
          current_value: "900.00",
          unrealized_gain: "-5.00",
        }),
        holding({
          symbol_id: "b",
          name: "Bravo ETF",
          current_value: "250.00",
          unrealized_gain: "70.00",
        }),
      ],
    });
    renderWallet();
    const table = await holdingsTable();
    const names = () =>
      table
        .getAllByRole("row")
        .slice(1, 4)
        .map((r) => within(r).getByRole("link").textContent);

    expect(table.getByRole("columnheader", { name: /Value/ })).toHaveAttribute(
      "aria-sort",
      "descending",
    );
    expect(names()).toEqual(["Charlie ETF", "Bravo ETF", "Alpha ETF"]);

    fireEvent.click(table.getByRole("button", { name: /Symbol/ }));
    expect(table.getByRole("columnheader", { name: /Symbol/ })).toHaveAttribute(
      "aria-sort",
      "ascending",
    );
    expect(table.getByRole("columnheader", { name: /^Value/ })).toHaveAttribute(
      "aria-sort",
      "none",
    );
    expect(names()).toEqual(["Alpha ETF", "Bravo ETF", "Charlie ETF"]);

    fireEvent.click(table.getByRole("button", { name: /Unrealized €/ }));
    expect(names()).toEqual(["Bravo ETF", "Alpha ETF", "Charlie ETF"]);
    fireEvent.click(table.getByRole("button", { name: /Unrealized €/ }));
    expect(names()).toEqual(["Charlie ETF", "Alpha ETF", "Bravo ETF"]);
  });

  it("links each Symbol to its screen", async () => {
    stubApi(filled);
    renderWallet();

    const link = await screen.findByRole("link", { name: "Example Tech Sector UCITS ETF" });
    expect(link).toHaveAttribute("href", "/symbols/sym-2");
  });

  it("warns that prices are stale when the refresh answers stale for a held Symbol", async () => {
    stubApi(filled, [{ symbol_id: "sym-2", latest_price: null, stale: true }]);
    renderWallet();

    expect(await screen.findByText(/^Stale: prices from/)).toBeVisible();
  });

  it("shows no stale warning when no held Symbol is stale", async () => {
    stubApi(filled, [{ symbol_id: "sym-2", latest_price: null, stale: false }]);
    renderWallet();

    expect(await screen.findByText(/Prices as of/)).toBeVisible();
    await waitFor(() => expect(screen.queryByText(/^Stale: prices from/)).toBeNull());
  });

  it("titles the Holdings card at the section size", async () => {
    stubApi(filled);
    renderWallet();
    expect(await screen.findByRole("heading", { name: "Holdings" })).toHaveClass(
      "text-section-title",
    );
  });

  it("shows the data-age badge in the Holdings title bar", async () => {
    stubApi(filled);
    renderWallet();

    expect(await screen.findByText(/Prices as of 24 nov/)).toBeVisible();
  });

  it("falls back to not stale, and keeps the prices' date, when the quote refresh fails", async () => {
    stubApi(filled, json({ type: "about:blank", title: "x", status: 502 }, 502));
    renderWallet();

    expect(await screen.findByText(/Prices as of/)).toBeVisible();
    expect(screen.queryByText(/^Stale: prices from/)).toBeNull();
  });

  it("signs the realized gain like the unrealized gain", async () => {
    stubApi({
      ...filled,
      rows: [holding({ realized_gain: "-20.50" })],
      totals: { ...totals, realized_gain: "0.00" },
    });
    renderWallet();

    const table = await holdingsTable();
    const row = table.getByRole("row", { name: /Example S&P 500/ });
    expect(within(row).getByText("\u2212€ 20,50")).toBeVisible();
    const total = table.getByRole("row", { name: /^Total/ });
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
    const row = (await holdingsTable()).getByRole("row", { name: /Example S&P 500/ });
    expect(within(row).getAllByText("\u2014").length).toBe(3);
  });

  it("shows no incomplete note when every price is known", async () => {
    stubApi(filled);
    renderWallet();

    await screen.findByText("Example Tech Sector UCITS ETF");
    expect(screen.queryByText(/has no price yet/i)).toBeNull();
  });

  it("says nothing is held yet when only transactions without a Symbol exist", async () => {
    stubApi(empty, [], [fee]);
    renderWallet();

    const holdingsCard = await screen.findByRole("table", { name: "Holdings" });
    expect(holdingsCard).toBeVisible();
    expect(await screen.findByText("Nothing held yet")).toBeVisible();
    expect(screen.getByRole("table", { name: "Transactions" })).toBeVisible();
  });

  it("shows an error in the Holdings card when the holdings cannot load", async () => {
    stubApi(json({ type: "about:blank", title: "x", status: 500, detail: "boom" }, 500), [], [fee]);
    renderWallet();

    expect(await screen.findByRole("alert")).toHaveTextContent("Could not load holdings.");
    expect(screen.getByRole("heading", { name: "Holdings" })).toBeVisible();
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

describe("Wallet page: empty and loading", () => {
  it("is one card pointing to Import CSV and Add transaction when nothing is recorded", async () => {
    stubApi(empty);
    renderWallet();
    await screen.findByRole("main");

    const card = await main().findByRole("region", { name: "No transactions yet" });
    expect(
      within(card).getByText(
        "Import your history from DEGIRO or Interactive Brokers, or add a transaction by hand.",
      ),
    ).toBeVisible();
    expect(within(card).getByRole("link", { name: "Import CSV" })).toHaveAttribute(
      "href",
      "/import",
    );
    expect(within(card).getByRole("button", { name: "Add transaction" })).toBeVisible();
    expect(main().getByText("Nothing recorded yet")).toBeVisible();
    expect(main().queryByRole("table")).toBeNull();
    expect(main().queryByRole("link", { name: "Box 3 estimate" })).toBeNull();
    expect(main().getAllByRole("button", { name: "Add transaction" })).toHaveLength(1);
    expect(main().queryByRole("heading", { name: "Performance" })).toBeNull();
  });

  it("opens the add sheet from the empty card", async () => {
    stubApi(empty);
    renderWallet();
    await screen.findByRole("main");

    fireEvent.click(await main().findByRole("button", { name: "Add transaction" }));

    expect(await screen.findByRole("dialog", { name: "Add transaction" })).toBeVisible();
  });

  it("shows the page's shape in skeletons while loading", async () => {
    stubApi("never");
    renderWallet();
    await screen.findByRole("main");

    expect(await main().findByRole("region", { name: "Holdings loading" })).toHaveAttribute(
      "aria-busy",
      "true",
    );
    expect(main().getByRole("region", { name: "Transactions loading" })).toHaveAttribute(
      "aria-busy",
      "true",
    );
    expect(main().queryByRole("button", { name: "Add transaction" })).toBeNull();
    expect(main().queryByText(/Loading/)).toBeNull();
  });
});
