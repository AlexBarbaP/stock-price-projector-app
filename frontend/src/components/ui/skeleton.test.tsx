import { render, screen } from "@testing-library/react";
import { Skeleton } from "./skeleton";

describe("Skeleton", () => {
  it("is hidden from screen readers (the loading region carries aria-busy)", () => {
    render(
      <div aria-busy="true" data-testid="region">
        <Skeleton data-testid="block" className="h-9 w-40" />
      </div>,
    );

    expect(screen.getByTestId("block")).toHaveAttribute("aria-hidden", "true");
  });

  it("fills with the skeleton token on the small radius and pulses only without reduced motion", () => {
    render(<Skeleton data-testid="block" />);

    expect(screen.getByTestId("block")).toHaveClass(
      "bg-skeleton",
      "rounded-sm",
      "animate-skeleton",
      "motion-reduce:animate-none",
    );
  });
});
