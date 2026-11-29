import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";
import { settingsSections } from "./sections";

const json = (body: unknown) =>
  new Response(JSON.stringify(body), { headers: { "content-type": "application/json" } });

function renderAt(path: string) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = input instanceof Request ? input.url : String(input);
      const pathname = new URL(url, "http://localhost").pathname;
      if (pathname === "/api/v1/auth/registration") return json({ open: false });
      return json({ identifier: "owner@example.com" });
    }),
  );
  const router = createAppRouter(createMemoryHistory({ initialEntries: [path] }));
  render(<App router={router} />);
  return router;
}

const REGISTERED = [...settingsSections];
afterEach(() => {
  settingsSections.splice(0, settingsSections.length, ...REGISTERED);
});

describe("Settings", () => {
  it("opens the Account section first", async () => {
    renderAt("/settings");

    expect(await screen.findByRole("heading", { level: 1, name: "Settings" })).toBeVisible();
    const nav = screen.getByRole("navigation", { name: "Settings sections" });
    expect(within(nav).getByRole("link", { name: "Account" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(screen.getByRole("heading", { level: 2, name: "Account" })).toBeVisible();
  });

  it("describes the page and names the Box 3 section as the design does", async () => {
    renderAt("/settings");

    expect(
      await screen.findByText("One section per area. Each section saves on its own."),
    ).toBeVisible();
    const nav = screen.getByRole("navigation", { name: "Settings sections" });
    expect(within(nav).getByRole("link", { name: "Taxation (Box 3)" })).toBeVisible();
  });

  it("lists a registered section in order and shows it when selected", async () => {
    settingsSections.splice(2);
    settingsSections.push({
      id: "valuation",
      title: "Valuation",
      order: 30,
      component: () => <p>valuation body</p>,
    });
    const router = renderAt("/settings");

    const nav = await screen.findByRole("navigation", { name: "Settings sections" });
    expect(
      within(nav)
        .getAllByRole("link")
        .map((link) => link.textContent),
    ).toEqual(["Account", "Market data", "Valuation"]);

    fireEvent.click(within(nav).getByRole("link", { name: "Valuation" }));

    expect(await screen.findByText("valuation body")).toBeVisible();
    expect(router.state.location.search).toEqual({ section: "valuation" });
  });

  it("selects the section named in the query, falling back to the first", async () => {
    settingsSections.splice(2);
    settingsSections.push({
      id: "valuation",
      title: "Valuation",
      order: 30,
      component: () => <p>valuation body</p>,
    });
    renderAt("/settings?section=valuation");
    expect(await screen.findByText("valuation body")).toBeVisible();
  });

  it("falls back to the first section for an unknown id", async () => {
    renderAt("/settings?section=nope");
    expect(await screen.findByRole("heading", { level: 2, name: "Account" })).toBeVisible();
  });
});

describe("Settings without sections", () => {
  it("shows an empty state when no section is registered", async () => {
    const saved = settingsSections.splice(0);
    try {
      renderAt("/settings");

      expect(await screen.findByRole("heading", { level: 1, name: "Settings" })).toBeVisible();
      expect(screen.getByText("No settings yet.")).toBeVisible();
    } finally {
      settingsSections.push(...saved);
    }
  });
});
