import { createMemoryHistory } from "@tanstack/react-router";
import { render, screen } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";
import { dashboardTiles } from "@/features/dashboard/tiles";
import { LabelsTile } from "./LabelsTile";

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

beforeEach(() => {
  dashboardTiles.length = 0;
  dashboardTiles.push({
    id: "valuation-labels",
    order: 20,
    title: "Valuation labels",
    component: LabelsTile,
  });
});

function renderDashboard() {
  render(<App router={createAppRouter(createMemoryHistory({ initialEntries: ["/"] }))} />);
}

describe("LabelsTile", () => {
  it("shows name, label and score per entry from one request, and links to the Symbol screen", async () => {
    const calls = stubApi({
      items: [
        entry("sym-1", "Example World ETF", "underpriced", 42),
        entry("sym-2", "Example Bond ETF", "overpriced", -17),
      ],
      next_cursor: null,
    });
    renderDashboard();

    const link = await screen.findByRole("link", { name: /Example World ETF/ });
    expect(link).toHaveAttribute("href", "/symbols/sym-1");
    expect(link).toHaveTextContent("Underpriced");
    expect(link).toHaveTextContent("+42");
    const second = screen.getByRole("link", { name: /Example Bond ETF/ });
    expect(second).toHaveTextContent("Overpriced");
    expect(second).toHaveTextContent("−17");
    expect(
      screen.getByText("Estimates based on historical prices, not investment advice."),
    ).toBeVisible();
    expect(calls.filter((c) => c === "GET /api/v1/valuation/labels")).toHaveLength(1);
    expect(requests[0]?.searchParams.get("limit")).toBe("100");
    expect(screen.getByText("Underpriced").closest("[data-label]")).toHaveAttribute(
      "data-label",
      "underpriced",
    );
  });

  it("shows an empty state when there are no labels", async () => {
    stubApi({ items: [], next_cursor: null });
    renderDashboard();

    expect(await screen.findByText("No valuation labels yet.")).toBeVisible();
  });

  it("shows a skeleton while the request is pending", async () => {
    stubApi("never");
    renderDashboard();

    expect(await screen.findByLabelText("Loading Valuation labels")).toBeVisible();
    expect(screen.queryByRole("link", { name: /ETF/ })).toBeNull();
  });
});
