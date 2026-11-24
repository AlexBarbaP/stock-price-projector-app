import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { useState } from "react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";
import { SettingsSaved } from "./SettingsSaved";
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

afterEach(() => {
  settingsSections.splice(2);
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

  it("lists a registered section in order and shows it when selected", async () => {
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

describe("SettingsSaved", () => {
  function Harness() {
    const [open, setOpen] = useState(true);
    return <SettingsSaved open={open} onClose={() => setOpen(false)} />;
  }

  it("announces the save and can be dismissed", () => {
    render(<Harness />);

    expect(screen.getByRole("status")).toHaveTextContent("Settings saved");
    fireEvent.click(screen.getByRole("button", { name: "Dismiss" }));
    expect(screen.queryByRole("status")).toBeNull();
  });
});
