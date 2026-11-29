import { expect, test, type Page } from "@playwright/test";
import { ensureLoggedIn } from "./support/auth";

// Wallet journey (spec 04): track a Symbol, record a buy and a sell, read the holdings, edit,
// try an oversell, delete, and see the Dashboard value. The market data provider is the canned
// offline one (one fake EUR listing, flat price 100): run with `MARKET_DATA_PROVIDER=fake make gate`.
test.skip(
  process.env.MARKET_DATA_PROVIDER !== "fake",
  "needs the offline provider: MARKET_DATA_PROVIDER=fake make gate",
);

const FUND = "Fake World Fund";
// Fixed past dates: never in the future on any calendar day. The journey deletes what it records at
// the end, so nothing is left for the Box 3 journey whatever year it runs in.

async function recordTrade(
  page: Page,
  trade: { type: "Buy" | "Sell"; date: string; quantity: string; price: string },
) {
  await page.getByRole("button", { name: "Add transaction" }).click();
  const sheet = page.getByRole("dialog", { name: "Add transaction" });
  await sheet.getByLabel("Type").selectOption({ label: trade.type });
  await sheet.getByLabel("Date").fill(trade.date);
  await sheet.getByLabel("Symbol").selectOption({ label: FUND });
  await sheet.getByLabel("Quantity").fill(trade.quantity);
  await sheet.getByLabel("Price").fill(trade.price);
  await sheet.getByRole("button", { name: "Save" }).click();
}

test("wallet journey: buy, sell, edit, oversell refusal, delete, Dashboard value", async ({
  page,
}) => {
  await ensureLoggedIn(page, "/symbols");

  // Track the fake listing (already tracked when the journey reruns on the same stack).
  await page.getByLabel("Search by name, ticker or ISIN").fill("fake world");
  const add = page.getByRole("button", { name: `Add ${FUND} on XETR (FAKE.DE)` });
  const added = page.getByRole("button", { name: "Added" });
  await expect(add.or(added)).toBeVisible();
  if (await add.isVisible()) {
    await add.click();
    await expect(page.getByRole("status").filter({ hasText: `Added ${FUND}` })).toBeVisible();
  }

  await page.goto("/wallet");
  await expect(page.getByRole("heading", { name: "Wallet", level: 1 })).toBeVisible();

  // Buy 10 at 100, sell 4 at 110: 6 shares held, cost basis 600.
  await recordTrade(page, { type: "Buy", date: "2025-01-05", quantity: "10", price: "100" });
  await expect(page.getByRole("dialog")).toBeHidden();
  await recordTrade(page, { type: "Sell", date: "2025-02-02", quantity: "4", price: "110" });
  await expect(page.getByRole("dialog")).toBeHidden();

  const holdings = page.getByRole("table", { name: "Holdings per Symbol" });
  const row = holdings.getByRole("row", { name: new RegExp(FUND) });
  await expect(row).toContainText(/6/);
  await expect(row).toContainText(/600,00/);
  await expect(holdings.getByRole("row", { name: /^Total/ })).toContainText(/600,00/);

  // Edit the buy to 12 shares: 8 held.
  await page.getByRole("button", { name: new RegExp(`^Edit buy of ${FUND}`) }).click();
  const edit = page.getByRole("dialog", { name: "Edit transaction" });
  await edit.getByLabel("Quantity").fill("12");
  await edit.getByRole("button", { name: "Save" }).click();
  await expect(page.getByRole("dialog")).toBeHidden();
  await expect(row).toContainText(/800,00/);

  // Oversell: 8 held on the date, 50 refused, and the form stays open with D05's sentence.
  await recordTrade(page, { type: "Sell", date: "2025-03-02", quantity: "50", price: "100" });
  await expect(page.getByRole("alert")).toContainText(
    /You hold 8 shares on .*; you can't sell 50\./,
  );
  await page.getByRole("button", { name: "Cancel" }).click();
  await expect(page.getByRole("dialog")).toBeHidden();

  // Delete the sell: 12 held, value 1.200,00.
  await page.getByRole("button", { name: new RegExp(`^Delete sell of ${FUND}`) }).click();
  await page.getByRole("alertdialog").getByRole("button", { name: "Delete" }).click();
  await expect(page.getByRole("alertdialog")).toBeHidden();
  await expect(row).toContainText(/1\.200,00/);

  // The Dashboard value tile shows the same total.
  await page
    .getByRole("navigation", { name: "Main" })
    .getByRole("link", { name: "Dashboard" })
    .click();
  await expect(page.getByRole("heading", { name: "Dashboard", level: 1 })).toBeVisible();
  await expect(
    page
      .getByRole("region", { name: "Portfolio value" })
      .getByText(/€\s1\.200,00/)
      .first(),
  ).toBeVisible();

  // Clean up: delete the buy so the holdings are empty again.
  await page.goto("/wallet");
  await page.getByRole("button", { name: new RegExp(`^Delete buy of ${FUND}`) }).click();
  await page.getByRole("alertdialog").getByRole("button", { name: "Delete" }).click();
  await expect(page.getByRole("alertdialog")).toBeHidden();
  await expect(row).toBeHidden();
});
