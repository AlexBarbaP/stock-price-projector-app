import { render, screen } from "@testing-library/react";
import { ValuationLabelBadge } from "./ValuationLabelBadge";

describe("ValuationLabelBadge", () => {
  it.each([
    ["overpriced", "Overpriced", "text-valuation-overpriced-text"],
    ["on_price", "On price", "text-valuation-on-price-text"],
    ["underpriced", "Underpriced", "text-valuation-underpriced-text"],
  ] as const)("shows %s with its text and its D00 colour token", (label, text, colour) => {
    render(<ValuationLabelBadge label={label} />);
    const badge = screen.getByText(text);
    expect(badge).toHaveAttribute("data-label", label);
    expect(badge).toHaveClass(colour);
  });
});
