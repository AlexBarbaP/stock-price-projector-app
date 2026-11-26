import { expect, test } from "@playwright/test";
import { ensureLoggedIn } from "./support/auth";

// Journey 3 (spec 10): open the monthly plan, record the suggested sale, see it counted as withdrawn
// and the next suggestion change, and find the sell in the Wallet. The offline provider's "Fake
// Growth Fund" has a long fake history, so the valuation runs. The journey tracks the Symbol, buys
// shares and sets this year's target through the API, and removes what it can at the end (a Withdrawal
// year has no delete; its target stays on the throwaway stack). Fixed past buy date, current year.
// Run with `MARKET_DATA_PROVIDER=fake make gate`.
test.skip(
  process.env.MARKET_DATA_PROVIDER !== "fake",
  "needs the offline provider: MARKET_DATA_PROVIDER=fake make gate",
);

const FUND = "Fake Growth Fund";
const YEAR = new Date().getFullYear();

test("withdrawal plan journey: open the plan, record the suggested sale, see the plan update", async ({
  page,
}) => {
  await ensureLoggedIn(page, "/symbols");

  await page.getByLabel("Search by name, ticker or ISIN").fill("fake growth");
  const add = page.getByRole("button", { name: `Add ${FUND} on XETR (FAKEG.DE)` });
  const added = page.getByRole("button", { name: "Added" });
  await expect(add.or(added)).toBeVisible();
  if (await add.isVisible()) {
    await add.click();
    await expect(page.getByRole("status").filter({ hasText: `Added ${FUND}` })).toBeVisible();
  }
  const row = page.getByRole("row").filter({ hasText: FUND });
  await expect(row).toContainText("Complete", { timeout: 30_000 });

  // Setup through the API: 1000 shares bought on a fixed past date, and a target for this year.
  const symbols = await (await page.request.get("/api/v1/symbols")).json();
  const symbol = symbols.items.find((s: { name: string }) => s.name === FUND);
  const buy = await page.request.post("/api/v1/transactions", {
    data: {
      type: "buy",
      trade_date: "2020-01-02",
      symbol_id: symbol.id,
      quantity: "1000",
      price: "10",
      fees: "0",
    },
  });
  expect(buy.ok()).toBeTruthy();
  const target = await page.request.put(`/api/v1/withdrawal/years/${YEAR}`, {
    data: { target: "24000" },
  });
  expect(target.ok()).toBeTruthy();

  // The plan suggests a sale of the fund in the current month.
  await page.goto("/withdrawal-plan");
  await expect(page.getByRole("heading", { name: "Withdrawal plan", level: 1 })).toBeVisible();
  const table = page.getByRole("table", { name: /monthly plan/i });
  const current = table.locator("tr[aria-current=date]");
  const record = current.getByRole("button", { name: `Record sale of ${FUND}` });
  await expect(record).toBeVisible();
  const before = await current.innerText();
  const progress = page.getByRole("region", { name: "Progress" });
  const progressBefore = await progress.innerText();

  // Record it as suggested (the sheet is prefilled; today is a valid date).
  await record.click();
  const sheet = page.getByRole("dialog");
  await expect(sheet.getByLabel("Type")).toHaveValue("sell");
  await expect(sheet.getByLabel("Symbol")).toContainText(FUND);
  await sheet.getByRole("button", { name: "Save" }).click();
  await expect(page.getByRole("status").filter({ hasText: /Sale recorded\./ })).toBeVisible();
  await expect(sheet).toBeHidden();

  // The sale counts as withdrawn and the month's suggestion changes.
  await expect(progress).not.toHaveText(progressBefore);
  await expect(current).not.toHaveText(before);

  // The sell is in the Wallet; remove it and the buy, then the Symbol.
  await page.goto("/wallet");
  const sell = page.getByRole("button", { name: new RegExp(`^Delete sell of ${FUND}`) });
  await expect(sell).toBeVisible();
  await sell.click();
  await page.getByRole("alertdialog").getByRole("button", { name: "Delete" }).click();
  await expect(page.getByRole("alertdialog")).toBeHidden();
  await page.getByRole("button", { name: new RegExp(`^Delete buy of ${FUND}`) }).click();
  await page.getByRole("alertdialog").getByRole("button", { name: "Delete" }).click();
  await expect(page.getByRole("alertdialog")).toBeHidden();

  await page.goto("/symbols");
  await page.getByRole("button", { name: `Remove ${FUND}` }).click();
  await page.getByRole("button", { name: "Confirm remove" }).click();
  await expect(page.getByRole("row").filter({ hasText: FUND })).toHaveCount(0);
});
