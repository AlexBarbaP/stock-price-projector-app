import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import type { LinkScreen } from "@/api/generated";
import { App } from "@/App";
import { createAppRouter } from "@/router";
import { navItems } from "@/features/shell/nav";
import { notificationLink } from "./links";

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

const NOW = new Date("2026-11-24T12:00:00Z");

const item = (over: Partial<Item> & { id: string }): Item => ({
  kind: "unexpected_error",
  severity: "error",
  title: `Title ${over.id}`,
  message: `Message ${over.id}`,
  link: null,
  created_at: "2026-11-24T11:00:00Z",
  read_at: null,
  occurrences: 1,
  ...over,
});

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

type Api = {
  items: Item[];
  pageSize?: number;
  countFails?: boolean;
  /** Holds the unread-count response until resolved. */
  countHeld?: Promise<void>;
};

/** A tiny in-memory notifications API behind `fetch`. */
function stubApi(api: Api, delayMs = 0) {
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
      if (key === "GET /api/v1/notifications") {
        if (delayMs) await new Promise((resolve) => setTimeout(resolve, delayMs));
        const unreadOnly = url.searchParams.get("unread") === "true";
        const all = api.items.filter((i) => !unreadOnly || i.read_at === null);
        const start = Number(url.searchParams.get("cursor") ?? 0);
        const size = api.pageSize ?? 25;
        const next = start + size < all.length ? String(start + size) : null;
        return json({ items: all.slice(start, start + size), next_cursor: next });
      }
      if (key === "GET /api/v1/notifications/unread-count") {
        await api.countHeld;
        return api.countFails
          ? json({}, 500)
          : json({ count: api.items.filter((i) => i.read_at === null).length });
      }
      if (key === "POST /api/v1/notifications/read-all") {
        const unread = api.items.filter((i) => i.read_at === null);
        unread.forEach((i) => (i.read_at = NOW.toISOString()));
        return json({ marked: unread.length });
      }
      const read = /^POST \/api\/v1\/notifications\/([^/]+)\/read$/.exec(key);
      if (read) {
        const found = api.items.find((i) => i.id === read[1]);
        if (found) found.read_at ??= NOW.toISOString();
        return new Response(null, { status: 204 });
      }
      throw new Error(`unexpected request ${key}`);
    }),
  );
  return calls;
}

function renderPage() {
  const router = createAppRouter(createMemoryHistory({ initialEntries: ["/notifications"] }));
  render(<App router={router} />);
  return router;
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(NOW);
});

afterEach(() => {
  vi.useRealTimers();
});

const entry = (title: string) => screen.getByText(title).closest("li") as HTMLElement;

describe("Notifications screen", () => {
  it("shows each kind with title, message, relative time, unread dot and count above one", async () => {
    stubApi({
      items: [
        item({
          id: "a",
          kind: "event_dead_lettered",
          title: "Background task failed",
          occurrences: 3,
          created_at: "2026-11-24T11:00:00Z",
        }),
        item({
          id: "b",
          kind: "unexpected_error",
          title: "Unexpected error",
          read_at: "2026-11-24T11:30:00Z",
          created_at: "2026-11-22T12:00:00Z",
        }),
        item({ id: "p", kind: "price_update_failed", severity: "warning", title: "Price p" }),
        item({ id: "q", kind: "provider_unavailable", severity: "warning", title: "Price q" }),
        item({ id: "c", kind: "something_new", severity: "info", title: "Future kind" }),
      ],
    });
    renderPage();

    expect(await screen.findByRole("heading", { level: 1, name: "Notifications" })).toBeVisible();
    const first = within(await waitFor(() => entry("Background task failed")));
    expect(first.getByText("Message a")).toBeVisible();
    expect(first.getByText("1 h ago")).toBeVisible();
    expect(first.getByText("3 times")).toBeVisible();
    expect(first.getByLabelText("Unread")).toBeVisible();
    expect(first.getByRole("button", { name: "Mark as read" })).toBeVisible();
    expect(first.getByTestId("kind-event_dead_lettered")).toBeVisible();

    const second = within(entry("Unexpected error"));
    expect(second.getByText("2 days ago")).toBeVisible();
    expect(second.queryByLabelText("Unread")).toBeNull();
    expect(second.queryByRole("button", { name: "Mark as read" })).toBeNull();
    expect(second.queryByText(/times/)).toBeNull();
    expect(second.getByTestId("kind-unexpected_error")).toBeVisible();

    expect(within(entry("Price p")).getByTestId("kind-price_update_failed")).toBeVisible();
    expect(within(entry("Price q")).getByTestId("kind-provider_unavailable")).toBeVisible();
    // An unknown kind still renders, with the default icon.
    expect(within(entry("Future kind")).getByTestId("kind-default")).toBeVisible();
  });

  it("lists in the order the API returns them", async () => {
    stubApi({ items: [item({ id: "1" }), item({ id: "2" })] });
    renderPage();

    await screen.findByText("Title 1");
    const titles = within(screen.getByRole("main"))
      .getAllByRole("listitem")
      .map((li) => li.textContent);
    expect(titles[0]).toContain("Title 1");
    expect(titles[1]).toContain("Title 2");
  });

  it("switches between All and Unread", async () => {
    const calls = stubApi({
      items: [item({ id: "u" }), item({ id: "r", read_at: "2026-11-24T11:30:00Z" })],
    });
    renderPage();
    await screen.findByText("Title r");
    expect(screen.getByRole("tab", { name: "All" })).toHaveAttribute("aria-selected", "true");

    fireEvent.click(screen.getByRole("tab", { name: /^Unread/ }));

    expect(await screen.findByText("Title u")).toBeVisible();
    expect(screen.queryByText("Title r")).toBeNull();
    expect(screen.getByRole("tab", { name: /^Unread/ })).toHaveAttribute("aria-selected", "true");
    expect(calls.some((c) => c.includes("unread=true"))).toBe(true);
  });

  it("marks one notification read and refreshes the list and the unread count", async () => {
    const calls = stubApi({ items: [item({ id: "u" })] });
    renderPage();
    const row = within(await waitFor(() => entry("Title u")));
    expect(await screen.findByRole("tab", { name: "Unread (1)" })).toBeVisible();

    fireEvent.click(row.getByRole("button", { name: "Mark as read" }));

    expect(await screen.findByRole("tab", { name: "Unread (0)" })).toBeVisible();
    expect(row.queryByRole("button", { name: "Mark as read" })).toBeNull();
    expect(calls).toContain("POST /api/v1/notifications/u/read");
  });

  it("marks all as read and then shows every item read", async () => {
    stubApi({ items: [item({ id: "1" }), item({ id: "2" })] });
    renderPage();
    await screen.findByText("Title 1");

    fireEvent.click(screen.getByRole("button", { name: "Mark all as read" }));

    await waitFor(() =>
      expect(screen.queryAllByRole("button", { name: "Mark as read" })).toEqual([]),
    );
    expect(screen.queryAllByLabelText("Unread")).toEqual([]);
    expect(await screen.findByRole("tab", { name: "Unread (0)" })).toBeVisible();
    expect(screen.getByRole("button", { name: "Mark all as read" })).toBeDisabled();
  });

  it("enables mark all as read when only an unloaded page holds unread items", async () => {
    const read_at = "2026-11-24T11:30:00Z";
    stubApi({
      pageSize: 2,
      items: [item({ id: "1", read_at }), item({ id: "2", read_at }), item({ id: "3" })],
    });
    renderPage();
    await screen.findByText("Title 1");
    const button = screen.getByRole("button", { name: "Mark all as read" });
    await waitFor(() => expect(button).toBeEnabled());

    fireEvent.click(button);

    expect(await screen.findByRole("tab", { name: "Unread (0)" })).toBeVisible();
    expect(button).toBeDisabled();
  });

  it("keeps mark all as read enabled while the unread count is unknown", async () => {
    stubApi({ items: [item({ id: "1" })], countFails: true });
    renderPage();
    await screen.findByText("Title 1");

    expect(screen.getByRole("button", { name: "Mark all as read" })).toBeEnabled();
  });

  it("keeps mark all as read enabled while the unread count is loading", async () => {
    let release = () => {};
    const countHeld = new Promise<void>((resolve) => (release = resolve));
    stubApi({ items: [item({ id: "1" })], countHeld });
    renderPage();
    await screen.findByText("Title 1");

    expect(screen.getByRole("button", { name: "Mark all as read" })).toBeEnabled();
    release();
  });

  it("shows 'No notifications' when there are none", async () => {
    stubApi({ items: [] });
    renderPage();

    expect(await screen.findByText("No notifications")).toBeVisible();
  });

  it("shows 'No notifications' in the Unread filter when everything is read", async () => {
    stubApi({ items: [item({ id: "r", read_at: "2026-11-24T11:30:00Z" })] });
    renderPage();
    await screen.findByText("Title r");

    fireEvent.click(screen.getByRole("tab", { name: /^Unread/ }));

    expect(await screen.findByText("No notifications")).toBeVisible();
  });

  it("shows a loading skeleton while the first page loads", async () => {
    stubApi({ items: [item({ id: "1" })] }, 50);
    renderPage();

    expect(await screen.findByLabelText("Loading notifications")).toBeVisible();
    expect(await screen.findByText("Title 1")).toBeVisible();
    expect(screen.queryByLabelText("Loading notifications")).toBeNull();
  });

  it("loads more pages on request", async () => {
    stubApi({
      pageSize: 2,
      items: [item({ id: "1" }), item({ id: "2" }), item({ id: "3" })],
    });
    renderPage();
    await screen.findByText("Title 1");
    expect(screen.queryByText("Title 3")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Load more" }));

    expect(await screen.findByText("Title 3")).toBeVisible();
    expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  });

  it("links to the related screen where there is one", async () => {
    stubApi({
      items: [
        item({ id: "w", link: { screen: "wallet", id: null } }),
        item({ id: "n" }),
        item({ id: "x", link: { screen: "from_the_future" as LinkScreen, id: null } }),
      ],
    });
    renderPage();
    await screen.findByText("Title w");

    expect(within(entry("Title w")).getByRole("link", { name: /open/i })).toHaveAttribute(
      "href",
      "/wallet",
    );
    expect(within(entry("Title n")).queryByRole("link")).toBeNull();
    expect(within(entry("Title x")).queryByRole("link")).toBeNull();
  });

  it("opens Settings on the Market data section for a market data settings link", async () => {
    stubApi({
      items: [item({ id: "m", link: { screen: "market_data_settings", id: null } })],
    });
    renderPage();
    await screen.findByText("Title m");

    expect(
      within(entry("Title m")).getByRole("link", { name: "Open market data settings" }),
    ).toHaveAttribute("href", "/settings?section=market-data");
  });

  it("renders a symbol notification's link to the symbol's page", async () => {
    stubApi({ items: [item({ id: "s", link: { screen: "symbol", id: "sym-1" } })] });
    renderPage();
    await screen.findByText("Title s");

    expect(within(entry("Title s")).getByRole("link", { name: /open/i })).toHaveAttribute(
      "href",
      "/symbols/sym-1",
    );
  });

  it("shows a label change with its own icon and a link to the symbol", async () => {
    stubApi({
      items: [
        item({
          id: "l",
          kind: "valuation_label_changed",
          severity: "info",
          title: "Valuation label changed",
          message: "Fake World Fund: on price → overpriced (score +40).",
          link: { screen: "symbol", id: "sym-1" },
        }),
      ],
    });
    renderPage();
    await screen.findByText("Fake World Fund: on price → overpriced (score +40).");

    const label = within(entry("Valuation label changed"));
    expect(label.getByTestId("kind-valuation_label_changed")).toBeVisible();
    expect(label.getByRole("link", { name: /open/i })).toHaveAttribute("href", "/symbols/sym-1");
  });

  it("shows a new plan month with its own icon and a link to the Withdrawal plan", async () => {
    stubApi({
      items: [
        item({
          id: "m",
          kind: "plan_month_started",
          severity: "info",
          title: "New plan month",
          message: "December 2026 plan is ready: sell ≈ €9,000.00.",
          link: { screen: "withdrawal_plan", id: null },
        }),
      ],
    });
    renderPage();
    await screen.findByText("December 2026 plan is ready: sell ≈ €9,000.00.");

    const month = within(entry("New plan month"));
    expect(month.getByTestId("kind-plan_month_started")).toBeVisible();
    expect(month.getByRole("link", { name: /open/i })).toHaveAttribute("href", "/withdrawal-plan");
  });

  it("shows a limit price reached as actionable with its icon and a link to the plan", async () => {
    stubApi({
      items: [
        item({
          id: "l",
          kind: "limit_price_reached",
          severity: "info",
          title: "Limit price reached",
          message: "Fake World Fund closed at €51.25, above this month's limit €50.00.",
          link: { screen: "withdrawal_plan", id: null },
          read_at: null,
        }),
      ],
    });
    renderPage();
    await screen.findByText("Fake World Fund closed at €51.25, above this month's limit €50.00.");

    const limit = within(entry("Limit price reached"));
    expect(limit.getByTestId("kind-limit_price_reached")).toBeVisible();
    expect(limit.getByRole("link", { name: /open/i })).toHaveAttribute("href", "/withdrawal-plan");
    expect(entry("Limit price reached").className).toContain("border-destructive/40");
  });

  it("is a ready item in the navigation", () => {
    expect(navItems.find((n) => n.id === "notifications")?.status).toBe("ready");
  });
});

describe("notificationLink", () => {
  it.each<[LinkScreen, string]>([
    ["wallet", "/wallet"],
    ["withdrawal_plan", "/withdrawal-plan"],
    ["import", "/import"],
    ["settings", "/settings"],
    ["symbols", "/symbols"],
  ])("maps %s to %s", (screenName, path) => {
    expect(notificationLink({ screen: screenName, id: null })).toEqual({ to: path });
  });

  it("maps market_data_settings to the Market data section of Settings", () => {
    expect(notificationLink({ screen: "market_data_settings", id: null })).toEqual({
      to: "/settings",
      search: { section: "market-data" },
    });
  });

  it("maps a symbol link to the symbol's page", () => {
    expect(notificationLink({ screen: "symbol", id: "abc" })).toEqual({
      to: "/symbols/$symbolId",
      params: { symbolId: "abc" },
    });
  });

  it("gives no link for an unknown screen, a symbol without an id or no link", () => {
    expect(notificationLink({ screen: "nope" as LinkScreen, id: null })).toBeNull();
    expect(notificationLink({ screen: "symbol", id: null })).toBeNull();
    expect(notificationLink(null)).toBeNull();
  });
});
