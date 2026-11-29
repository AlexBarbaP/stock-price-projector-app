import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import { TransactionFormSheet } from "./TransactionFormSheet";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

const saved = {
  id: "tx-9",
  type: "buy",
  trade_date: "2026-03-01",
  symbol_id: "sym-1",
  quantity: "40.000000",
  price: "80.0000",
  amount: "3200.00",
  fees: "1.50",
  source: "manual",
  external_reference: null,
};

// Bodies as the backend answers them (captured from POST /api/v1/transactions): a
// ValidationProblem from `validation_problem` or pydantic (`loc` starts with "body", a trade
// field has the type tag in between), and the negative-holding problem with 6 dp strings.
const problem = (status: number, detail: string, extra: Record<string, unknown> = {}) => ({
  type: "about:blank",
  title: status === 409 ? "Conflict" : "Unprocessable Content",
  status,
  detail,
  instance: "/api/v1/transactions",
  ...extra,
});
const fieldProblem = (loc: string[], msg: string, type: string) =>
  problem(422, "Request validation failed.", { errors: [{ loc, msg, type }] });
const negativeHolding = problem(
  422,
  "Selling 55.000000 shares on 2026-03-01 would leave a negative holding: only 40.000000 held then.",
  {
    type: "negative-holding",
    held: "40.000000",
    requested: "55.000000",
    trade_date: "2026-03-01",
  },
);

type Sent = { method: string; path: string; body: unknown };

/** The preview requests of the last `stubApi`, kept apart from the saves in `sent`. */
let previews: Sent[] = [];

/** The query strings of the Holding requests of the last `stubApi`. */
let holdingQueries: string[] = [];

/** When set, the Symbols come in two pages instead of one. */
let pagedSymbols = false;

const SYMBOLS = [
  { id: "sym-1", name: "Example S&P 500 UCITS ETF (Acc)", ticker: "EXSP", isin: "XS0000FAKE01" },
  { id: "sym-2", name: "Example Tech Sector UCITS ETF", ticker: "EXTC", isin: "XS0000FAKE02" },
];

function stubApi(answer?: (sent: Sent) => Response) {
  const sent: Sent[] = [];
  previews = [];
  holdingQueries = [];
  pagedSymbols = false;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const url = new URL(request.url);
      if (request.method === "GET" && url.pathname === "/api/v1/symbols") {
        if (pagedSymbols) {
          return url.searchParams.get("cursor") === "s2"
            ? json({
                items: [
                  { id: "sym-101", name: "Symbol number 101", ticker: "S101", isin: "XS0101" },
                ],
                next_cursor: null,
              })
            : json({
                items: [{ id: "sym-1", name: "Symbol one", ticker: "S1", isin: "XS0001" }],
                next_cursor: "s2",
              });
        }
        return json({ items: SYMBOLS, next_cursor: null });
      }
      if (request.method === "GET" && url.pathname === "/api/v1/holdings/sym-1") {
        holdingQueries.push(url.search);
        return json({ symbol_id: "sym-1", shares: "40.000000" });
      }
      if (request.method === "GET" && url.pathname.startsWith("/api/v1/holdings/")) {
        return json(problem(404, "No transactions for this Symbol."), 404);
      }
      const text = await request.text();
      if (url.pathname === "/api/v1/transactions/preview") {
        const body = JSON.parse(text);
        previews.push({ method: "POST", path: url.pathname + url.search, body });
        if (body.type === "sell" && body.quantity === "55") return json(negativeHolding, 422);
        return json({ amount: body.quantity === "40" ? "3200.00" : "1234.57" });
      }
      const entry = {
        method: request.method,
        path: url.pathname,
        body: text ? JSON.parse(text) : undefined,
      };
      sent.push(entry);
      return answer ? answer(entry) : json(saved, request.method === "POST" ? 201 : 200);
    }),
  );
  return sent;
}

function renderSheet(props: Partial<React.ComponentProps<typeof TransactionFormSheet>> = {}) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const invalidate = vi.spyOn(queryClient, "invalidateQueries");
  const onClose = vi.fn();
  const onSaved = vi.fn();
  render(
    <QueryClientProvider client={queryClient}>
      <TransactionFormSheet mode="add" onClose={onClose} onSaved={onSaved} {...props} />
    </QueryClientProvider>,
  );
  return { onClose, onSaved, invalidate };
}

const field = (name: string) => screen.getByLabelText(name);
const fill = (name: string, value: string) => fireEvent.change(field(name), { target: { value } });
const pickType = (name: string) => fireEvent.click(screen.getByRole("radio", { name }));
const symbolSelect = (name: string | RegExp = /^Symbol/) => screen.getByRole("combobox", { name });
async function chooseSymbol(option: string | RegExp) {
  fireEvent.keyDown(symbolSelect(), { key: "Enter" });
  fireEvent.click(await screen.findByRole("option", { name: option }));
}
const submit = (name = "Add transaction") => fireEvent.click(screen.getByRole("button", { name }));

async function fillBuy() {
  fill("Date", "2026-03-01");
  await chooseSymbol(/^Example S&P 500/);
  fill("Quantity", "40");
  fill("Price", "80,00");
  fill("Fees", "1,50");
}

describe("TransactionFormSheet, add", () => {
  it("is the designed sheet: title, subtitle, type toggle, close and footer", async () => {
    stubApi();
    renderSheet();

    const sheet = screen.getByRole("dialog", { name: "Add transaction" });
    expect(sheet).toHaveAccessibleDescription("Choose the type first; the fields change with it.");
    expect(within(sheet).getByRole("button", { name: "Close" })).toBeVisible();
    expect(within(sheet).getByRole("button", { name: "Cancel" })).toHaveClass("bg-secondary");
    const types = within(sheet).getByRole("radiogroup", { name: "Transaction type" });
    expect(
      within(types)
        .getAllByRole("radio")
        .map((r) => r.textContent),
    ).toEqual(["Buy", "Sell", "Dividend", "Fee"]);
    expect(within(types).getByRole("radio", { name: "Buy" })).toHaveAttribute(
      "aria-checked",
      "true",
    );
    expect(symbolSelect("Symbol")).toHaveTextContent("Choose a symbol");
    expect(field("Fees")).toHaveAccessibleDescription(expect.stringContaining("Optional."));
  });

  it("starts the date at today", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date(2026, 10, 21, 12));
    stubApi();
    renderSheet();
    vi.useRealTimers();

    expect(field("Date")).toHaveValue("2026-11-21");
  });

  it("posts a buy with the typed values and reports the saved Transaction", async () => {
    const sent = stubApi();
    const { onSaved, onClose } = renderSheet();

    await fillBuy();
    submit();

    await waitFor(() =>
      expect(onSaved).toHaveBeenCalledWith(expect.objectContaining({ id: "tx-9" })),
    );
    expect(sent).toEqual([
      {
        method: "POST",
        path: "/api/v1/transactions",
        body: {
          type: "buy",
          trade_date: "2026-03-01",
          symbol_id: "sym-1",
          quantity: "40",
          price: "80.00",
          fees: "1.50",
        },
      },
    ]);
    expect(onClose).toHaveBeenCalled();
  });

  it("names each Symbol with its ISIN and says how many shares are held", async () => {
    stubApi();
    renderSheet();

    await chooseSymbol("Example S&P 500 UCITS ETF (Acc) · XS0000FAKE01");

    await waitFor(() =>
      expect(symbolSelect("Symbol")).toHaveAccessibleDescription("You hold 40 shares."),
    );
    expect(symbolSelect("Symbol")).toHaveTextContent(
      "Example S&P 500 UCITS ETF (Acc) · XS0000FAKE01",
    );
  });

  it("says nothing about shares held for a Symbol with no transactions", async () => {
    stubApi();
    renderSheet();

    await chooseSymbol(/^Example Tech Sector/);

    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(symbolSelect("Symbol")).not.toHaveAccessibleDescription();
  });

  it("asks for the shares held on the trade date, the one the oversell refusal uses", async () => {
    stubApi();
    renderSheet({ lockedType: "sell", initialValues: SELL_VALUES });

    await waitFor(() => expect(holdingQueries).toContain("?on=2026-03-01"));
  });

  it("asks for the shares held without the Transaction being edited", async () => {
    stubApi();
    renderSheet({ mode: "edit", initialValues: { ...SELL_VALUES, id: "tx-9" } });

    await waitFor(() => expect(holdingQueries).toContain("?on=2026-03-01&leaving_out=tx-9"));
  });

  it("asks for the shares held without leaving out an edited buy: its own shares count", async () => {
    stubApi();
    renderSheet({ mode: "edit", initialValues: { ...SELL_VALUES, id: "tx-9", type: "buy" } });

    await waitFor(() => expect(holdingQueries).toContain("?on=2026-03-01"));
    expect(holdingQueries.some((q) => q.includes("leaving_out"))).toBe(false);
  });

  it("shows the amount the server previews in the read-only Amount field", async () => {
    stubApi();
    renderSheet();
    expect(field("Amount")).toHaveValue("—");
    expect(field("Amount")).toBeDisabled();
    expect(field("Amount")).toHaveAccessibleDescription(
      expect.stringContaining("Calculated by the server from quantity and price."),
    );

    await fillBuy();

    await waitFor(() => expect(field("Amount")).toHaveValue("3.200,00"));
    expect(previews.at(-1)?.body).toEqual({
      type: "buy",
      trade_date: "2026-03-01",
      symbol_id: "sym-1",
      quantity: "40",
      price: "80.00",
      fees: "1.50",
    });

    fill("Quantity", "41");
    await waitFor(() => expect(field("Amount")).toHaveValue("1.234,57"));
  });

  it("draws the Symbol select with the up-down chevrons of the design", () => {
    stubApi();
    renderSheet();
    const trigger = symbolSelect("Symbol");
    expect(trigger.querySelector("svg.lucide-chevrons-up-down")).not.toBeNull();
    expect(trigger.querySelector("svg.lucide-chevron-down")).toBeNull();
  });

  it("asks the preview to leave out the Transaction being edited, and only then", async () => {
    stubApi();
    renderSheet({ mode: "edit", initialValues: { ...SELL_VALUES, id: "tx-9" } });
    await waitFor(() => expect(previews.length).toBeGreaterThan(0));
    expect(previews.at(-1)?.path).toBe("/api/v1/transactions/preview?transaction_id=tx-9");
  });

  it("asks the preview about a new Transaction without a transaction_id", async () => {
    stubApi();
    renderSheet();
    await fillBuy();
    await waitFor(() => expect(previews.length).toBeGreaterThan(0));
    expect(previews.at(-1)?.path).toBe("/api/v1/transactions/preview");
  });

  it("clears the shown amount as soon as an input changes, until the new preview arrives", async () => {
    stubApi();
    renderSheet();
    await fillBuy();
    await waitFor(() => expect(field("Amount")).toHaveValue("3.200,00"));

    fill("Quantity", "41");

    expect(field("Amount")).toHaveValue("—");
    await waitFor(() => expect(field("Amount")).toHaveValue("1.234,57"));
  });

  it("offers every Symbol, past the first page", async () => {
    stubApi();
    pagedSymbols = true;
    renderSheet();

    await waitFor(() => expect(fetchedSymbolPages()).toBe(2));
    fireEvent.keyDown(symbolSelect(), { key: "Enter" });
    expect(await screen.findByRole("option", { name: /Symbol number 101/ })).toBeVisible();
    expect(screen.getByRole("option", { name: /Symbol one/ })).toBeVisible();
  });

  it("does not ask for a preview until the trade is filled in", async () => {
    stubApi();
    renderSheet();
    fill("Quantity", "40");

    await new Promise((resolve) => setTimeout(resolve, 500));
    expect(previews).toEqual([]);
    expect(field("Amount")).toHaveValue("—");
  });

  it("shows the fields of the chosen type", async () => {
    stubApi();
    renderSheet();

    expect(field("Quantity")).toBeVisible();
    expect(field("Fees")).toBeVisible();

    pickType("Dividend");
    expect(field("Amount")).toBeEnabled();
    expect(field("Amount")).toHaveAccessibleDescription(
      expect.stringContaining("The dividend amount received, in euro."),
    );
    expect(screen.queryByLabelText("Quantity")).toBeNull();
    expect(screen.queryByLabelText("Price")).toBeNull();
    expect(screen.queryByLabelText("Fees")).toBeNull();

    pickType("Fee");
    expect(field("Amount")).toBeVisible();
    expect(symbolSelect("Symbol (optional)")).toHaveTextContent("None");
  });

  it("posts a dividend with its amount", async () => {
    const sent = stubApi();
    renderSheet();
    pickType("Dividend");
    fill("Date", "2026-03-01");
    await chooseSymbol(/^Example Tech Sector/);
    fill("Amount", "54,10");

    submit();

    await waitFor(() => expect(sent.length).toBe(1));
    expect(sent[0]?.body).toEqual({
      type: "dividend",
      trade_date: "2026-03-01",
      symbol_id: "sym-2",
      amount: "54.10",
    });
  });

  it("posts a fee without a Symbol", async () => {
    const sent = stubApi();
    renderSheet();
    pickType("Fee");
    fill("Date", "2026-03-01");
    fill("Amount", "4,50");

    submit();

    await waitFor(() => expect(sent.length).toBe(1));
    expect(sent[0]?.body).toEqual({
      type: "fee",
      trade_date: "2026-03-01",
      symbol_id: null,
      amount: "4.50",
    });
  });
});

let symbolPages = 0;
const fetchedSymbolPages = () => {
  symbolPages = vi
    .mocked(fetch)
    .mock.calls.filter(([input]) =>
      String(input instanceof Request ? input.url : input).includes("/api/v1/symbols"),
    ).length;
  return symbolPages;
};

const SELL_VALUES = {
  type: "sell",
  trade_date: "2026-03-01",
  symbol_id: "sym-1",
  quantity: "40.000000",
  price: "80.0000",
  fees: "1.50",
} as const;

describe("TransactionFormSheet, edit and prefill", () => {
  it("puts the edited values to the Transaction and keeps its type and Symbol read-only", async () => {
    const sent = stubApi();
    const { onSaved } = renderSheet({
      mode: "edit",
      initialValues: { ...SELL_VALUES, id: "tx-9", type: "buy" },
    });

    const sheet = screen.getByRole("dialog", { name: "Edit transaction" });
    expect(sheet).toHaveAccessibleDescription(
      "The type and symbol stay as recorded; change the rest.",
    );
    expect(screen.getByRole("radio", { name: "Buy" })).toBeDisabled();
    expect(symbolSelect("Symbol")).toBeDisabled();
    expect(field("Quantity")).toHaveValue("40,000000");

    fill("Quantity", "35");
    submit("Save changes");

    await waitFor(() => expect(onSaved).toHaveBeenCalled());
    expect(sent).toEqual([
      {
        method: "PUT",
        path: "/api/v1/transactions/tx-9",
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

  it("prefills from initialValues and locks the type when lockedType is set", async () => {
    stubApi();
    renderSheet({ lockedType: "sell", initialValues: SELL_VALUES });

    expect(screen.getByRole("dialog", { name: "Record sale" })).toBeVisible();
    expect(screen.getByRole("radio", { name: "Sell" })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByRole("radio", { name: "Sell" })).toBeDisabled();
    expect(symbolSelect("Symbol")).toBeEnabled();
    await waitFor(() =>
      expect(symbolSelect("Symbol")).toHaveTextContent("Example S&P 500 UCITS ETF (Acc)"),
    );
    expect(field("Date")).toHaveValue("2026-03-01");
    expect(field("Price")).toHaveValue("80,0000");
  });

  it("reads typed numbers by the Dutch rules: 1.500 is 1500, 61,23 has decimals", async () => {
    const sent = stubApi();
    renderSheet();
    fill("Date", "2026-03-01");
    await chooseSymbol(/^Example S&P 500/);
    fill("Quantity", "1.500");
    fill("Price", "61,23");
    fill("Fees", "1.234,50");
    submit();

    await waitFor(() => expect(sent.length).toBe(1));
    expect(sent[0]?.body).toEqual({
      type: "buy",
      trade_date: "2026-03-01",
      symbol_id: "sym-1",
      quantity: "1500",
      price: "61.23",
      fees: "1234.50",
    });
  });

  it("shows the 0,00 placeholder in Fees", () => {
    renderSheet();
    expect(field("Fees")).toHaveAttribute("placeholder", "0,00");
  });

  it("sends a fractional quantity typed with a dot as a decimal: 0.125 is not 125", async () => {
    const sent = stubApi();
    renderSheet();
    fill("Date", "2026-03-01");
    await chooseSymbol(/^Example S&P 500/);
    fill("Quantity", "0.125");
    fill("Price", "80,00");
    submit();

    await waitFor(() => expect(sent.length).toBe(1));
    expect(sent[0]?.body).toMatchObject({ quantity: "0.125", price: "80.00" });
  });

  it("shows prefilled prices and quantities with a decimal comma", async () => {
    stubApi();
    renderSheet({
      lockedType: "sell",
      initialValues: { ...SELL_VALUES, quantity: "1500.5", price: "61.23", fees: "1.50" },
    });

    expect(field("Quantity")).toHaveValue("1500,5");
    expect(field("Price")).toHaveValue("61,23");
    expect(field("Fees")).toHaveValue("1,50");
  });

  it("calls the onSubmit override instead of the default request", async () => {
    const sent = stubApi();
    const onSubmit = vi.fn(async () => undefined);
    const { onSaved, onClose } = renderSheet({
      lockedType: "sell",
      initialValues: SELL_VALUES,
      onSubmit,
    });

    submit("Record sale");

    await waitFor(() => expect(onClose).toHaveBeenCalled());
    expect(onSubmit).toHaveBeenCalledWith({
      type: "sell",
      trade_date: "2026-03-01",
      symbol_id: "sym-1",
      quantity: "40.000000",
      price: "80.0000",
      fees: "1.50",
    });
    expect(sent).toEqual([]);
    expect(onSaved).toHaveBeenCalledTimes(1);
  });
});

describe("TransactionFormSheet, refusals", () => {
  it("puts a refused save's oversell under Quantity in D05's words", async () => {
    stubApi(() => json(negativeHolding, 422));
    const { onClose } = renderSheet({
      lockedType: "sell",
      initialValues: { ...SELL_VALUES, quantity: "54" },
    });

    submit("Record sale");

    await waitFor(() =>
      expect(field("Quantity")).toHaveAccessibleDescription(
        "You hold 40 shares; you can't sell 55.",
      ),
    );
    expect(onClose).not.toHaveBeenCalled();
  });

  it("puts a field problem next to its field in plain words", async () => {
    stubApi(() =>
      json(
        fieldProblem(["body", "buy", "quantity"], "Input should be greater than 0", "greater_than"),
        422,
      ),
    );
    renderSheet();
    await fillBuy();

    submit();

    const quantity = field("Quantity");
    await waitFor(() =>
      expect(quantity).toHaveAccessibleDescription("Enter a quantity greater than 0."),
    );
    expect(quantity).toBeInvalid();
    expect(field("Price")).toBeValid();
    expect(screen.queryByText(/Input should be/)).toBeNull();
  });

  it("enables the button again once a refused field changes", async () => {
    stubApi(() =>
      json(
        fieldProblem(["body", "buy", "quantity"], "Input should be greater than 0", "greater_than"),
        422,
      ),
    );
    renderSheet();
    await fillBuy();
    submit();
    await waitFor(() => expect(field("Quantity")).toBeInvalid());
    expect(screen.getByRole("button", { name: "Add transaction" })).toBeDisabled();

    fill("Quantity", "30");

    expect(field("Quantity")).toBeValid();
    expect(screen.getByRole("button", { name: "Add transaction" })).toBeEnabled();
  });

  it("shows a problem for the whole body as a form-level alert", async () => {
    const msg =
      "An edit cannot change the type or the Symbol; delete the transaction and add a new one instead.";
    stubApi(() => json(fieldProblem(["body"], msg, "invalid_transaction"), 422));
    renderSheet();
    await fillBuy();

    submit();

    expect(await screen.findByRole("alert")).toHaveTextContent(msg);
  });

  it("shows the detail of a 409 race and stays open", async () => {
    stubApi(() => json(problem(409, "The ledger changed meanwhile; try again."), 409));
    const { onClose } = renderSheet();
    await fillBuy();

    submit();

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The ledger changed meanwhile; try again.",
    );
    expect(onClose).not.toHaveBeenCalled();
  });

  it("shows a refusal thrown by the onSubmit override the same way", async () => {
    stubApi();
    const onSubmit = vi.fn(async () => {
      throw negativeHolding;
    });
    renderSheet({ lockedType: "sell", initialValues: SELL_VALUES, onSubmit });

    submit("Record sale");

    await waitFor(() =>
      expect(field("Quantity")).toHaveAccessibleDescription(
        "You hold 40 shares; you can't sell 55.",
      ),
    );
  });
});

describe("TransactionFormSheet, after saving", () => {
  it("refreshes the transactions list, the holdings and one holding", async () => {
    stubApi();
    const { invalidate, onSaved } = renderSheet();
    await fillBuy();

    submit();
    await waitFor(() => expect(onSaved).toHaveBeenCalled());

    const [{ predicate }] = invalidate.mock.calls[0] as unknown as [
      { predicate: (q: { queryKey: unknown[] }) => boolean },
    ];
    const key = (id: string) => ({ queryKey: [{ _id: id }] });
    expect(predicate(key("listTransactions"))).toBe(true);
    expect(predicate(key("listHoldings"))).toBe(true);
    expect(predicate(key("getHolding"))).toBe(true);
    expect(predicate(key("listSymbols"))).toBe(false);
  });
});

describe("TransactionFormSheet, focus and closing", () => {
  it("focuses the chosen type when adding", async () => {
    stubApi();
    renderSheet();
    await waitFor(() => expect(screen.getByRole("radio", { name: "Buy" })).toHaveFocus());
  });

  it("focuses Date when the type is locked", async () => {
    stubApi();
    renderSheet({ lockedType: "sell", initialValues: SELL_VALUES });
    await waitFor(() => expect(field("Date")).toHaveFocus());
  });

  it("closes from the close button and from Cancel", async () => {
    stubApi();
    const { onClose } = renderSheet();

    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));

    expect(onClose).toHaveBeenCalledTimes(2);
  });
});

describe("TransactionFormSheet, plain field errors (behaviour fixes)", () => {
  const button = () => screen.getByRole("button", { name: "Add transaction" });

  it("shows plain field errors for an empty form and keeps Add transaction disabled", async () => {
    const sent = stubApi();
    renderSheet();

    fireEvent.click(button());

    expect(await screen.findByLabelText("Quantity")).toHaveAccessibleDescription(
      "Enter a quantity greater than 0.",
    );
    expect(field("Quantity")).toBeInvalid();
    expect(field("Price")).toHaveAccessibleDescription(
      expect.stringContaining("Enter a price greater than 0."),
    );
    expect(button()).toBeDisabled();
    expect(sent).toEqual([]);
  });

  it("marks the Symbol select invalid with its own error", async () => {
    stubApi();
    renderSheet();

    fireEvent.click(button());

    const symbol = await screen.findByRole("combobox", { name: "Symbol" });
    expect(symbol).toHaveAttribute("aria-invalid", "true");
    expect(symbol).toHaveAccessibleDescription("Choose a symbol.");
  });

  it("refuses an oversell under Quantity before saving, from the preview", async () => {
    const sent = stubApi();
    renderSheet({ lockedType: "sell", initialValues: { ...SELL_VALUES, quantity: "55" } });

    await waitFor(() =>
      expect(field("Quantity")).toHaveAccessibleDescription(
        "You hold 40 shares; you can't sell 55.",
      ),
    );
    expect(field("Quantity")).toBeInvalid();
    expect(field("Amount")).toHaveValue("—");
    expect(screen.getByRole("button", { name: "Record sale" })).toBeDisabled();
    expect(sent).toEqual([]);
  });
});

describe("TransactionFormSheet, Record sale (a suggested sale from the plan)", () => {
  const SALE_VALUES = {
    type: "sell" as const,
    symbol_id: "sym-1",
    quantity: "12",
    price: "98.40",
    fees: "0.00",
    trade_date: "2026-11-21",
  };
  const RECORD = {
    month: "November",
    suggestion: { shares: "12.000000", limit_price: "98.4000", amount: "1180.80" },
  };
  const sheet = () => screen.getByRole("dialog", { name: "Record sale" });
  const flat = (el: HTMLElement) => (el.textContent ?? "").replaceAll(" ", " ");

  function renderSale(over: Partial<React.ComponentProps<typeof TransactionFormSheet>> = {}) {
    return renderSheet({
      lockedType: "sell",
      initialValues: SALE_VALUES,
      recordSale: RECORD,
      ...over,
    });
  }

  it("is titled Record sale with the month's help line", async () => {
    stubApi();
    renderSale();

    expect(sheet()).toHaveAccessibleDescription(
      "Prefilled from the November plan. Change what differs from your broker's fill.",
    );
  });

  it("shows the suggestion in a box with the advice notice", async () => {
    stubApi();
    renderSale();

    const box = screen.getByTestId("suggestion");
    expect(flat(box)).toBe(
      "Suggested: sell 12 shares at limit € 98,40 ≈ € 1.180,80Estimates based on historical prices, not investment advice.",
    );
    expect(within(box).getByText("12 shares").tagName).toBe("B");
    expect(within(box).getByText("€ 98,40").tagName).toBe("B");
  });

  it("says one share, not one shares", async () => {
    stubApi();
    renderSale({
      recordSale: { ...RECORD, suggestion: { ...RECORD.suggestion, shares: "1.000000" } },
    });

    expect(screen.getByTestId("suggestion")).toHaveTextContent("sell 1 share at limit");
  });

  it("has no Type and no Amount, and lays the fields out as the design does", async () => {
    stubApi();
    renderSale();

    expect(screen.queryByRole("radiogroup", { name: "Transaction type" })).toBeNull();
    expect(screen.queryByLabelText("Amount")).toBeNull();
    const labels = ["Symbol", "Shares", "Price per share", "Date", "Fees"].map((n) =>
      n === "Symbol" ? symbolSelect(n) : field(n),
    );
    for (let i = 1; i < labels.length; i++) {
      expect(
        labels[i - 1].compareDocumentPosition(labels[i]) & Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
    }
    expect(field("Shares").closest(".grid")).toBe(field("Price per share").closest(".grid"));
    expect(field("Date").closest(".grid")).toBe(field("Fees").closest(".grid"));
    expect(field("Shares").closest(".grid")).not.toBe(field("Date").closest(".grid"));
  });

  it("prefills clean values: whole shares, the price and fees at 2 decimals", async () => {
    stubApi();
    renderSale();

    expect(field("Shares")).toHaveValue("12");
    expect(field("Price per share")).toHaveValue("98,40");
    expect(field("Fees")).toHaveValue("0,00");
  });

  it("explains each field and what is held", async () => {
    stubApi();
    renderSale();

    await waitFor(() =>
      expect(field("Shares")).toHaveAccessibleDescription("Suggested 12. You hold 40."),
    );
    expect(field("Price per share")).toHaveAccessibleDescription(
      expect.stringContaining("The limit price. Enter the actual fill price if it differs."),
    );
    expect(field("Fees")).toHaveAccessibleDescription(
      expect.stringContaining("Broker costs for this order."),
    );
    expect(symbolSelect("Symbol")).not.toHaveAccessibleDescription(/You hold/);
  });

  it("closes with what the sale does to the wallet and the plan", async () => {
    stubApi();
    renderSale();

    expect(
      screen.getByText(
        "Saved as a sell transaction in your wallet. Net proceeds after fees count toward your yearly target, and the plan recalculates.",
      ),
    ).toBeVisible();
  });

  it("ends with Cancel and a Record sale button carrying a check", async () => {
    stubApi();
    renderSale();

    const button = screen.getByRole("button", { name: "Record sale" });
    expect(button.querySelector("svg")).not.toBeNull();
    expect(screen.getByRole("button", { name: "Cancel" })).toBeVisible();
  });

  it("draws Cancel as an outline button here (WP-68), secondary in the other forms", async () => {
    stubApi();
    renderSale();

    expect(screen.getByRole("button", { name: "Cancel" })).toHaveClass("bg-card", "border-input");
    expect(screen.getByRole("button", { name: "Cancel" })).not.toHaveClass("bg-secondary");
  });

  it("refuses an oversell under Shares with the alert icon, keeping the button enabled", async () => {
    const sent = stubApi();
    renderSale({ initialValues: { ...SALE_VALUES, quantity: "55" } });

    await waitFor(() =>
      expect(field("Shares")).toHaveAccessibleDescription("You hold 40 shares; you can't sell 55."),
    );
    expect(field("Shares")).toBeInvalid();
    expect(
      screen.getByText("You hold 40 shares; you can't sell 55.").querySelector("svg"),
    ).not.toBeNull();
    expect(screen.getByRole("button", { name: "Record sale" })).toBeEnabled();
    fireEvent.click(screen.getByRole("button", { name: "Record sale" }));
    expect(sent).toEqual([]);
  });
});
