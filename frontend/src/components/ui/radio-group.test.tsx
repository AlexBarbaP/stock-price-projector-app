import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { RadioCard, RadioGroup, RadioGroupItem } from "./radio-group";

describe("RadioGroup", () => {
  it("is a radio group whose arrow keys move the choice", async () => {
    const onValueChange = vi.fn();
    render(
      <RadioGroup aria-label="Unit" defaultValue="months" onValueChange={onValueChange}>
        <label>
          <RadioGroupItem value="weeks" /> weeks
        </label>
        <label>
          <RadioGroupItem value="months" /> months
        </label>
        <label>
          <RadioGroupItem value="years" /> years
        </label>
      </RadioGroup>,
    );

    expect(screen.getByRole("radiogroup", { name: "Unit" })).toBeVisible();
    const months = screen.getByRole("radio", { name: "months" });
    expect(months).toBeChecked();

    months.focus();
    fireEvent.keyDown(months, { key: "ArrowDown" });

    const years = screen.getByRole("radio", { name: "years" });
    await waitFor(() => expect(years).toHaveFocus());
    await waitFor(() => expect(years).toBeChecked());
    expect(onValueChange).toHaveBeenCalledWith("years");
    expect(months).not.toBeChecked();
  });
});

describe("RadioCard", () => {
  function Sources() {
    return (
      <RadioGroup aria-label="Targets from" defaultValue="default_model">
        <RadioCard
          value="default_model"
          title="Default model"
          description="Targets come from the model you pick."
        />
        <RadioCard
          value="consensus"
          title="Consensus"
          description="Targets are the weighted average of all models."
        />
      </RadioGroup>
    );
  }

  it("is a bordered option card named by its title and described by its explanation", () => {
    render(<Sources />);

    const card = screen.getByRole("radio", { name: "Default model" });
    expect(card).toHaveAccessibleDescription("Targets come from the model you pick.");
    expect(card).toBeChecked();
  });

  it("marks the selected card with the primary border on the target-source fill", () => {
    render(<Sources />);

    fireEvent.click(screen.getByRole("radio", { name: "Consensus" }));

    const consensus = screen.getByRole("radio", { name: "Consensus" });
    expect(consensus).toBeChecked();
    expect(consensus).toHaveClass(
      "data-[state=checked]:border-primary",
      "data-[state=checked]:bg-target-source-subtle",
    );
    expect(screen.getByRole("radio", { name: "Default model" })).not.toBeChecked();
  });
});
