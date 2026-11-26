import { render, screen } from "@testing-library/react";
import { ValuationLabelBadge } from "./ValuationLabelBadge";

describe("ValuationLabelBadge", () => {
  it.each([
    ["overpriced", "Overpriced", "text-label-overpriced"],
    ["on_price", "On price", "text-label-on-price"],
    ["underpriced", "Underpriced", "text-label-underpriced"],
  ] as const)("shows %s with its text and its D00 colour token", (label, text, colour) => {
    render(<ValuationLabelBadge label={label} />);
    const badge = screen.getByText(text);
    expect(badge).toHaveAttribute("data-label", label);
    expect(badge).toHaveClass(colour);
  });
});
