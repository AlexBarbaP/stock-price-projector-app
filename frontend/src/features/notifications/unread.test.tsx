import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { showTiles } from "@/test/dashboardTiles";
import { createAppRouter } from "@/router";
import { unreadCountOptions, unreadLatestOptions } from "./unread";

type Item = {
  id: string;
  kind: string;
  severity: string;
  title: string;
  message: string;
  link: { screen: string; id: string | null } | null;
  created_at: string;
  read_at: string | null;
  occurrences: number;
};

const item = (id: string, over: Partial<Item> = {}): Item => ({
  id,
  kind: "unexpected_error",
  severity: "error",
  title: `Title ${id}`,
  message: `Message ${id}`,
  link: null,
  created_at: "2026-11-24T11:00:00Z",
  read_at: null,
  occurrences: 1,
  ...over,
});

const json = (body: unknown) =>
  new Response(JSON.stringify(body), { headers: { "content-type": "application/json" } });

/** In-memory API; `count` overrides the unread count so the cap can be tested. */
function stubApi(items: Item[], count?: number, holdCount?: Promise<void>) {
  const calls: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const url = new URL(request.url);
      const key = `${request.method} ${url.pathname}`;
      calls.push(`${key}${url.search}`);
      if (key === "GET /api/v1/auth/registration") return json({ open: false });
      if (key === "GET /api/v1/auth/session") return json({ identifier: "owner@example.com" });
      if (key === "GET /api/v1/system/status") return json({ status: "ok", database: "ready" });
      if (key === "GET /api/v1/notifications/unread-count") {
        await holdCount;
        return json({ count: count ?? items.filter((i) => i.read_at === null).length });
      }
      if (key === "GET /api/v1/notifications") {
        const unreadOnly = url.searchParams.get("unread") === "true";
        const limit = Number(url.searchParams.get("limit") ?? 25);
        const rows = items.filter((i) => !unreadOnly || i.read_at === null).slice(0, limit);
        return json({ items: rows, next_cursor: null });
      }
      if (key === "POST /api/v1/symbols/quotes/refresh") return json([]);
      if (key === "GET /api/v1/withdrawal/plan")
        return json({ status: "no-target", year: 2026, months: [] });
      if (key === "GET /api/v1/valuation/labels") return json({ items: [], next_cursor: null });
      if (key === "GET /api/v1/holdings") {
        const zero = "0.00";
        return json({
          rows: [],
          totals: {
            cost_basis: zero,
            current_value: zero,
            unrealized_gain: zero,
            unrealized_gain_pct: null,
            realized_gain: zero,
            dividends: zero,
            fees_paid: zero,
          },
          prices_as_of: null,
          incomplete: false,
        });
      }
      const read = /^POST \/api\/v1\/notifications\/([^/]+)\/read$/.exec(key);
      if (read) {
        const found = items.find((i) => i.id === read[1]);
        if (found) found.read_at = "2026-11-24T12:00:00Z";
        return new Response(null, { status: 204 });
      }
      throw new Error(`unexpected request ${key}`);
    }),
  );
  return calls;
}

function renderAt(path: string) {
  const router = createAppRouter(createMemoryHistory({ initialEntries: [path] }));
  render(<App router={router} />);
}

const navLink = async () =>
  within(await screen.findByRole("navigation", { name: "Main" })).getByRole("link", {
    name: /^Notifications/,
  });

describe("unread count query", () => {
  it("refetches on window focus and every 60 seconds", () => {
    expect(unreadCountOptions.refetchOnWindowFocus).toBe(true);
    expect(unreadCountOptions.refetchInterval).toBe(60_000);
  });

  it("refetches the tile's list on the same schedule as the count", () => {
    expect(unreadLatestOptions.refetchOnWindowFocus).toBe(true);
    expect(unreadLatestOptions.refetchInterval).toBe(unreadCountOptions.refetchInterval);
  });
});

describe("unread badge in the navigation", () => {
  it("is hidden at 0 unread", async () => {
    stubApi([item("a", { read_at: "2026-11-24T10:00:00Z" })]);
    renderAt("/settings");

    const link = await navLink();
    await waitFor(() => expect(link.textContent).toBe("Notifications"));
    expect(screen.queryByText(/unread notification/i)).toBeNull();
  });

  it("shows the count as readable text", async () => {
    stubApi([item("a"), item("b")]);
    renderAt("/settings");

    const label = await screen.findByText("2 unread notifications");
    expect(label).toHaveClass("sr-only");
    expect(await navLink()).toContainElement(label);
    expect(label.parentElement).not.toHaveAttribute("aria-label");
    expect(await screen.findByText("2", { selector: "[aria-hidden='true']" })).toBeVisible();
  });

  it("caps the display at 99+", async () => {
    stubApi([item("a")], 150);
    renderAt("/settings");

    expect(await screen.findByText("150 unread notifications")).toBeInTheDocument();
    expect(screen.getByText("99+")).toHaveAttribute("aria-hidden", "true");
  });

  it("updates after marking a notification read on the screen", async () => {
    stubApi([item("a"), item("b")]);
    renderAt("/notifications");

    await screen.findByText("2 unread notifications");
    fireEvent.click((await screen.findAllByRole("button", { name: "Mark as read" }))[0]);

    expect(await screen.findByText("1 unread notification")).toBeInTheDocument();
  });
});

describe("Unread notifications dashboard tile", () => {
  beforeEach(() => showTiles("unread-notifications"));

  const tileOf = async () =>
    within(await screen.findByRole("region", { name: "Unread notifications" }));

  it("shows the count as a pill in the title row and the three latest with dot, message and age", async () => {
    const calls = stubApi([
      item("a", { created_at: new Date(Date.now() - 2 * 3600_000).toISOString() }),
      item("b"),
      item("c"),
      item("d"),
    ]);
    renderAt("/");

    const tile = await tileOf();
    expect(await tile.findByText("4 unread notifications")).toBeInTheDocument();
    const pill = tile.getByText("4", { selector: "[aria-hidden='true']" }).parentElement;
    expect(pill).toHaveClass("bg-unread");
    expect(pill?.parentElement).toBe(
      tile.getByRole("heading", { name: "Unread notifications" }).parentElement,
    );
    expect(tile.getByText("Title a")).toBeVisible();
    expect(tile.getByText("Message a")).toBeVisible();
    expect(tile.getByText("2 h ago")).toBeVisible();
    expect(tile.getByText("Title c")).toBeVisible();
    expect(tile.queryByText("Title d")).toBeNull();
    expect(tile.getAllByRole("listitem")).toHaveLength(3);
    for (const row of tile.getAllByRole("listitem")) {
      expect(row.querySelector(".bg-unread")).not.toBeNull();
    }
    expect(tile.getByRole("link", { name: "All notifications" })).toHaveAttribute(
      "href",
      "/notifications",
    );
    expect(calls.some((c) => c.includes("limit=3"))).toBe(true);
  });

  it("fetches the count and the list in parallel", async () => {
    let release = () => {};
    const hold = new Promise<void>((resolve) => (release = resolve));
    const calls = stubApi([item("a")], undefined, hold);
    renderAt("/");

    await waitFor(() => expect(calls.some((c) => c.includes("limit=3"))).toBe(true));
    release();
    expect(await screen.findByText("Title a")).toBeVisible();
  });

  it("shows the designed empty state, with no pill, at 0 unread", async () => {
    stubApi([item("a", { read_at: "2026-11-24T10:00:00Z" })]);
    renderAt("/");

    const tile = await tileOf();
    expect(await tile.findByText("No notifications")).toBeVisible();
    expect(
      tile.getByText("Limit prices reached, label changes and failed updates show up here."),
    ).toBeVisible();
    expect(tile.queryByText(/unread notification/)).toBeNull();
  });

  it("shows a skeleton of three two-line items while loading", async () => {
    stubApi([item("a")], undefined, new Promise<void>(() => {}));
    renderAt("/");

    const loading = await screen.findByLabelText("Loading Unread notifications");
    expect(loading).toHaveAttribute("aria-busy", "true");
    expect(within(loading).getAllByRole("listitem")).toHaveLength(3);
  });
});
