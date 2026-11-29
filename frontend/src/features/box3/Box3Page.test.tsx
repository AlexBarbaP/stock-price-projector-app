import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

const rates = (over: Record<string, unknown> = {}) => ({
  year: 2025,
  deemed_return: "0.0500",
  rate: "0.3000",
  allowance_per_person: "1000.00",
  fiscal_partner: false,
  owners_allocation: "1",
  ...over,
});

const line = (over: Record<string, unknown> = {}) => ({
  symbol_id: "sym-1",
  name: "Example World ETF",
  ticker: "EXWD",
  isin: "IE00FAKE0001",
  shares: "10.000000",
  price: "50.0000",
  price_date: "2024-12-31",
  value: "500.00",
  ...over,
});

const estimate = (over: Record<string, unknown> = {}) => ({
  year: 2025,
  value_date: "2025-01-01",
  value_date_reached: true,
  first_year: 2023,
  last_year: 2026,
  is_estimate: true,
  lines: [
    line(),
    line({
      symbol_id: "sym-2",
      name: "Example Bond ETF",
      ticker: "EXBD",
      isin: "IE00FAKE0002",
      value: "300.00",
      price: "30.0000",
      shares: "10.000000",
    }),
  ],
  value_on_1_january: "800.00",
  household_allowance: "100.00",
  base: "700.00",
  deemed_return_amount: "35.00",
  household_tax: "10.50",
  owners_share: "10.50",
  no_tax_reason: null,
  rates: rates(),
  ...over,
});

class Failure {
  constructor(
    readonly status: number,
    readonly body: unknown,
  ) {}
}

/** The years the API says are valid: this year by its clock, and next year as the newest. */
const BOUNDS = { items: [], years_without_rates: [], current_year: 2026, last_year: 2027 };

function stubApi(byYear: Record<number, unknown>, bounds: unknown = BOUNDS) {
  const calls: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const path = new URL(request.url).pathname;
      const key = `${request.method} ${path}`;
      calls.push(key);
      if (key === "GET /api/v1/auth/registration") return json({ open: false });
      if (key === "GET /api/v1/auth/session") return json({ identifier: "owner@example.com" });
      if (key === "GET /api/v1/notifications/unread-count") return json({ count: 0 });
      if (key === "GET /api/v1/system/status") return json({ status: "ok", database: "ready" });
      if (key === "GET /api/v1/box3/rates")
        return bounds instanceof Failure ? json(bounds.body, bounds.status) : json(bounds);
      const match = /^GET \/api\/v1\/box3\/estimates\/(\d+)$/.exec(key);
      if (match) {
        const value = await byYear[Number(match[1])];
        return value instanceof Failure ? json(value.body, value.status) : json(value);
      }
      throw new Error(`unexpected request ${key}`);
    }),
  );
  return calls;
}

function renderBox3(year: number | null = 2025) {
  const entry = year === null ? "/box3" : `/box3?year=${year}`;
  const router = createAppRouter(createMemoryHistory({ initialEntries: [entry] }));
  render(<App router={router} />);
}

const NO_TAX = {
  household_allowance: null,
  base: null,
  deemed_return_amount: null,
  household_tax: null,
  owners_share: null,
};

const unpriced = line({
  symbol_id: "sym-2",
  name: "Example Bond ETF",
  ticker: "EXBD",
  price: null,
  price_date: null,
  value: null,
});

const calculation = () => screen.findByRole("region", { name: "Calculation" });

describe("Box 3 estimate page", () => {
  it("shows the problem's detail when a Symbol is not quoted in EUR", async () => {
    stubApi({
      2025: new Failure(422, {
        type: "currency-not-supported",
        title: "Unprocessable Entity",
        status: 422,
        detail: "EXUS is quoted in USD; the app handles EUR only.",
      }),
    });
    renderBox3();

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "EXUS is quoted in USD; the app handles EUR only.",
    );
    expect(screen.queryByText("Could not load the estimate.")).toBeNull();
  });

  it("keeps the generic message when the failure has no detail", async () => {
    stubApi({ 2025: new Failure(500, {}) });
    renderBox3();

    expect(await screen.findByRole("alert")).toHaveTextContent("Could not load the estimate.");
  });

  it("has the Wallet / Box 3 estimate trail, the Estimate badge on the title and the state's meta line", async () => {
    stubApi({ 2025: estimate() });
    renderBox3();

    const trail = await screen.findByRole("navigation", { name: "Breadcrumb" });
    expect(within(trail).getByRole("link", { name: "Wallet" })).toHaveAttribute("href", "/wallet");
    expect(within(trail).getByText("Box 3 estimate")).toHaveAttribute("aria-current", "page");
    expect(screen.queryByText("Back to the Wallet")).toBeNull();
    const title = screen.getByRole("heading", { level: 1, name: "Box 3 estimate" });
    expect(title.nextElementSibling).toHaveTextContent("Estimate");
    expect(await screen.findByText("Holdings on 1 jan 2025")).toBeVisible();
    expect(screen.getByText("Prices: last close on or before that date")).toBeVisible();
  });

  it("explains in a note that this is an estimate", async () => {
    stubApi({ 2025: estimate() });
    renderBox3();

    await screen.findByRole("table", { name: "Value on 1 jan 2025" });
    const note = screen.getByRole("note");
    expect(note).toHaveTextContent("This is an estimate, not a tax assessment");
    expect(note).toHaveTextContent(
      "It uses the rates you entered in Settings and covers this portfolio only. Savings, debts and a fiscal partner are not included, so the amount you actually owe can differ.",
    );
  });

  it("lists the holdings with name, ISIN, price and the day of the close, and the value", async () => {
    stubApi({ 2025: estimate() });
    renderBox3();

    const table = await screen.findByRole("table", { name: "Value on 1 jan 2025" });
    expect(screen.getByRole("heading", { level: 2, name: "Value on 1 jan 2025" })).toBeVisible();
    expect(screen.getByText("Value = shares × price used")).toBeVisible();
    expect(
      within(table)
        .getAllByRole("columnheader")
        .map((h) => h.textContent),
    ).toEqual(["Symbol", "Shares", "Last close on or before 1 Jan", "Value"]);
    expect(within(table).getByRole("link", { name: "Example World ETF" })).toHaveAttribute(
      "href",
      "/symbols/sym-1",
    );
    expect(within(table).getByText("IE00FAKE0001")).toBeVisible();
    expect(within(table).getByText("€ 50,00")).toBeVisible();
    expect(within(table).getAllByText("close 31 dec 2024")).toHaveLength(2);
    expect(within(table).getByText("€ 500,00")).toBeVisible();
    const footer = within(table).getAllByRole("row").at(-1) as HTMLElement;
    expect(footer).toHaveTextContent("Value on 1 jan 2025");
    expect(footer).toHaveTextContent("€ 800,00");
  });

  it("shows the rates for the year with two decimals and a link to edit them", async () => {
    stubApi({ 2025: estimate({ rates: rates({ allowance_per_person: "51396.00" }) }) });
    renderBox3();

    const card = await screen.findByRole("region", { name: "Rates for 2025" });
    expect(within(card).getByText("Entered by you in Settings, one set per year.")).toBeVisible();
    expect(within(card).getByText("Deemed return").nextElementSibling).toHaveTextContent("5,00%");
    expect(within(card).getByText("Tax-free allowance").nextElementSibling).toHaveTextContent(
      "€ 51.396,00",
    );
    expect(within(card).getByText("Tax rate").nextElementSibling).toHaveTextContent("30,00%");
    expect(
      within(card).getByRole("link", { name: "Edit rates for 2025 in Settings" }),
    ).toHaveAttribute("href", "/settings?section=taxation");
  });

  it("walks the calculation in numbered steps with the API's figures and ends in the estimated tax", async () => {
    stubApi({ 2025: estimate() });
    renderBox3();

    const card = await calculation();
    expect(
      within(card).getByText(
        "(Value on 1 jan − tax-free allowance, at least € 0) × deemed return × rate",
      ),
    ).toBeVisible();
    const steps = within(card).getAllByRole("listitem");
    expect(steps).toHaveLength(4);
    const text = steps.map((s) => (s.textContent ?? "").replace(/\u00a0/g, " "));
    expect(text[0]).toBe("1Value on 1 jan 2025Total of the holdings table€ 800,00Value");
    expect(text[1]).toBe(
      "2Subtract the tax-free allowance€ 800,00 − € 100,00, never below € 0€ 700,00Base",
    );
    expect(text[2]).toBe("3Apply the deemed return€ 700,00 × 5,00%€ 35,00Deemed return");
    expect(text[3]).toBe("4Apply the tax rate€ 35,00 × 30,00%€ 10,50Tax");
    const result = within(card).getByRole("group", { name: /Estimated tax 2025/ });
    expect(within(result).getByText("Estimate")).toBeVisible();
    expect(result).toHaveTextContent("Estimate only, not an assessment");
    expect(result).toHaveTextContent("€ 10,50");
    expect(
      within(card).getByText(
        "Check by hand: (800,00 − 100,00) × 5,00% × 30,00% = 10,50. Steps are shown rounded to cents; the tax is rounded once, at the end.",
      ),
    ).toBeVisible();
  });

  it("explains a value at or below the allowance instead of printing arithmetic that does not add up", async () => {
    stubApi({
      2025: estimate({
        lines: [line()],
        value_on_1_january: "500.00",
        household_allowance: "1000.00",
        base: "0.00",
        deemed_return_amount: "0.00",
        household_tax: "0.00",
        owners_share: "0.00",
      }),
    });
    renderBox3();
    const card = await calculation();
    const text = (card.textContent ?? "").replace(/\u00a0/g, " ");
    expect(text).toContain(
      "Check by hand: the value (500,00) is not above the allowance (1.000,00), so the base is 0,00 and the tax is 0,00. Steps are shown rounded to cents; the tax is rounded once, at the end.",
    );
    expect(text).not.toContain("(500,00 − 1.000,00)");
  });

  it("fits a fiscal partner in: the doubled allowance, the household tax and your share as a fifth step", async () => {
    stubApi({
      2025: estimate({
        household_allowance: "2000.00",
        base: "0.00",
        deemed_return_amount: "0.00",
        household_tax: "20.00",
        owners_share: "12.00",
        rates: rates({ fiscal_partner: true, owners_allocation: "0.6" }),
      }),
    });
    renderBox3();

    const card = await calculation();
    const steps = within(card).getAllByRole("listitem");
    expect(steps).toHaveLength(5);
    const text = steps.map((s) => (s.textContent ?? "").replace(/\u00a0/g, " "));
    expect(text[1]).toContain("Subtract the tax-free allowance (you and your fiscal partner)");
    expect(text[1]).toContain("€ 800,00 − € 2.000,00, never below € 0");
    expect(text[3]).toContain("Household tax");
    expect(text[3]).toContain("€ 20,00");
    expect(text[4]).toBe("5Your share€ 20,00 × 60,00%€ 12,00Your tax");
    expect(within(card).getByRole("group", { name: /Estimated tax 2025/ })).toHaveTextContent(
      "€ 12,00",
    );
    const rates_ = screen.getByRole("region", { name: "Rates for 2025" });
    expect(rates_).toHaveTextContent("Fiscal partnerYes");
    expect(rates_).toHaveTextContent("Your allocation60,00%");
    expect(rates_).toHaveTextContent("Tax-free allowance (each)");
  });

  it("warns that there are no rates, keyed on the rates and not on the reason, with Add rates", async () => {
    stubApi({
      2025: estimate({ rates: null, no_tax_reason: "no_rates", ...NO_TAX }),
    });
    renderBox3();

    const warning = await screen.findByText("No Box 3 rates for 2025 yet — add them in Settings");
    const alert = warning.closest("[data-slot=alert]") as HTMLElement;
    expect(alert).toHaveAttribute("data-tone", "warning");
    expect(alert).toHaveTextContent(
      "The app never reuses another year's rates, so there is no estimate until you add the deemed return, tax-free allowance and rate for 2025.",
    );
    expect(within(alert).getByRole("link", { name: "Add rates for 2025" })).toHaveAttribute(
      "href",
      "/settings?section=taxation",
    );
    expect(screen.getByText("Tax year 2025")).toBeVisible();
    expect(screen.getByText("No rates set")).toBeVisible();
    expect(screen.queryByText("This is an estimate, not a tax assessment")).toBeNull();
    // Rates card with every value Not set.
    const rates_ = screen.getByRole("region", { name: "Rates for 2025" });
    expect(within(rates_).getAllByText("Not set")).toHaveLength(3);
    expect(
      within(rates_).getByRole("link", { name: "Add rates for 2025 in Settings" }),
    ).toBeVisible();
    // The calculation in its no-rates form, and the value that is known.
    const card = await calculation();
    expect(card).toHaveTextContent("Needs the 2025 rates");
    expect(card).toHaveTextContent("No estimate");
    expect(card).toHaveTextContent("Add the 2025 rates to get one");
    expect(card).toHaveTextContent("No tax is shown for a year without rates.");
    expect(within(card).getAllByText("—")).toHaveLength(3);
    expect(screen.getByRole("table", { name: "Value on 1 jan 2025" })).toBeVisible();
  });

  it("warns about missing rates for a year still ahead and shows the empty card and the no-rates steps", async () => {
    stubApi({
      2026: estimate({
        year: 2026,
        value_date: "2026-01-01",
        value_date_reached: false,
        lines: [],
        value_on_1_january: "0.00",
        rates: null,
        no_tax_reason: "date_not_reached",
        ...NO_TAX,
      }),
    });
    renderBox3(2026);

    expect(
      await screen.findByText("No Box 3 rates for 2026 yet — add them in Settings"),
    ).toBeVisible();
    expect(screen.getByText("No value for 1 jan 2026 yet")).toBeVisible();
    expect(screen.getByText("Tax year 2026")).toBeVisible();
    expect(screen.getByText("No rates set")).toBeVisible();
    const card = await calculation();
    expect(card).toHaveTextContent("Needs the 2026 rates");
    expect(card).toHaveTextContent("Add the 2026 rates to get one");
    expect(card).toHaveTextContent("Not available yet");
    expect(card).not.toHaveTextContent("€ 0,00");
    expect(within(card).getAllByText("—")).toHaveLength(4);
  });

  it("shows the empty 'No value yet' card and a dash when 1 January is still ahead, rates or not", async () => {
    const ahead = {
      year: 2026,
      value_date: "2026-01-01",
      value_date_reached: false,
      lines: [],
      value_on_1_january: "0.00",
      no_tax_reason: "date_not_reached",
      ...NO_TAX,
    };
    stubApi({ 2026: estimate({ ...ahead, rates: rates({ year: 2026 }) }) });
    renderBox3(2026);

    expect(await screen.findByText("No value for 1 jan 2026 yet")).toBeVisible();
    expect(
      screen.getByText(
        "1 jan 2026 is still ahead. The holdings and their prices appear here once that date has passed.",
      ),
    ).toBeVisible();
    expect(screen.queryByRole("table", { name: /Value on 1 jan/ })).toBeNull();
    // Rates are there, so no warning: the estimate waits for the date.
    expect(screen.queryByText(/No Box 3 rates for/)).toBeNull();
    const card = await calculation();
    expect(card).not.toHaveTextContent("€ 0,00");
    expect(within(card).getAllByText("—")).toHaveLength(4);
    expect(card).toHaveTextContent("Not available yet");
    expect(card).toHaveTextContent("No estimate");
    expect(card).toHaveTextContent("Available once 1 jan 2026 has passed");
    expect(screen.getByRole("region", { name: "Rates for 2026" })).toHaveTextContent("5,00%");
  });

  it("explains an empty table when 1 January has passed and nothing was held", async () => {
    stubApi({
      2025: estimate({ lines: [], value_on_1_january: "0.00", ...NO_TAX, no_tax_reason: null }),
    });
    renderBox3();

    expect(await screen.findByText("No holdings on 1 jan 2025")).toBeVisible();
    expect(screen.queryByRole("table", { name: /Value on 1 jan/ })).toBeNull();
  });

  it("marks the row, says the total is incomplete in a warning and shows no tax when a price is missing", async () => {
    stubApi({
      2025: estimate({
        lines: [line(), unpriced],
        value_on_1_january: "500.00",
        ...NO_TAX,
        no_tax_reason: "price_missing",
      }),
    });
    renderBox3();

    const warning = await screen.findByText(/No price for EXBD on or before 1 jan 2025/);
    const alert = warning.closest("[data-slot=alert]") as HTMLElement;
    expect(alert).toHaveAttribute("data-tone", "warning");
    expect(alert).toHaveTextContent(/total on 1 jan 2025 is incomplete and no tax is shown/i);
    const table = await screen.findByRole("table", { name: "Value on 1 jan 2025" });
    expect(within(table).getByText("No price")).toBeVisible();
    expect(within(table).getAllByRole("row").at(-1)).toHaveTextContent(/incomplete/i);
    const card = await calculation();
    expect(card).toHaveTextContent("Needs a price for every holding");
    expect(card).toHaveTextContent("No tax is shown while a price is missing.");
    expect(within(card).queryByText("€ 10,50")).toBeNull();
    expect(screen.getByRole("region", { name: "Rates for 2025" })).toHaveTextContent("5,00%");
  });

  it("offers years from the first one to next year as the API says, and loads the one picked", async () => {
    const calls = stubApi({
      2025: estimate({ last_year: 2035 }),
      2024: estimate({ year: 2024, rates: rates({ year: 2024 }), value_on_1_january: "400.00" }),
    });
    renderBox3();

    const picker = await screen.findByRole("combobox", { name: "Tax year" });
    await screen.findByRole("table", { name: /Value on 1 jan 2025/ });
    expect(picker).toHaveTextContent("2025");
    fireEvent.keyDown(picker, { key: "Enter" });
    expect(screen.getAllByRole("option").map((o) => o.textContent)).toEqual(
      Array.from({ length: 13 }, (_, i) => String(2023 + i)),
    );
    fireEvent.click(screen.getByRole("option", { name: "2024" }));

    expect(
      await screen.findByRole("link", { name: "Edit rates for 2024 in Settings" }),
    ).toBeVisible();
    await waitFor(() => expect(calls).toContain("GET /api/v1/box3/estimates/2024"));
  });

  it("shows skeletons in the final shape while loading, with the header and the note in place", async () => {
    stubApi({ 2025: new Promise(() => {}) });
    renderBox3();

    expect(await screen.findByRole("heading", { level: 1, name: "Box 3 estimate" })).toBeVisible();
    expect(await screen.findByRole("combobox", { name: "Tax year" })).toBeVisible();
    expect(screen.getByText("This is an estimate, not a tax assessment")).toBeVisible();
    expect(screen.getByRole("region", { name: "Value on 1 jan loading" })).toHaveAttribute(
      "aria-busy",
      "true",
    );
    expect(screen.getByRole("region", { name: "Rates loading" })).toBeVisible();
    const card = screen.getByRole("region", { name: "Calculation loading" });
    expect(within(card).getByRole("heading", { name: "Calculation" })).toBeVisible();
    expect(screen.queryByText("Loading estimate…")).toBeNull();
  });

  it("does not show the previous year's figures while a new year loads", async () => {
    let release: (value: unknown) => void = () => {};
    stubApi({
      2025: estimate(),
      2024: new Promise((resolve) => (release = resolve)),
    });
    renderBox3();
    await screen.findByRole("table", { name: "Value on 1 jan 2025" });

    fireEvent.keyDown(screen.getByRole("combobox", { name: "Tax year" }), { key: "Enter" });
    fireEvent.click(screen.getByRole("option", { name: "2024" }));
    await waitFor(() =>
      expect(screen.getByRole("combobox", { name: "Tax year" })).toHaveTextContent("2024"),
    );

    expect(screen.queryByRole("table", { name: "Value on 1 jan 2025" })).toBeNull();
    release(estimate({ year: 2024, value_date: "2024-01-01", rates: rates({ year: 2024 }) }));
    expect(await screen.findByRole("table", { name: "Value on 1 jan 2024" })).toBeVisible();
  });

  it("opens on the API's current year when the URL names none, not on the browser's clock", async () => {
    // The API's clock says 2024; the browser's says otherwise.
    const calls = stubApi(
      { 2024: estimate({ year: 2024, value_date: "2024-01-01" }) },
      { ...BOUNDS, current_year: 2024, last_year: 2025 },
    );
    renderBox3(null);

    expect(await screen.findByRole("combobox", { name: "Tax year" })).toHaveTextContent("2024");
    expect(calls).toContain("GET /api/v1/box3/estimates/2024");
    expect(calls.filter((c) => c.includes("estimates/2026"))).toEqual([]);
  });

  it("says so when the valid years cannot be loaded, and asks for no estimate", async () => {
    const calls = stubApi(
      { 2026: estimate({ year: 2026 }) },
      new Failure(500, {
        type: "about:blank",
        title: "Server Error",
        status: 500,
        detail: "The years are unavailable.",
      }),
    );
    renderBox3(null);

    expect(await screen.findByRole("alert")).toHaveTextContent("The years are unavailable.");
    expect(calls.some((c) => c.includes("estimates/"))).toBe(false);
  });

  it("ignores a year beyond the API's last year in the URL and opens on its current year", async () => {
    const calls = stubApi({ 2026: estimate({ year: 2026 }) });
    renderBox3(2028);

    await waitFor(() => expect(calls).toContain("GET /api/v1/box3/estimates/2026"));
    expect(calls.filter((c) => c.includes("2028"))).toEqual([]);
  });

  it("keeps a year up to the API's last year, which is next year by its clock", async () => {
    const calls = stubApi({ 2027: estimate({ year: 2027, value_date: "2027-01-01" }) });
    renderBox3(2027);

    await waitFor(() => expect(calls).toContain("GET /api/v1/box3/estimates/2027"));
    expect(calls.filter((c) => c.includes("estimates/2026"))).toEqual([]);
  });
});
