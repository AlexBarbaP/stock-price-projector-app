import { render, screen } from "@testing-library/react";
import { DataAgeBadge } from "./DataAgeBadge";

describe("DataAgeBadge", () => {
  it("shows the as-of date and the age of a fresh price", () => {
    render(<DataAgeBadge asOf="2026-11-24T12:00:00Z" dataAge={7200} stale={false} />);

    const badge = screen.getByRole("status");
    expect(badge).toHaveTextContent("24 Nov");
    expect(badge).toHaveTextContent("2 h old");
    expect(badge).toHaveAttribute("data-stale", "false");
    expect(badge).not.toHaveTextContent(/stale/i);
  });

  it.each([
    [30, "just now"],
    [300, "5 min old"],
    [86_400 * 3, "3 d old"],
  ])("words an age of %s seconds as %s", (seconds, text) => {
    render(<DataAgeBadge asOf="2026-11-20T12:00:00Z" dataAge={seconds} stale={false} />);

    expect(screen.getByRole("status")).toHaveTextContent(text);
  });

  it("warns when the data is stale", () => {
    render(<DataAgeBadge asOf="2026-11-20T12:00:00Z" dataAge={345_600} stale />);

    const badge = screen.getByRole("status");
    expect(badge).toHaveAttribute("data-stale", "true");
    expect(badge).toHaveTextContent("Stale");
    expect(badge).toHaveTextContent("20 Nov");
    expect(badge.className).toMatch(/amber/);
  });

  it("says there is no price yet when the price is missing", () => {
    render(<DataAgeBadge asOf={null} dataAge={null} stale={false} />);

    expect(screen.getByRole("status")).toHaveTextContent("No price yet");
  });
});
