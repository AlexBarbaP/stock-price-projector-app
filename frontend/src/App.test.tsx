import { render, screen } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "./App";

// The account exists and the session is live, so "/" shows the status page.
function stubStatusEndpoint(respond: () => Response | Promise<Response>) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const url = input instanceof Request ? input.url : String(input);
    const path = new URL(url, "http://localhost").pathname;
    if (path === "/api/v1/auth/registration") return json({ open: false });
    if (path === "/api/v1/auth/session") return json({ identifier: "owner@example.com" });
    if (path === "/api/v1/notifications/unread-count") return json({ count: 0 });
    if (path === "/api/v1/notifications") return json({ items: [], next_cursor: null });
    expect(path).toBe("/api/v1/system/status");
    return respond();
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });

describe("shell page", () => {
  it("shows the app name and a loading state first", async () => {
    stubStatusEndpoint(() => new Promise<Response>(() => {}));
    render(<App />);
    expect(await screen.findByRole("heading", { name: "Dashboard" })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Checking backend");
  });

  it("shows Backend ready when the database is ready", async () => {
    stubStatusEndpoint(() => json({ status: "ok", database: "ready" }));
    render(<App />);
    expect(await screen.findByText("Backend ready")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Backend ready");
  });

  it("shows Database unavailable when the backend reports it", async () => {
    stubStatusEndpoint(() => json({ status: "ok", database: "unavailable" }));
    render(<App />);
    expect(await screen.findByText("Database unavailable")).toBeInTheDocument();
  });

  it("shows an error when the backend cannot be reached", async () => {
    stubStatusEndpoint(() => json({ title: "boom" }, 500));
    render(<App />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Backend unreachable");
  });
});
