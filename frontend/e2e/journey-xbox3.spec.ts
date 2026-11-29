import { expect, test } from "@playwright/test";
import { ensureLoggedIn } from "./support/auth";

// Box 3 journey (spec 07): a buy dated last year, synthetic rates for this year, the Box 3 estimate
// from the Wallet, then an edit that moves the figures. Offline provider (one fake EUR listing,
// flat price 100): run with `MARKET_DATA_PROVIDER=fake make gate`. The Wallet journey dates its
// transactions in the current year, so they never count on this year's 1 January; this journey
// deletes its own buy at the end, so reruns start clean.
test.skip(
  process.env.MARKET_DATA_PROVIDER !== "fake",
  "needs the offline provider: MARKET_DATA_PROVIDER=fake make gate",
);

const FUND = "Fake World Fund";
const THIS_YEAR = new Date().getFullYear();
const BUY_DATE = `${THIS_YEAR - 1}-06-03`;

test("box 3 journey: buy last year, enter rates, read the estimate, edit, see it update", async ({
  page,
}) => {
  await ensureLoggedIn(page, "/symbols");

  await page.getByLabel("Find a listing to add").fill("fake world");
  const add = page.getByRole("button", { name: `Add ${FUND}, XETRA, EUR` });
  const added = page.getByText("Added", { exact: true });
  await expect(add.or(added)).toBeVisible();
  if (await add.isVisible()) {
    await add.click();
    await expect(page.getByText("Symbol added")).toBeVisible();
  }

  // Buy 10 at 100 last year: 1.000,00 on 1 January.
  await page.goto("/wallet");
  await page.getByRole("button", { name: "Add transaction" }).click();
  const sheet = page.getByRole("dialog", { name: "Add transaction" });
  await sheet.getByRole("radio", { name: "Buy" }).click();
  await sheet.getByLabel("Date").fill(BUY_DATE);
  await sheet.getByRole("combobox", { name: "Symbol" }).click();
  await page.getByRole("option", { name: new RegExp(`^${FUND}`) }).click();
  await sheet.getByLabel("Quantity").fill("10");
  await sheet.getByLabel("Price").fill("100");
  await sheet.getByRole("button", { name: "Add transaction" }).click();
  await expect(page.getByRole("dialog")).toBeHidden();

  // Synthetic rates for this year: deemed return 6 %, allowance 500, rate 36 %, no partner.
  // A year without rates is a "No rates set" row with an Edit button; a stored year is editable.
  await page.goto("/settings?section=taxation");
  const year = String(THIS_YEAR);
  const editRates = page.getByRole("button", { name: `Edit ${year}`, exact: true });
  const row = page.getByRole("row", { name: `Rates ${year}`, exact: true });
  await expect(row).toBeVisible();
  if (await editRates.isVisible()) await editRates.click();
  await row.getByLabel(`Deemed return ${year}`).fill("6");
  await row.getByLabel(`Tax-free allowance ${year}`).fill("500");
  await row.getByLabel(`Rate ${year}`).fill("36");
  await page.getByRole("button", { name: "Save Box 3 rates" }).click();
  await expect(page.getByText("Box 3 settings are in effect.")).toBeVisible();

  // Open Box 3 from the Wallet: value 1.000,00, base 500,00, tax 10,80.
  await page.goto("/wallet");
  await page.getByRole("link", { name: "Box 3 estimate" }).click();
  await expect(page.getByRole("heading", { name: "Box 3 estimate", level: 1 })).toBeVisible();
  const calculation = page.getByRole("region", { name: "Calculation" });
  await expect(calculation).toContainText(/Value on 1 jan \d{4}[\s\S]*€\s*1\.000,00/);
  await expect(calculation).toContainText(/Estimated tax \d{4}[\s\S]*€\s*10,80/);

  // Edit the buy to 20 shares: value 2.000,00, base 1.500,00, tax 32,40.
  await page.goto("/wallet");
  await page
    .getByRole("button", { name: new RegExp(`^Edit buy of ${FUND} on 3 jun ${THIS_YEAR - 1}`) })
    .click();
  const edit = page.getByRole("dialog", { name: "Edit transaction" });
  await edit.getByLabel("Quantity").fill("20");
  await edit.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByRole("dialog")).toBeHidden();
  await page.getByRole("link", { name: "Box 3 estimate" }).click();
  await expect(calculation).toContainText(/Value on 1 jan \d{4}[\s\S]*€\s*2\.000,00/);
  await expect(calculation).toContainText(/Estimated tax \d{4}[\s\S]*€\s*32,40/);

  // Clean up so the Wallet journey's holdings stay as it expects on a rerun.
  await page.goto("/wallet");
  await page
    .getByRole("button", { name: new RegExp(`^Delete buy of ${FUND} on 3 jun ${THIS_YEAR - 1}`) })
    .click();
  await page.getByRole("alertdialog").getByRole("button", { name: "Delete transaction" }).click();
  await expect(page.getByRole("alertdialog")).toBeHidden();
});
