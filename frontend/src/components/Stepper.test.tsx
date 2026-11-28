import { fireEvent, render, screen, within } from "@testing-library/react";
import { Stepper, type Step } from "./Stepper";

const steps: Step[] = [
  { label: "Upload", state: "done" },
  { label: "Preview", state: "blocked", count: "2 unreadable" },
  { label: "Match", state: "current" },
  { label: "Duplicates", state: "upcoming" },
  { label: "Confirm", state: "upcoming" },
];

describe("Stepper", () => {
  it("is an ordered list of the steps with their numbers", () => {
    render(<Stepper aria-label="Import steps" steps={steps} />);

    const list = screen.getByRole("list", { name: "Import steps" });
    const items = within(list).getAllByRole("listitem");
    expect(items).toHaveLength(5);
    expect(items[3]).toHaveTextContent(/^4Duplicates$/);
  });

  it("marks the current step for assistive technology", () => {
    render(<Stepper aria-label="Import steps" steps={steps} />);

    const current = screen.getAllByRole("listitem")[2];
    expect(current).toHaveAttribute("aria-current", "step");
    expect(current).toHaveAttribute("data-state", "current");
    expect(screen.getAllByRole("listitem")[3]).not.toHaveAttribute("aria-current");
  });

  it("shows a done step with a check, and says it is done", () => {
    render(<Stepper aria-label="Import steps" steps={steps} />);

    const done = screen.getAllByRole("listitem")[0];
    expect(done).toHaveAttribute("data-state", "done");
    expect(done).toHaveTextContent(/done/i);
    expect(done.querySelector("svg")).not.toBeNull();
  });

  it("shows a blocked step with its count in an error badge", () => {
    render(<Stepper aria-label="Import steps" steps={steps} />);

    const blocked = screen.getAllByRole("listitem")[1];
    expect(blocked).toHaveAttribute("data-state", "blocked");
    expect(within(blocked).getByText("2 unreadable")).toHaveAttribute("data-variant", "error");
  });

  it("lets the owner go back to a done step when the step is clickable", () => {
    const onSelect = vi.fn();
    render(
      <Stepper
        aria-label="Import steps"
        steps={[
          { label: "Upload", state: "done", onSelect },
          { label: "Preview", state: "current" },
        ]}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: /Upload/ }));

    expect(onSelect).toHaveBeenCalledOnce();
    expect(screen.queryByRole("button", { name: /Preview/ })).toBeNull();
  });
});
