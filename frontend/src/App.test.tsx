import { render, screen } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "./App";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });

describe("shell page", () => {
  it("shows the Dashboard, with no backend status line, for a live session", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = input instanceof Request ? input.url : String(input);
        const path = new URL(url, "http://localhost").pathname;
        if (path === "/api/v1/auth/registration") return json({ open: false });
        if (path === "/api/v1/auth/session") return json({ identifier: "owner@example.com" });
        if (path === "/api/v1/notifications/unread-count") return json({ count: 0 });
        if (path === "/api/v1/notifications") return json({ items: [], next_cursor: null });
        return json({ title: "not stubbed" }, 404);
      }),
    );
    render(<App />);

    expect(await screen.findByRole("heading", { name: "Dashboard", level: 1 })).toBeVisible();
    expect(screen.queryByText(/Backend ready|Checking backend|System status/)).toBeNull();
  });
});
