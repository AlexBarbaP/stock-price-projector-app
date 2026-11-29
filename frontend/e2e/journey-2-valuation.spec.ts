import { expect, test, type Page } from "@playwright/test";
import { ensureLoggedIn } from "./support/auth";

// Journey 2 (spec 08): open a Symbol, choose a 3-month sell window, see the suggested period,
// change the period, and see the four models, the targets, the gauge and the label update. The
// offline provider's "Fake Growth Fund" has a long, moving fake history (since 2012, whatever
// today is). The journey adds the Symbol itself and removes it at the end, so it leaves nothing
// for the other journeys and starts clean on a rerun. Run with `MARKET_DATA_PROVIDER=fake make gate`.
test.skip(
  process.env.MARKET_DATA_PROVIDER !== "fake",
  "needs the offline provider: MARKET_DATA_PROVIDER=fake make gate",
);

const FUND = "Fake Growth Fund";
const MODELS = [
  "Log-linear trend channel",
  "Monte Carlo (GBM)",
  "Record high / drawdown",
  "Technical indicators",
];

async function trackFund(page: Page): Promise<void> {
  await page.getByLabel("Find a listing to add").fill("fake growth");
  const add = page.getByRole("button", { name: `Add ${FUND}, XETRA, EUR` });
  const added = page.getByText("Added", { exact: true });
  await expect(add.or(added)).toBeVisible();
  if (await add.isVisible()) {
    await add.click();
    await expect(page.getByText("Symbol added")).toBeVisible();
  }
}

/** Waits for the projection of the current choices: cards and table drawn, not recalculating. */
async function settled(page: Page): Promise<{ summary: string; table: string; gauge: string }> {
  await expect(page.getByText(/^Updating targets, score and accuracy/)).toBeHidden();
  const score = page.getByRole("region", { name: "Valuation score" });
  const limit = page.getByRole("region", { name: "Suggested limit sell price" });
  const table = page.getByRole("region", { name: "Model comparison" }).getByRole("table");
  const gauge = score.getByRole("meter", { name: "Valuation score" });
  await expect(gauge).toBeVisible();
  await expect(table).toBeVisible();
  return {
    summary: `${await score.innerText()}\n${await limit.innerText()}`,
    table: await table.innerText(),
    gauge: (await gauge.getAttribute("aria-valuetext")) ?? "",
  };
}

test("valuation journey: choose a window, see the suggested period, change it, see it update", async ({
  page,
}) => {
  await ensureLoggedIn(page, "/symbols");
  await trackFund(page);

  // The backfill stores the whole fake history before the models can run.
  const row = page
    .getByRole("table", { name: "Added symbols" })
    .getByRole("row")
    .filter({ hasText: FUND });
  await expect(row).toBeVisible();
  await expect(row.getByText("Backfilling history")).toHaveCount(0, { timeout: 30_000 });
  // A failed backfill also stops showing "Backfilling history": fail the journey here.
  await expect(row.getByText("History failed")).toHaveCount(0);
  await row.getByRole("link", { name: FUND }).click();
  await expect(page.getByRole("heading", { name: FUND, level: 1 })).toBeVisible();

  // A 3-month window (the default) suggests 3 years of history, which applies until the owner
  // picks another.
  const inputs = page.getByRole("region", { name: "Valuation inputs" });
  await inputs.getByLabel("Number of weeks, months or years").fill("3");
  await inputs
    .getByRole("radiogroup", { name: "Unit" })
    .getByRole("radio", { name: "months" })
    .click();
  await expect(inputs.getByText("Suggested for a 3-month window: 3Y")).toBeVisible();
  const periods = inputs.getByRole("radiogroup", { name: "Analysis period" });
  await expect(periods.getByRole("radio", { name: "3Y" })).toHaveAttribute("aria-checked", "true");
  const suggested = await settled(page);

  // Every model is listed, a limit sell price is suggested and the gauge carries score and label.
  const table = page.getByRole("region", { name: "Model comparison" }).getByRole("table");
  for (const model of MODELS) {
    await expect(table.getByRole("row").filter({ hasText: model })).toBeVisible();
  }
  // The Accuracy columns show a measured hit rate for the first model (spec 09); an empty
  // state there would be a regression with this much fake history.
  for (const column of ["Hit rate", "Median error", "Samples"]) {
    await expect(table.getByRole("columnheader", { name: new RegExp(column) })).toBeVisible();
  }
  await expect(table.getByRole("row").filter({ hasText: MODELS[0] })).toContainText(/\d+%/);
  await expect(page.getByRole("region", { name: "Suggested limit sell price" })).toContainText(
    /by \d+ \w+ \d{4}/,
  );
  await expect(page.getByRole("region", { name: "Valuation score" })).toContainText(
    /Overpriced|On price|Underpriced/,
  );
  expect(suggested.gauge).toMatch(/(overpriced|on price|underpriced)$/);

  // The whole history instead: the models learn from other data, so the figures move.
  await periods.getByRole("radio", { name: "Max" }).click();
  await expect(periods.getByRole("radio", { name: "Max" })).toHaveAttribute("aria-checked", "true");
  await expect(
    inputs.getByText("Suggested for a 3-month window: 3Y. You chose Max."),
  ).toBeVisible();
  await expect(table).not.toHaveText(suggested.table);
  const changed = await settled(page);
  for (const model of MODELS) {
    await expect(table.getByRole("row").filter({ hasText: model })).toBeVisible();
  }
  expect(changed.summary).not.toEqual(suggested.summary);
  await expect(table.getByRole("row").filter({ hasText: MODELS[0] })).toContainText(/\d+%/);
  expect(changed.gauge).toMatch(/(overpriced|on price|underpriced)$/);

  // Clean up: remove the Symbol (and its stored prices) so a rerun starts from nothing.
  await page.goto("/symbols");
  await page.getByRole("button", { name: `Remove ${FUND}` }).click();
  await page.getByRole("button", { name: "Confirm remove" }).click();
  await expect(page.getByRole("row").filter({ hasText: FUND })).toHaveCount(0);
});
