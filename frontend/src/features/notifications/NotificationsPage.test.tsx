import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import type { LinkScreen } from "@/api/generated";
import { App } from "@/App";
import { createAppRouter } from "@/router";
import { navItems } from "@/features/shell/nav";
import { notificationLink, notificationLinkLabel } from "./links";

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
  reference: string | null;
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
  reference: null,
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
  /** Makes the list request fail. */
  listFails?: boolean;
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
        if (api.listFails) return json({}, 500);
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
    expect(screen.getByRole("radio", { name: "All" })).toBeChecked();

    fireEvent.click(screen.getByRole("radio", { name: /^Unread/ }));

    expect(await screen.findByText("Title u")).toBeVisible();
    expect(screen.queryByText("Title r")).toBeNull();
    expect(screen.getByRole("radio", { name: /^Unread/ })).toBeChecked();
    expect(calls.some((c) => c.includes("unread=true"))).toBe(true);
  });

  it("marks one notification read and refreshes the list and the unread count", async () => {
    const calls = stubApi({ items: [item({ id: "u" })] });
    renderPage();
    const row = within(await waitFor(() => entry("Title u")));
    expect(await screen.findByRole("radio", { name: "Unread (1)" })).toBeVisible();

    fireEvent.click(row.getByRole("button", { name: "Mark as read" }));

    expect(await screen.findByRole("radio", { name: "Unread (0)" })).toBeVisible();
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
    expect(await screen.findByRole("radio", { name: "Unread (0)" })).toBeVisible();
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

    expect(await screen.findByRole("radio", { name: "Unread (0)" })).toBeVisible();
    expect(button).toBeDisabled();
  });

  it("keeps mark all as read enabled while the unread count is unknown", async () => {
    stubApi({ items: [item({ id: "1" })], countFails: true });
    renderPage();
    await screen.findByText("Title 1");

    expect(screen.getByRole("button", { name: "Mark all as read" })).toBeEnabled();
  });

  it("disables mark all as read while the unread count is loading", async () => {
    let release = () => {};
    const countHeld = new Promise<void>((resolve) => (release = resolve));
    stubApi({ items: [item({ id: "1" })], countHeld });
    renderPage();
    await screen.findByText("Title 1");

    expect(screen.getByRole("button", { name: "Mark all as read" })).toBeDisabled();
    release();
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Mark all as read" })).toBeEnabled(),
    );
  });

  it("shows 'No notifications' in the card when there are none", async () => {
    stubApi({ items: [] });
    renderPage();

    const heading = await screen.findByRole("heading", { name: "No notifications" });
    expect(
      within(screen.getByRole("region", { name: "Notifications list" })).getByText(
        "No notifications",
      ),
    ).toBe(heading);
  });

  it("shows 'You're all caught up' in the Unread filter and offers all notifications", async () => {
    stubApi({ items: [item({ id: "r", read_at: "2026-11-24T11:30:00Z" })] });
    renderPage();
    await screen.findByText("Title r");

    fireEvent.click(screen.getByRole("radio", { name: /^Unread/ }));

    expect(await screen.findByRole("heading", { name: "You're all caught up" })).toBeVisible();
    expect(
      screen.getByText("No unread notifications. Read ones are still under All."),
    ).toBeVisible();
    expect(screen.getByRole("region", { name: "Unread notifications" })).toBeVisible();

    fireEvent.click(screen.getByRole("button", { name: "Show all notifications" }));

    expect(await screen.findByText("Title r")).toBeVisible();
    expect(screen.getByRole("radio", { name: "All" })).toBeChecked();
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
    expect(entry("Limit price reached").className).toContain("border-l-status-success");
    expect(entry("Limit price reached").className).not.toContain("status-error");
  });

  it("frames an unread error kind red, a read limit price and a plain kind not at all", async () => {
    stubApi({
      items: [
        item({ id: "e", kind: "unexpected_error", title: "Boom", read_at: null }),
        item({
          id: "l",
          kind: "limit_price_reached",
          severity: "info",
          title: "Limit read",
          read_at: "2026-11-24T11:30:00Z",
        }),
        item({
          id: "v",
          kind: "valuation_label_changed",
          severity: "info",
          title: "Label",
          read_at: null,
        }),
      ],
    });
    renderPage();
    await screen.findByText("Boom");

    expect(entry("Boom").className).toContain("border-l-status-error");
    expect(entry("Boom").className).not.toContain("status-success");
    expect(entry("Limit read").className).not.toContain("border-l-status");
    expect(entry("Label").className).not.toContain("border-l-status");
  });

  it("heads the page with the unread count and where notifications appear", async () => {
    stubApi({ items: [item({ id: "1" }), item({ id: "2", read_at: "2026-11-24T11:30:00Z" })] });
    renderPage();

    const header = (await screen.findByRole("heading", { level: 1 })).closest("header")!;
    expect(await within(header).findByText("1 unread")).toBeVisible();
    expect(
      within(header).getByText(
        "Nothing is sent outside the app. This list is the only place notifications appear.",
      ),
    ).toBeVisible();
    expect(within(header).getByRole("button", { name: "Mark all as read" })).toBeVisible();
  });

  it("filters with a named segmented control and says the order", async () => {
    stubApi({ items: [item({ id: "1" })] });
    renderPage();
    await screen.findByText("Title 1");

    expect(screen.getByRole("radiogroup", { name: "Filter notifications" })).toBeVisible();
    expect(screen.getByText("Newest first")).toBeVisible();
    expect(await screen.findByRole("radio", { name: "Unread (1)" })).toBeVisible();
  });

  it("puts the list in one card named for the filter, rows divided inside it", async () => {
    stubApi({ items: [item({ id: "1" }), item({ id: "2", read_at: "2026-11-24T11:30:00Z" })] });
    renderPage();
    await screen.findByText("Title 1");

    const card = screen.getByRole("region", { name: "Notifications list" });
    expect(within(card).getAllByRole("listitem")).toHaveLength(2);

    fireEvent.click(screen.getByRole("radio", { name: /^Unread/ }));
    expect(await screen.findByRole("region", { name: "Unread notifications" })).toBeVisible();
  });

  it("keeps the unread dot in its own column so titles share one left edge", async () => {
    stubApi({ items: [item({ id: "u" }), item({ id: "r", read_at: "2026-11-24T11:30:00Z" })] });
    renderPage();
    await screen.findByText("Title u");

    const unread = entry("Title u");
    const read = entry("Title r");
    expect(unread.children).toHaveLength(4);
    expect(read.children).toHaveLength(4);
    expect(within(unread.children[0] as HTMLElement).getByLabelText("Unread")).toBeVisible();
    expect(read.children[0]).toBeEmptyDOMElement();
    expect(screen.getByText("Title u").closest("div")).toBe(unread.children[2] as HTMLElement);
  });

  it("tones the kind tiles by the design: act, neutral, warning, error", async () => {
    stubApi({
      items: [
        item({ id: "a", kind: "limit_price_reached" }),
        item({ id: "b", kind: "plan_month_started" }),
        item({ id: "c", kind: "valuation_label_changed" }),
        item({ id: "d", kind: "price_update_failed" }),
        item({ id: "e", kind: "provider_unavailable" }),
        item({ id: "f", kind: "event_dead_lettered" }),
        item({ id: "g", kind: "unexpected_error" }),
      ],
    });
    renderPage();
    await screen.findByText("Title a");

    const toned = (key: string, ...classes: string[]) => {
      const el = screen.getAllByTestId(`kind-${key}`)[0];
      for (const c of classes) expect(el).toHaveClass(c);
      expect(el).toHaveClass("rounded-md");
      expect(el).not.toHaveClass("rounded-full");
    };
    toned("limit_price_reached", "bg-target-source-subtle", "text-primary");
    toned("plan_month_started", "bg-target-source-subtle", "text-primary");
    toned("valuation_label_changed", "bg-muted", "text-muted-foreground");
    toned("price_update_failed", "bg-status-warning-subtle", "text-status-warning-text");
    toned("provider_unavailable", "bg-status-warning-subtle", "text-status-warning-text");
    toned("event_dead_lettered", "bg-status-error-subtle", "text-status-error-text");
    toned("unexpected_error", "bg-status-error-subtle", "text-status-error-text");
  });

  it("gives every kind the icon the design draws", async () => {
    stubApi({
      items: [
        item({ id: "a", kind: "limit_price_reached" }),
        item({ id: "b", kind: "valuation_label_changed" }),
        item({ id: "c", kind: "price_update_failed" }),
        item({ id: "d", kind: "event_dead_lettered" }),
        item({ id: "e", kind: "unexpected_error" }),
        item({ id: "f", kind: "plan_month_started" }),
      ],
    });
    renderPage();
    await screen.findByText("Title a");

    const icon = (key: string) => screen.getByTestId(`kind-${key}`).querySelector("svg");
    expect(icon("limit_price_reached")).toHaveClass("lucide-target");
    expect(icon("valuation_label_changed")).toHaveClass("lucide-tag");
    expect(icon("price_update_failed")).toHaveClass("lucide-triangle-alert");
    expect(icon("event_dead_lettered")).toHaveClass("lucide-circle-alert");
    expect(icon("unexpected_error")).toHaveClass("lucide-octagon-alert");
    expect(icon("plan_month_started")).toHaveClass("lucide-calendar-check");
  });

  it("writes the time as the design does, with the exact date-time on hover", async () => {
    stubApi({ items: [item({ id: "t", created_at: "2026-11-22T10:04:00Z" })] });
    renderPage();
    await screen.findByText("Title t");

    const time = within(entry("Title t")).getByText("2 days ago");
    expect(time).toHaveAttribute("title", "22 nov 2026, 11:04");
    expect(time).toHaveAttribute("datetime", "2026-11-22T10:04:00Z");
  });

  it("labels each link by its screen", async () => {
    stubApi({
      items: [
        item({ id: "p", link: { screen: "withdrawal_plan", id: null } }),
        item({ id: "s", link: { screen: "symbol", id: "sym-1" } }),
        item({ id: "w", link: { screen: "wallet", id: null } }),
      ],
    });
    renderPage();
    await screen.findByText("Title p");

    expect(
      within(entry("Title p")).getByRole("link", { name: "Open withdrawal plan" }),
    ).toBeVisible();
    expect(within(entry("Title s")).getByRole("link", { name: "Open symbol" })).toBeVisible();
    expect(within(entry("Title w")).getByRole("link", { name: "Open wallet" })).toBeVisible();
  });

  it("shows an error's reference in mono with a button that copies it", async () => {
    const writeText = vi.fn(async () => {});
    vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText } });
    stubApi({
      items: [
        item({
          id: "e",
          message: "Quote refresh stopped after 5 attempts. Reference 01J9Z8K2QF.",
          reference: "01J9Z8K2QF",
        }),
        item({ id: "n" }),
      ],
    });
    renderPage();
    await screen.findByText("Title e");

    const row = within(entry("Title e"));
    expect(row.getByText("01J9Z8K2QF")).toHaveClass("text-mono");
    expect(entry("Title e")).toHaveTextContent("Quote refresh stopped after 5 attempts.");
    fireEvent.click(row.getByRole("button", { name: "Copy reference" }));

    expect(writeText).toHaveBeenCalledWith("01J9Z8K2QF");
    expect(await row.findByRole("button", { name: "Copied" })).toBeVisible();
    expect(within(entry("Title n")).queryByRole("button", { name: "Copy reference" })).toBeNull();
  });

  it("keeps the button as it was when the clipboard refuses", async () => {
    const writeText = vi.fn(async () => {
      throw new Error("denied");
    });
    vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText } });
    stubApi({
      items: [
        item({ id: "e", message: "Stopped. Reference 01J9Z8K2QF.", reference: "01J9Z8K2QF" }),
      ],
    });
    renderPage();
    await screen.findByText("Title e");

    fireEvent.click(within(entry("Title e")).getByRole("button", { name: "Copy reference" }));

    await waitFor(() => expect(writeText).toHaveBeenCalled());
    await Promise.resolve();
    expect(within(entry("Title e")).getByRole("button", { name: "Copy reference" })).toBeVisible();
    expect(within(entry("Title e")).queryByRole("button", { name: "Copied" })).toBeNull();
  });

  it("stops the Copied timer when the row goes away", async () => {
    const writeText = vi.fn(async () => {});
    vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText } });
    stubApi({
      items: [
        item({ id: "e", message: "Stopped. Reference 01J9Z8K2QF.", reference: "01J9Z8K2QF" }),
      ],
    });
    const { unmount } = render(
      <App router={createAppRouter(createMemoryHistory({ initialEntries: ["/notifications"] }))} />,
    );
    await screen.findByText("Title e");
    const started = vi.spyOn(globalThis, "setTimeout");
    const clear = vi.spyOn(globalThis, "clearTimeout");
    fireEvent.click(within(entry("Title e")).getByRole("button", { name: "Copy reference" }));
    await screen.findByRole("button", { name: "Copied" });
    const resetIndex = started.mock.calls.findIndex(([, delay]) => delay === 2000);
    const resetTimer = started.mock.results[resetIndex]?.value;
    expect(resetIndex).toBeGreaterThanOrEqual(0);

    unmount();

    expect(clear).toHaveBeenCalledWith(resetTimer);
    started.mockRestore();
    clear.mockRestore();
  });

  it("marks as read with a ghost button under the time", async () => {
    stubApi({ items: [item({ id: "u" })] });
    renderPage();
    await screen.findByText("Title u");

    const button = within(entry("Title u")).getByRole("button", { name: "Mark as read" });
    expect(button).toHaveAttribute("data-variant", "ghost");
    expect(button).toHaveAttribute("data-size", "sm");
    expect(button.parentElement).toContainElement(screen.getByText("1 h ago"));
  });

  it("shows the loading rows inside the card", async () => {
    stubApi({ items: [item({ id: "1" })] }, 50);
    renderPage();

    const loading = await screen.findByLabelText("Loading notifications");
    expect(screen.getByRole("region", { name: "Notifications list" })).toContainElement(loading);
    expect(loading).toHaveAttribute("aria-busy", "true");
  });

  it("puts Load more inside the card", async () => {
    stubApi({ pageSize: 1, items: [item({ id: "1" }), item({ id: "2" })] });
    renderPage();
    await screen.findByText("Title 1");

    expect(
      within(screen.getByRole("region", { name: "Notifications list" })).getByRole("button", {
        name: "Load more",
      }),
    ).toBeVisible();
  });

  it("says when the list cannot be loaded, as an error alert", async () => {
    stubApi({ items: [], listFails: true });
    renderPage();

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveAttribute("data-tone", "error");
    expect(alert).toHaveTextContent("Could not load notifications.");
  });

  it("keeps the repeat count of a notification beside its time", async () => {
    stubApi({ items: [item({ id: "o", occurrences: 4 })] });
    renderPage();
    await screen.findByText("Title o");

    expect(within(entry("Title o")).getByText("4 times")).toBeVisible();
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

  it.each<[LinkScreen, string]>([
    ["withdrawal_plan", "Open withdrawal plan"],
    ["symbol", "Open symbol"],
    ["symbols", "Open symbols"],
    ["wallet", "Open wallet"],
    ["import", "Open import"],
    ["settings", "Open settings"],
    ["market_data_settings", "Open market data settings"],
  ])("labels a %s link %s", (screenName, label) => {
    expect(notificationLinkLabel({ screen: screenName, id: "x" })).toBe(label);
  });

  it("labels an unknown screen's link plainly", () => {
    expect(notificationLinkLabel({ screen: "nope" as LinkScreen, id: null })).toBe("Open");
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
