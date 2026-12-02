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

    // F36: from the click to twelve month rows, under one second.
    const table = page.getByRole("table", { name: /^Next-year preview/ });
    const rows = table.locator("tbody tr");
    const started = Date.now();
    await tab.click();
    await expect(rows).toHaveCount(12);
    await expect(rows.last()).toBeVisible();
    expect(Date.now() - started).toBeLessThan(1000);
    expect(new URL(page.url()).searchParams.get("view")).toBe("next-year");

    // Twelve months adding up to the target (the total is the API's, shown as it comes).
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
