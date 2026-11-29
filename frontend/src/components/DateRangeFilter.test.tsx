import { fireEvent, render, screen } from "@testing-library/react";
import { vi } from "vitest";
import { DateRangeFilter } from "./DateRangeFilter";

const button = () => screen.getByRole("button", { name: "Filter by date range" });

describe("DateRangeFilter", () => {
  it("reads All dates when no range is set", () => {
    render(<DateRangeFilter onChange={() => {}} />);

    expect(button()).toHaveTextContent("All dates");
    expect(button()).toHaveAttribute("aria-expanded", "false");
  });

  it("shows a set range as two dates", () => {
    render(<DateRangeFilter from="2026-09-01" to="2026-11-21" onChange={() => {}} />);

    expect(button()).toHaveTextContent("1 sep 2026 – 21 nov 2026");
    expect(button()).toHaveAccessibleDescription("1 sep 2026 – 21 nov 2026");
  });

  it("shows an open-ended range by its one end", () => {
    const { rerender } = render(<DateRangeFilter from="2026-09-01" onChange={() => {}} />);
    expect(button()).toHaveTextContent("From 1 sep 2026");

    rerender(<DateRangeFilter to="2026-11-21" onChange={() => {}} />);
    expect(button()).toHaveTextContent("Until 21 nov 2026");
  });

  it("opens a From and To pair and reports each change", () => {
    const onChange = vi.fn();
    render(<DateRangeFilter from="2026-09-01" onChange={onChange} />);

    fireEvent.click(button());
    expect(button()).toHaveAttribute("aria-expanded", "true");
    fireEvent.change(screen.getByLabelText("To"), { target: { value: "2026-11-21" } });

    expect(onChange).toHaveBeenCalledWith({ from: "2026-09-01", to: "2026-11-21" });
    expect(screen.getByLabelText("From")).toHaveValue("2026-09-01");
  });

  it("clears an end when its date is emptied", () => {
    const onChange = vi.fn();
    render(<DateRangeFilter from="2026-09-01" to="2026-11-21" onChange={onChange} />);

    fireEvent.click(button());
    fireEvent.change(screen.getByLabelText("From"), { target: { value: "" } });

    expect(onChange).toHaveBeenCalledWith({ from: undefined, to: "2026-11-21" });
  });

  it("closes on Escape and gives focus back to the button", () => {
    render(<DateRangeFilter onChange={() => {}} />);

    fireEvent.click(button());
    fireEvent.keyDown(screen.getByLabelText("From"), { key: "Escape" });

    expect(screen.queryByLabelText("From")).toBeNull();
    expect(button()).toHaveFocus();
  });

  it("closes on a click outside it", () => {
    render(
      <>
        <DateRangeFilter onChange={() => {}} />
        <p>Elsewhere</p>
      </>,
    );

    fireEvent.click(button());
    fireEvent.pointerDown(screen.getByText("Elsewhere"));

    expect(screen.queryByLabelText("From")).toBeNull();
  });
});
