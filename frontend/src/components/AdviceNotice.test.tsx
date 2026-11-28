import { render, screen } from "@testing-library/react";
import { AdviceNotice } from "./AdviceNotice";

describe("AdviceNotice", () => {
  it("is a note with the exact F35 sentence", () => {
    render(<AdviceNotice />);

    expect(screen.getByRole("note")).toHaveTextContent(
      "Estimates based on historical prices, not investment advice.",
    );
  });

  it("is a muted box with the info icon by default (block)", () => {
    render(<AdviceNotice />);

    const note = screen.getByRole("note");
    expect(note).toHaveAttribute("data-variant", "block");
    expect(note).toHaveClass("bg-muted", "text-muted-foreground", "text-xs");
    expect(note.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
  });

  it("has an inline variant with no fill for tight card headers", () => {
    render(<AdviceNotice variant="inline" />);

    const note = screen.getByRole("note");
    expect(note).toHaveAttribute("data-variant", "inline");
    expect(note).not.toHaveClass("bg-muted");
  });
});
