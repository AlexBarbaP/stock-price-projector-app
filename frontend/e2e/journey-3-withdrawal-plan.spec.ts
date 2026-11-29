import { expect, test, type APIRequestContext } from "@playwright/test";
import { ensureLoggedIn } from "./support/auth";

// Journey 3 (spec 10): open the monthly plan, record the suggested sale, see it counted as withdrawn
// and the next suggestion change, and find the sell in the Wallet. The offline provider's "Fake
// Steady Fund" is a steady uptrend that ends on a new high on any day, so its valuation is never
// underpriced and the plan always suggests a sale. The journey tracks the Symbol, buys shares and
// sets the target through the API (the year comes from the server). Whatever happens, the `finally`
// removes the transactions and the Symbol and puts a previous target back; a Withdrawal year has
// no delete, so a target that did not exist before stays on the throwaway stack.
// Run with `MARKET_DATA_PROVIDER=fake make gate`.
test.skip(
  process.env.MARKET_DATA_PROVIDER !== "fake",
  "needs the offline provider: MARKET_DATA_PROVIDER=fake make gate",
);

const FUND = "Fake Steady Fund";

type Item = { id: string; type: string; symbol_name: string };
type Page<T> = { items: T[]; next_cursor: string | null };

/** Every item of a cursor-paginated list, not just the first page. */
async function listAll<T>(api: APIRequestContext, path: string): Promise<T[]> {
  const all: T[] = [];
  let cursor: string | null = null;
  do {
    const url: string = cursor ? `${path}?cursor=${encodeURIComponent(cursor)}` : path;
    const page = (await (await api.get(url)).json()) as Page<T>;
    all.push(...page.items);
    cursor = page.next_cursor;
  } while (cursor);
  return all;
}

async function findFund(api: APIRequestContext) {
  const symbols = await listAll<{ id: string; name: string }>(api, "/api/v1/symbols");
  return symbols.find((s) => s.name === FUND);
}

/** Sells first, then buys, so no holding goes negative while deleting. */
async function removeFundTransactions(api: APIRequestContext) {
  const listed = await listAll<Item>(api, "/api/v1/transactions");
  const mine = listed.filter((t) => t.symbol_name === FUND);
  for (const type of ["sell", "buy"]) {
    for (const t of mine.filter((x) => x.type === type)) {
      await api.delete(`/api/v1/transactions/${t.id}`);
    }
  }
}

test("withdrawal plan journey: open the plan, record the suggested sale, see the plan update", async ({
  page,
}) => {
  await ensureLoggedIn(page, "/symbols");
  const api = page.request;
  let year: number | undefined;
  let previous: { target: string; dividends_count: boolean } | null = null;

  try {
    await page.getByLabel("Find a listing to add").fill("fake steady");
    const add = page.getByRole("button", { name: `Add ${FUND}, XETRA, EUR` });
    const added = page.getByText("Added", { exact: true });
    await expect(add.or(added)).toBeVisible();
    if (await add.isVisible()) {
      await add.click();
      await expect(page.getByText("Symbol added")).toBeVisible();
    }
    const tracked = page
      .getByRole("table", { name: "Added symbols" })
      .getByRole("row")
      .filter({ hasText: FUND });
    await expect(tracked).toBeVisible();
    await expect(tracked.getByText("Backfilling history")).toHaveCount(0, { timeout: 30_000 });
    // A failed backfill also stops showing "Backfilling history": fail the journey here.
    await expect(tracked.getByText("History failed")).toHaveCount(0);

    // Setup through the API: shares bought on a fixed past date, and a target for the server's year.
    const symbol = await findFund(api);
    expect(symbol).toBeDefined();
    const buy = await api.post("/api/v1/transactions", {
      data: {
        type: "buy",
        trade_date: "2020-01-02",
        symbol_id: symbol?.id,
        quantity: "1000",
        price: "10",
        fees: "0",
      },
    });
    expect(buy.ok()).toBeTruthy();
    year = (await (await api.get("/api/v1/withdrawal/plan")).json()).year as number;
    const existing = await (await api.get(`/api/v1/withdrawal/years/${year}`)).json();
    if (existing.target !== null) {
      previous = { target: existing.target, dividends_count: existing.dividends_count };
    }
    const target = await api.put(`/api/v1/withdrawal/years/${year}`, { data: { target: "24000" } });
    expect(target.ok()).toBeTruthy();

    // The month's amount is covered by the Steady Fund: the API's plan names it as a sale this month.
    // A recalculation after the setup may be asynchronous on a reused stack, so poll for it.
    await expect
      .poll(
        async () => {
          const planned = await (await api.get("/api/v1/withdrawal/plan")).json();
          const month = (
            planned.months as { kind: string; sales: { symbol_id: string }[] }[] | undefined
          )?.find((m) => m.kind === "current");
          return month?.sales.map((x) => x.symbol_id) ?? [];
        },
        { timeout: 30_000 },
      )
      .toContain(symbol?.id);

    // The plan suggests a sale of the fund in the current month.
    await page.goto("/withdrawal-plan");
    await expect(page.getByRole("heading", { name: "Withdrawal plan", level: 1 })).toBeVisible();
    const table = page.getByRole("table", { name: /^Withdrawal plan per month for the rest of/ });
    // One row per sale line: the current month's lines all carry aria-current.
    const current = table.locator("tr[aria-current=date]");
    const record = current.getByRole("button", { name: `Record sale of ${FUND}` });
    await expect(record).toBeVisible();
    const before = await table.innerText();
    const progress = page.getByRole("region", { name: "Yearly progress" });
    const progressBefore = await progress.innerText();

    // Record it as suggested (the sheet is prefilled; its default date is the browser's today,
    // which is a valid date; the API offers the server's year and month but no day).
    await record.click();
    const sheet = page.getByRole("dialog");
    await expect(sheet.getByRole("heading", { name: "Record sale" })).toBeVisible();
    await expect(sheet.getByTestId("suggestion")).toContainText("Suggested: sell");
    await expect(sheet.getByLabel("Symbol")).toContainText(FUND);
    await sheet.getByRole("button", { name: "Record sale" }).click();
    // Scoped to the toast: the month table's recorded row also links "View in wallet".
    const toast = page.locator("[data-sonner-toast]");
    await expect(toast.getByText(/^Sale recorded\./)).toBeVisible();
    await expect(toast.getByRole("link", { name: "View in wallet" })).toBeVisible();
    await expect(sheet).toBeHidden();

    // The sale counts as withdrawn and the month's suggestion changes.
    await expect(progress).not.toHaveText(progressBefore);
    await expect(table).not.toHaveText(before);
    await expect(current.getByText("Recorded", { exact: true }).first()).toBeVisible();

    // The sell is in the Wallet.
    await page.goto("/wallet");
    await expect(
      page.getByRole("button", { name: new RegExp(`^Delete sell of ${FUND}`) }),
    ).toBeVisible();
  } finally {
    await removeFundTransactions(api);
    const symbol = await findFund(api);
    if (symbol) await api.delete(`/api/v1/symbols/${symbol.id}`);
    if (year !== undefined && previous) {
      await api.put(`/api/v1/withdrawal/years/${year}`, { data: previous });
    }
  }
});
