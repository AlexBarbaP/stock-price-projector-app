import { fireEvent, render, screen } from "@testing-library/react";
import { LoadMoreButton } from "./LoadMoreButton";

describe("LoadMoreButton", () => {
  it("loads the next page", () => {
    const onClick = vi.fn();
    render(<LoadMoreButton onClick={onClick} loading={false} />);

    fireEvent.click(screen.getByRole("button", { name: "Load more" }));

    expect(onClick).toHaveBeenCalledOnce();
  });

  it("keeps its place and says it is loading while the page comes in", () => {
    const onClick = vi.fn();
    render(<LoadMoreButton onClick={onClick} loading />);

    const button = screen.getByRole("button", { name: "Loading…" });
    expect(button).toBeDisabled();
    fireEvent.click(button);
    expect(onClick).not.toHaveBeenCalled();
  });

  it("is an outline button", () => {
    render(<LoadMoreButton onClick={() => {}} loading={false} />);

    expect(screen.getByRole("button", { name: "Load more" })).toHaveAttribute(
      "data-variant",
      "outline",
    );
  });
});
