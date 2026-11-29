import { fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "./select";

function ModelPicker({ onChange = () => {} }: { onChange?: (value: string) => void }) {
  const [value, setValue] = useState("trend_channel");
  return (
    <Select
      value={value}
      onValueChange={(next) => {
        setValue(next);
        onChange(next);
      }}
    >
      <SelectTrigger aria-label="Default model">
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        <SelectItem value="trend_channel">Log-linear trend channel</SelectItem>
        <SelectItem value="monte_carlo">Monte Carlo GBM</SelectItem>
        <SelectItem value="record_high">Record high / drawdown</SelectItem>
      </SelectContent>
    </Select>
  );
}

describe("Select", () => {
  it("shows the chosen option on an input-styled trigger", () => {
    render(<ModelPicker />);

    const trigger = screen.getByRole("combobox", { name: "Default model" });
    expect(trigger).toHaveTextContent("Log-linear trend channel");
    expect(trigger).toHaveClass("border-input", "h-control-height");
  });

  it("opens from the keyboard, lists the options and marks the chosen one", () => {
    render(<ModelPicker />);

    fireEvent.keyDown(screen.getByRole("combobox", { name: "Default model" }), { key: "Enter" });

    const listbox = screen.getByRole("listbox");
    expect(listbox).toBeVisible();
    expect(screen.getAllByRole("option").map((o) => o.textContent)).toEqual([
      "Log-linear trend channel",
      "Monte Carlo GBM",
      "Record high / drawdown",
    ]);
    expect(screen.getByRole("option", { name: "Log-linear trend channel" })).toHaveAttribute(
      "data-state",
      "checked",
    );
    expect(screen.getByRole("option", { name: "Monte Carlo GBM" })).toHaveAttribute(
      "data-state",
      "unchecked",
    );
  });

  it("picks an option and closes", () => {
    const onChange = vi.fn();
    render(<ModelPicker onChange={onChange} />);

    fireEvent.keyDown(screen.getByRole("combobox", { name: "Default model" }), { key: "Enter" });
    fireEvent.click(screen.getByRole("option", { name: "Monte Carlo GBM" }));

    expect(onChange).toHaveBeenCalledWith("monte_carlo");
    expect(screen.queryByRole("listbox")).toBeNull();
    expect(screen.getByRole("combobox", { name: "Default model" })).toHaveTextContent(
      "Monte Carlo GBM",
    );
  });

  it("closes on Escape without changing the value", () => {
    const onChange = vi.fn();
    render(<ModelPicker onChange={onChange} />);

    fireEvent.keyDown(screen.getByRole("combobox", { name: "Default model" }), { key: "Enter" });
    fireEvent.keyDown(screen.getByRole("listbox"), { key: "Escape" });

    expect(screen.queryByRole("listbox")).toBeNull();
    expect(onChange).not.toHaveBeenCalled();
  });

  it("draws one down chevron by default and the up-down pair when asked", () => {
    const { container, rerender } = render(
      <Select value="a">
        <SelectTrigger aria-label="One">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value="a">A</SelectItem>
        </SelectContent>
      </Select>,
    );
    expect(container.querySelector("svg.lucide-chevron-down")).not.toBeNull();
    expect(container.querySelector("svg.lucide-chevrons-up-down")).toBeNull();

    rerender(
      <Select value="a">
        <SelectTrigger aria-label="One" icon="chevrons">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value="a">A</SelectItem>
        </SelectContent>
      </Select>,
    );
    expect(container.querySelector("svg.lucide-chevrons-up-down")).not.toBeNull();
    expect(container.querySelector("svg.lucide-chevron-down")).toBeNull();
  });
});
