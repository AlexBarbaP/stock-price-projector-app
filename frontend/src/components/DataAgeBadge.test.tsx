import { render, screen } from "@testing-library/react";
import { DataAgeBadge } from "./DataAgeBadge";

describe("DataAgeBadge", () => {
  it("shows the as-of date and the age of a fresh price", () => {
    render(<DataAgeBadge live asOf="2026-11-24T12:00:00Z" dataAge={7200} stale={false} />);

    const badge = screen.getByRole("status");
    expect(badge).toHaveTextContent("Prices as of 24 nov 2026, 13:00");
    expect(badge).toHaveTextContent("2 h old");
    expect(badge).toHaveAttribute("data-stale", "false");
    expect(badge).not.toHaveTextContent(/stale/i);
  });

  it.each([
    [30, "just now"],
    [300, "5 min old"],
    [86_400 * 3, "3 d old"],
  ])("words an age of %s seconds as %s", (seconds, text) => {
    render(<DataAgeBadge live asOf="2026-11-20T12:00:00Z" dataAge={seconds} stale={false} />);

    expect(screen.getByRole("status")).toHaveTextContent(text);
  });

  it("warns when the data is stale", () => {
    render(<DataAgeBadge live asOf="2026-11-20T12:00:00Z" dataAge={345_600} stale />);

    const badge = screen.getByRole("status");
    expect(badge).toHaveAttribute("data-stale", "true");
    expect(badge).toHaveTextContent("Stale");
    expect(badge).toHaveTextContent("20 nov 2026, 13:00");
    expect(badge.className).toMatch(/amber/);
  });

  it("shows the time in Europe/Amsterdam, so a late UTC time is the next local day", () => {
    render(<DataAgeBadge live asOf="2026-11-24T23:30:00Z" dataAge={60} stale={false} />);

    expect(screen.getByRole("status")).toHaveTextContent("25 nov 2026, 00:30");
  });

  it("says there is no price yet when the price is missing", () => {
    render(<DataAgeBadge live asOf={null} dataAge={null} stale={false} />);

    expect(screen.getByRole("status")).toHaveTextContent("No price yet");
  });
});

describe("DataAgeBadge live region", () => {
  it("is not a live region by default", () => {
    render(<DataAgeBadge asOf="2026-11-24T12:00:00Z" dataAge={60} stale={false} />);

    expect(screen.queryByRole("status")).toBeNull();
    expect(screen.getByText(/Prices as of/)).toBeVisible();
  });

  it("is a status region when live", () => {
    render(<DataAgeBadge asOf="2026-11-24T12:00:00Z" dataAge={60} stale={false} live />);

    expect(screen.getByRole("status")).toHaveTextContent("Prices as of");
  });

  it("is not a live region by default when there is no price", () => {
    render(<DataAgeBadge asOf={null} dataAge={null} stale={false} />);

    expect(screen.queryByRole("status")).toBeNull();
    expect(screen.getByText("No price yet")).toBeVisible();
  });
});
