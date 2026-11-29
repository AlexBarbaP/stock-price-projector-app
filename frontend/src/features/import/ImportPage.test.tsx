import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import type {
  ImportPreviewResponse,
  ListingSuggestionResponse,
  ParsedRowResponse,
  ProductMatchResponse,
} from "@/api/generated";
import { App } from "@/App";
import { formatMoney } from "@/lib/format";
import { createAppRouter } from "@/router";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
const problem = (status: number, detail: string, extra: object = {}) =>
  json({ type: "about:blank", title: "Problem", status, detail, instance: "/x", ...extra }, status);

const product = (over: Partial<ProductMatchResponse> = {}): ProductMatchResponse => ({
  key: "IE00FAKE0001:XET",
  name: "Example S&P 500 UCITS ETF",
  isin: "IE00FAKE0001",
  exchange_code: "XET",
  currency: "EUR",
  state: "matched",
  symbol_id: "sym-1",
  candidates: [
    {
      symbol_id: "sym-1",
      name: "Example S&P 500 UCITS ETF",
      exchange: "XETRA",
      exchange_name: "XETRA",
      currency: "EUR",
      ticker: "EXS5",
    },
  ],
  reason: null,
  listing: {
    symbol_id: "sym-1",
    name: "Example S&P 500 UCITS ETF",
    exchange: "XETRA",
    exchange_name: "XETRA",
    currency: "EUR",
    ticker: "EXS5",
  },
  transaction_count: 1,
  new_count: 1,
  duplicate_count: 0,
  ...over,
});

const row = (over: Partial<ParsedRowResponse> = {}): ParsedRowResponse => ({
  line: 2,
  kind: "buy",
  trade_date: "2026-03-02",
  product: {
    name: "Example S&P 500 UCITS ETF",
    isin: "IE00FAKE0001",
    exchange_code: "XET",
    currency: "EUR",
  },
  quantity: "10",
  price: "80.0000",
  amount: "800.00",
  fees: "1.00",
  currency: "EUR",
  fees_currency: "EUR",
  fingerprint: "fp-2",
  source: "degiro_import",
  status: "new",
  imported_on: null,
  ...over,
});

const preview = (over: Partial<ImportPreviewResponse> = {}): ImportPreviewResponse => ({
  id: "imp-1",
  format: "degiro-transactions",
  rows: [
    row(),
    row({ line: 3, kind: "sell", quantity: "2", fingerprint: "fp-3", status: "duplicate" }),
  ],
  ignored: [{ line: 4, reason: "Deposit, not a wallet transaction" }],
  errors: [],
  counts: { rows: 2, new: 1, duplicate: 1, ignored: 1, errors: 0 },
  products: [product()],
  can_confirm: true,
  reasons: [],
  created_at: "2026-11-25T10:00:00Z",
  expires_at: "2026-11-26T10:00:00Z",
  ...over,
});

type Handler = (request: Request) => Response | Promise<Response>;

function stubApi(routes: Record<string, Handler>) {
  const base: Record<string, Handler> = {
    "GET /api/v1/auth/registration": () => json({ open: false }),
    "GET /api/v1/auth/session": () => json({ identifier: "owner@example.com" }),
    "GET /api/v1/notifications/unread-count": () => json({ count: 0 }),
    "GET /api/v1/notifications": () => json({ items: [], next_cursor: null }),
    ...routes,
  };
  const calls: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const key = `${request.method} ${new URL(request.url).pathname}`;
      calls.push(key);
      const handler = base[key];
      if (!handler) throw new Error(`unexpected request ${key}`);
      return handler(request);
    }),
  );
  return calls;
}

function renderImport() {
  const router = createAppRouter(createMemoryHistory({ initialEntries: ["/import"] }));
  render(<App router={router} />);
  return router;
}

async function upload(text = "a,b\n1,2\n", name = "export.csv") {
  const input = await screen.findByLabelText(/choose a csv file/i);
  fireEvent.change(input, { target: { files: [new File([text], name, { type: "text/csv" })] } });
}

async function goTo(step: string) {
  await upload();
  await screen.findByText(/detected:/i);
  const order = ["Preview", "Match", "Duplicates", "Confirm"];
  for (const name of order) {
    fireEvent.click(await screen.findByRole("button", { name: /^continue$/i }));
    await screen.findByRole("heading", { level: 2, name });
    if (name === step) return;
  }
}

const IMPORTS = "POST /api/v1/imports";
const ONE = "/api/v1/imports/imp-1";
const SUGGESTIONS = `GET ${ONE}/suggestions`;
const SYMBOLS = "POST /api/v1/symbols";

const noSuggestion = (p: ProductMatchResponse): ListingSuggestionResponse => ({
  key: p.key,
  suggestion: null,
  reason: "No EUR listing found on XETR",
});
const suggested = (p: ProductMatchResponse, ticker: string): ListingSuggestionResponse => ({
  key: p.key,
  suggestion: {
    isin: p.isin,
    exchange: "XETR",
    exchange_name: "XETR",
    ticker,
    name: p.name,
    currency: "EUR",
  },
  reason: null,
});

describe("Upload", () => {
  it("sends the file as {filename, content} and shows the detected format", async () => {
    let body: unknown;
    stubApi({
      [IMPORTS]: async (r) => {
        body = await r.json();
        return json(preview(), 201);
      },
    });
    renderImport();
    await upload("date,qty\n1,2\n", "trades.csv");
    expect(await screen.findByText("Detected: DEGIRO Transactions")).toBeVisible();
    expect(body).toEqual({ filename: "trades.csv", content: "date,qty\n1,2\n" });
  });

  it("shows an unrecognised format as nothing imported", async () => {
    stubApi({ [IMPORTS]: () => problem(422, "The file is not a supported export.") });
    renderImport();
    await upload();
    expect(
      await screen.findByText(/unrecognised file format\. nothing was imported\./i),
    ).toBeVisible();
    expect(screen.getByText(/supported exports: degiro/i)).toBeVisible();
  });

  it("shows an oversize file as nothing imported", async () => {
    stubApi({ [IMPORTS]: () => problem(413, "Too large") });
    renderImport();
    await upload();
    expect(await screen.findByText(/file is too large.*nothing was imported/i)).toBeVisible();
  });
});

describe("Preview", () => {
  it("shows the count chips, the rows and the ignored lines", async () => {
    stubApi({ [IMPORTS]: () => json(preview(), 201) });
    renderImport();
    await goTo("Preview");
    expect(screen.getByText("1 new")).toBeVisible();
    expect(screen.getByText("1 duplicate")).toBeVisible();
    expect(screen.getByText("1 ignored")).toBeVisible();
    expect(screen.getByText("0 unreadable")).toBeVisible();
    const table = screen.getByRole("table", { name: /parsed rows/i });
    const first = within(table).getAllByRole("row")[1] as HTMLElement;
    expect(within(first).getByText("buy")).toBeVisible();
    expect(within(first).getByText("IE00FAKE0001")).toBeVisible();
    expect(within(first).getByText("new")).toBeVisible();
    expect(screen.getByText(/line 4: deposit, not a wallet transaction/i)).toBeVisible();
  });

  it("labels the fees with their own currency, not the trade's", async () => {
    const usdTrade = row({ currency: "USD", fees_currency: "EUR" });
    stubApi({ [IMPORTS]: () => json(preview({ rows: [usdTrade] }), 201) });
    renderImport();
    await goTo("Preview");
    const table = screen.getByRole("table", { name: /parsed rows/i });
    const first = within(table).getAllByRole("row")[1] as HTMLElement;
    const [amount, fees] = within(first)
      .getAllByRole("cell")
      .slice(7, 9)
      .map((cell) => cell.textContent);
    expect([amount, fees]).toEqual([formatMoney("800.00", "USD"), formatMoney("1.00", "EUR")]);
  });

  it("blocks Continue with the API's reason while rows are unreadable", async () => {
    stubApi({
      [IMPORTS]: () =>
        json(
          preview({
            errors: [{ line: 17, reason: "price is not a number", raw: null }],
            counts: { rows: 2, new: 1, duplicate: 1, ignored: 1, errors: 1 },
            can_confirm: false,
            reasons: ["1 row could not be read"],
          }),
          201,
        ),
    });
    renderImport();
    await upload();
    await screen.findByText(/detected:/i);
    fireEvent.click(screen.getByRole("button", { name: /^continue$/i }));
    await screen.findByRole("heading", { level: 2, name: "Preview" });
    expect(screen.getByText("Line 17: price is not a number")).toBeVisible();
    expect(screen.getByText(/1 row could not be read/)).toBeVisible();
    expect(screen.getByText(/nothing is imported while any row is unreadable/i)).toBeVisible();
    expect(screen.getByRole("button", { name: /^continue$/i })).toBeDisabled();
  });
});

describe("Match", () => {
  const ambiguous = product({
    key: "IE00FAKE0002:AEX",
    name: "Example World ETF",
    isin: "IE00FAKE0002",
    exchange_code: "AEX",
    state: "ambiguous",
    symbol_id: null,
    reason: "Several listings",
    candidates: [
      {
        symbol_id: "sym-x",
        name: "Example World ETF",
        exchange: "XETRA",
        exchange_name: "XETRA",
        currency: "EUR",
        ticker: "EXS5",
      },
      {
        symbol_id: "sym-a",
        name: "Example World ETF",
        exchange: "Euronext Amsterdam",
        exchange_name: "Euronext Amsterdam",
        currency: "EUR",
        ticker: "EXSA",
      },
    ],
  });
  const missing = product({
    key: "IE00FAKE0003:XET",
    name: "Example Bond ETF",
    isin: "IE00FAKE0003",
    state: "missing",
    symbol_id: null,
    candidates: [],
    reason: "No tracked Symbol has this ISIN",
  });
  const nonEur = product({
    key: "IE00FAKE0004:NDQ",
    name: "Example Dollar ETF",
    isin: "IE00FAKE0004",
    currency: "USD",
    state: "non-eur",
    symbol_id: null,
    candidates: [],
    reason: "Trades in USD",
  });

  it("shows each state, and a matched product with its exchange", async () => {
    stubApi({
      [IMPORTS]: () =>
        json(
          preview({
            products: [product(), ambiguous, missing, nonEur],
            can_confirm: false,
            reasons: ["Choose a listing"],
          }),
          201,
        ),
      [SUGGESTIONS]: () => json({ products: [noSuggestion(missing)] }),
    });
    renderImport();
    await goTo("Match");
    expect(screen.getByText(/IE00FAKE0001 · broker exchange XET/)).toBeVisible();
    expect(screen.getByText(/matched.*xetra/i)).toBeVisible();
    expect(screen.getByRole("radio", { name: /xetra/i })).toBeVisible();
    expect(screen.getByRole("radio", { name: /euronext amsterdam/i })).toBeVisible();
    expect(screen.getByRole("link", { name: /search and add symbol/i })).toHaveAttribute(
      "href",
      "/symbols",
    );
    expect(await screen.findByText("No EUR listing found on XETR")).toBeVisible();
    expect(screen.getByText(/trades in usd/i)).toBeVisible();
    expect(screen.getByText(/blocks the import/i)).toBeVisible();
    expect(screen.getByRole("button", { name: /^continue$/i })).toBeDisabled();
  });

  it("saves a radio choice with PUT and shows the updated preview", async () => {
    let body: unknown;
    stubApi({
      [IMPORTS]: () =>
        json(preview({ products: [ambiguous], can_confirm: false, reasons: ["Choose"] }), 201),
      [`PUT ${ONE}/products/IE00FAKE0002%3AAEX`]: async (r) => {
        body = await r.json();
        return json(
          preview({ products: [{ ...ambiguous, state: "matched", symbol_id: "sym-a" }] }),
        );
      },
    });
    renderImport();
    await goTo("Match");
    fireEvent.click(screen.getByRole("radio", { name: /euronext amsterdam/i }));
    await waitFor(() => expect(screen.getByRole("button", { name: /^continue$/i })).toBeEnabled());
    expect(body).toEqual({ symbol_id: "sym-a" });
  });

  it("reads the preview again after a Symbol was added", async () => {
    let reads = 0;
    stubApi({
      [IMPORTS]: () => json(preview({ products: [missing], can_confirm: false }), 201),
      [SUGGESTIONS]: () => json({ products: [noSuggestion(missing)] }),
      [`GET ${ONE}`]: () => {
        reads += 1;
        return json(preview());
      },
    });
    renderImport();
    await goTo("Match");
    fireEvent.click(screen.getByRole("button", { name: /check again/i }));
    await waitFor(() => expect(screen.getByRole("button", { name: /^continue$/i })).toBeEnabled());
    expect(reads).toBeGreaterThan(0);
  });
});

describe("Match suggestions", () => {
  const missing = (n: number): ProductMatchResponse =>
    product({
      key: `IE00FAKE000${n}:XET`,
      name: `Example Fund ${n}`,
      isin: `IE00FAKE000${n}`,
      state: "missing",
      symbol_id: null,
      candidates: [],
      reason: "No tracked Symbol has this ISIN",
    });
  const matched = (p: ProductMatchResponse): ProductMatchResponse => ({
    ...p,
    state: "matched",
    symbol_id: `sym-${p.isin}`,
    candidates: [
      {
        symbol_id: `sym-${p.isin}`,
        name: p.name,
        exchange: "XETR",
        exchange_name: "XETR",
        currency: "EUR",
        ticker: "X",
      },
    ],
    reason: null,
  });
  const symbolView = (body: { isin: string; exchange: string; ticker: string }) =>
    json({ id: `sym-${body.isin}`, name: "Example", currency: "EUR", ...body }, 201);

  it("shows the found listing with Add and match, and no Add all for one", async () => {
    stubApi({
      [IMPORTS]: () => json(preview({ products: [missing(1)], can_confirm: false }), 201),
      [SUGGESTIONS]: () => json({ products: [suggested(missing(1), "EXF1.DE")] }),
    });
    renderImport();
    await goTo("Match");
    expect(await screen.findByText("Found: Example Fund 1, XETR, EXF1.DE, EUR")).toBeVisible();
    expect(screen.getByRole("button", { name: /add and match/i })).toBeVisible();
    expect(screen.queryByRole("button", { name: /add all/i })).toBeNull();
  });

  it("adds the listing with POST /symbols, reads the preview again and shows it matched", async () => {
    const added: unknown[] = [];
    stubApi({
      [IMPORTS]: () => json(preview({ products: [missing(1)], can_confirm: false }), 201),
      [SUGGESTIONS]: () => json({ products: [suggested(missing(1), "EXF1.DE")] }),
      [SYMBOLS]: async (r) => {
        const body = (await r.json()) as { isin: string; exchange: string; ticker: string };
        added.push(body);
        return symbolView(body);
      },
      [`GET ${ONE}`]: () => json(preview({ products: [matched(missing(1))] })),
    });
    renderImport();
    await goTo("Match");
    fireEvent.click(await screen.findByRole("button", { name: /add and match/i }));
    await waitFor(() => expect(screen.getByRole("button", { name: /^continue$/i })).toBeEnabled());
    expect(added).toEqual([{ isin: "IE00FAKE0001", exchange: "XETR", ticker: "EXF1.DE" }]);
    expect(screen.getByText(/matched.*xetr/i)).toBeVisible();
  });

  it("adds every suggestion with Add all", async () => {
    const added: string[] = [];
    stubApi({
      [IMPORTS]: () =>
        json(preview({ products: [missing(1), missing(2)], can_confirm: false }), 201),
      [SUGGESTIONS]: () =>
        json({
          products: [suggested(missing(1), "EXF1.DE"), suggested(missing(2), "EXF2.DE")],
        }),
      [SYMBOLS]: async (r) => {
        const body = (await r.json()) as { isin: string; exchange: string; ticker: string };
        added.push(body.ticker);
        return symbolView(body);
      },
      [`GET ${ONE}`]: () => json(preview({ products: [matched(missing(1)), matched(missing(2))] })),
    });
    renderImport();
    await goTo("Match");
    fireEvent.click(await screen.findByRole("button", { name: /add all/i }));
    await waitFor(() => expect(screen.getByRole("button", { name: /^continue$/i })).toBeEnabled());
    expect(added.sort()).toEqual(["EXF1.DE", "EXF2.DE"]);
  });

  it("shows an add error on that product only and still matches the others", async () => {
    stubApi({
      [IMPORTS]: () =>
        json(preview({ products: [missing(1), missing(2)], can_confirm: false }), 201),
      [SUGGESTIONS]: () =>
        json({
          products: [suggested(missing(1), "EXF1.DE"), suggested(missing(2), "EXF2.DE")],
        }),
      [SYMBOLS]: async (r) => {
        const body = (await r.json()) as { isin: string; exchange: string; ticker: string };
        return body.ticker === "EXF1.DE"
          ? problem(503, "The market data provider is unavailable.")
          : symbolView(body);
      },
      [`GET ${ONE}`]: () =>
        json(
          preview({
            products: [missing(1), matched(missing(2))],
            can_confirm: false,
          }),
        ),
    });
    renderImport();
    await goTo("Match");
    fireEvent.click(await screen.findByRole("button", { name: /add all/i }));
    const first = (await screen.findByText("Example Fund 1")).closest("li")!;
    expect(
      await within(first).findByText("The market data provider is unavailable."),
    ).toBeVisible();
    const second = screen.getByText("Example Fund 2").closest("li")!;
    await waitFor(() => expect(within(second).getByText(/^matched/i)).toBeVisible());
    expect(within(second).queryByRole("alert")).toBeNull();
  });
});

describe("Duplicates", () => {
  it("lists the skipped rows", async () => {
    stubApi({ [IMPORTS]: () => json(preview(), 201) });
    renderImport();
    await goTo("Duplicates");
    const table = screen.getByRole("table", { name: /skipped rows/i });
    expect(within(table).getAllByRole("row")).toHaveLength(2);
    expect(within(table).getByText("sell")).toBeVisible();
  });

  it("says nothing new to import when every row is a duplicate", async () => {
    stubApi({
      [IMPORTS]: () =>
        json(
          preview({
            rows: [row({ status: "duplicate" })],
            counts: { rows: 1, new: 0, duplicate: 1, ignored: 0, errors: 0 },
          }),
          201,
        ),
    });
    renderImport();
    await goTo("Duplicates");
    expect(screen.getByText("Nothing new to import")).toBeVisible();
  });
});

describe("Confirm", () => {
  it("confirms and shows the success frame, refreshing the wallet", async () => {
    const calls = stubApi({
      [IMPORTS]: () => json(preview(), 201),
      [`POST ${ONE}/confirm`]: () => json({ written: 1, skipped: 1 }),
    });
    renderImport();
    await goTo("Confirm");
    expect(
      screen.getByText("1 new transaction will be added. 1 duplicate will be skipped."),
    ).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: /confirm import/i }));
    expect(await screen.findByText("Import complete")).toBeVisible();
    expect(screen.getByRole("link", { name: /go to wallet/i })).toHaveAttribute("href", "/wallet");
    expect(calls).toContain(`POST ${ONE}/confirm`);
  });

  it("shows the reasons and the rows of a refused confirm, and keeps the import", async () => {
    stubApi({
      [IMPORTS]: () => json(preview(), 201),
      [`POST ${ONE}/confirm`]: () =>
        problem(409, "Nothing was written.", {
          type: "import-not-confirmable",
          reasons: ["Line 3 (sell): you hold 0 shares; you can't sell 2."],
          rows: [2],
        }),
    });
    renderImport();
    await goTo("Confirm");
    fireEvent.click(screen.getByRole("button", { name: /confirm import/i }));
    expect(await screen.findByText(/line 3 \(sell\): you hold 0 shares/i)).toBeVisible();
    const rows = screen.getByRole("table", { name: /rows refused/i });
    expect(within(rows).getByText("3")).toBeVisible();
    expect(screen.getByRole("button", { name: /confirm import/i })).toBeVisible();
  });

  it("offers a retry after a race conflict", async () => {
    let attempts = 0;
    stubApi({
      [IMPORTS]: () => json(preview(), 201),
      [`POST ${ONE}/confirm`]: () => {
        attempts += 1;
        return attempts === 1
          ? problem(409, "The wallet changed meanwhile; nothing was written. Try again.")
          : json({ written: 1, skipped: 1 });
      },
    });
    renderImport();
    await goTo("Confirm");
    fireEvent.click(screen.getByRole("button", { name: /confirm import/i }));
    expect(await screen.findByText(/the wallet changed meanwhile/i)).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: /try again/i }));
    expect(await screen.findByText("Import complete")).toBeVisible();
  });

  it("confirms an all-duplicates import as nothing new", async () => {
    stubApi({
      [IMPORTS]: () =>
        json(
          preview({
            rows: [row({ status: "duplicate" })],
            counts: { rows: 1, new: 0, duplicate: 1, ignored: 0, errors: 0 },
          }),
          201,
        ),
      [`POST ${ONE}/confirm`]: () => json({ written: 0, skipped: 1 }),
    });
    renderImport();
    await goTo("Confirm");
    fireEvent.click(screen.getByRole("button", { name: /finish/i }));
    expect(await screen.findByText("Nothing new to import")).toBeVisible();
  });
});

describe("Cancel and expiry", () => {
  it("cancels at a step with DELETE and returns to Upload", async () => {
    const calls = stubApi({
      [IMPORTS]: () => json(preview(), 201),
      [`DELETE ${ONE}`]: () => new Response(null, { status: 204 }),
    });
    renderImport();
    await goTo("Match");
    fireEvent.click(screen.getByRole("button", { name: /cancel import/i }));
    expect(await screen.findByLabelText(/choose a csv file/i)).toBeVisible();
    expect(calls).toContain(`DELETE ${ONE}`);
  });

  it("offers to start again when the session expired", async () => {
    stubApi({
      [IMPORTS]: () => json(preview(), 201),
      [`GET ${ONE}`]: () => problem(410, "This import expired.", { type: "import-expired" }),
      [`PUT ${ONE}/products/IE00FAKE0001%3AXET`]: () =>
        problem(410, "This import expired.", { type: "import-expired" }),
    });
    renderImport();
    await goTo("Match");
    fireEvent.click(screen.getByRole("button", { name: /check again/i }));
    expect(await screen.findByText(/this import expired/i)).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: /start again/i }));
    expect(await screen.findByLabelText(/choose a csv file/i)).toBeVisible();
  });
  it("shows the expired frame when confirm answers 410", async () => {
    stubApi({
      [IMPORTS]: () => json(preview(), 201),
      [`POST ${ONE}/confirm`]: () =>
        problem(410, "This import expired.", { type: "import-expired" }),
    });
    renderImport();
    await goTo("Confirm");
    fireEvent.click(screen.getByRole("button", { name: /confirm import/i }));
    expect(await screen.findByText(/this import expired or no longer exists/i)).toBeVisible();
    expect(screen.queryByRole("button", { name: /try again/i })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /start again/i }));
    expect(await screen.findByLabelText(/choose a csv file/i)).toBeVisible();
  });

  it("shows the expired frame when a match choice answers 410", async () => {
    const ambiguous = product({
      key: "IE00FAKE0002:AEX",
      name: "Example World ETF",
      isin: "IE00FAKE0002",
      exchange_code: "AEX",
      state: "ambiguous",
      symbol_id: null,
      reason: "Several listings",
      candidates: [
        {
          symbol_id: "sym-a",
          name: "Example World ETF",
          exchange: "Euronext Amsterdam",
          exchange_name: "Euronext Amsterdam",
          currency: "EUR",
          ticker: "EXSA",
        },
      ],
    });
    stubApi({
      [IMPORTS]: () =>
        json(preview({ products: [ambiguous], can_confirm: false, reasons: ["Choose"] }), 201),
      [`PUT ${ONE}/products/IE00FAKE0002%3AAEX`]: () =>
        problem(410, "This import expired.", { type: "import-expired" }),
    });
    renderImport();
    await goTo("Match");
    fireEvent.click(screen.getByRole("radio", { name: /euronext amsterdam/i }));
    expect(await screen.findByText(/this import expired or no longer exists/i)).toBeVisible();
    expect(screen.getByRole("button", { name: /start again/i })).toBeVisible();
  });

  it("lets the owner pick the same file again after an upload error", async () => {
    let attempts = 0;
    stubApi({
      [IMPORTS]: () => {
        attempts += 1;
        return attempts === 1
          ? problem(422, "Unrecognised", { type: "unrecognised-format" })
          : json(preview(), 201);
      },
    });
    renderImport();
    const input = await screen.findByLabelText<HTMLInputElement>(/choose a csv file/i);
    await upload();
    let stored = "C:\\fakepath\\export.csv";
    Object.defineProperty(input, "value", {
      configurable: true,
      get: () => stored,
      set: (v: string) => {
        stored = v;
      },
    });
    await screen.findByText(/unrecognised file format/i);
    await upload();
    await waitFor(() => expect(stored).toBe(""));
  });
});

describe("Focus and announcements", () => {
  it("moves focus to the heading of each new step, also when Continue unmounts", async () => {
    stubApi({ [IMPORTS]: () => json(preview(), 201) });
    renderImport();
    await goTo("Match");
    expect(screen.getByRole("heading", { level: 2, name: "Match" })).toHaveFocus();
    fireEvent.click(screen.getByRole("button", { name: /^continue$/i }));
    expect(await screen.findByRole("heading", { level: 2, name: "Duplicates" })).toHaveFocus();
    fireEvent.click(screen.getByRole("button", { name: /^continue$/i }));
    expect(await screen.findByRole("heading", { level: 2, name: "Confirm" })).toHaveFocus();
    fireEvent.click(screen.getByRole("button", { name: /^back$/i }));
    expect(await screen.findByRole("heading", { level: 2, name: "Duplicates" })).toHaveFocus();
  });

  it("moves focus to the success frame, a live region, when confirm succeeds", async () => {
    stubApi({
      [IMPORTS]: () => json(preview(), 201),
      [`POST ${ONE}/confirm`]: () => json({ written: 1, skipped: 1 }),
      "GET /api/v1/wallet/transactions": () => json({ items: [], next_cursor: null }),
    });
    renderImport();
    await goTo("Confirm");
    fireEvent.click(screen.getByRole("button", { name: /confirm import/i }));
    const heading = await screen.findByRole("heading", { level: 2, name: "Import complete" });
    expect(heading).toHaveFocus();
    expect(heading.closest("section")).toHaveAttribute("role", "status");
  });
});

describe("Match follow-ups", () => {
  const twoListings = product({
    key: "IE00FAKE0002:AEX",
    name: "Example World ETF",
    isin: "IE00FAKE0002",
    exchange_code: "AEX",
    state: "matched",
    symbol_id: "sym-x",
    candidates: [
      {
        symbol_id: "sym-x",
        name: "Example World ETF",
        exchange: "XETRA",
        exchange_name: "XETRA",
        currency: "EUR",
        ticker: "EXS5",
      },
      {
        symbol_id: "sym-a",
        name: "Example World ETF",
        exchange: "Euronext Amsterdam",
        exchange_name: "Euronext Amsterdam",
        currency: "EUR",
        ticker: "EXSA",
      },
    ],
  });

  it("shows the ticker on a matched product", async () => {
    stubApi({ [IMPORTS]: () => json(preview(), 201) });
    renderImport();
    await goTo("Match");
    expect(screen.getByText(/matched: xetra \(exs5\)/i)).toBeVisible();
  });

  it("lets the owner change the choice of a matched product with several listings", async () => {
    const bodies: unknown[] = [];
    stubApi({
      [IMPORTS]: () => json(preview({ products: [twoListings] }), 201),
      [`PUT ${ONE}/products/IE00FAKE0002%3AAEX`]: async (r) => {
        const body = (await r.json()) as { symbol_id: string };
        bodies.push(body);
        return json(preview({ products: [{ ...twoListings, symbol_id: body.symbol_id }] }));
      },
    });
    renderImport();
    await goTo("Match");
    expect(screen.getByRole("radio", { name: /xetra/i })).toBeChecked();
    fireEvent.click(screen.getByRole("radio", { name: /euronext amsterdam/i }));
    await waitFor(() =>
      expect(screen.getByRole("radio", { name: /euronext amsterdam/i })).toBeChecked(),
    );
    expect(bodies).toEqual([{ symbol_id: "sym-a" }]);
  });

  it("blocks Continue and shows the reasons from can_confirm, not from product states", async () => {
    stubApi({
      [IMPORTS]: () =>
        json(preview({ can_confirm: false, reasons: ["Another rule refuses this import"] }), 201),
    });
    renderImport();
    await goTo("Match");
    expect(screen.getByText("Another rule refuses this import")).toBeVisible();
    expect(screen.getByRole("button", { name: /^continue$/i })).toBeDisabled();
  });

  it("shows the expired frame when the suggestions answer 410", async () => {
    const missing = product({ state: "missing", symbol_id: null, candidates: [] });
    stubApi({
      [IMPORTS]: () => json(preview({ products: [missing], can_confirm: false }), 201),
      [SUGGESTIONS]: () => problem(410, "This import expired.", { type: "import-expired" }),
    });
    renderImport();
    await goTo("Match");
    expect(await screen.findByText(/this import expired or no longer exists/i)).toBeVisible();
  });

  it.each([
    [409, "That Symbol already exists."],
    [422, "The ISIN is not valid."],
    [502, "The market data provider answered badly."],
  ])("shows a %i add error on that product", async (status, detail) => {
    const missing = product({ state: "missing", symbol_id: null, candidates: [] });
    stubApi({
      [IMPORTS]: () => json(preview({ products: [missing], can_confirm: false }), 201),
      [SUGGESTIONS]: () => json({ products: [suggested(missing, "EXF1.DE")] }),
      [SYMBOLS]: () => problem(status, detail),
      [`GET ${ONE}`]: () => json(preview({ products: [missing], can_confirm: false })),
    });
    renderImport();
    await goTo("Match");
    fireEvent.click(await screen.findByRole("button", { name: /add and match/i }));
    expect(await screen.findByText(detail)).toBeVisible();
    expect(screen.getByRole("button", { name: /^continue$/i })).toBeDisabled();
  });
});
