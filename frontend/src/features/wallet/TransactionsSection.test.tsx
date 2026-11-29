import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

const tx = (over: Record<string, unknown>) => ({
  id: "tx-1",
  type: "buy",
  trade_date: "2026-03-01",
  symbol_id: "sym-1",
  symbol_name: "Example S&P 500 UCITS ETF (Acc)",
  ticker: "EXSP",
  quantity: "40.000000",
  price: "80.0000",
  amount: "3200.00",
  fees: "1.50",
  source: "manual",
  external_reference: null,
  ...over,
});

const holdings = {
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
  incomplete: false,
};

type Page = { items: unknown[]; next_cursor: string | null };

type Api = {
  pages?: (url: URL) => Page;
  symbolPages?: (url: URL) => Page;
  onDelete?: (id: string) => Response;
};

function stubApi(api: Api) {
  const calls: string[] = [];
  const listUrls: URL[] = [];
  const writes: { key: string; body: unknown }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const url = new URL(request.url);
      const key = `${request.method} ${url.pathname}`;
      calls.push(key);
      if (key === "GET /api/v1/auth/registration") return json({ open: false });
      if (key === "GET /api/v1/auth/session") return json({ identifier: "owner@example.com" });
      if (key === "GET /api/v1/notifications/unread-count") return json({ count: 0 });
      if (key === "GET /api/v1/system/status") return json({ status: "ok", database: "ready" });
      if (key === "POST /api/v1/symbols/quotes/refresh") return json([]);
      if (key === "GET /api/v1/holdings") return json(holdings);
      if (key === "GET /api/v1/symbols") {
        if (api.symbolPages) return json(api.symbolPages(url));
        return json({
          items: [
            {
              id: "sym-1",
              name: "Example S&P 500 UCITS ETF (Acc)",
              ticker: "EXSP",
              isin: "XS0000FAKE01",
            },
            {
              id: "sym-2",
              name: "Example Tech Sector UCITS ETF",
              ticker: "EXTC",
              isin: "XS0000FAKE02",
            },
          ],
          next_cursor: null,
        });
      }
      if (key === "GET /api/v1/transactions") {
        listUrls.push(url);
        return json(api.pages ? api.pages(url) : { items: [tx({})], next_cursor: null });
      }
      if (key === "POST /api/v1/transactions" || key === "PUT /api/v1/transactions/tx-1") {
        writes.push({ key, body: await request.json() });
        return json(tx({}), key.startsWith("POST") ? 201 : 200);
      }
      if (key === "POST /api/v1/transactions/preview") return json({ amount: "3200.00" });
      if (key.startsWith("GET /api/v1/holdings/")) return json({ shares: "40.000000" });
      if (key === "DELETE /api/v1/transactions/tx-1") {
        return api.onDelete ? api.onDelete("tx-1") : new Response(null, { status: 204 });
      }
      throw new Error(`unexpected request ${key}`);
    }),
  );
  return { calls, listUrls, writes };
}

function renderWallet(path = "/wallet") {
  const router = createAppRouter(createMemoryHistory({ initialEntries: [path] }));
  render(<App router={router} />);
  return router;
}

const txTable = async () => within(await screen.findByRole("table", { name: "Transactions" }));
const NAME = "Example S&P 500 UCITS ETF (Acc)";

/** Opens one of the filter selects and picks an option. */
async function chooseFilter(label: string, option: string) {
  fireEvent.keyDown(await screen.findByRole("combobox", { name: label }), { key: "Enter" });
  fireEvent.click(await screen.findByRole("option", { name: option }));
}

describe("Transactions table", () => {
  it("shows each Transaction with its badges, formatted values and dashes", async () => {
    stubApi({
      pages: () => ({
        items: [
          tx({}),
          tx({
            id: "tx-2",
            type: "dividend",
            quantity: null,
            price: null,
            amount: "12.50",
            fees: "0.00",
            source: "degiro_import",
            trade_date: "2026-02-10",
          }),
          tx({
            id: "tx-3",
            type: "fee",
            symbol_id: null,
            symbol_name: null,
            ticker: null,
            quantity: null,
            price: null,
            amount: "2.00",
            fees: "0.00",
            source: "ibkr_import",
          }),
        ],
        next_cursor: null,
      }),
    });
    renderWallet();

    const table = await txTable();
    const [buy, dividend, fee] = table.getAllByRole("row").slice(1);
    const cells = (row: HTMLElement) =>
      within(row)
        .getAllByRole("cell")
        .map((c) => c.textContent?.replace(/\u00a0/g, " "));
    expect(cells(buy!)).toEqual([
      "1 mrt 2026",
      "Buy",
      NAME,
      "40",
      "€ 80,00",
      "€ 3.200,00",
      "€ 1,50",
      "Manual",
      "",
    ]);
    expect(within(buy!).queryByText("EXSP")).toBeNull();
    expect(cells(dividend!).slice(1, 8)).toEqual([
      "Dividend",
      NAME,
      "\u2014",
      "\u2014",
      "€ 12,50",
      "\u2014",
      "DEGIRO import",
    ]);
    expect(cells(fee!).slice(1, 8)).toEqual([
      "Fee",
      "\u2014",
      "\u2014",
      "\u2014",
      "€ 2,00",
      "\u2014",
      "IBKR import",
    ]);
    expect(within(buy!).getByText("Buy")).toHaveAttribute("data-variant", "outline");
    expect(within(dividend!).getByText("Dividend")).toHaveAttribute("data-variant", "secondary");
    expect(within(buy!).getByText("Manual").closest("[data-slot=badge]")).toHaveAttribute(
      "data-variant",
      "outline",
    );
    expect(
      within(dividend!).getByText("DEGIRO import").closest("[data-slot=badge]"),
    ).toHaveAttribute("data-variant", "secondary");
  });

  it("marks Date as the newest-first order and keeps the Actions heading for screen readers", async () => {
    stubApi({});
    renderWallet();

    const table = await txTable();
    expect(table.getByRole("columnheader", { name: "Date" })).toHaveAttribute(
      "aria-sort",
      "descending",
    );
    expect(table.getByRole("columnheader", { name: "Actions" })).toBeInTheDocument();
  });

  it("offers pen and bin icon buttons that name the Transaction", async () => {
    stubApi({});
    renderWallet();

    const table = await txTable();
    const edit = table.getByRole("button", { name: `Edit buy of ${NAME} on 1 mrt 2026` });
    const remove = table.getByRole("button", { name: `Delete buy of ${NAME} on 1 mrt 2026` });
    expect(edit).toHaveAttribute("data-variant", "ghost");
    expect(edit).toHaveAttribute("data-size", "icon");
    expect(edit).toHaveTextContent("");
    expect(remove).toHaveAttribute("data-variant", "ghost");
  });

  it("sends the filters from the URL and writes a changed filter back to it", async () => {
    const { listUrls } = stubApi({});
    const router = renderWallet("/wallet?type=sell&from=2026-01-01");

    await txTable();
    expect(listUrls[0]!.searchParams.get("type")).toBe("sell");
    expect(listUrls[0]!.searchParams.get("from")).toBe("2026-01-01");
    expect(screen.getByRole("combobox", { name: "Filter by type" })).toHaveTextContent("Sell");
    expect(screen.getByRole("button", { name: "Filter by date range" })).toHaveTextContent(
      "From 1 jan 2026",
    );

    await chooseFilter("Filter by source", "Manual");
    await waitFor(() => expect(router.state.location.search).toMatchObject({ source: "manual" }));
    await chooseFilter("Filter by symbol", "Example Tech Sector UCITS ETF");
    await waitFor(() => expect(router.state.location.search).toMatchObject({ symbol: "sym-2" }));
    fireEvent.click(screen.getByRole("button", { name: "Filter by date range" }));
    fireEvent.change(screen.getByLabelText("To"), { target: { value: "2026-06-30" } });

    await waitFor(() => {
      const last = listUrls[listUrls.length - 1]!.searchParams;
      expect(last.get("source")).toBe("manual");
      expect(last.get("symbol")).toBe("sym-2");
      expect(last.get("to")).toBe("2026-06-30");
      expect(last.get("type")).toBe("sell");
    });
    expect(router.state.location.search).toMatchObject({
      type: "sell",
      source: "manual",
      symbol: "sym-2",
      from: "2026-01-01",
      to: "2026-06-30",
    });
  });

  it("names the empty filters All symbols, All types, All sources and All dates", async () => {
    stubApi({});
    renderWallet();

    const filters = within(await screen.findByRole("group", { name: "Filter transactions" }));
    expect(filters.getByRole("combobox", { name: "Filter by symbol" })).toHaveTextContent(
      "All symbols",
    );
    expect(filters.getByRole("combobox", { name: "Filter by type" })).toHaveTextContent(
      "All types",
    );
    expect(filters.getByRole("combobox", { name: "Filter by source" })).toHaveTextContent(
      "All sources",
    );
    expect(filters.getByRole("button", { name: "Filter by date range" })).toHaveTextContent(
      "All dates",
    );
    expect(filters.queryByRole("button", { name: "Clear filters" })).toBeNull();
  });

  it("clears every filter with the Clear filters link", async () => {
    stubApi({});
    const router = renderWallet("/wallet?type=buy&source=manual");

    const filters = within(await screen.findByRole("group", { name: "Filter transactions" }));
    fireEvent.click(filters.getByRole("button", { name: "Clear filters" }));

    await waitFor(() => expect(router.state.location.search).toEqual({}));
  });

  it("asks for 10 transactions per load and uses the section title size", async () => {
    const { listUrls } = stubApi({ pages: () => ({ items: [tx({})], next_cursor: null }) });
    renderWallet();

    await txTable();
    expect(listUrls.every((u) => u.searchParams.get("limit") === "10")).toBe(true);
    expect(screen.getByRole("heading", { name: "Transactions" })).toHaveClass("text-section-title");
  });

  it("loads the next page under the rows with Load more", async () => {
    const { listUrls } = stubApi({
      pages: (url) =>
        url.searchParams.get("cursor") === "c2"
          ? { items: [tx({ id: "tx-2", symbol_name: "Second page ETF" })], next_cursor: null }
          : { items: [tx({ id: "tx-0", symbol_name: "First page ETF" })], next_cursor: "c2" },
    });
    renderWallet();

    const table = await txTable();
    expect(table.getByText("First page ETF")).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Load more" }));

    expect(await table.findByText("Second page ETF")).toBeVisible();
    expect(table.getByText("First page ETF")).toBeVisible();
    expect(listUrls.at(-1)!.searchParams.get("cursor")).toBe("c2");
    expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
    expect(screen.queryByRole("button", { name: /Previous|Next/ })).toBeNull();
  });

  it("starts again from the first page when a filter changes", async () => {
    const { listUrls } = stubApi({
      pages: (url) =>
        url.searchParams.get("cursor") === "c2"
          ? { items: [tx({ id: "tx-2" })], next_cursor: null }
          : { items: [tx({ id: "tx-0" })], next_cursor: "c2" },
    });
    const router = renderWallet();
    await txTable();
    fireEvent.click(screen.getByRole("button", { name: "Load more" }));
    await waitFor(() => expect(listUrls.at(-1)!.searchParams.get("cursor")).toBe("c2"));

    await chooseFilter("Filter by type", "Buy");

    await waitFor(() => expect(router.state.location.search).toEqual({ type: "buy" }));
    await waitFor(() => expect(listUrls.at(-1)!.searchParams.get("type")).toBe("buy"));
    expect(listUrls.at(-1)!.searchParams.get("cursor")).toBeNull();
  });

  it("lists every Symbol in the filter, past the first page of 100", async () => {
    stubApi({
      symbolPages: (url) =>
        url.searchParams.get("cursor") === "s2"
          ? {
              items: [{ id: "sym-101", name: "Symbol number 101", ticker: "S101", isin: "X1" }],
              next_cursor: null,
            }
          : {
              items: [{ id: "sym-1", name: "Symbol one", ticker: "S1", isin: "X2" }],
              next_cursor: "s2",
            },
    });
    renderWallet();
    await txTable();
    // The second page of Symbols has been asked for.
    await waitFor(() =>
      expect(
        vi
          .mocked(fetch)
          .mock.calls.some(([r]) => r instanceof Request && r.url.includes("cursor=s2")),
      ).toBe(true),
    );

    fireEvent.keyDown(screen.getByRole("combobox", { name: "Filter by symbol" }), {
      key: "Enter",
    });
    expect(await screen.findByRole("option", { name: "Symbol number 101" })).toBeVisible();
    expect(screen.getByRole("option", { name: "Symbol one" })).toBeVisible();
  });

  it("keeps the header row when the filters match nothing, and offers to clear them", async () => {
    stubApi({ pages: () => ({ items: [], next_cursor: null }) });
    const router = renderWallet("/wallet?type=fee");

    const table = await txTable();
    expect(table.getByRole("columnheader", { name: "Quantity" })).toBeVisible();
    const sentence = await screen.findByText("No transactions match these filters.");
    expect(sentence).toBeVisible();
    expect(sentence.tagName).toBe("P");
    expect(sentence).toHaveClass("text-muted-foreground");
    expect(
      screen.queryByRole("heading", { name: "No transactions match these filters." }),
    ).toBeNull();
    const clears = screen.getAllByRole("button", { name: "Clear filters" });
    expect(clears).toHaveLength(2);
    fireEvent.click(clears[1]!);

    await waitFor(() => expect(router.state.location.search).toEqual({}));
  });

  it("shows an error in the card when the list cannot load", async () => {
    stubApi({
      pages: () => {
        throw new Error("boom");
      },
    });
    renderWallet();

    expect(await screen.findByRole("alert")).toHaveTextContent("Could not load transactions.");
    expect(screen.getByRole("heading", { name: "Transactions" })).toBeVisible();
  });
});

describe("Deleting a Transaction", () => {
  it("names the Transaction and asks with a red Delete transaction button", async () => {
    stubApi({});
    renderWallet();

    fireEvent.click(await screen.findByRole("button", { name: /^Delete/ }));
    const dialog = await screen.findByRole("alertdialog", { name: "Delete this transaction?" });
    expect(dialog).toHaveAccessibleDescription(
      `Buy · 1 mrt 2026 · 40 × ${NAME} · €\u00a03.200,00 · Manual. Holdings and the plan are recalculated. This can't be undone.`,
    );
    expect(within(dialog).getByRole("button", { name: "Delete transaction" })).toHaveAttribute(
      "data-variant",
      "destructive",
    );
  });

  it("names a fee without a Symbol by what it has", async () => {
    stubApi({
      pages: () => ({
        items: [
          tx({
            type: "fee",
            symbol_id: null,
            symbol_name: null,
            quantity: null,
            price: null,
            amount: "4.50",
            source: "degiro_import",
            trade_date: "2026-10-31",
          }),
        ],
        next_cursor: null,
      }),
    });
    renderWallet();

    fireEvent.click(await screen.findByRole("button", { name: /^Delete/ }));
    expect(await screen.findByRole("alertdialog")).toHaveAccessibleDescription(
      "Fee · 31 okt 2026 · €\u00a04,50 · DEGIRO import. Holdings and the plan are recalculated. This can't be undone.",
    );
  });

  it("starts on Cancel and gives focus back to the opener on Escape", async () => {
    stubApi({});
    renderWallet();
    const opener = await screen.findByRole("button", { name: /^Delete/ });
    opener.focus();
    fireEvent.click(opener);

    const dialog = await screen.findByRole("alertdialog");
    await waitFor(() =>
      expect(within(dialog).getByRole("button", { name: "Cancel" })).toHaveFocus(),
    );
    fireEvent.keyDown(document.activeElement!, { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(opener).toHaveFocus();
  });

  it("asks first, then deletes and refreshes the list and the holdings", async () => {
    const { calls } = stubApi({});
    renderWallet();

    fireEvent.click(await screen.findByRole("button", { name: /^Delete/ }));
    const dialog = await screen.findByRole("alertdialog");
    expect(calls).not.toContain("DELETE /api/v1/transactions/tx-1");

    const listBefore = calls.filter((c) => c === "GET /api/v1/transactions").length;
    const holdingsBefore = calls.filter((c) => c === "GET /api/v1/holdings").length;
    fireEvent.click(within(dialog).getByRole("button", { name: "Delete transaction" }));

    await waitFor(() => expect(calls).toContain("DELETE /api/v1/transactions/tx-1"));
    await waitFor(() => {
      expect(calls.filter((c) => c === "GET /api/v1/transactions").length).toBeGreaterThan(
        listBefore,
      );
      expect(calls.filter((c) => c === "GET /api/v1/holdings").length).toBeGreaterThan(
        holdingsBefore,
      );
    });
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
  });

  it("does nothing when the confirmation is cancelled", async () => {
    const { calls } = stubApi({});
    renderWallet();

    fireEvent.click(await screen.findByRole("button", { name: /^Delete/ }));
    fireEvent.click(
      within(await screen.findByRole("alertdialog")).getByRole("button", { name: "Cancel" }),
    );

    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(calls).not.toContain("DELETE /api/v1/transactions/tx-1");
  });

  it("shows a negative-holding refusal as a readable error", async () => {
    stubApi({
      onDelete: () =>
        json(
          {
            type: "negative-holding",
            title: "Unprocessable",
            status: 422,
            detail:
              "Selling 15.000000 shares on 2026-03-10 would leave a negative holding: only 2.500000 held then.",
            instance: "/api/v1/transactions/tx-1",
            held: "2.500000",
            requested: "15.000000",
            trade_date: "2026-03-10",
          },
          422,
        ),
    });
    renderWallet();

    fireEvent.click(await screen.findByRole("button", { name: /^Delete/ }));
    const dialog = await screen.findByRole("alertdialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Delete transaction" }));

    expect(await within(dialog).findByRole("alert")).toHaveTextContent(
      "You hold 2,5 shares on 10 mrt 2026; you can't sell 15.",
    );
    expect(screen.getByRole("alertdialog")).toBeVisible();
  });

  it("shows a 409 as a try-again message", async () => {
    stubApi({
      onDelete: () =>
        json(
          {
            type: "about:blank",
            title: "Conflict",
            status: 409,
            detail: "The ledger changed meanwhile; try again.",
          },
          409,
        ),
    });
    renderWallet();

    fireEvent.click(await screen.findByRole("button", { name: /^Delete/ }));
    const dialog = await screen.findByRole("alertdialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Delete transaction" }));

    expect(await within(dialog).findByRole("alert")).toHaveTextContent(
      "The ledger changed meanwhile; try again.",
    );
  });
});

describe("Add and edit from the Wallet", () => {
  it("opens the sheet from Add transaction, saves and refetches the list", async () => {
    const { writes, listUrls } = stubApi({});
    renderWallet();
    await txTable();
    const before = listUrls.length;

    fireEvent.click(screen.getByRole("button", { name: "Add transaction" }));
    const sheet = await screen.findByRole("dialog", { name: "Add transaction" });
    fireEvent.click(within(sheet).getByRole("radio", { name: "Dividend" }));
    fireEvent.change(within(sheet).getByLabelText("Date"), { target: { value: "2026-04-01" } });
    fireEvent.keyDown(within(sheet).getByRole("combobox", { name: "Symbol" }), { key: "Enter" });
    fireEvent.click(await screen.findByRole("option", { name: /^Example Tech Sector/ }));
    fireEvent.change(within(sheet).getByLabelText("Amount"), { target: { value: "12,50" } });
    fireEvent.click(within(sheet).getByRole("button", { name: "Add transaction" }));

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(writes).toEqual([
      {
        key: "POST /api/v1/transactions",
        body: { type: "dividend", trade_date: "2026-04-01", symbol_id: "sym-2", amount: "12.50" },
      },
    ]);
    await waitFor(() => expect(listUrls.length).toBeGreaterThan(before));
  });

  it("opens the sheet from a row's Edit with its values", async () => {
    const { writes } = stubApi({});
    renderWallet();

    fireEvent.click(await screen.findByRole("button", { name: /^Edit/ }));
    const sheet = await screen.findByRole("dialog", { name: "Edit transaction" });
    expect(within(sheet).getByLabelText("Quantity")).toHaveValue("40,000000");
    expect(within(sheet).getByRole("radio", { name: "Buy" })).toBeDisabled();
    fireEvent.change(within(sheet).getByLabelText("Quantity"), { target: { value: "35" } });
    fireEvent.click(within(sheet).getByRole("button", { name: "Save changes" }));

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(writes).toEqual([
      {
        key: "PUT /api/v1/transactions/tx-1",
        body: {
          type: "buy",
          trade_date: "2026-03-01",
          symbol_id: "sym-1",
          quantity: "35",
          price: "80.0000",
          fees: "1.50",
        },
      },
    ]);
  });

  it("closes on Escape and returns focus to the button", async () => {
    stubApi({});
    renderWallet();
    await txTable();
    const opener = screen.getByRole("button", { name: "Add transaction" });
    opener.focus();

    fireEvent.click(opener);
    await screen.findByRole("dialog", { name: "Add transaction" });
    fireEvent.keyDown(document.activeElement!, { key: "Escape" });

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(opener).toHaveFocus();
  });
});
