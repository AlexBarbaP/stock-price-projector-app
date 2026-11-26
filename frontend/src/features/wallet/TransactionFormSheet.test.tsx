import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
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

/** When set, the Symbols come in two pages instead of one. */
let pagedSymbols = false;

function stubApi(answer?: (sent: Sent) => Response) {
  const sent: Sent[] = [];
  previews = [];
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
                items: [{ id: "sym-101", name: "Symbol number 101", ticker: "S101" }],
                next_cursor: null,
              })
            : json({
                items: [{ id: "sym-1", name: "Symbol one", ticker: "S1" }],
                next_cursor: "s2",
              });
        }
        return json({
          items: [
            { id: "sym-1", name: "Example S&P 500 UCITS ETF (Acc)", ticker: "EXSP" },
            { id: "sym-2", name: "Example Tech Sector UCITS ETF", ticker: "EXTC" },
          ],
          next_cursor: null,
        });
      }
      const text = await request.text();
      if (url.pathname === "/api/v1/transactions/preview") {
        const body = JSON.parse(text);
        previews.push({ method: "POST", path: url.pathname + url.search, body });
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
const submit = () => fireEvent.click(screen.getByRole("button", { name: "Save" }));

async function fillBuy() {
  await screen.findByRole("option", { name: /Example Tech Sector/ });
  fill("Date", "2026-03-01");
  fill("Symbol", "sym-1");
  fill("Quantity", "40");
  fill("Price", "80,00");
  fill("Fees", "1,50");
}

describe("TransactionFormSheet, add", () => {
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

  it("shows the amount the server previews, read-only, as quantity and price change", async () => {
    stubApi();
    renderSheet();
    await fillBuy();

    await waitFor(() => expect(screen.getByTestId("preview-amount")).toHaveTextContent("3.200,00"));
    expect(previews.at(-1)?.body).toEqual({
      type: "buy",
      trade_date: "2026-03-01",
      symbol_id: "sym-1",
      quantity: "40",
      price: "80.00",
      fees: "1.50",
    });
    expect(screen.queryByLabelText("Amount")).toBeNull();

    fill("Quantity", "41");
    await waitFor(() => expect(screen.getByTestId("preview-amount")).toHaveTextContent("1.234,57"));
  });

  it("clears the shown amount as soon as an input changes, until the new preview arrives", async () => {
    stubApi();
    renderSheet();
    await fillBuy();
    await waitFor(() => expect(screen.getByTestId("preview-amount")).toHaveTextContent("3.200,00"));

    fill("Quantity", "41");

    expect(screen.queryByTestId("preview-amount")).toBeNull();
    await waitFor(() => expect(screen.getByTestId("preview-amount")).toHaveTextContent("1.234,57"));
  });

  it("offers every Symbol, past the first page", async () => {
    stubApi();
    pagedSymbols = true;
    renderSheet();

    expect(await screen.findByRole("option", { name: "Symbol number 101" })).toBeVisible();
    expect(screen.getByRole("option", { name: "Symbol one" })).toBeVisible();
  });

  it("does not ask for a preview until the trade is filled in", async () => {
    stubApi();
    renderSheet();
    await screen.findByRole("option", { name: /Example Tech Sector/ });
    fill("Quantity", "40");

    await new Promise((resolve) => setTimeout(resolve, 500));
    expect(previews).toEqual([]);
    expect(screen.queryByTestId("preview-amount")).toBeNull();
  });

  it("shows the fields of the chosen type", async () => {
    stubApi();
    renderSheet();
    await screen.findByRole("option", { name: /Example Tech Sector/ });

    expect(screen.getByLabelText("Quantity")).toBeVisible();
    expect(screen.getByLabelText("Fees")).toBeVisible();
    expect(screen.queryByLabelText("Amount")).toBeNull();

    fill("Type", "dividend");
    expect(screen.getByLabelText("Amount")).toBeVisible();
    expect(screen.queryByLabelText("Quantity")).toBeNull();
    expect(screen.queryByLabelText("Price")).toBeNull();
    expect(screen.queryByLabelText("Fees")).toBeNull();

    fill("Type", "fee");
    expect(screen.getByLabelText("Amount")).toBeVisible();
    expect(screen.getByLabelText("Symbol (optional)")).toBeVisible();
  });
});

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
    await screen.findByRole("option", { name: /Example Tech Sector/ });

    expect(screen.getByRole("heading", { name: "Edit transaction" })).toBeVisible();
    expect(field("Type")).toBeDisabled();
    expect(field("Symbol")).toBeDisabled();
    expect(field("Quantity")).toHaveValue("40,000000");

    fill("Quantity", "35");
    submit();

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
    await screen.findByRole("option", { name: /Example Tech Sector/ });

    expect(field("Type")).toHaveValue("sell");
    expect(field("Type")).toBeDisabled();
    expect(field("Symbol")).toBeEnabled();
    expect(field("Symbol")).toHaveValue("sym-1");
    expect(field("Date")).toHaveValue("2026-03-01");
    expect(field("Price")).toHaveValue("80,0000");
  });

  it("reads typed numbers by the Dutch rules: 1.500 is 1500, 61,23 has decimals", async () => {
    const sent = stubApi();
    renderSheet();
    await screen.findByRole("option", { name: /Example Tech Sector/ });
    fill("Date", "2026-03-01");
    fill("Symbol", "sym-1");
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

  it("sends a fractional quantity typed with a dot as a decimal: 0.125 is not 125", async () => {
    const sent = stubApi();
    renderSheet();
    await screen.findByRole("option", { name: /Example Tech Sector/ });
    fill("Date", "2026-03-01");
    fill("Symbol", "sym-1");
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
    await screen.findByRole("option", { name: /Example Tech Sector/ });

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
    await screen.findByRole("option", { name: /Example Tech Sector/ });

    submit();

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
  it("builds the oversell sentence from the structured negative-holding fields", async () => {
    stubApi(() => json(negativeHolding, 422));
    const { onClose } = renderSheet({ lockedType: "sell", initialValues: SELL_VALUES });
    await screen.findByRole("option", { name: /Example Tech Sector/ });

    fill("Quantity", "55");
    submit();

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "You hold 40 shares on 1 mrt 2026; you can't sell 55.",
    );
    expect(onClose).not.toHaveBeenCalled();
  });

  it("puts a field problem next to its field", async () => {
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
      expect(quantity).toHaveAccessibleDescription("Input should be greater than 0"),
    );
    expect(quantity).toBeInvalid();
    expect(field("Price")).toBeValid();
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
    await screen.findByRole("option", { name: /Example Tech Sector/ });

    submit();

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "You hold 40 shares on 1 mrt 2026; you can't sell 55.",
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

describe("TransactionFormSheet, focus", () => {
  it("focuses Type when adding", async () => {
    stubApi();
    renderSheet();
    expect(field("Type")).toHaveFocus();
  });

  it("focuses Date when the type is locked", async () => {
    stubApi();
    renderSheet({ lockedType: "sell", initialValues: SELL_VALUES });
    expect(field("Date")).toHaveFocus();
  });

  it("keeps Tab inside the sheet", async () => {
    stubApi();
    renderSheet();
    await screen.findByRole("option", { name: /Example Tech Sector/ });
    screen.getByRole("button", { name: "Save" }).focus();
    fireEvent.keyDown(document.activeElement!, { key: "Tab" });
    expect(field("Type")).toHaveFocus();
    fireEvent.keyDown(document.activeElement!, { key: "Tab", shiftKey: true });
    expect(screen.getByRole("button", { name: "Save" })).toHaveFocus();
  });
});
