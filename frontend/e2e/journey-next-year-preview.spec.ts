import { expect, test } from "@playwright/test";
import { ensureLoggedIn } from "./support/auth";

// Journey (spec 15): set next year's target in Withdrawal settings, open the Withdrawal plan,
// switch to next year and see twelve months adding up to the target, within one second of the
// click (F36). The preview needs no Symbol or market data, so it runs with any provider. A
// Withdrawal year has no delete: a previous target is put back in the `finally`, and a target that
// did not exist before stays on the throwaway stack.
const TARGET = "24000";

test("next-year preview journey: set the target, switch to next year, see twelve months", async ({
  page,
}) => {
  await ensureLoggedIn(page, "/settings?section=withdrawal");
  const api = page.request;
  let nextYear: number | undefined;
  let previous: { target: string; dividends_count: boolean } | null = null;

  try {
    const years = (await (await api.get("/api/v1/withdrawal/years")).json()) as {
      current: number;
      years: number[];
    };
    nextYear = years.years[1];
    expect(nextYear).toBeDefined();
    const existing = await (await api.get(`/api/v1/withdrawal/years/${nextYear}`)).json();
    if (existing.target !== null) {
      previous = { target: existing.target, dividends_count: existing.dividends_count };
    }

    // Set next year's target through the settings screen.
    await page.getByLabel("Year", { exact: true }).click();
    await page.getByRole("option", { name: String(nextYear) }).click();
    await page.getByLabel("Yearly target").fill(TARGET);
    await page.getByRole("button", { name: "Save withdrawal settings" }).click();
    await expect(page.getByText("Settings saved")).toBeVisible();
    await expect
      .poll(
        async () => (await (await api.get(`/api/v1/withdrawal/years/${nextYear}`)).json()).target,
      )
      .toBe("24000.00");

    await page.goto("/withdrawal-plan");
    await expect(page.getByRole("heading", { name: "Withdrawal plan", level: 1 })).toBeVisible();
    const tab = page.getByRole("radio", { name: String(nextYear) });
    await expect(tab).toBeVisible();
    await expect(tab).not.toBeChecked();

    // F36: from the click to twelve month rows, under one second. Measured inside the page (click
    // and a requestAnimationFrame poll share one clock), so Playwright's retry back-off and
    // round trips do not count.
    const table = page.getByRole("table", { name: /^Next-year preview/ });
    const rows = table.locator("tbody tr");
    // A script string: the e2e project has no DOM types, and this runs in the page.
    const script = `new Promise((resolve, reject) => {
      const radio = Array.from(document.querySelectorAll('[role="radio"]')).find(
        (el) => el.textContent.trim() === ${JSON.stringify(String(nextYear))},
      );
      if (!radio) return reject(new Error("no year tab"));
      const started = performance.now();
      radio.click();
      const poll = () => {
        const now = performance.now();
        if (document.querySelectorAll('table[aria-label^="Next-year preview"] tbody tr').length === 12) return resolve(now - started);
        if (now - started > 10000) return reject(new Error("no twelve rows within 10 s"));
        requestAnimationFrame(poll);
      };
      requestAnimationFrame(poll);
    })`;
    const elapsed = await page.evaluate<number>(script);
    expect(elapsed).toBeLessThan(1000);
    expect(new URL(page.url()).searchParams.get("view")).toBe("next-year");

    // Twelve months adding up to the target (the total is the API's, shown as it comes).
    // Each month shows its share of the target: 24.000 / 12.
    for (let i = 0; i < 12; i++) {
      await expect(rows.nth(i)).toContainText("2.000,00");
    }
    await expect(table.locator("tfoot")).toContainText("24.000,00");
    await expect(page.getByTestId("preview-target")).toContainText("24.000,00");
    await expect(page.getByRole("note")).toContainText("not investment advice");

    // A reload keeps the tab.
    await page.reload();
    await expect(rows).toHaveCount(12);
  } finally {
    if (nextYear !== undefined && previous) {
      await api.put(`/api/v1/withdrawal/years/${nextYear}`, { data: previous });
    }
  }
});
