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
import { formatMoney, formatPrice } from "@/lib/format";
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
  counts: {
    rows: 2,
    new: 1,
    duplicate: 1,
    ignored: 1,
    errors: 0,
    without_product_new: 0,
    without_product_duplicate: 0,
    lines: 3,
  },
  products: [product()],
  match_counts: { total: 1, matched: 1, ambiguous: 0, missing: 0, non_eur: 0, unresolved: 0 },
  can_confirm: true,
  reasons: [],
  blockers: [],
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

const HEADINGS = {
  Preview: "Preview",
  Match: "Match products to symbols",
  Duplicates: "Duplicates",
  Confirm: "Confirm import",
} as const;

async function goTo(step: keyof typeof HEADINGS) {
  await upload();
  await screen.findByText(/detected:/i);
  for (const name of ["Preview", "Match", "Duplicates", "Confirm"] as const) {
    fireEvent.click(
      await screen.findByRole("button", { name: `Continue to ${name.toLowerCase()}` }),
    );
    await screen.findByRole("heading", { level: 2, name: HEADINGS[name] });
    if (name === step) return;
  }
}

const stepItems = () =>
  within(screen.getByRole("region", { name: "Import progress" })).getAllByRole("listitem");

const continueButton = () => screen.getByRole("button", { name: /^continue/i });

/** A preview blocked at one step, with its reasons as the API words them. */
const blocked = (
  step: "preview" | "match" | "duplicates",
  reasons: string[],
  over: Partial<ImportPreviewResponse> = {},
) =>
  preview({
    can_confirm: false,
    reasons,
    blockers: reasons.map((reason) => ({ step, reason, product_key: null })),
    ...over,
  });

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

describe("Page frame", () => {
  it("titles the page, frames step 1 and holds Continue back until a file is chosen", async () => {
    stubApi({});
    renderImport();
    expect(
      await screen.findByRole("heading", { level: 1, name: "Import transactions" }),
    ).toBeVisible();
    expect(screen.getByText("Step 1 of 5")).toBeVisible();
    expect(screen.getByText("Nothing is saved until you confirm in step 5")).toBeVisible();
    const steps = within(screen.getByRole("region", { name: "Import progress" })).getAllByRole(
      "listitem",
    );
    expect(steps.map((s) => s.textContent)).toEqual([
      "1Upload",
      "2Preview",
      "3Match",
      "4Duplicates",
      "5Confirm",
    ]);
    expect(steps[0]).toHaveAttribute("aria-current", "step");
    expect(screen.getByRole("heading", { level: 2, name: "Upload a file" })).toBeVisible();
    expect(screen.getByRole("button", { name: "Choose file" })).toBeVisible();
    expect(screen.getByText(".csv only. The format is detected automatically.")).toBeVisible();
    expect(screen.getByRole("button", { name: "Continue" })).toBeDisabled();
    expect(screen.getByText("Choose a file to continue.")).toBeVisible();
    expect(screen.queryByRole("button", { name: "Cancel import" })).toBeNull();
  });

  it("lists every format the app accepts, with the columns each needs", async () => {
    stubApi({});
    renderImport();
    const card = await screen.findByRole("region", { name: "Supported exports" });
    expect(within(card).getByText("DEGIRO: Transactions")).toBeVisible();
    expect(within(card).getByText("DEGIRO: Account statement")).toBeVisible();
    expect(within(card).getByText("Interactive Brokers: Flex Query")).toBeVisible();
    expect(
      within(card).getByText(/^Date, Product, ISIN, Reference exchange, Quantity/),
    ).toBeVisible();
    expect(within(card).queryByText(/not supported/i)).toBeNull();
  });

  it("frames each later step with its counter, file and format, and Cancel import in the header", async () => {
    stubApi({ [IMPORTS]: () => json(preview(), 201) });
    renderImport();
    await goTo("Match");
    expect(screen.getByText("Step 3 of 5")).toBeVisible();
    expect(screen.getByText("export.csv")).toBeVisible();
    expect(screen.getByText("DEGIRO Transactions")).toBeVisible();
    const header = screen.getByRole("banner");
    expect(within(header).getByRole("button", { name: "Cancel import" })).toBeVisible();
    const steps = within(screen.getByRole("region", { name: "Import progress" })).getAllByRole(
      "listitem",
    );
    expect(steps.map((s) => s.getAttribute("data-state"))).toEqual([
      "done",
      "done",
      "current",
      "upcoming",
      "upcoming",
    ]);
  });

  it("goes back a step with Back inside the step card", async () => {
    stubApi({ [IMPORTS]: () => json(preview(), 201) });
    renderImport();
    await goTo("Duplicates");
    fireEvent.click(screen.getByRole("button", { name: "Back" }));
    expect(
      await screen.findByRole("heading", { level: 2, name: "Match products to symbols" }),
    ).toBeVisible();
  });
});

describe("Upload", () => {
  it("sends the file as {filename, content} and shows the detected file", async () => {
    let body: unknown;
    stubApi({
      [IMPORTS]: async (r) => {
        body = await r.json();
        return json(preview({ counts: { ...preview().counts, lines: 55 } }), 201);
      },
    });
    renderImport();
    await upload("date,qty\n1,2\n", "trades.csv");
    expect(await screen.findByText("✓ Detected: DEGIRO Transactions")).toBeVisible();
    expect(body).toEqual({ filename: "trades.csv", content: "date,qty\n1,2\n" });
    expect(screen.getByText("trades.csv")).toBeVisible();
    expect(screen.getByText(/· 55 data lines$/)).toBeVisible();
    expect(screen.getByRole("button", { name: "Choose another file" })).toBeVisible();
    expect(screen.getByRole("button", { name: "Continue to preview" })).toBeEnabled();
    const detected = within(screen.getByRole("region", { name: "Supported exports" }))
      .getByText("DEGIRO: Transactions")
      .closest("li");
    expect(detected).toHaveAttribute("data-detected", "true");
  });

  it("names the columns an unrecognised file lacks, and blocks Upload", async () => {
    stubApi({
      [IMPORTS]: () =>
        problem(422, "The file is not in a supported broker export format.", {
          type: "unrecognised-format",
          closest_format: "degiro-transactions",
          missing_columns: ["Product", "ISIN", "Quantity"],
        }),
    });
    renderImport();
    await upload("a,b\n", "portfolio-overview.csv");
    const alert = await screen.findByRole("alert");
    expect(
      within(alert).getByText("Unrecognised file format. Nothing was imported."),
    ).toBeVisible();
    expect(alert).toHaveTextContent(
      "portfolio-overview.csv does not match a supported export: the columns Product, ISIN and Quantity of a DEGIRO Transactions export were not found in the header row.",
    );
    expect(screen.getByRole("button", { name: "Choose another file" })).toBeVisible();
    expect(screen.getByText("Upload a supported file to continue.")).toBeVisible();
    const upload1 = stepItems()[0];
    expect(upload1).toHaveAttribute("data-state", "blocked");
    expect(upload1).toHaveTextContent("Not recognised");
  });

  it("shows an oversize file as nothing imported", async () => {
    stubApi({ [IMPORTS]: () => problem(413, "Too large") });
    renderImport();
    await upload();
    expect(await screen.findByText(/file is too large.*nothing was imported/i)).toBeVisible();
  });

  it("drops the first import when another file is chosen", async () => {
    let uploads = 0;
    const calls = stubApi({
      [IMPORTS]: () => {
        uploads += 1;
        return json(preview(), 201);
      },
      [`DELETE ${ONE}`]: () => new Response(null, { status: 204 }),
    });
    renderImport();
    await upload();
    await screen.findByText(/detected:/i);
    await upload("x\n", "other.csv");
    await waitFor(() => expect(uploads).toBe(2));
    expect(calls).toContain(`DELETE ${ONE}`);
    expect(await screen.findByText("other.csv")).toBeVisible();
  });
});

describe("Upload step reason", () => {
  it("shows the next-step hint as plain muted text, without an icon", async () => {
    stubApi({ [IMPORTS]: () => json(preview(), 201) });
    renderImport();
    await upload();
    const hint = await screen.findByText(
      "Next, every row is read and shown to you. Nothing is saved yet.",
    );
    expect(hint.closest("p")).toHaveClass("text-muted-foreground");
    expect(hint.closest("p")?.querySelector("svg")).toBeNull();
  });

  it("keeps the icon on a blocking reason", async () => {
    stubApi({
      [IMPORTS]: () =>
        json(
          blocked("match", ["Choose a listing."], {
            match_counts: { ...preview().match_counts, ambiguous: 1, unresolved: 1 },
          }),
          201,
        ),
    });
    renderImport();
    await goTo("Match");
    const why = screen.getByText(/^Continue is disabled: choose a listing/);
    expect(why.closest("p")?.querySelector("svg")).not.toBeNull();
  });
});

describe("Preview", () => {
  it("shows the count chips, the parsed rows with ISIN under the name, and the ignored lines", async () => {
    stubApi({ [IMPORTS]: () => json(preview(), 201) });
    renderImport();
    await goTo("Preview");
    const card = screen.getByRole("region", { name: "Preview" });
    expect(within(card).getByText("new").parentElement).toHaveTextContent("1 new");
    expect(within(card).getByText("duplicate").parentElement).toHaveTextContent("1 duplicate");
    expect(within(card).getByText("ignored").parentElement).toHaveTextContent("1 ignored");
    expect(within(card).getByText("unreadable").parentElement).toHaveTextContent("0 unreadable");
    expect(screen.getByText("All 2 rows were read")).toBeVisible();
    const table = screen.getByRole("table", { name: /parsed rows/i });
    expect(within(table).queryByRole("columnheader", { name: "ISIN" })).toBeNull();
    const first = within(table).getAllByRole("row")[1] as HTMLElement;
    expect(within(first).getByText("Buy")).toBeVisible();
    expect(within(first).getByText("IE00FAKE0001")).toBeVisible();
    expect(within(first).getByText("New")).toBeVisible();
    const ignored = screen.getByRole("table", { name: "Ignored rows" });
    expect(within(ignored).getByText("Line 4")).toBeVisible();
    expect(within(ignored).getByText("Deposit, not a wallet transaction")).toBeVisible();
  });

  it("filters the parsed rows to New or Duplicate", async () => {
    stubApi({ [IMPORTS]: () => json(preview(), 201) });
    renderImport();
    await goTo("Preview");
    const table = () => screen.getByRole("table", { name: /parsed rows/i });
    expect(within(table()).getAllByRole("row")).toHaveLength(3);
    fireEvent.click(screen.getByRole("radio", { name: "Duplicate 1" }));
    expect(within(table()).getAllByRole("row")).toHaveLength(2);
    expect(within(table()).getByText("Sell")).toBeVisible();
    fireEvent.click(screen.getByRole("radio", { name: "New 1" }));
    expect(within(table()).getByText("Buy")).toBeVisible();
  });

  it("prices a row in its own currency and labels the fees with theirs", async () => {
    const usdTrade = row({ currency: "USD", fees_currency: "EUR" });
    stubApi({ [IMPORTS]: () => json(preview({ rows: [usdTrade] }), 201) });
    renderImport();
    await goTo("Preview");
    const table = screen.getByRole("table", { name: /parsed rows/i });
    const first = within(table).getAllByRole("row")[1] as HTMLElement;
    const [price, amount, fees] = within(first)
      .getAllByRole("cell")
      .slice(5, 8)
      .map((cell) => cell.textContent);
    expect([price, amount, fees]).toEqual([
      formatPrice("80.0000", "USD"),
      formatMoney("800.00", "USD"),
      formatMoney("1.00", "EUR"),
    ]);
  });

  it("blocks Continue while rows are unreadable and shows them as found in the file", async () => {
    stubApi({
      [IMPORTS]: () =>
        json(
          blocked("preview", ["1 row(s) in the file could not be read."], {
            errors: [{ line: 17, reason: 'Price is not a number: "n/a"', raw: "14/03/2026,n/a" }],
            counts: {
              rows: 2,
              new: 1,
              duplicate: 1,
              ignored: 1,
              errors: 1,
              without_product_new: 0,
              without_product_duplicate: 0,
              lines: 4,
            },
          }),
          201,
        ),
    });
    renderImport();
    await upload();
    fireEvent.click(await screen.findByRole("button", { name: "Continue to preview" }));
    await screen.findByRole("heading", { level: 2, name: "Preview" });
    expect(screen.getByText("1 row could not be read")).toBeVisible();
    expect(screen.getByRole("button", { name: "Upload fixed file" })).toBeVisible();
    const table = screen.getByRole("table", { name: "Unreadable rows" });
    expect(within(table).getByText("Line 17")).toBeVisible();
    expect(within(table).getByText("14/03/2026,n/a")).toBeVisible();
    expect(continueButton()).toBeDisabled();
    expect(continueButton()).toHaveAccessibleName("Continue to match");
    expect(screen.getByText("Continue is disabled: 1 row is unreadable.")).toBeVisible();
    const step = stepItems()[1];
    expect(step).toHaveAttribute("data-state", "blocked");
    expect(step).toHaveTextContent("1 unreadable");
  });

  it("returns to Upload and drops the import with Upload fixed file", async () => {
    const calls = stubApi({
      [IMPORTS]: () =>
        json(
          blocked("preview", ["1 row(s) in the file could not be read."], {
            errors: [{ line: 17, reason: "Bad", raw: null }],
            counts: {
              rows: 2,
              new: 1,
              duplicate: 1,
              ignored: 1,
              errors: 1,
              without_product_new: 0,
              without_product_duplicate: 0,
              lines: 4,
            },
          }),
          201,
        ),
      [`DELETE ${ONE}`]: () => new Response(null, { status: 204 }),
    });
    renderImport();
    await goTo("Preview");
    fireEvent.click(screen.getByRole("button", { name: "Upload fixed file" }));
    expect(await screen.findByRole("button", { name: "Choose file" })).toBeVisible();
    expect(calls).toContain(`DELETE ${ONE}`);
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
    listing: null,
    reason: "Choose the Symbol for Example World ETF.",
    transaction_count: 9,
    candidates: [
      {
        symbol_id: "sym-x",
        name: "Example World ETF",
        exchange: "XETR",
        exchange_name: "XETRA",
        currency: "EUR",
        ticker: "EXS5",
      },
      {
        symbol_id: "sym-a",
        name: "Example World ETF",
        exchange: "XAMS",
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
    listing: null,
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
    listing: null,
    candidates: [],
    reason: "Trades in USD",
  });
  const allFour = (over: Partial<ImportPreviewResponse> = {}) =>
    preview({
      products: [product(), ambiguous, missing, nonEur],
      can_confirm: false,
      reasons: [ambiguous.reason!, missing.reason!, nonEur.reason!],
      blockers: [ambiguous, missing, nonEur].map((p) => ({
        step: "match" as const,
        reason: p.reason!,
        product_key: p.key,
      })),
      match_counts: { total: 4, matched: 1, ambiguous: 1, missing: 1, non_eur: 1, unresolved: 3 },
      ...over,
    });

  it("shows each state in the design's words, the counts and the reason beside Continue", async () => {
    stubApi({
      [IMPORTS]: () => json(allFour(), 201),
      [SUGGESTIONS]: () => json({ products: [noSuggestion(missing)] }),
    });
    renderImport();
    await goTo("Match");
    const card = screen.getByRole("region", { name: "Match products to symbols" });
    for (const text of ["matched", "choose listing", "missing symbol", "non-EUR"]) {
      expect(within(card).getByText(text).parentElement).toHaveTextContent(`1 ${text}`);
    }
    expect(screen.getByText("3 products need attention")).toBeVisible();
    expect(
      screen.getByText(
        "Choose a listing, add the missing symbol, and remove the non-EUR product from your file. Nothing is imported until every product is matched.",
      ),
    ).toBeVisible();
    const rows = within(card).getAllByRole("listitem");
    expect(rows[0]).toHaveTextContent("Matched");
    expect(rows[0]).toHaveTextContent("XETRA EXS5 · EUR");
    expect(rows[0]).toHaveTextContent("1 transaction");
    expect(within(rows[1]).getByText("Several listings found")).toBeVisible();
    expect(rows[1]).toHaveTextContent("9 transactions");
    expect(screen.getByRole("radio", { name: "XETRA EXS5" })).toHaveAccessibleDescription(
      "XETR · EUR · Example World ETF",
    );
    expect(screen.getByRole("radio", { name: "Euronext Amsterdam EXSA" })).toBeVisible();
    expect(within(rows[2]).getByText("No symbol found")).toBeVisible();
    expect(within(rows[2]).getByRole("link", { name: /search and add symbol/i })).toHaveAttribute(
      "href",
      "/symbols?q=IE00FAKE0003",
    );
    expect(rows[2]).toHaveTextContent("Searches by ISIN IE00FAKE0003");
    expect(await within(rows[2]).findByText("No EUR listing found on XETR")).toBeVisible();
    expect(within(rows[3]).getByText("Non-EUR (blocking)")).toBeVisible();
    expect(
      within(rows[3]).getByText("This product trades in USD. Only EUR products can be imported."),
    ).toBeVisible();
    expect(continueButton()).toBeDisabled();
    expect(
      screen.getByText(
        "Continue is disabled: choose a listing for 1 product, add a symbol for 1, and remove 1 non-EUR product.",
      ),
    ).toBeVisible();
    const step = stepItems()[2];
    expect(step).toHaveTextContent("3 to resolve");
  });

  it("counts the stepper badge from the API's unresolved products, not from the blockers", async () => {
    stubApi({
      [IMPORTS]: () =>
        json(allFour({ match_counts: { ...allFour().match_counts, unresolved: 5 } }), 201),
      [SUGGESTIONS]: () => json({ products: [noSuggestion(missing)] }),
    });
    renderImport();
    await goTo("Match");
    expect(stepItems()[2]).toHaveTextContent("5 to resolve");
  });

  it("falls back to the step's blockers when no product is unresolved (a row-level blocker)", async () => {
    stubApi({
      [IMPORTS]: () =>
        json(
          blocked("match", ["The row on line 2 is not in EUR."], {
            match_counts: { ...preview().match_counts, unresolved: 0 },
          }),
          201,
        ),
    });
    renderImport();
    await goTo("Match");
    const step = stepItems()[2];
    expect(step).toHaveTextContent("1 to resolve");
    expect(step).not.toHaveTextContent("0 to resolve");
  });

  it("saves a radio choice with PUT and shows the updated preview", async () => {
    let body: unknown;
    const resolved = {
      ...ambiguous,
      state: "matched" as const,
      symbol_id: "sym-a",
      listing: ambiguous.candidates[1]!,
      reason: null,
    };
    stubApi({
      [IMPORTS]: () =>
        json(
          blocked("match", [ambiguous.reason!], {
            products: [ambiguous],
            match_counts: { ...preview().match_counts, matched: 0, ambiguous: 1, unresolved: 1 },
          }),
          201,
        ),
      [`PUT ${ONE}/products/IE00FAKE0002%3AAEX`]: async (r) => {
        body = await r.json();
        return json(preview({ products: [resolved] }));
      },
    });
    renderImport();
    await goTo("Match");
    fireEvent.click(screen.getByRole("radio", { name: /euronext amsterdam/i }));
    await waitFor(() => expect(continueButton()).toBeEnabled());
    expect(body).toEqual({ symbol_id: "sym-a" });
    expect(screen.getByText("Every product is matched")).toBeVisible();
    expect(screen.getByText("Listing chosen")).toBeVisible();
    expect(screen.getByRole("radio", { name: /euronext amsterdam/i })).toBeChecked();
    expect(screen.getByText("of 1 matched").parentElement).toHaveTextContent("1 of 1 matched");
  });

  it("offers the only listing on another exchange as a choice (Grill Decision 24)", async () => {
    const single = { ...ambiguous, candidates: [ambiguous.candidates[0]!] };
    stubApi({
      [IMPORTS]: () =>
        json(
          blocked("match", [single.reason!], {
            products: [single],
            match_counts: {
              total: 1,
              matched: 0,
              ambiguous: 1,
              missing: 0,
              non_eur: 0,
              unresolved: 1,
            },
          }),
          201,
        ),
    });
    renderImport();
    await goTo("Match");
    expect(screen.getByText("Exchange differs")).toBeVisible();
    expect(screen.getByRole("alert")).toHaveTextContent(
      "1 product needs attentionChoose a listing. Nothing is imported until every product is matched.",
    );
    expect(screen.queryByText("Several listings found")).toBeNull();
    expect(screen.getByRole("radio", { name: "XETRA EXS5" })).not.toBeChecked();
  });

  it("reads the preview again with Check again after a Symbol was added elsewhere", async () => {
    let reads = 0;
    stubApi({
      [IMPORTS]: () => json(blocked("match", [missing.reason!], { products: [missing] }), 201),
      [SUGGESTIONS]: () => json({ products: [noSuggestion(missing)] }),
      [`GET ${ONE}`]: () => {
        reads += 1;
        return json(preview());
      },
    });
    renderImport();
    await goTo("Match");
    fireEvent.click(screen.getByRole("button", { name: /check again/i }));
    await waitFor(() => expect(continueButton()).toBeEnabled());
    expect(reads).toBeGreaterThan(0);
  });

  it("returns to Upload from a non-EUR product with Upload a different file", async () => {
    const calls = stubApi({
      [IMPORTS]: () => json(blocked("match", [nonEur.reason!], { products: [nonEur] }), 201),
      [`DELETE ${ONE}`]: () => new Response(null, { status: 204 }),
    });
    renderImport();
    await goTo("Match");
    fireEvent.click(screen.getByRole("button", { name: "Upload a different file" }));
    expect(await screen.findByRole("button", { name: "Choose file" })).toBeVisible();
    expect(calls).toContain(`DELETE ${ONE}`);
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
      listing: null,
      candidates: [],
      reason: "No tracked Symbol has this ISIN",
    });
  const matched = (p: ProductMatchResponse): ProductMatchResponse => {
    const candidate = {
      symbol_id: `sym-${p.isin}`,
      name: p.name,
      exchange: "XETR",
      exchange_name: "XETRA",
      currency: "EUR",
      ticker: "X",
    };
    return {
      ...p,
      state: "matched",
      symbol_id: candidate.symbol_id,
      candidates: [candidate],
      listing: candidate,
      reason: null,
    };
  };
  const missingAt = (products: ProductMatchResponse[]) =>
    blocked(
      "match",
      products.map((p) => p.reason!),
      { products },
    );
  const symbolView = (body: { isin: string; exchange: string; ticker: string }) =>
    json({ id: `sym-${body.isin}`, name: "Example", currency: "EUR", ...body }, 201);

  it("shows the found listing with Add and match, and no Add all for one", async () => {
    stubApi({
      [IMPORTS]: () => json(missingAt([missing(1)]), 201),
      [SUGGESTIONS]: () => json({ products: [suggested(missing(1), "EXF1.DE")] }),
    });
    renderImport();
    await goTo("Match");
    expect(await screen.findByText(/Found: Example Fund 1, XETR,/)).toHaveTextContent(
      "Found: Example Fund 1, XETR, EXF1.DE, EUR",
    );
    expect(screen.getByRole("button", { name: /add and match/i })).toBeVisible();
    expect(screen.queryByRole("button", { name: /add all/i })).toBeNull();
  });

  it("adds the listing with POST /symbols, reads the preview again and marks it added just now", async () => {
    const added: unknown[] = [];
    stubApi({
      [IMPORTS]: () => json(missingAt([missing(1)]), 201),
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
    await waitFor(() => expect(continueButton()).toBeEnabled());
    expect(added).toEqual([{ isin: "IE00FAKE0001", exchange: "XETR", ticker: "EXF1.DE" }]);
    expect(screen.getByText("Matched")).toBeVisible();
    expect(screen.getByText("Symbol added just now")).toBeVisible();
  });

  it("adds every suggestion with Add all", async () => {
    const added: string[] = [];
    stubApi({
      [IMPORTS]: () => json(missingAt([missing(1), missing(2)]), 201),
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
    await waitFor(() => expect(continueButton()).toBeEnabled());
    expect(added.sort()).toEqual(["EXF1.DE", "EXF2.DE"]);
  });

  it("shows an add error on that product only and still matches the others", async () => {
    stubApi({
      [IMPORTS]: () => json(missingAt([missing(1), missing(2)]), 201),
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
          blocked("match", [missing(1).reason!], {
            products: [missing(1), matched(missing(2))],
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
    await waitFor(() => expect(within(second).getByText("Matched")).toBeVisible());
    expect(within(second).queryByRole("alert")).toBeNull();
  });

  it.each([
    [409, "That Symbol already exists."],
    [422, "The ISIN is not valid."],
    [502, "The market data provider answered badly."],
  ])("shows a %i add error on that product", async (status, detail) => {
    const one = missing(1);
    stubApi({
      [IMPORTS]: () => json(missingAt([one]), 201),
      [SUGGESTIONS]: () => json({ products: [suggested(one, "EXF1.DE")] }),
      [SYMBOLS]: () => problem(status, detail),
      [`GET ${ONE}`]: () => json(missingAt([one])),
    });
    renderImport();
    await goTo("Match");
    fireEvent.click(await screen.findByRole("button", { name: /add and match/i }));
    expect(await screen.findByText(detail)).toBeVisible();
    expect(continueButton()).toBeDisabled();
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
        exchange: "XETR",
        exchange_name: "XETRA",
        currency: "EUR",
        ticker: "EXS5",
      },
      {
        symbol_id: "sym-a",
        name: "Example World ETF",
        exchange: "XAMS",
        exchange_name: "Euronext Amsterdam",
        currency: "EUR",
        ticker: "EXSA",
      },
    ],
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

  it("blocks Continue on a blocker that is not about one product, and lists it in the alert", async () => {
    stubApi({
      [IMPORTS]: () => json(blocked("match", ["Another rule refuses this import"]), 201),
    });
    renderImport();
    await goTo("Match");
    const alert = screen.getByRole("alert");
    expect(within(alert).getByText("1 row needs attention")).toBeVisible();
    expect(within(alert).getByText("Another rule refuses this import")).toBeVisible();
    expect(continueButton()).toBeDisabled();
  });

  it("shows the expired frame when the suggestions answer 410", async () => {
    const missing = product({ state: "missing", symbol_id: null, candidates: [], listing: null });
    stubApi({
      [IMPORTS]: () => json(blocked("match", ["Missing"], { products: [missing] }), 201),
      [SUGGESTIONS]: () => problem(410, "This import expired.", { type: "import-expired" }),
    });
    renderImport();
    await goTo("Match");
    expect(
      await screen.findByRole("heading", { level: 2, name: "Import session expired" }),
    ).toBeVisible();
  });
});

describe("Duplicates", () => {
  it("lists the skipped rows with the date each was imported earlier", async () => {
    stubApi({
      [IMPORTS]: () =>
        json(
          preview({
            rows: [
              row(),
              row({
                line: 3,
                kind: "sell",
                fingerprint: "fp-3",
                status: "duplicate",
                imported_on: "2026-09-20",
              }),
            ],
          }),
          201,
        ),
    });
    renderImport();
    await goTo("Duplicates");
    const card = screen.getByRole("region", { name: "Duplicates" });
    expect(within(card).getByText("skipped").parentElement).toHaveTextContent("1 skipped");
    expect(within(card).getByText("still new").parentElement).toHaveTextContent("1 still new");
    expect(screen.getByText("1 row will be skipped")).toBeVisible();
    const table = screen.getByRole("table", { name: /skipped rows/i });
    expect(within(table).getAllByRole("row")).toHaveLength(2);
    expect(within(table).getByRole("columnheader", { name: "Imported earlier" })).toBeVisible();
    expect(within(table).getByText("Sell")).toBeVisible();
    expect(within(table).getByText("Skipped")).toBeVisible();
    expect(within(table).getByText(/^on /)).toHaveTextContent(/^on 20 sep 2026$/);
    expect(continueButton()).toHaveAccessibleName("Continue to confirm");
    expect(continueButton()).toBeEnabled();
  });

  it("says so when no row was imported before (no design; W15)", async () => {
    stubApi({
      [IMPORTS]: () =>
        json(
          preview({
            rows: [row()],
            counts: {
              rows: 1,
              new: 1,
              duplicate: 0,
              ignored: 0,
              errors: 0,
              without_product_new: 0,
              without_product_duplicate: 0,
              lines: 1,
            },
          }),
          201,
        ),
    });
    renderImport();
    await goTo("Duplicates");
    expect(screen.getByText("No row in this file was imported before.")).toBeVisible();
  });
});

describe("Confirm", () => {
  it("summarises new and skipped rows per product with the chosen listing, then confirms", async () => {
    const calls = stubApi({
      [IMPORTS]: () => json(preview(), 201),
      [`POST ${ONE}/confirm`]: () => json({ written: 1, skipped: 1 }),
    });
    renderImport();
    await goTo("Confirm");
    expect(screen.getByText("1 new transaction will be added.")).toBeVisible();
    expect(screen.getByText("1 duplicate will be skipped.")).toBeVisible();
    const table = screen.getByRole("table", { name: "New and skipped rows per product" });
    const [, first, total] = within(table).getAllByRole("row");
    expect(first).toHaveTextContent("Example S&P 500 UCITS ETF");
    expect(first).toHaveTextContent("XETRA · EXS5");
    expect(total).toHaveTextContent("Total11");
    expect(
      screen.getByText("The import is all or nothing: if saving fails, no transaction is added."),
    ).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Confirm import" }));
    expect(await screen.findByRole("heading", { level: 2, name: "Import complete" })).toBeVisible();
    expect(
      screen.getByText("1 transaction was added to your Wallet. 1 duplicate was skipped."),
    ).toBeVisible();
    expect(screen.getByRole("link", { name: /go to wallet/i })).toHaveAttribute("href", "/wallet");
    expect(screen.getByText("Finished")).toBeVisible();
    expect(screen.queryByRole("button", { name: "Cancel import" })).toBeNull();
    const steps = within(screen.getByRole("region", { name: "Import progress" })).getAllByRole(
      "listitem",
    );
    expect(steps.every((s) => s.getAttribute("data-state") === "done")).toBe(true);
    expect(calls).toContain(`POST ${ONE}/confirm`);
  });

  it("starts over with Import another file", async () => {
    stubApi({
      [IMPORTS]: () => json(preview(), 201),
      [`POST ${ONE}/confirm`]: () => json({ written: 1, skipped: 1 }),
    });
    renderImport();
    await goTo("Confirm");
    fireEvent.click(screen.getByRole("button", { name: "Confirm import" }));
    fireEvent.click(await screen.findByRole("button", { name: "Import another file" }));
    expect(await screen.findByRole("button", { name: "Choose file" })).toBeVisible();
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
    expect(await screen.findByRole("heading", { name: "Import complete" })).toBeVisible();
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
    expect(await screen.findByLabelText(/choose a csv file/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Choose file" })).toBeVisible();
    expect(calls).toContain(`DELETE ${ONE}`);
  });

  it("shows the designed expired state, with the current step blocked", async () => {
    stubApi({
      [IMPORTS]: () => json(blocked("match", ["Missing"]), 201),
      [`GET ${ONE}`]: () => problem(410, "This import expired.", { type: "import-expired" }),
    });
    renderImport();
    await goTo("Match");
    fireEvent.click(screen.getByRole("button", { name: /check again/i }));
    expect(
      await screen.findByRole("heading", { level: 2, name: "Import session expired" }),
    ).toBeVisible();
    expect(screen.getByText("Session ended")).toBeVisible();
    const step = stepItems()[2];
    expect(step).toHaveAttribute("data-state", "blocked");
    expect(step).toHaveTextContent("Session expired");
    expect(screen.getByRole("link", { name: "Go to Wallet" })).toHaveAttribute("href", "/wallet");
    fireEvent.click(screen.getByRole("button", { name: "Start a new import" }));
    expect(await screen.findByRole("button", { name: "Choose file" })).toBeVisible();
  });

  it("shows the expired state when confirm answers 410", async () => {
    stubApi({
      [IMPORTS]: () => json(preview(), 201),
      [`POST ${ONE}/confirm`]: () =>
        problem(410, "This import expired.", { type: "import-expired" }),
    });
    renderImport();
    await goTo("Confirm");
    fireEvent.click(screen.getByRole("button", { name: /confirm import/i }));
    expect(
      await screen.findByRole("heading", { level: 2, name: "Import session expired" }),
    ).toBeVisible();
    expect(screen.queryByRole("button", { name: /try again/i })).toBeNull();
  });

  it("shows the expired state when a match choice answers 410", async () => {
    const one = product({
      key: "IE00FAKE0002:AEX",
      state: "ambiguous",
      symbol_id: null,
      listing: null,
      reason: "Choose",
      candidates: [
        {
          symbol_id: "sym-a",
          name: "Example World ETF",
          exchange: "XAMS",
          exchange_name: "Euronext Amsterdam",
          currency: "EUR",
          ticker: "EXSA",
        },
      ],
    });
    stubApi({
      [IMPORTS]: () => json(blocked("match", ["Choose"], { products: [one] }), 201),
      [`PUT ${ONE}/products/IE00FAKE0002%3AAEX`]: () =>
        problem(410, "This import expired.", { type: "import-expired" }),
    });
    renderImport();
    await goTo("Match");
    fireEvent.click(screen.getByRole("radio", { name: /euronext amsterdam/i }));
    expect(
      await screen.findByRole("heading", { level: 2, name: "Import session expired" }),
    ).toBeVisible();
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
    expect(
      screen.getByRole("heading", { level: 2, name: "Match products to symbols" }),
    ).toHaveFocus();
    fireEvent.click(continueButton());
    expect(await screen.findByRole("heading", { level: 2, name: "Duplicates" })).toHaveFocus();
    fireEvent.click(continueButton());
    expect(await screen.findByRole("heading", { level: 2, name: "Confirm import" })).toHaveFocus();
    fireEvent.click(screen.getByRole("button", { name: /^back$/i }));
    expect(await screen.findByRole("heading", { level: 2, name: "Duplicates" })).toHaveFocus();
  });

  it("moves focus to the success state, a live region, when confirm succeeds", async () => {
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

describe("Confirm, rows without a product", () => {
  it("draws the account costs as their own row so the Total adds up, from the API's counts", async () => {
    stubApi({
      [IMPORTS]: () =>
        json(
          preview({
            counts: {
              rows: 5,
              new: 4,
              duplicate: 1,
              without_product_new: 3,
              without_product_duplicate: 1,
              ignored: 0,
              errors: 0,
              lines: 5,
            },
          }),
          201,
        ),
    });
    renderImport();
    await goTo("Confirm");
    const table = screen.getByRole("table", { name: "New and skipped rows per product" });
    const [, first, costs, total] = within(table).getAllByRole("row");
    expect(first).toHaveTextContent("XETRA · EXS510");
    expect(costs).toHaveTextContent("Account costs (no product)–31");
    expect(total).toHaveTextContent("Total41");
  });

  it("has no account costs row when every row has a product", async () => {
    stubApi({ [IMPORTS]: () => json(preview(), 201) });
    renderImport();
    await goTo("Confirm");
    expect(screen.queryByText("Account costs (no product)")).toBeNull();
  });
});

describe("Behaviour fixes", () => {
  it("stops an import with nothing new at Duplicates: no way to confirm it", async () => {
    const allDuplicates = preview({
      rows: [row({ status: "duplicate", imported_on: "2026-09-20" })],
      counts: {
        rows: 1,
        new: 0,
        duplicate: 1,
        ignored: 0,
        errors: 0,
        without_product_new: 0,
        without_product_duplicate: 0,
        lines: 1,
      },
      can_confirm: false,
      reasons: ["Nothing new to import."],
      blockers: [{ step: "duplicates", reason: "Nothing new to import.", product_key: null }],
    });
    stubApi({ [IMPORTS]: () => json(allDuplicates, 201) });
    renderImport();
    await upload();
    for (const name of ["Preview", "Match products to symbols", "Duplicates"]) {
      fireEvent.click(await screen.findByRole("button", { name: /^continue/i }));
      await screen.findByRole("heading", { level: 2, name });
    }
    expect(screen.getByRole("heading", { name: "Nothing new to import" })).toBeVisible();
    expect(screen.getByRole("button", { name: /^continue/i })).toBeDisabled();
    expect(screen.getByText("Continue is disabled: there is nothing new to add.")).toBeVisible();
    expect(screen.queryByRole("button", { name: /finish|confirm import/i })).toBeNull();
  });

  it("draws the nothing-new Duplicates step as designed: current step, muted reason, no subtitle", async () => {
    const allDuplicates = preview({
      rows: [row({ status: "duplicate", imported_on: "2026-09-20" })],
      counts: {
        rows: 1,
        new: 0,
        duplicate: 1,
        ignored: 0,
        errors: 0,
        without_product_new: 0,
        without_product_duplicate: 0,
        lines: 1,
      },
      can_confirm: false,
      reasons: ["Nothing new to import."],
      blockers: [{ step: "duplicates", reason: "Nothing new to import.", product_key: null }],
    });
    stubApi({ [IMPORTS]: () => json(allDuplicates, 201) });
    renderImport();
    await upload();
    for (const name of ["Preview", "Match products to symbols", "Duplicates"]) {
      fireEvent.click(await screen.findByRole("button", { name: /^continue/i }));
      await screen.findByRole("heading", { level: 2, name });
    }
    const current = document.querySelector('[aria-current="step"]');
    expect(current).toHaveTextContent("Duplicates");
    expect(current).not.toHaveTextContent("Nothing new");
    expect(screen.queryByText("Nothing new")).toBeNull();
    const why = screen.getByText("Continue is disabled: there is nothing new to add.");
    expect(why.closest("p")).toHaveClass("text-muted-foreground");
    expect(why.closest("p")).not.toHaveClass("text-status-error-text");
    expect(screen.getByRole("button", { name: /^continue/i })).toHaveAccessibleDescription(
      "Continue is disabled: there is nothing new to add.",
    );
    expect(screen.queryByText(/rows that match a transaction you imported earlier/i)).toBeNull();
  });

  it("shows each blocking reason on the Match step once", async () => {
    const ambiguous = product({
      key: "IE00FAKE0002:AEX",
      name: "Example World ETF",
      isin: "IE00FAKE0002",
      state: "ambiguous",
      symbol_id: null,
      listing: null,
      reason: "Choose the Symbol for Example World ETF.",
    });
    const rowReason = "Line 7: amounts in USD; only EUR amounts can be imported.";
    stubApi({
      [IMPORTS]: () =>
        json(
          preview({
            products: [ambiguous],
            can_confirm: false,
            reasons: [ambiguous.reason!, rowReason],
            blockers: [
              { step: "match", reason: ambiguous.reason!, product_key: ambiguous.key },
              { step: "match", reason: rowReason, product_key: null },
            ],
            match_counts: {
              total: 1,
              matched: 0,
              ambiguous: 1,
              missing: 0,
              non_eur: 0,
              unresolved: 1,
            },
          }),
          201,
        ),
    });
    renderImport();
    await upload();
    for (let i = 0; i < 2; i++) {
      fireEvent.click(await screen.findByRole("button", { name: /^continue/i }));
    }
    await screen.findByRole("heading", { level: 2, name: /match/i });
    expect(screen.queryAllByText(ambiguous.reason!).length).toBeLessThanOrEqual(1);
    expect(screen.getAllByText(rowReason)).toHaveLength(1);
  });
});
