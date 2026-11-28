import { render, screen } from "@testing-library/react";
import { DataAgeBadge } from "./DataAgeBadge";

describe("DataAgeBadge", () => {
  it("says when the prices are from, in the design's words", () => {
    render(<DataAgeBadge live asOf="2026-11-21T17:35:00Z" stale={false} />);

    const badge = screen.getByRole("status");
    expect(badge).toHaveTextContent("Prices as of 21 nov, 18:35");
    expect(badge).not.toHaveTextContent(/stale|old/i);
  });

  it("is a muted badge with the clock icon when the prices are fresh", () => {
    render(<DataAgeBadge asOf="2026-11-21T17:35:00Z" stale={false} />);

    const badge = screen.getByText("Prices as of 21 nov, 18:35").closest("[data-stale]");
    expect(badge).toHaveAttribute("data-stale", "false");
    expect(badge).toHaveClass("bg-muted", "text-muted-foreground", "border-border");
    expect(badge?.querySelector("svg")).toHaveAttribute("data-icon", "clock");
  });

  it("warns in the warning tone with the triangle icon when the data is stale", () => {
    render(<DataAgeBadge live asOf="2026-11-20T12:00:00Z" stale />);

    const badge = screen.getByRole("status").querySelector("[data-stale]");
    expect(screen.getByRole("status")).toHaveTextContent("Stale: prices from 20 nov");
    expect(badge).toHaveAttribute("data-stale", "true");
    expect(badge).toHaveClass(
      "bg-status-warning-subtle",
      "text-status-warning-text",
      "border-status-warning-border",
    );
    expect(badge?.querySelector("svg")).toHaveAttribute("data-icon", "alert-triangle");
  });

  it("uses no raw palette colour (the old stale badge used amber classes)", () => {
    render(<DataAgeBadge asOf="2026-11-20T12:00:00Z" stale />);

    const badge = screen.getByText(/Stale/).closest("[data-stale]");
    expect(badge?.className).not.toMatch(/amber|yellow|orange/);
  });

  it("shows the time in Europe/Amsterdam, so a late UTC time is the next local day", () => {
    render(<DataAgeBadge live asOf="2026-11-24T23:30:00Z" stale={false} />);

    expect(screen.getByRole("status")).toHaveTextContent("25 nov, 00:30");
  });

  it("shows the full timestamp in a tooltip when the badge is focused from the keyboard", async () => {
    render(<DataAgeBadge asOf="2026-11-21T17:35:00Z" stale={false} />);

    const badge = screen
      .getByText("Prices as of 21 nov, 18:35")
      .closest<HTMLElement>("[data-stale]")!;
    badge.focus();

    expect(badge).toHaveFocus();
    expect(await screen.findByRole("tooltip")).toHaveTextContent(
      "Last quote stored 21 nov 2026, 18:35",
    );
    expect(badge).not.toHaveAttribute("title");
  });

  it("can drop the tab stop for dense tables and still offers the full timestamp to assistive tech", () => {
    render(<DataAgeBadge asOf="2026-11-21T17:35:00Z" stale={false} focusable={false} />);

    const badge = screen.getByText("Prices as of 21 nov, 18:35").closest("[data-stale]")!;
    expect(badge).not.toHaveAttribute("tabindex");
    expect(badge).toHaveTextContent("Last quote stored 21 nov 2026, 18:35");
  });

  it("says there is no price yet when the price is missing", () => {
    render(<DataAgeBadge live asOf={null} stale={false} />);

    expect(screen.getByRole("status")).toHaveTextContent("No price yet");
  });
});

describe("DataAgeBadge live region", () => {
  it("is not a live region by default", () => {
    render(<DataAgeBadge asOf="2026-11-24T12:00:00Z" stale={false} />);

    expect(screen.queryByRole("status")).toBeNull();
    expect(screen.getByText(/Prices as of/)).toBeVisible();
  });

  it("is a status region when live", () => {
    render(<DataAgeBadge asOf="2026-11-24T12:00:00Z" stale={false} live />);

    expect(screen.getByRole("status")).toHaveTextContent("Prices as of");
  });

  it("is not a live region by default when there is no price", () => {
    render(<DataAgeBadge asOf={null} stale={false} />);

    expect(screen.queryByRole("status")).toBeNull();
    expect(screen.getByText("No price yet")).toBeVisible();
  });
});
