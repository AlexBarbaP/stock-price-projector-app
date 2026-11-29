import { createMemoryHistory } from "@tanstack/react-router";
import { render, screen, within } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";
import { showTiles } from "@/test/dashboardTiles";

const json = (body: unknown) =>
  new Response(JSON.stringify(body), { headers: { "content-type": "application/json" } });

const entry = (symbol_id: string, name: string, label: string, score: number) => ({
  symbol_id,
  name,
  label,
  score,
  period: "1Y",
  last_price_date: "2026-11-24",
});

const requests: URL[] = [];

function stubApi(labels: unknown | "never") {
  const calls: string[] = [];
  requests.length = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const key = `${request.method} ${new URL(request.url).pathname}`;
      calls.push(key);
      if (key === "GET /api/v1/valuation/labels") requests.push(new URL(request.url));
      if (key === "GET /api/v1/auth/registration") return json({ open: false });
      if (key === "GET /api/v1/auth/session") return json({ identifier: "owner@example.com" });
      if (key === "GET /api/v1/notifications/unread-count") return json({ count: 0 });
      if (key === "GET /api/v1/system/status") return json({ status: "ok", database: "ready" });
      if (key === "GET /api/v1/valuation/labels") {
        if (labels === "never") return new Promise<Response>(() => {});
        return json(labels);
      }
      throw new Error(`unexpected request ${key}`);
    }),
  );
  return calls;
}

beforeEach(() => showTiles("valuation-labels"));

function renderDashboard() {
  render(<App router={createAppRouter(createMemoryHistory({ initialEntries: ["/"] }))} />);
}

describe("LabelsTile", () => {
  it("lists every entry as a table row with a name link and the filled badge carrying the score", async () => {
    const calls = stubApi({
      items: [
        entry("sym-1", "Example World ETF", "underpriced", 42),
        entry("sym-2", "Example Bond ETF", "overpriced", -17),
      ],
      next_cursor: null,
    });
    renderDashboard();

    const table = await screen.findByRole("table", {
      name: "Current valuation label and score per ETF",
    });
    const rows = within(table).getAllByRole("row");
    expect(rows).toHaveLength(2);
    const first = within(rows[0]);
    expect(first.getByRole("link", { name: "Example World ETF" })).toHaveAttribute(
      "href",
      "/symbols/sym-1",
    );
    expect(first.getByText("Underpriced").closest("[data-label]")).toHaveTextContent("+42");
    expect(within(rows[1]).getByText("Overpriced").closest("[data-label]")).toHaveTextContent(
      "−17",
    );
    expect(calls.filter((c) => c === "GET /api/v1/valuation/labels")).toHaveLength(1);
    expect(requests[0]?.searchParams.get("limit")).toBe("100");
  });

  it("keeps the Score caption and shows the sell-window footnote, not the advice notice", async () => {
    stubApi({
      items: [entry("sym-1", "Example World ETF", "underpriced", 42)],
      next_cursor: null,
      shared_period: "1Y",
      oldest_last_price_date: "2026-11-24",
    });
    renderDashboard();

    const tile = within(await screen.findByRole("region", { name: "Valuation labels" }));
    expect(await tile.findByText("Score −100 to +100")).toBeVisible();
    expect(
      tile.getByText(
        "For a 1-month sell window (1Y analysis period). Open an ETF for its targets and models.",
      ),
    ).toBeVisible();
    expect(tile.queryByRole("note")).toBeNull();
  });

  it("leaves the analysis period out when the labels use different ones", async () => {
    stubApi({
      items: [
        entry("sym-1", "Example World ETF", "underpriced", 42),
        { ...entry("sym-2", "Example Bond ETF", "overpriced", 7), period: "3Y" },
      ],
      next_cursor: null,
      shared_period: null,
      oldest_last_price_date: "2026-11-24",
    });
    renderDashboard();

    expect(
      await screen.findByText("For a 1-month sell window. Open an ETF for its targets and models."),
    ).toBeVisible();
  });

  it("takes the period and the oldest close from the API's summary of the whole board, not from the rows shown", async () => {
    // Both rows say 1Y and 24 nov; the board behind the page says otherwise (more entries).
    stubApi({
      items: [
        entry("sym-1", "Example World ETF", "underpriced", 42),
        entry("sym-2", "Example Bond ETF", "overpriced", 7),
      ],
      next_cursor: "more",
      shared_period: "3Y",
      oldest_last_price_date: "2026-10-02",
    });
    renderDashboard();

    expect(
      await screen.findByText(
        "For a 1-month sell window (3Y analysis period). Open an ETF for its targets and models.",
      ),
    ).toBeVisible();
  });

  it("shows the designed empty state when there are no labels", async () => {
    stubApi({ items: [], next_cursor: null });
    renderDashboard();

    expect(
      await screen.findByText(
        "Each ETF you hold gets a label: overpriced, on price or underpriced.",
      ),
    ).toBeVisible();
  });

  it("shows a skeleton of four rows while the request is pending", async () => {
    stubApi("never");
    renderDashboard();

    await screen.findByLabelText("Loading Valuation labels");
    expect(screen.getByText("Score −100 to +100")).toBeVisible();
    expect(screen.queryByRole("link", { name: /ETF/ })).toBeNull();
  });
});
