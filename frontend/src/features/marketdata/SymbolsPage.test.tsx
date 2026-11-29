import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import type { ListingView, SymbolView } from "@/api/generated";
import { App } from "@/App";
import { createAppRouter } from "@/router";

vi.mock("./poll", () => ({ POLL_MS: 20 }));

type Symbol = SymbolView;
type Listing = ListingView;

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

const problem = (status: number, detail: string) =>
  json({ type: "about:blank", title: "Problem", status, detail, instance: "/x" }, status);

const symbol = (over: Partial<Symbol> & { id: string }): Symbol => ({
  isin: "IE00FAKE0001",
  exchange: "XETR",
  exchange_name: "XETRA",
  ticker: "EXS5",
  name: "Example S&P 500 UCITS ETF",
  currency: "EUR",
  backfill_state: "complete",
  backfill_finished_at: "2026-11-23T10:00:00Z",
  first_trading_date: "2010-01-04",
  latest_price: {
    price: "98.3100",
    as_of: "2026-11-24T10:00:00Z",
    data_age_seconds: 7200,
    source: "quote",
  },
  ...over,
});

const xetra: Listing = {
  isin: "IE00FAKE0001",
  exchange: "XETR",
  exchange_name: "XETRA",
  ticker: "EXS5",
  name: "Example S&P 500 UCITS ETF",
  currency: "EUR",
  can_add: true,
  reason: null,
  symbol_id: null,
};
const lse: Listing = {
  ...xetra,
  exchange: "XLON",
  exchange_name: "London Stock Exchange",
  ticker: "EXS5L",
  currency: "USD",
  can_add: false,
  reason: "Only EUR listings can be added",
};

type Api = {
  symbols: Symbol[];
  listings?: Listing[];
  searchStatus?: number;
  addResponse?: () => Response;
  staleIds?: string[];
  removeResponse?: () => Response;
  /** Search results carry `symbol_id` of a tracked Symbol, as the API does. */
  trackFromSymbols?: boolean;
  listDelayMs?: number;
  /** The list-level `prices_as_of` the API sends (null when there are no Symbols). */
  pricesAsOf?: string | null;
  searchDelayMs?: number;
  /** The quote refresh answers with this price instead of the symbol's own. */
  refreshPrice?: Symbol["latest_price"];
  /** Called on each list request; may change `api.symbols`. */
  onList?: (n: number) => void;
};

/** What the API sends for a listing that is already a tracked Symbol. */
function trackedAs(symbols: Symbol[], l: Listing) {
  const id =
    symbols.find((s) => s.isin === l.isin && s.exchange === l.exchange && s.ticker === l.ticker)
      ?.id ?? null;
  return id === null
    ? { symbol_id: null }
    : { symbol_id: id, can_add: false, reason: "Already added" };
}

function stubApi(api: Api) {
  const calls: string[] = [];
  const bodies: unknown[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const url = new URL(request.url);
      const key = `${request.method} ${url.pathname}`;
      calls.push(`${key}${url.search}`);
      if (key === "GET /api/v1/auth/registration") return json({ open: false });
      if (key === "GET /api/v1/auth/session") return json({ identifier: "owner@example.com" });
      if (key === "GET /api/v1/notifications/unread-count") return json({ count: 0 });
      if (key === "GET /api/v1/notifications") return json({ items: [], next_cursor: null });
      if (key === "GET /api/v1/symbols") {
        if (api.listDelayMs) await new Promise((resolve) => setTimeout(resolve, api.listDelayMs));
        api.onList?.(calls.filter((c) => c.startsWith("GET /api/v1/symbols?")).length);
        return json({
          items: api.symbols,
          next_cursor: null,
          prices_as_of: api.pricesAsOf ?? null,
        });
      }
      if (key === "POST /api/v1/symbols/quotes/refresh") {
        return json(
          api.symbols.map((s) => ({
            symbol_id: s.id,
            latest_price: api.refreshPrice === undefined ? s.latest_price : api.refreshPrice,
            stale: api.staleIds?.includes(s.id) ?? false,
          })),
        );
      }
      if (key === "GET /api/v1/symbols/search") {
        if (api.searchDelayMs) await new Promise((r) => setTimeout(r, api.searchDelayMs));
        if (api.searchStatus)
          return problem(api.searchStatus, "Symbol search is unavailable right now.");
        const listings = api.listings ?? [];
        if (!api.trackFromSymbols) return json(listings);
        return json(
          listings.map((l) => ({
            ...l,
            ...trackedAs(api.symbols, l),
          })),
        );
      }
      if (key === "POST /api/v1/symbols") {
        bodies.push(await request.json());
        const response = api.addResponse?.();
        if (response) return response;
        const added = symbol({ id: "new", backfill_state: "pending", latest_price: null });
        api.symbols.push(added);
        return json(added, 201);
      }
      const del = /^DELETE \/api\/v1\/symbols\/([^/]+)$/.exec(key);
      if (del) {
        const response = api.removeResponse?.();
        if (response) return response;
        api.symbols = api.symbols.filter((s) => s.id !== del[1]);
        return new Response(null, { status: 204 });
      }
      throw new Error(`unexpected request ${key}`);
    }),
  );
  return { calls, bodies };
}

function renderAt(path: string) {
  const router = createAppRouter(createMemoryHistory({ initialEntries: [path] }));
  render(<App router={router} />);
  return router;
}

const row = (text: string) => screen.getByText(text).closest("tr") as HTMLElement;
const SEARCHBOX = "Find a listing to add";
const search = (q: string) =>
  fireEvent.change(screen.getByRole("searchbox", { name: SEARCHBOX }), { target: { value: q } });
const resultsTable = () => screen.findByRole("table", { name: /listings? for/ });

describe("Symbols page: tracked symbols", () => {
  it("lists each symbol with ISIN under the name, exchange name and code, ticker, price and as-of", async () => {
    stubApi({
      symbols: [
        symbol({ id: "a" }),
        symbol({
          id: "b",
          name: "Example World ETF",
          isin: "IE00FAKE0002",
          exchange: "XLON",
          exchange_name: "London Stock Exchange",
          ticker: "EXW",
          backfill_state: "pending",
          latest_price: null,
        }),
      ],
    });
    renderAt("/symbols");

    expect(await screen.findByRole("heading", { level: 1, name: "Symbols" })).toBeVisible();
    const table = await screen.findByRole("table", { name: "Added symbols" });
    expect(screen.getByText("Sorted by name")).toBeVisible();
    const headings = within(table)
      .getAllByRole("columnheader")
      .map((h) => h.textContent);
    expect(headings).toEqual(["Symbol", "Exchange", "Ticker", "Last price", "As of", "Actions"]);
    expect(within(table).getByRole("columnheader", { name: "Symbol" })).toHaveAttribute(
      "aria-sort",
      "ascending",
    );

    const first = within(row("Example S&P 500 UCITS ETF"));
    expect(first.getByText("IE00FAKE0001")).toBeVisible();
    expect(first.getByText("XETRA (XETR)")).toBeVisible();
    expect(first.getByText("EXS5")).toBeVisible();
    expect(first.getByText("€ 98,31")).toBeVisible();
    expect(first.getByText("24 nov, 11:00")).toBeVisible();
    expect(first.queryByText(/Backfilling/)).toBeNull();
    expect(first.getByRole("link", { name: "Example S&P 500 UCITS ETF" })).toHaveAttribute(
      "href",
      "/symbols/a",
    );

    const second = within(row("Example World ETF"));
    expect(second.getByText("London Stock Exchange (XLON)")).toBeVisible();
    expect(second.getByText("Backfilling history")).toBeVisible();
  });

  it("refreshes quotes when the page opens and marks a stale symbol", async () => {
    const { calls } = stubApi({ symbols: [symbol({ id: "a" })], staleIds: ["a"] });
    renderAt("/symbols");

    await waitFor(() =>
      expect(within(row("Example S&P 500 UCITS ETF")).getByText("Stale")).toBeVisible(),
    );
    expect(calls).toContain("POST /api/v1/symbols/quotes/refresh");
  });

  it("makes one list request for 50 symbols and no per-row requests", async () => {
    const symbols = Array.from({ length: 50 }, (_, n) =>
      symbol({ id: `s${n}`, name: `Fund ${n}`, ticker: `T${n}` }),
    );
    const { calls } = stubApi({ symbols });
    renderAt("/symbols");

    await screen.findByText("Fund 49");
    await waitFor(() => expect(calls).toContain("POST /api/v1/symbols/quotes/refresh"));
    // The opening list read, plus at most one refetch after the refresh; never one per row.
    expect(calls.filter((c) => c.startsWith("GET /api/v1/symbols")).length).toBeLessThanOrEqual(2);
    expect(calls.filter((c) => /symbols\/s\d/.test(c))).toEqual([]);
  });

  it("shows the API's list-level prices_as_of in the header, with no symbol count", async () => {
    stubApi({
      symbols: [symbol({ id: "a" }), symbol({ id: "b", name: "Other Fund" })],
      pricesAsOf: "2026-11-25T09:30:00Z",
    });
    renderAt("/symbols");

    const header = (await screen.findByRole("heading", { level: 1, name: "Symbols" }))
      .parentElement as HTMLElement;
    expect(await within(header).findByText("Prices as of 25 nov, 10:30")).toBeVisible();
    expect(within(header).queryByText(/\d+ symbols?/)).toBeNull();
  });

  it("leaves the prices-as-of chip out when the API sends null", async () => {
    stubApi({ symbols: [], pricesAsOf: null });
    renderAt("/symbols");

    await screen.findByRole("heading", { name: "No symbols yet" });
    expect(screen.queryByText(/Prices as of/)).toBeNull();
  });

  it("keeps the loading skeleton inside the Added symbols card", async () => {
    stubApi({ symbols: [symbol({ id: "a" })], listDelayMs: 50 });
    renderAt("/symbols");

    const loading = await screen.findByRole("group", { name: "Loading symbols" });
    expect(within(loading).getByRole("heading", { name: "Added symbols" })).toBeVisible();
  });

  it("shows skeleton rows while the list loads", async () => {
    stubApi({ symbols: [symbol({ id: "a" })], listDelayMs: 50 });
    renderAt("/symbols");

    expect(await screen.findByRole("group", { name: "Loading symbols" })).toBeVisible();
    await waitFor(() =>
      expect(screen.queryByRole("group", { name: "Loading symbols" })).toBeNull(),
    );
  });

  it("keeps the newer price when the opening refresh answers with an older one", async () => {
    stubApi({
      symbols: [symbol({ id: "a" })],
      refreshPrice: {
        price: "10.0000",
        as_of: "2026-11-01T10:00:00Z",
        data_age_seconds: 99999,
        source: "quote",
      },
    });
    renderAt("/symbols");
    const tracked = within(await waitFor(() => row("Example S&P 500 UCITS ETF")));

    await waitFor(() => expect(tracked.getByText(/€ 98,31/)).toBeVisible());
    expect(tracked.queryByText(/€ 10,00/)).toBeNull();
  });

  it("shows the list's price after a refetch when the as_of values are equal", async () => {
    const priced = (price: string, age: number): Symbol["latest_price"] => ({
      price,
      as_of: "2026-11-24T10:00:00Z",
      data_age_seconds: age,
      source: "quote",
    });
    const api: Api = {
      symbols: [symbol({ id: "a", latest_price: priced("98.3100", 7200) })],
      refreshPrice: priced("98.3100", 7200),
      onList: (n) => {
        if (n >= 2) api.symbols = [symbol({ id: "a", latest_price: priced("99.0000", 10800) })];
      },
    };
    stubApi(api);
    renderAt("/symbols");
    const tracked = within(await waitFor(() => row("Example S&P 500 UCITS ETF")));

    await waitFor(() => expect(tracked.getByText("€ 99,00")).toBeVisible());
    expect(tracked.queryByText("€ 98,31")).toBeNull();
  });

  it("shows the backfilling badge while a backfill runs, polls, then drops it", async () => {
    const api: Api = {
      symbols: [symbol({ id: "a", backfill_state: "pending" })],
      onList: (n) => {
        if (n >= 3) api.symbols = [symbol({ id: "a", backfill_state: "complete" })];
      },
    };
    stubApi(api);
    renderAt("/symbols");

    const tracked = within(await waitFor(() => row("Example S&P 500 UCITS ETF")));
    expect(tracked.getByText("Backfilling history")).toBeVisible();
    await waitFor(() => expect(tracked.queryByText("Backfilling history")).toBeNull());
  });

  it("marks a failed backfill with an error badge", async () => {
    stubApi({ symbols: [symbol({ id: "a", backfill_state: "failed" })] });
    renderAt("/symbols");

    expect(
      within(await waitFor(() => row("Example S&P 500 UCITS ETF"))).getByText("History failed"),
    ).toBeVisible();
  });

  it("shows an empty state when nothing is tracked", async () => {
    stubApi({ symbols: [] });
    renderAt("/symbols");

    expect(await screen.findByRole("heading", { name: "No symbols yet" })).toBeVisible();
    expect(screen.getByText("Search above to add one.")).toBeVisible();
  });

  it("shows an error alert when the list cannot load", async () => {
    stubApi({ symbols: [] });
    const fetchMock = vi.mocked(fetch);
    const inner = fetchMock.getMockImplementation()!;
    fetchMock.mockImplementation(async (input, init) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      if (request.method === "GET" && new URL(request.url).pathname === "/api/v1/symbols")
        return problem(500, "boom");
      return inner(input, init);
    });
    renderAt("/symbols");

    expect(await screen.findByRole("alert")).toHaveTextContent("Could not load symbols.");
  });

  it("removes a symbol only after confirmation", async () => {
    const { calls } = stubApi({ symbols: [symbol({ id: "a" })] });
    renderAt("/symbols");
    const tracked = within(await waitFor(() => row("Example S&P 500 UCITS ETF")));

    fireEvent.click(tracked.getByRole("button", { name: "Remove Example S&P 500 UCITS ETF" }));
    const dialog = await screen.findByRole("alertdialog");
    expect(within(dialog).getByText("Remove Example S&P 500 UCITS ETF?")).toBeVisible();
    expect(within(dialog).getByText("Its stored prices are deleted too.")).toBeVisible();
    expect(calls.some((c) => c.startsWith("DELETE"))).toBe(false);
    fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(calls.some((c) => c.startsWith("DELETE"))).toBe(false);

    fireEvent.click(tracked.getByRole("button", { name: "Remove Example S&P 500 UCITS ETF" }));
    fireEvent.click(
      within(await screen.findByRole("alertdialog")).getByRole("button", {
        name: "Confirm remove",
      }),
    );

    expect(await screen.findByRole("heading", { name: "No symbols yet" })).toBeVisible();
    expect(calls).toContain("DELETE /api/v1/symbols/a");
  });

  it("shows why a removal was refused", async () => {
    stubApi({
      symbols: [symbol({ id: "a" })],
      removeResponse: () => problem(409, "This symbol has transactions."),
    });
    renderAt("/symbols");
    const tracked = within(await waitFor(() => row("Example S&P 500 UCITS ETF")));

    fireEvent.click(tracked.getByRole("button", { name: "Remove Example S&P 500 UCITS ETF" }));
    fireEvent.click(
      within(await screen.findByRole("alertdialog")).getByRole("button", {
        name: "Confirm remove",
      }),
    );

    expect(await screen.findByRole("alert")).toHaveTextContent("This symbol has transactions.");
  });
});

describe("Symbols page: search and add", () => {
  it("shows the card with its label, help text and the empty-search block", async () => {
    stubApi({ symbols: [] });
    renderAt("/symbols");

    const box = await screen.findByRole("searchbox", { name: SEARCHBOX });
    expect(box).toHaveAttribute("placeholder", "Search by name, ticker or ISIN");
    expect(
      screen.getByText(
        "Add the exact listing you hold: the same fund can trade on several exchanges and in several currencies. Only EUR listings can be added.",
      ),
    ).toBeVisible();
    expect(screen.getByRole("heading", { name: "Search to add a symbol" })).toBeVisible();
    expect(screen.getByText(/for example “S&P 500” or “XS0000FAKE01”/)).toBeVisible();
  });

  it("opens with the ISIN the Import sent in the search field, and searches for it", async () => {
    stubApi({ symbols: [], listings: [xetra] });
    renderAt("/symbols?q=IE00FAKE0001");

    const box = await screen.findByRole("searchbox", { name: SEARCHBOX });
    expect(box).toHaveValue("IE00FAKE0001");
    const table = await resultsTable();
    expect(table).toHaveAccessibleName(/1 listing for “IE00FAKE0001”/);
  });

  it("shows one ETF on two exchanges as two table rows with the listing fields", async () => {
    stubApi({ symbols: [], listings: [xetra, lse] });
    renderAt("/symbols");
    await screen.findByRole("searchbox");

    search("EXS5");

    const table = await resultsTable();
    expect(within(table).getByRole("columnheader", { name: "Fund" })).toBeVisible();
    const rows = within(table).getAllByRole("row").slice(1);
    expect(rows).toHaveLength(2);
    expect(table).toHaveAccessibleName(/2 listings for “EXS5”. The same fund appears once/);
    expect(rows[0]).toHaveTextContent("Example S&P 500 UCITS ETF");
    expect(rows[0]).toHaveTextContent("IE00FAKE0001");
    expect(rows[0]).toHaveTextContent("XETRA (XETR)");
    expect(rows[0]).toHaveTextContent("EXS5");
    expect(rows[0]).toHaveTextContent("EUR");
    expect(rows[1]).toHaveTextContent("London Stock Exchange (XLON)");
    expect(rows[1]).toHaveTextContent("USD");
  });

  it("shows the count line as a label, not a heading, and the empty heading at 14px", async () => {
    stubApi({ symbols: [], listings: [xetra] });
    renderAt("/symbols");
    await screen.findByRole("searchbox");
    expect(screen.getByRole("heading", { name: "Search to add a symbol" })).toHaveClass(
      "text-card-title",
    );

    search("EXS5");

    await resultsTable();
    expect(screen.queryByRole("heading", { name: /listing for/ })).toBeNull();
  });

  it("shows a skeleton table while searching", async () => {
    stubApi({ symbols: [], listings: [xetra], searchDelayMs: 100 });
    renderAt("/symbols");
    await screen.findByRole("searchbox");

    search("EXS5");

    const busy = await screen.findByRole("table", { name: "Searching listings…" });
    expect(busy).toHaveAttribute("aria-busy", "true");
    await resultsTable();
    expect(screen.queryByRole("table", { name: "Searching listings…" })).toBeNull();
  });

  it("debounces: one search request for fast typing, none under two characters", async () => {
    const { calls } = stubApi({ symbols: [], listings: [xetra] });
    renderAt("/symbols");
    await screen.findByRole("searchbox");

    search("E");
    search("EX");
    search("EXS");
    await resultsTable();

    expect(calls.filter((c) => c.includes("/symbols/search"))).toEqual([
      "GET /api/v1/symbols/search?q=EXS",
    ]);
  });

  it("disables Add for a non-EUR listing and says why next to the button", async () => {
    stubApi({ symbols: [], listings: [xetra, lse] });
    renderAt("/symbols");
    await screen.findByRole("searchbox");
    search("EXS5");

    const table = await resultsTable();
    const [eur, usd] = within(table).getAllByRole("row").slice(1);
    expect(
      within(eur).getByRole("button", { name: "Add Example S&P 500 UCITS ETF, XETRA, EUR" }),
    ).toBeEnabled();
    const blocked = within(usd).getByRole("button", {
      name: "Add Example S&P 500 UCITS ETF, London Stock Exchange, USD",
    });
    expect(blocked).toBeDisabled();
    expect(blocked).toHaveAccessibleDescription("Only EUR listings can be added");
    expect(within(usd).getByText("USD").closest("[data-variant]")).toHaveAttribute(
      "data-variant",
      "error",
    );
    expect(within(eur).getByText("EUR").closest("[data-variant]")).toHaveAttribute(
      "data-variant",
      "outline",
    );
  });

  it("shows an Added badge for a listing that is already tracked", async () => {
    stubApi({
      symbols: [],
      listings: [{ ...xetra, can_add: false, reason: "Already added", symbol_id: "a" }],
    });
    renderAt("/symbols");
    await screen.findByRole("searchbox");
    search("EXS5");

    const table = await resultsTable();
    expect(within(table).getByText("Added").closest("[data-variant]")).toHaveAttribute(
      "data-variant",
      "success",
    );
    expect(within(table).queryByRole("button")).toBeNull();
    expect(within(table).queryByText("Already added")).toBeNull();
  });

  it("adds the exact listing, toasts it, highlights its row and shows it in the table", async () => {
    const { bodies } = stubApi({ symbols: [], listings: [xetra, lse], trackFromSymbols: true });
    renderAt("/symbols");
    await screen.findByRole("searchbox");
    search("EXS5");
    const results = await resultsTable();

    fireEvent.click(
      within(results).getByRole("button", { name: "Add Example S&P 500 UCITS ETF, XETRA, EUR" }),
    );

    expect(await screen.findByText("Symbol added")).toBeVisible();
    expect(
      screen.getByText(
        "Example S&P 500 UCITS ETF · XETRA · EUR. Loading full price history in the background.",
      ),
    ).toBeVisible();
    expect(bodies).toEqual([{ isin: "IE00FAKE0001", exchange: "XETR", ticker: "EXS5" }]);
    const added = await screen.findByRole("table", { name: "Added symbols" });
    expect(
      within(added).getByRole("link", { name: "Example S&P 500 UCITS ETF" }).closest("tr"),
    ).toHaveAttribute("data-emphasis", "current");
    await waitFor(() => expect(within(results).getByText("Added")).toBeVisible());
  });

  it("offers Add again after the added symbol is removed", async () => {
    stubApi({ symbols: [], listings: [xetra], trackFromSymbols: true });
    renderAt("/symbols");
    await screen.findByRole("searchbox");
    search("EXS5");
    const results = await resultsTable();
    fireEvent.click(within(results).getByRole("button", { name: /^Add Example/ }));
    await waitFor(() => expect(within(results).getByText("Added")).toBeVisible());

    fireEvent.click(
      await screen.findByRole("button", { name: "Remove Example S&P 500 UCITS ETF" }),
    );
    fireEvent.click(
      within(await screen.findByRole("alertdialog")).getByRole("button", {
        name: "Confirm remove",
      }),
    );

    await waitFor(() =>
      expect(within(results).getByRole("button", { name: /^Add Example/ })).toBeEnabled(),
    );
  });

  it("shows 'already added' on a 409", async () => {
    stubApi({
      symbols: [],
      listings: [xetra],
      addResponse: () => problem(409, "This listing is already added."),
    });
    renderAt("/symbols");
    await screen.findByRole("searchbox");
    search("EXS5");
    const results = await resultsTable();

    fireEvent.click(within(results).getByRole("button", { name: /^Add Example/ }));

    expect(await screen.findByRole("alert")).toHaveTextContent("This listing is already added.");

    search("EXS");
    expect(screen.queryByText("This listing is already added.")).toBeNull();
  });

  it("shows the no-results block and Clear search empties the field", async () => {
    stubApi({ symbols: [], listings: [] });
    renderAt("/symbols");
    const box = await screen.findByRole("searchbox");

    search("nothing");

    expect(
      await screen.findByRole("heading", { name: "No listings found for “nothing”" }),
    ).toBeVisible();
    expect(
      screen.getByText(/Check the spelling, or try the ticker or part of the fund name/),
    ).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Clear search" }));
    expect(box).toHaveValue("");
    expect(box).toHaveFocus();
    expect(screen.getByRole("heading", { name: "Search to add a symbol" })).toBeVisible();
  });

  it("says search is unavailable when the provider is down", async () => {
    stubApi({ symbols: [], searchStatus: 503 });
    renderAt("/symbols");
    await screen.findByRole("searchbox");

    search("EXS5");

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Symbol search is unavailable right now.",
    );
  });
});

describe("Dashboard entry point", () => {
  it("links to the Symbols page", async () => {
    stubApi({ symbols: [] });
    renderAt("/");

    // The sidebar footer has its own "Search symbols" entry; this is the Dashboard tile's.
    const main = await screen.findByRole("main");
    const link = await within(main).findByRole("link", { name: "Search symbols" });
    expect(link).toHaveAttribute("href", "/symbols");
  });
});
