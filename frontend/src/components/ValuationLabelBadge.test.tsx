import { render, screen } from "@testing-library/react";
import { ValuationLabelBadge } from "./ValuationLabelBadge";

describe("ValuationLabelBadge", () => {
  it.each([
    [
      "overpriced",
      "Overpriced",
      "bg-valuation-overpriced-subtle",
      "text-valuation-overpriced-text",
    ],
    ["on_price", "On price", "bg-valuation-on-price-subtle", "text-valuation-on-price-text"],
    [
      "underpriced",
      "Underpriced",
      "bg-valuation-underpriced-subtle",
      "text-valuation-underpriced-text",
    ],
  ] as const)("shows %s with its word on its subtle fill", (label, text, fill, colour) => {
    render(<ValuationLabelBadge label={label} />);

    const badge = screen.getByText(text).closest("[data-label]");
    expect(badge).toHaveAttribute("data-label", label);
    expect(badge).toHaveClass(fill, colour);
  });

  it("shows Underpriced in the blue underpriced token, never the loss or destructive red", () => {
    render(<ValuationLabelBadge label="underpriced" />);

    const badge = screen.getByText("Underpriced").closest("[data-label]");
    expect(badge?.className).toMatch(/valuation-underpriced/);
    expect(badge?.className).not.toMatch(/destructive|loss|status-error|amber|red/);
  });

  it.each([
    ["overpriced", "diamond"],
    ["on_price", "dot"],
    ["underpriced", "ring"],
  ] as const)("marks %s with a %s as the second signal", (label, marker) => {
    const { container } = render(<ValuationLabelBadge label={label} />);

    const shape = container.querySelector("[data-marker]");
    expect(shape).toHaveAttribute("data-marker", marker);
    expect(shape).toHaveAttribute("aria-hidden", "true");
  });

  it("shows the score with its sign inside the badge", () => {
    render(<ValuationLabelBadge label="overpriced" score={47} />);

    const badge = screen.getByText("Overpriced").closest("[data-label]");
    expect(badge).toHaveTextContent("Overpriced+47");
    expect(screen.getByText("+47")).toHaveClass("font-normal");
  });

  it("writes a negative score with the true minus sign", () => {
    render(<ValuationLabelBadge label="underpriced" score={-52} />);

    expect(screen.getByText("−52")).toBeVisible();
  });

  it("has a solid variant for the one call-out per screen", () => {
    render(<ValuationLabelBadge label="overpriced" solid />);

    const badge = screen.getByText("Overpriced").closest("[data-label]");
    expect(badge).toHaveAttribute("data-solid", "true");
    expect(badge).toHaveClass("bg-valuation-overpriced", "text-valuation-overpriced-foreground");
  });
});
