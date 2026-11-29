import { createMemoryHistory } from "@tanstack/react-router";
import { render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";

vi.mock("./poll", () => ({ POLL_MS: 20 }));
vi.mock("@/features/valuation/ValuationSection", () => ({
  ValuationSection: () => <div data-testid="valuation" />,
}));
vi.mock("./PriceChart", () => ({
  default: ({ dates }: { dates: string[] }) => <div data-testid="chart">{dates.length} points</div>,
}));

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

const latest = {
  price: "98.3100",
  as_of: "2026-11-20T16:00:00Z",
  data_age_seconds: 7200,
  source: "quote",
};
const base = {
  id: "a",
  isin: "IE00FAKE0001",
  exchange: "XETR",
  exchange_name: "XETRA",
  ticker: "EXS5",
  name: "Example S&P 500 UCITS ETF",
  currency: "EUR",
  backfill_state: "complete",
  backfill_finished_at: null,
  first_trading_date: "2010-01-04",
  latest_price: latest,
};

function stub(opts: {
  states?: string[];
  stale?: boolean;
  asOf?: string;
  refreshFails?: boolean;
  delayMs?: number;
  firstTradingDate?: string | null;
}) {
  const calls: string[] = [];
  const states = [...(opts.states ?? ["complete"])];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const key = `${request.method} ${new URL(request.url).pathname}`;
      calls.push(key);
      if (opts.delayMs) await new Promise((resolve) => setTimeout(resolve, opts.delayMs));
      if (key === "GET /api/v1/auth/registration") return json({ open: false });
      if (key === "GET /api/v1/auth/session") return json({ identifier: "owner@example.com" });
      if (key === "GET /api/v1/notifications/unread-count") return json({ count: 0 });
      if (key === "GET /api/v1/notifications") return json({ items: [], next_cursor: null });
      if (key === "GET /api/v1/symbols/a") {
        const state = states.length > 1 ? states.shift() : states[0];
        return json({
          ...base,
          backfill_state: state,
          first_trading_date:
            opts.firstTradingDate === undefined ? base.first_trading_date : opts.firstTradingDate,
        });
      }
      if (key === "POST /api/v1/symbols/a/quote/refresh") {
        if (opts.refreshFails) return json({ detail: "Provider down." }, 502);
        return json({
          symbol_id: "a",
          latest_price: { ...latest, as_of: opts.asOf ?? latest.as_of },
          stale: opts.stale ?? false,
        });
      }
      if (key === "GET /api/v1/symbols/a/prices")
        return json({ dates: ["2010-01-04", "2010-01-05"], closes: ["50.0", "51.0"] });
      throw new Error(`unexpected request ${key}`);
    }),
  );
  return calls;
}

const open = () =>
  render(<App router={createAppRouter(createMemoryHistory({ initialEntries: ["/symbols/a"] }))} />);

describe("Symbol screen", () => {
  it("shows the breadcrumb and the header row of ISIN, venue, ticker, currency and quote", async () => {
    const calls = stub({});
    open();
    expect(await screen.findByRole("heading", { level: 1, name: base.name })).toBeVisible();
    const crumb = screen.getByRole("navigation", { name: "Breadcrumb" });
    expect(within(crumb).getByRole("link", { name: "Symbols" })).toHaveAttribute(
      "href",
      "/symbols",
    );
    expect(within(crumb).getByText("Symbol")).toHaveAttribute("aria-current", "page");
    expect(screen.getByText("IE00FAKE0001")).toBeVisible();
    expect(screen.getByText("XETRA (XETR) · EXS5")).toBeVisible();
    expect(screen.getByText("EUR")).toBeVisible();
    expect(await screen.findByText("€ 98,31")).toBeVisible();
    expect(screen.getByText("(delayed)")).toBeVisible();
    expect(screen.getByText(/Prices as of 20 nov, 17:00/)).toBeVisible();
    expect(await screen.findByTestId("chart")).toHaveTextContent("2 points");
    expect(calls.filter((c) => c === "POST /api/v1/symbols/a/quote/refresh")).toHaveLength(1);
    expect(calls.filter((c) => c === "GET /api/v1/symbols/a/prices")).toHaveLength(1);
    expect(screen.queryByText("Loading full price history…")).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByRole("radiogroup", { name: "Range" })).toBeNull();
  });

  it("shows the backfilling alert, the loading card and the valuation area, then the chart", async () => {
    stub({ states: ["backfilling", "complete"] });
    open();
    const alert = await screen.findByText("Loading full price history…", { selector: "p" });
    expect(alert.closest("[data-tone]")).toHaveAttribute("data-tone", "info");
    expect(
      screen.getByText(/Prices back to the fund's first trading day are loading in the background/),
    ).toBeVisible();

    const card = screen.getByRole("region", { name: "Price history" });
    expect(card).toHaveAttribute("aria-busy", "true");
    expect(within(card).getByText("Daily closes from 4 jan 2010 to today")).toBeVisible();
    expect(
      within(card).getByText(/Daily close since the first trading day, 4 jan 2010/),
    ).toBeVisible();
    const range = within(card).getByRole("radiogroup", { name: "Range" });
    for (const radio of within(range).getAllByRole("radio")) expect(radio).toBeDisabled();
    expect(
      within(range)
        .getAllByRole("radio")
        .map((b) => b.textContent),
    ).toEqual(["1M", "6M", "1Y", "5Y", "10Y", "Max"]);
    expect(within(card).getByRole("radiogroup", { name: "View" })).toBeVisible();
    expect(screen.getByTestId("valuation")).toBeVisible();
    expect(screen.queryByTestId("chart")).toBeNull();

    expect(await screen.findByTestId("chart")).toBeVisible();
    await waitFor(() => expect(screen.queryByRole("region", { name: "Price history" })).toBeNull());
    expect(screen.getByTestId("valuation")).toBeVisible();
  });

  it("leaves the date out of the loading card until the first trading day is known", async () => {
    stub({ states: ["pending"], firstTradingDate: null });
    open();
    const card = await screen.findByRole("region", { name: "Price history" });
    expect(
      within(card).getByText("Daily closes from the first trading day to today"),
    ).toBeVisible();
    expect(
      within(card).getByText(/Daily close since the first trading day\. Scroll/),
    ).toBeVisible();
  });

  it("warns with a title and a body when the API flags the data stale", async () => {
    stub({ stale: true });
    open();
    const warning = await screen.findByText("Market data unavailable");
    expect(warning.closest("[data-tone]")).toHaveAttribute("data-tone", "warning");
    expect(
      screen.getByText("Showing prices from 20 nov. They update when the provider is back."),
    ).toBeVisible();
    expect(screen.getByText("Stale: prices from 20 nov")).toBeVisible();
  });

  it("shows the stale warning date in Amsterdam time, not UTC", async () => {
    stub({ stale: true, asOf: "2026-11-20T23:30:00Z" });
    open();
    expect(
      await screen.findByText("Showing prices from 21 nov. They update when the provider is back."),
    ).toBeVisible();
  });

  it("shows skeletons while the symbol loads", async () => {
    stub({ delayMs: 50 });
    open();
    expect(await screen.findByRole("group", { name: "Loading symbol" })).toBeVisible();
    expect(await screen.findByRole("heading", { level: 1, name: base.name })).toBeVisible();
    expect(screen.queryByRole("group", { name: "Loading symbol" })).toBeNull();
  });

  it("tells the owner when the latest price could not be refreshed", async () => {
    stub({ refreshFails: true });
    open();
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The latest price could not be refreshed. Provider down.",
    );
  });
});
