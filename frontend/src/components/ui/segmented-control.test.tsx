import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { useState } from "react";
import { SegmentedControl } from "./segmented-control";

const PERIODS = [
  { value: "6M", label: "6M" },
  { value: "1Y", label: "1Y" },
  { value: "3Y", label: "3Y" },
  { value: "MAX", label: "Max" },
];

function Periods({ onChange = () => {} }: { onChange?: (value: string) => void }) {
  const [value, setValue] = useState("1Y");
  return (
    <SegmentedControl
      aria-label="Analysis period"
      options={PERIODS}
      value={value}
      suggested="3Y"
      onValueChange={(next) => {
        setValue(next);
        onChange(next);
      }}
    />
  );
}

describe("SegmentedControl", () => {
  it("is a named radio group with exactly one selected segment", () => {
    render(<Periods />);

    expect(screen.getByRole("radiogroup", { name: "Analysis period" })).toBeVisible();
    const pressed = screen
      .getAllByRole("radio")
      .filter((segment) => segment.getAttribute("aria-checked") === "true");
    expect(pressed.map((s) => s.textContent)).toEqual(["1Y"]);
  });

  it("selects another segment on click", () => {
    const onChange = vi.fn();
    render(<Periods onChange={onChange} />);

    fireEvent.click(screen.getByRole("radio", { name: "Max" }));

    expect(onChange).toHaveBeenCalledWith("MAX");
    expect(screen.getByRole("radio", { name: "Max" })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByRole("radio", { name: "1Y" })).toHaveAttribute("aria-checked", "false");
  });

  it("never deselects: clicking the selected segment keeps it selected", () => {
    const onChange = vi.fn();
    render(<Periods onChange={onChange} />);

    fireEvent.click(screen.getByRole("radio", { name: "1Y" }));

    expect(onChange).not.toHaveBeenCalled();
    expect(screen.getByRole("radio", { name: "1Y" })).toHaveAttribute("aria-checked", "true");
  });

  it("moves focus between segments with the arrow keys (one tab stop)", async () => {
    render(<Periods />);

    const selected = screen.getByRole("radio", { name: "1Y" });
    selected.focus();
    fireEvent.keyDown(selected, { key: "ArrowRight" });

    await waitFor(() => expect(screen.getByRole("radio", { name: "3Y" })).toHaveFocus());
  });

  it("keeps the suggested dot on the suggestion, also when another segment is picked", () => {
    render(<Periods />);

    expect(screen.getByRole("radio", { name: "3Y" })).toHaveAttribute("data-suggested", "true");
    expect(screen.getByRole("radio", { name: "3Y" })).toHaveAccessibleDescription("Suggested");
    expect(screen.getByRole("radio", { name: "1Y" })).not.toHaveAttribute("data-suggested");
  });

  it("calls onPress on every press, also on the selected segment, beside onValueChange", () => {
    const onPress = vi.fn();
    const onValueChange = vi.fn();
    render(
      <SegmentedControl
        aria-label="Period"
        options={PERIODS}
        value="1Y"
        onValueChange={onValueChange}
        onPress={onPress}
      />,
    );

    fireEvent.click(screen.getByRole("radio", { name: "1Y" }));
    expect(onPress).toHaveBeenLastCalledWith("1Y");
    expect(onValueChange).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("radio", { name: "Max" }));
    expect(onPress).toHaveBeenLastCalledWith("MAX");
    expect(onValueChange).toHaveBeenCalledWith("MAX");
    expect(onPress).toHaveBeenCalledTimes(2);
  });
});
