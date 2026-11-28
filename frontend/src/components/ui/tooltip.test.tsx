import { fireEvent, render, screen } from "@testing-library/react";
import { InfoTooltip, Tooltip, TooltipContent, TooltipTrigger } from "./tooltip";

describe("Tooltip", () => {
  it("shows its content when the trigger gets keyboard focus, and hides on Escape", async () => {
    render(
      <Tooltip>
        <TooltipTrigger>Prices as of 21 nov, 18:35</TooltipTrigger>
        <TooltipContent>Last quote stored 21 nov 2026, 18:35</TooltipContent>
      </Tooltip>,
    );

    fireEvent.focus(screen.getByRole("button", { name: "Prices as of 21 nov, 18:35" }));

    expect(await screen.findByRole("tooltip")).toHaveTextContent(
      "Last quote stored 21 nov 2026, 18:35",
    );

    fireEvent.keyDown(document.activeElement ?? document.body, { key: "Escape" });
    expect(screen.queryByRole("tooltip")).toBeNull();
  });

  it("is inverted: foreground fill with background text", async () => {
    render(
      <Tooltip open>
        <TooltipTrigger>Hit rate</TooltipTrigger>
        <TooltipContent>Share of past targets reached.</TooltipContent>
      </Tooltip>,
    );

    const body = (await screen.findAllByText("Share of past targets reached."))[0];
    expect(body.closest("[data-slot='tooltip-content']")).toHaveClass(
      "bg-foreground",
      "text-background",
    );
  });
});

describe("InfoTooltip", () => {
  it("is a ghost info-icon button named by its question, with the definition on focus", async () => {
    render(<InfoTooltip label="What is hit rate?">Share of past targets reached.</InfoTooltip>);

    const trigger = screen.getByRole("button", { name: "What is hit rate?" });
    expect(trigger).toHaveAttribute("data-variant", "ghost");
    expect(trigger.querySelector("svg")).toHaveAttribute("aria-hidden", "true");

    fireEvent.focus(trigger);

    expect(await screen.findByRole("tooltip")).toHaveTextContent("Share of past targets reached.");
  });
});
