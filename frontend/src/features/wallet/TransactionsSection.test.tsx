import { createMemoryHistory } from "@tanstack/react-router";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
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
            { id: "sym-1", name: "Example S&P 500 UCITS ETF (Acc)", ticker: "EXSP" },
            { id: "sym-2", name: "Example Tech Sector UCITS ETF", ticker: "EXTC" },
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

/** The Symbol name also appears as a filter option, so look inside the table. */
const inTable = async () => within(await screen.findByRole("table"));
const NAME = "Example S&P 500 UCITS ETF (Acc)";

describe("Transactions table", () => {
  it("shows each Transaction with its type badge, formatted values and source", async () => {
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

    const buy = (await inTable()).getAllByText(NAME)[0].closest("tr") as HTMLElement;
    expect(within(buy).getByText("1 mrt 2026")).toBeVisible();
    expect(within(buy).getByText("Buy")).toBeVisible();
    expect(within(buy).getByText("40")).toBeVisible();
    expect(within(buy).getByText("€ 80,00")).toBeVisible();
    expect(within(buy).getByText("€ 3.200,00")).toBeVisible();
    expect(within(buy).getByText("€ 1,50")).toBeVisible();
    expect(within(buy).getByText("Manual")).toBeVisible();

    const dividend = within(screen.getByRole("table"))
      .getByText("Dividend")
      .closest("tr") as HTMLElement;
    expect(within(dividend).getByText("DEGIRO import")).toBeVisible();

    const fee = within(screen.getByRole("table")).getByText("Fee").closest("tr") as HTMLElement;
    expect(within(fee).getByText("IBKR import")).toBeVisible();
    expect(within(fee).getAllByText("–").length).toBeGreaterThanOrEqual(3);
  });

  it("sends the filters from the URL and writes a changed filter back to it", async () => {
    const { listUrls } = stubApi({});
    const router = renderWallet("/wallet?type=sell&from=2026-01-01");

    await inTable();
    expect(listUrls[0].searchParams.get("type")).toBe("sell");
    expect(listUrls[0].searchParams.get("from")).toBe("2026-01-01");
    expect(screen.getByLabelText("Type")).toHaveValue("sell");

    fireEvent.change(screen.getByLabelText("Source"), { target: { value: "manual" } });
    await waitFor(() => expect(router.state.location.search).toMatchObject({ source: "manual" }));
    fireEvent.change(await screen.findByLabelText("Symbol"), { target: { value: "sym-2" } });
    await waitFor(() => expect(router.state.location.search).toMatchObject({ symbol: "sym-2" }));
    fireEvent.change(screen.getByLabelText("To"), { target: { value: "2026-06-30" } });

    await waitFor(() => {
      const last = listUrls[listUrls.length - 1].searchParams;
      expect(last.get("source")).toBe("manual");
      expect(last.get("symbol")).toBe("sym-2");
      expect(last.get("to")).toBe("2026-06-30");
      expect(last.get("type")).toBe("sell");
    });
    expect(router.state.location.search).toMatchObject({
      type: "sell",
      source: "manual",
      symbol: "sym-2",
      to: "2026-06-30",
    });
  });

  it("steps back when deleting the only row of a later page empties it", async () => {
    let deleted = false;
    const { listUrls } = stubApi({
      pages: (url) => {
        if (url.searchParams.get("cursor") !== "c2")
          return { items: [tx({ id: "tx-0", symbol_name: "First page ETF" })], next_cursor: "c2" };
        return deleted ? { items: [], next_cursor: null } : { items: [tx({})], next_cursor: null };
      },
      onDelete: () => {
        deleted = true;
        return new Response(null, { status: 204 });
      },
    });
    renderWallet();

    await inTable();
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    await waitFor(() => expect(screen.queryByText("First page ETF")).toBeNull());
    fireEvent.click(await screen.findByRole("button", { name: /^Delete/ }));
    const dialog = await screen.findByRole("alertdialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Delete" }));

    expect(await screen.findByText("First page ETF")).toBeVisible();
    expect(screen.queryByText("No transactions yet.")).toBeNull();
    expect(listUrls[listUrls.length - 1].searchParams.get("cursor")).toBeNull();
  });

  it("pages with next_cursor and goes back to the previous page", async () => {
    const { listUrls } = stubApi({
      pages: (url) =>
        url.searchParams.get("cursor") === "c2"
          ? { items: [tx({ id: "tx-9", symbol_name: "Second page ETF" })], next_cursor: null }
          : { items: [tx({})], next_cursor: "c2" },
    });
    renderWallet();

    await inTable();
    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Next" }));

    expect(await screen.findByText("Second page ETF")).toBeVisible();
    expect(listUrls[listUrls.length - 1].searchParams.get("cursor")).toBe("c2");
    expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();

    fireEvent.click(screen.getByRole("button", { name: "Previous" }));
    expect((await inTable()).getByText(NAME)).toBeVisible();
    expect(within(screen.getByRole("table")).queryByText("Second page ETF")).toBeNull();
  });

  it("keeps the previous-page stack in the URL, so Previous works after a reload", async () => {
    stubApi({
      pages: (url) =>
        url.searchParams.get("cursor") === "c2"
          ? { items: [tx({ id: "tx-9", symbol_name: "Second page ETF" })], next_cursor: null }
          : { items: [tx({})], next_cursor: "c2" },
    });
    const first = renderWallet();
    await inTable();
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByText("Second page ETF")).toBeVisible();
    const href = first.state.location.href;
    cleanup();

    renderWallet(href);
    expect(await screen.findByText("Second page ETF")).toBeVisible();
    expect(screen.getByRole("button", { name: "Previous" })).toBeEnabled();
    fireEvent.click(screen.getByRole("button", { name: "Previous" }));
    await waitFor(() => expect(within(screen.getByRole("table")).getByText(NAME)).toBeVisible());
    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
  });

  it("drops the page and the previous-page stack when a filter changes", async () => {
    stubApi({
      pages: (url) =>
        url.searchParams.get("cursor") === "c2"
          ? { items: [tx({ id: "tx-9", symbol_name: "Second page ETF" })], next_cursor: null }
          : { items: [tx({})], next_cursor: "c2" },
    });
    const router = renderWallet();
    await inTable();
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    await screen.findByText("Second page ETF");

    fireEvent.change(screen.getByLabelText("Type"), { target: { value: "buy" } });

    await waitFor(() => expect(router.state.location.search).toEqual({ type: "buy" }));
  });

  it("lists every Symbol in the filter, past the first page of 100", async () => {
    stubApi({
      symbolPages: (url) =>
        url.searchParams.get("cursor") === "s2"
          ? {
              items: [{ id: "sym-101", name: "Symbol number 101", ticker: "S101" }],
              next_cursor: null,
            }
          : { items: [{ id: "sym-1", name: "Symbol one", ticker: "S1" }], next_cursor: "s2" },
    });
    renderWallet();

    const filter = await screen.findByRole("group", { name: "Filter transactions" });
    expect(await within(filter).findByRole("option", { name: "Symbol number 101" })).toBeVisible();
    expect(within(filter).getByRole("option", { name: "Symbol one" })).toBeVisible();
  });

  it("says so when the filters match nothing, and offers to clear them", async () => {
    stubApi({ pages: () => ({ items: [], next_cursor: null }) });
    renderWallet("/wallet?type=fee");

    expect(await screen.findByText("No transactions match these filters.")).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Clear filters" }));
    await waitFor(() => expect(screen.getByLabelText("Type")).toHaveValue(""));
  });

  it("says there are no transactions yet when nothing is filtered", async () => {
    stubApi({ pages: () => ({ items: [], next_cursor: null }) });
    renderWallet();

    expect(await screen.findByText("No transactions yet.")).toBeVisible();
  });

  it("shows an error when the list cannot load", async () => {
    stubApi({
      pages: () => {
        throw new Error("boom");
      },
    });
    renderWallet();

    expect(await screen.findByText("Could not load transactions.")).toBeVisible();
  });
});

describe("Deleting a Transaction", () => {
  it("keeps focus inside the delete dialog and gives it back to the opener", async () => {
    stubApi({});
    renderWallet();
    const opener = await screen.findByRole("button", { name: /^Delete/ });
    opener.focus();
    fireEvent.click(opener);

    const dialog = await screen.findByRole("alertdialog");
    const cancel = within(dialog).getByRole("button", { name: "Cancel" });
    const confirm = within(dialog).getByRole("button", { name: "Delete" });
    await waitFor(() => expect(cancel).toHaveFocus());
    confirm.focus();
    fireEvent.keyDown(confirm, { key: "Tab" });
    expect(cancel).toHaveFocus();
    fireEvent.keyDown(cancel, { key: "Tab", shiftKey: true });
    expect(confirm).toHaveFocus();

    fireEvent.keyDown(confirm, { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(opener).toHaveFocus();
  });

  it("asks first, then deletes and refreshes the list and the holdings", async () => {
    const { calls } = stubApi({});
    renderWallet();

    fireEvent.click(await screen.findByRole("button", { name: /^Delete/ }));
    const dialog = await screen.findByRole("alertdialog");
    expect(within(dialog).getByText(/Delete this buy/)).toBeVisible();
    expect(calls).not.toContain("DELETE /api/v1/transactions/tx-1");

    const listBefore = calls.filter((c) => c === "GET /api/v1/transactions").length;
    const holdingsBefore = calls.filter((c) => c === "GET /api/v1/holdings").length;
    fireEvent.click(within(dialog).getByRole("button", { name: "Delete" }));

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

    expect(screen.queryByRole("alertdialog")).toBeNull();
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
    fireEvent.click(within(dialog).getByRole("button", { name: "Delete" }));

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
    fireEvent.click(within(dialog).getByRole("button", { name: "Delete" }));

    expect(await within(dialog).findByRole("alert")).toHaveTextContent(
      "The ledger changed meanwhile; try again.",
    );
  });
});

describe("Add and edit from the Wallet", () => {
  it("opens the sheet from Add transaction, saves and refetches the list", async () => {
    const { writes, listUrls } = stubApi({});
    renderWallet();
    await inTable();
    const before = listUrls.length;

    fireEvent.click(screen.getByRole("button", { name: "Add transaction" }));
    const sheet = await screen.findByRole("dialog", { name: "Add transaction" });
    await within(sheet).findByRole("option", { name: "Example Tech Sector UCITS ETF" });
    fireEvent.change(within(sheet).getByLabelText("Type"), { target: { value: "dividend" } });
    fireEvent.change(within(sheet).getByLabelText("Date"), { target: { value: "2026-04-01" } });
    fireEvent.change(within(sheet).getByLabelText("Symbol"), { target: { value: "sym-2" } });
    fireEvent.change(within(sheet).getByLabelText("Amount"), { target: { value: "12,50" } });
    fireEvent.click(within(sheet).getByRole("button", { name: "Save" }));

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
    expect(within(sheet).getByLabelText("Type")).toBeDisabled();
    fireEvent.change(within(sheet).getByLabelText("Quantity"), { target: { value: "35" } });
    fireEvent.click(within(sheet).getByRole("button", { name: "Save" }));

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

  it("closes on Escape pressed where the focus is and returns focus to the button", async () => {
    stubApi({});
    renderWallet();
    await inTable();
    const opener = screen.getByRole("button", { name: "Add transaction" });
    opener.focus();

    fireEvent.click(opener);
    await screen.findByRole("dialog", { name: "Add transaction" });
    fireEvent.keyDown(document.activeElement!, { key: "Escape" });

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(opener).toHaveFocus();
  });
});
