import { render, screen } from "@testing-library/react";
import { Wordmark } from "./Wordmark";

describe("Wordmark", () => {
  it("shows the app mark beside the app name", () => {
    const { container } = render(<Wordmark />);
    expect(screen.getByText("Stock Price Projector")).toBeVisible();
    const mark = container.querySelector("svg");
    expect(mark).not.toBeNull();
    expect(mark).toHaveAttribute("aria-hidden", "true");
    expect(mark).toHaveAttribute("viewBox", "0 0 22 22");
  });
});
