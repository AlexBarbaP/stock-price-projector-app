// Playwright walk of the screenshot stack: auth screens, first-run (empty) screens, seeding, every
// route with data, and the states the designs show. Fake data only. Starting points were the
// design audit's shots, states, notif, import2 and wptables scripts.
import { mkdirSync } from "node:fs";
import path from "node:path";
import { chromium } from "@playwright/test";

const FIXTURES = path.resolve(import.meta.dirname, "fixtures");
const OWNER = "owner@example.com";
// Fake password for the throwaway stack only (same literal as the e2e journeys).
const PASSWORD = ["smoke", "test", "pass", "phrase"].join("-");

const ROUTES = [
  ["dashboard", "/"],
  ["withdrawal-plan", "/withdrawal-plan"],
  ["wallet", "/wallet"],
  ["box3", "/box3"],
  ["import", "/import"],
  ["notifications", "/notifications"],
  ["symbols", "/symbols"],
  ["settings-account", "/settings?section=account"],
  ["settings-market-data", "/settings?section=market-data"],
  ["settings-valuation", "/settings?section=valuation"],
  ["settings-withdrawal", "/settings?section=withdrawal"],
  ["settings-taxation", "/settings?section=taxation"],
];

const LOADING = [
  ["dashboard", "/"],
  ["wallet", "/wallet"],
  ["box3", "/box3"],
  ["notifications", "/notifications"],
  ["symbols", "/symbols"],
  ["withdrawal-plan", "/withdrawal-plan"],
  ["settings-valuation", "/settings?section=valuation"],
];

const slug = (text) => text.replace(/\W+/g, "-").toLowerCase();

export async function capture({ baseUrl, outDir, sql }) {
  mkdirSync(outDir, { recursive: true });
  const browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  page.setDefaultTimeout(8000);
  const api = page.request;
  const written = [];
  const failed = [];

  const go = (route) => page.goto(baseUrl + route);
  const settle = async () => {
    await page.waitForLoadState("networkidle", { timeout: 8000 }).catch(() => {});
    await page.waitForTimeout(700);
  };
  async function shot(name, { full = true, settled = true } = {}) {
    if (settled) await settle();
    await page.screenshot({ path: path.join(outDir, `${name}.png`), fullPage: full });
    written.push(name);
    console.log("shot", name);
  }
  async function step(name, fn) {
    try {
      await fn();
    } catch (error) {
      failed.push(`step:${name}`);
      console.log("FAILED", name, String(error).split("\n")[0].slice(0, 200));
      await page
        .screenshot({ path: path.join(outDir, `FAILED-${slug(name)}.png`), fullPage: true })
        .catch(() => {});
    }
  }
  async function walk(prefix, routes) {
    for (const [name, route] of routes) {
      try {
        await go(route);
        await shot(`${prefix}-${name}`);
      } catch (error) {
        failed.push(`${prefix}-${name}`);
        console.log("FAILED", prefix, name, String(error).split("\n")[0].slice(0, 200));
      }
    }
  }
  const search = () => page.getByLabel("Find a listing to add");

  async function authScreens() {
    await go("/");
    await page.getByRole("heading", { name: "Create your account" }).waitFor();
    await shot("auth-register");
    await page.getByRole("button", { name: "Create account" }).click();
    await shot("auth-register-errors");
    await page.getByLabel("E-mail or username").fill(OWNER);
    await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
    await page.getByLabel("Confirm password").fill(PASSWORD);
    await page.getByRole("button", { name: "Create account" }).click();
    await page.getByRole("heading", { name: "Log in" }).waitFor();
    await shot("auth-login");
    await page.getByLabel("E-mail or username").fill(OWNER);
    await page.getByLabel("Password").fill("wrong-pass-phrase-here");
    await page.getByRole("button", { name: "Log in" }).click();
    await shot("auth-login-wrong");
    await page.getByLabel("Password").fill(PASSWORD);
    // Hold the answer back so the form is caught submitting (busy button, disabled fields).
    const login = "**/api/v1/auth/login";
    await page.route(login, async (route) => {
      await new Promise((resolve) => setTimeout(resolve, 3000));
      await route.continue().catch(() => {});
    });
    await page.getByRole("button", { name: "Log in" }).click();
    await page.waitForTimeout(800);
    await shot("auth-login-submitting", { settled: false });
    await page.unroute(login);
    await page.getByRole("button", { name: "Log out" }).waitFor({ timeout: 15000 });
  }

  async function addFund(query, name) {
    await go("/symbols");
    await search().fill(query);
    const add = page.getByRole("button", { name: new RegExp(`^Add ${name}`) });
    await add
      .or(page.getByText("Added", { exact: true }))
      .first()
      .waitFor({ timeout: 15000 });
    if (query === "fake growth") await shot("state-symbols-search-results");
    if (await add.isVisible()) await add.click();
    await page.waitForTimeout(1500);
  }

  async function seed() {
    await addFund("fake world", "Fake World Fund");
    await addFund("fake growth", "Fake Growth Fund");
    await addFund("fake steady", "Fake Steady Fund");
    await page.waitForTimeout(15000); // price backfills
    const symbols = (await (await api.get(`${baseUrl}/api/v1/symbols`)).json()).items;
    const byName = Object.fromEntries(symbols.map((s) => [s.name, s.id]));
    const trades = [
      ["buy", "2020-01-02", "Fake Steady Fund", "1000", "10"],
      ["buy", "2021-03-01", "Fake Growth Fund", "200", "50"],
      ["buy", "2025-01-05", "Fake World Fund", "50", "100"],
      ["sell", "2025-02-03", "Fake World Fund", "10", "110"],
    ];
    for (const [type, trade_date, name, quantity, price] of trades) {
      const r = await api.post(`${baseUrl}/api/v1/transactions`, {
        data: { type, trade_date, symbol_id: byName[name], quantity, price, fees: "1" },
      });
      console.log("trade", type, name, r.status());
    }
    const plan = await (await api.get(`${baseUrl}/api/v1/withdrawal/plan`)).json();
    const target = await api.put(`${baseUrl}/api/v1/withdrawal/years/${plan.year}`, {
      data: { target: "24000" },
    });
    console.log("target", plan.year, target.status());
    await page.waitForTimeout(8000);
  }

  async function loadingStates() {
    const symbols = (await (await api.get(`${baseUrl}/api/v1/symbols`)).json()).items;
    const growth = symbols.find((s) => s.name === "Fake Growth Fund");
    const slow = /\/api\/v1\/(?!auth)/;
    await page.route(slow, async (route) => {
      await new Promise((resolve) => setTimeout(resolve, 4000));
      await route.continue().catch(() => {});
    });
    for (const [name, route] of [...LOADING, ["symbol", `/symbols/${growth.id}`]]) {
      await step(`loading-${name}`, async () => {
        await go(route);
        await page.waitForTimeout(1500);
        await shot(`state-loading-${name}`, { settled: false });
      });
    }
    await page.unroute(slow);
    await page.waitForTimeout(4500);
    return growth;
  }

  async function symbolStates(growth) {
    await step("symbols-no-results", async () => {
      await go("/symbols");
      await shot("state-symbols-empty-search");
      await search().fill("qqqzzz nothing");
      await page.waitForTimeout(1500);
      await shot("state-symbols-no-results");
      await search().fill("fake");
      await page.waitForTimeout(1500);
      await shot("state-symbols-results-added");
    });
    await step("valuation-windows", async () => {
      await go(`/symbols/${growth.id}`);
      const inputs = page.getByRole("region", { name: "Valuation inputs" });
      const amount = inputs.getByLabel("Number of weeks, months or years");
      const unit = (name) =>
        inputs.getByRole("radiogroup", { name: "Unit" }).getByRole("radio", { name });
      const settle = () =>
        page.getByRole("meter", { name: "Valuation score" }).waitFor({ timeout: 30_000 });
      await amount.waitFor();
      await amount.fill("5");
      await unit("years").click();
      await settle();
      await page.waitForTimeout(1500);
      await shot("state-valuation-long-window");
      await amount.fill("1");
      await unit("months").click();
      await settle();
      await page.waitForTimeout(1500);
      await shot("state-valuation-short-window");
      const chart = page.getByRole("region", { name: "Price and targets" });
      await chart.getByRole("radio", { name: "Show as table" }).click();
      await shot("state-valuation-table-view");
      await chart.getByRole("radio", { name: "Chart" }).click();
      await inputs
        .getByRole("radiogroup", { name: "Analysis period" })
        .getByRole("radio", { name: "6M" })
        .click();
      await settle();
      await page.waitForTimeout(1500);
      await shot("state-valuation-period-overridden");
      // Too-few-data badges and "Not enough history" must not push columns out of the card.
      const comparison = page
        .getByRole("region", { name: "Model comparison" })
        .locator('[data-slot="table-scroll"]');
      const spill = await comparison.evaluate((el) => el.scrollWidth - el.clientWidth);
      if (spill > 0) throw new Error(`Model comparison scrolls sideways by ${spill}px at 1440px`);
    });
  }

  async function walletStates() {
    const openSheet = async () => {
      await go("/wallet");
      await page.getByRole("button", { name: "Add transaction" }).click();
      return page.getByRole("dialog");
    };
    const fill = async (sheet, type, quantity) => {
      await sheet.getByRole("radio", { name: type }).click();
      await sheet.getByLabel("Date").fill("2026-11-02");
      await sheet.getByRole("combobox", { name: "Symbol" }).click();
      await page.getByRole("option", { name: /^Fake World Fund/ }).click();
      await sheet.getByLabel("Quantity").fill(quantity);
      await sheet.getByLabel("Price").fill("100");
    };
    await step("wallet-add-transaction", async () => {
      await openSheet();
      await shot("state-wallet-add-transaction", { full: false });
    });
    await step("wallet-add-buy", async () => {
      await fill(await openSheet(), "Buy", "5");
      await shot("state-wallet-add-buy", { full: false });
    });
    await step("wallet-add-dividend", async () => {
      const sheet = await openSheet();
      await sheet.getByRole("radio", { name: "Dividend" }).click();
      await shot("state-wallet-add-dividend", { full: false });
    });
    await step("wallet-form-errors", async () => {
      const sheet = await openSheet();
      await sheet.getByRole("button", { name: "Add transaction" }).click();
      await shot("state-wallet-form-errors", { full: false });
    });
    await step("wallet-oversell", async () => {
      const sheet = await openSheet();
      await fill(sheet, "Sell", "9999");
      await page.waitForTimeout(1500);
      // Refused from the preview under Quantity; the button stays disabled, so there is no "after save".
      await shot("state-wallet-oversell-before-save", { full: false });
    });
    await step("wallet-delete-confirm", async () => {
      await go("/wallet");
      await page
        .getByRole("button", { name: /^Delete / })
        .first()
        .click();
      await shot("state-wallet-delete-confirm", { full: false });
    });
    await step("wallet-no-match", async () => {
      await go("/wallet");
      const filters = page
        .getByRole("group", { name: "Filter transactions" })
        .or(page.getByLabel("Filter transactions"));
      await filters.getByRole("combobox", { name: "Filter by type" }).click();
      await page.getByRole("option", { name: "Dividend" }).click();
      await shot("state-wallet-filter-no-match");
    });
    await step("wallet-performance-table", async () => {
      await go("/wallet");
      await page.getByRole("button", { name: "Show as table" }).first().click();
      await shot("state-wallet-performance-table");
    });
  }

  async function box3AndSettingsStates() {
    await step("box3", async () => {
      await go("/box3");
      await shot("state-box3-missing-rates");
      for (const year of [2025, 2026]) {
        const r = await api.put(`${baseUrl}/api/v1/box3/rates/${year}`, {
          data: {
            deemed_return: "0.0588",
            allowance_per_person: "57684",
            rate: "0.36",
            fiscal_partner: false,
          },
        });
        console.log("rates", year, r.status());
      }
      await go("/box3");
      await shot("state-box3-with-rates");
      // Next year: 1 January is still ahead and there are no rates (the design's Box3-missing).
      await go("/box3?year=" + (new Date().getFullYear() + 1));
      await shot("state-box3-year-ahead");
      await go("/settings?section=taxation");
      await shot("state-settings-taxation-with-rates");
    });
    await step("settings-withdrawal-error", async () => {
      await go("/settings?section=withdrawal");
      await page.getByLabel("Yearly target").fill("-2.400,00");
      await page.getByLabel("Multiplier when overpriced").fill("1,5x");
      await page.getByRole("button", { name: "Save withdrawal settings" }).click();
      await shot("state-settings-withdrawal-error");
    });
    await step("settings-saved", async () => {
      await go("/settings?section=market-data");
      await page.getByRole("button", { name: "Save market data settings" }).click();
      await page.waitForTimeout(600);
      await shot("state-settings-market-data-saved", { settled: false });
    });
  }

  async function importStates() {
    const csv = path.join(FIXTURES, "degiro-sample.csv");
    await step("import-upload-error", async () => {
      await go("/import");
      await page
        .locator("#import-file")
        .setInputFiles(path.join(FIXTURES, "unrecognised-sample.csv"));
      await page.getByText("Unrecognised file format. Nothing was imported.").waitFor();
      await shot("state-import-upload-error");
    });
    for (const run of ["first", "second"]) {
      await step(`import-${run}`, async () => {
        await go("/import");
        const again = page.getByRole("button", { name: "Start a new import" });
        if (await again.isVisible().catch(() => false)) await again.click();
        await page.locator("#import-file").setInputFiles(csv);
        await page.getByText(/^✓ Detected:/).waitFor();
        await shot(`state-import-${run}-1-upload`);
        // Only the listing radios of the Match card: the Preview filter is a radio group too.
        const listings = page
          .getByRole("region", { name: "Match products to symbols" })
          .getByRole("radio");
        for (let i = 2; i <= 7; i++) {
          for (const radio of await listings.all()) {
            if (!(await radio.isChecked())) await radio.check().catch(() => {});
          }
          if ((await listings.count()) > 0) {
            await page.waitForTimeout(800);
            await shot(`state-import-${run}-${i - 1}b-match-resolved`);
          }
          const next = page.getByRole("button", { name: /^(Continue to|Confirm import)/ }).last();
          const ready = await next.isEnabled().catch(() => false);
          if (!ready) {
            console.log(run, "stopped before step", i);
            await shot(`state-import-${run}-${i - 1}-blocked`);
            break;
          }
          const label = slug((await next.innerText()).trim());
          await next.click();
          await shot(`state-import-${run}-${i}-after-${label}`);
          if (label === "confirm-import") break;
        }
      });
    }
  }

  async function withdrawalStates() {
    await step("withdrawal-tables", async () => {
      await go("/withdrawal-plan");
      const toggle = page.getByRole("radio", { name: "Show as table" });
      await toggle.first().waitFor();
      await page.waitForTimeout(1500);
      for (const radio of await toggle.all()) {
        if (await radio.isEnabled()) await radio.click();
      }
      await page.waitForTimeout(400);
      await shot("state-withdrawal-plan-tables");
    });
    await step("withdrawal-what-if", async () => {
      await page.getByLabel("Try another yearly target").fill("30000");
      await page.getByRole("button", { name: "Project" }).click();
      await page.waitForTimeout(3000);
      await shot("state-withdrawal-plan-what-if");
    });
    // The plan loads after the page does: wait for its month table (and the requests after it)
    // before deciding a button is genuinely absent.
    const planLoaded = async () => {
      await page
        .getByRole("table", { name: /^Withdrawal plan per month/ })
        .first()
        .waitFor({ timeout: 15000 });
      await settle();
    };
    const appears = (locator) =>
      locator
        .first()
        .waitFor({ timeout: 8000 })
        .then(() => true)
        .catch(() => false);
    await step("withdrawal-past-months", async () => {
      await go("/withdrawal-plan");
      await planLoaded();
      const toggle = page.getByRole("button", { name: "Show past months" });
      if (!(await appears(toggle))) {
        console.log("no past months: skipped state-withdrawal-plan-past-months");
        return;
      }
      await toggle.click();
      await shot("state-withdrawal-plan-past-months");
    });
    await step("withdrawal-snapshot", async () => {
      await go("/withdrawal-plan");
      await planLoaded();
      const view = page.getByRole("button", { name: "View snapshot" });
      if (!(await appears(view))) {
        console.log("no recalculation: skipped state-withdrawal-plan-snapshot");
        return;
      }
      await view.first().click();
      await page.getByRole("dialog").waitFor();
      await page.waitForTimeout(800);
      await shot("state-withdrawal-plan-snapshot", { full: false });
    });
    await step("withdrawal-record-sale", async () => {
      await go("/withdrawal-plan");
      await page
        .getByRole("button", { name: /^Record sale of/ })
        .first()
        .click();
      const sheet = page.getByRole("dialog");
      await sheet.waitFor();
      await shot("state-withdrawal-record-sale", { full: false });
      await sheet.getByLabel("Shares").fill("999999");
      await page.waitForTimeout(1500);
      // Refused under Shares from the preview; the button stays enabled, as in the design.
      await shot("state-withdrawal-record-sale-oversell", { full: false });
    });
    await step("withdrawal-sale-recorded", async () => {
      await go("/withdrawal-plan");
      await page
        .getByRole("button", { name: /^Record sale of/ })
        .first()
        .click();
      const sheet = page.getByRole("dialog");
      await sheet.getByRole("button", { name: "Record sale" }).click();
      await page.waitForTimeout(1200);
      await shot("state-withdrawal-sale-recorded", { settled: false });
      await page.waitForTimeout(6000);
      await go("/withdrawal-plan");
      await shot("state-withdrawal-plan-after-sale");
    });
  }

  // One fake notification per kind, severity and link screen; the first three are unread, one of
  // them repeated, so the rows, the unread tint, the count and "mark all as read" all show.
  const NOTIFICATIONS = [
    [
      "price_update_failed",
      "error",
      "Price update failed",
      "Fake World Fund could not be updated. Reference 01J9Z8K2QF.",
      "symbols",
      null,
      "10 minutes",
      false,
      3,
      "01J9Z8K2QF",
    ],
    [
      "valuation_label_changed",
      "info",
      "Valuation changed",
      "Fake Growth Fund moved from On price to Underpriced.",
      "symbols",
      null,
      "3 hours",
      false,
      1,
      null,
    ],
    [
      "limit_price_reached",
      "warning",
      "Limit price reached",
      "Fake Steady Fund reached its limit price.",
      "wallet",
      null,
      "1 day",
      false,
      1,
      null,
    ],
    [
      "plan_month_started",
      "info",
      "A new plan month started",
      "The withdrawal plan moved to a new month.",
      "withdrawal_plan",
      null,
      "2 days",
      true,
      1,
      null,
    ],
    [
      "provider_unavailable",
      "warning",
      "Market data provider unavailable",
      "The market data provider did not answer.",
      "market_data_settings",
      null,
      "9 days",
      true,
      1,
      null,
    ],
    [
      "event_dead_lettered",
      "error",
      "An event could not be handled",
      "An internal event failed after retries. Reference 01J9Z8K3AB.",
      "import",
      null,
      "20 days",
      true,
      1,
      "01J9Z8K3AB",
    ],
    [
      "unexpected_error",
      "error",
      "Unexpected error",
      "Something went wrong. Reference 01J9Z8K4CD.",
      "settings",
      null,
      "40 days",
      true,
      1,
      "01J9Z8K4CD",
    ],
  ];
  const quote = (value) => (value === null ? "NULL" : `'${String(value).replace(/'/g, "''")}'`);
  function seedNotifications() {
    const rows = NOTIFICATIONS.map(
      ([kind, severity, title, message, screen, id, ago, read, occurrences, reference]) =>
        `(gen_random_uuid(), ${quote(kind)}, ${quote(severity)}, ${quote(title)}, ${quote(message)}, ${quote(screen)}, ${quote(id)}, now() - interval '${ago}', ${read ? `now() - interval '${ago}' + interval '1 minute'` : "NULL"}, ${occurrences}, ${quote(reference)})`,
    );
    sql(
      `INSERT INTO notifications.notification (id, kind, severity, title, message, link_screen, link_id, created_at, read_at, occurrences, reference) VALUES ${rows.join(", ")}`,
    );
  }

  async function notificationStates() {
    await step("notifications", async () => {
      seedNotifications();
      await go("/");
      await shot("state-dashboard-with-notifications");
      await go("/notifications");
      await shot("state-notifications-rows-all");
      // The filter is a segmented control (radio group), named "Unread (n)".
      await page.getByRole("radio", { name: /^Unread/ }).click();
      await shot("state-notifications-rows-unread");
      const markAll = page.getByRole("button", { name: /Mark all as read/ });
      if (await markAll.isEnabled().catch(() => false)) {
        await markAll.click();
        await shot("state-notifications-rows-all-read");
        await page.getByRole("radio", { name: "All" }).click();
        await shot("state-notifications-rows-all-read-list");
      } else {
        console.log("nothing unread: skipped state-notifications-rows-all-read");
      }
    });
  }

  try {
    await authScreens();
    await walk("empty", ROUTES);
    await seed();
    const symbols = (await (await api.get(`${baseUrl}/api/v1/symbols`)).json()).items;
    const symbolRoutes = symbols.map((s) => [`symbol-${slug(s.name)}`, `/symbols/${s.id}`]);
    await walk("route", [...ROUTES, ...symbolRoutes]);
    const growth = await loadingStates();
    await symbolStates(growth);
    await walletStates();
    await box3AndSettingsStates();
    await importStates();
    await withdrawalStates();
    await notificationStates();
    await go("/");
    await shot("state-dashboard-final");
  } finally {
    await browser.close();
  }
  return { written, failed };
}
