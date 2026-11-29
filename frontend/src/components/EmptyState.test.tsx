import { render, screen } from "@testing-library/react";
import { Wallet } from "lucide-react";
import { Button } from "@/components/ui/button";
import { EmptyState } from "./EmptyState";

describe("EmptyState", () => {
  it("renders a muted sentence with no heading when it has no title", () => {
    render(<EmptyState compact description="Nothing matches." />);

    expect(screen.getByText("Nothing matches.")).toHaveClass("text-muted-foreground");
    expect(screen.queryByRole("heading")).toBeNull();
  });

  it("says what is missing, why, and offers the next step", () => {
    render(
      <EmptyState
        icon={Wallet}
        title="No transactions yet"
        description="Import a broker export or add a transaction to see your holdings."
        actions={
          <>
            <Button>Import CSV</Button>
            <Button variant="outline">Add transaction</Button>
          </>
        }
      />,
    );

    expect(screen.getByRole("heading", { level: 2, name: "No transactions yet" })).toHaveClass(
      "text-section-title",
    );
    expect(
      screen.getByText("Import a broker export or add a transaction to see your holdings."),
    ).toHaveClass("text-muted-foreground");
    expect(screen.getByRole("button", { name: "Import CSV" })).toBeVisible();
    expect(screen.getByRole("button", { name: "Add transaction" })).toBeVisible();
  });

  it("shows the icon in a muted 40px tile, hidden from screen readers", () => {
    const { container } = render(<EmptyState icon={Wallet} title="No notifications" />);

    const tile = container.querySelector("[data-slot='empty-icon']");
    expect(tile).toHaveClass("size-10", "bg-muted");
    expect(tile).toHaveAttribute("aria-hidden", "true");
  });

  it("has a compact form with no icon tile for a filtered table", () => {
    const { container } = render(
      <EmptyState
        compact
        icon={Wallet}
        title="No transactions match these filters"
        actions={<Button variant="outline">Clear filters</Button>}
      />,
    );

    expect(container.querySelector("[data-slot='empty-icon']")).toBeNull();
    expect(container.firstElementChild).toHaveAttribute("data-compact", "true");
    expect(screen.getByRole("button", { name: "Clear filters" })).toBeVisible();
  });

  it("takes a heading level to fit the page outline", () => {
    render(<EmptyState title="No sales recorded yet in 2026" headingLevel={3} />);

    expect(screen.getByRole("heading", { level: 3 })).toHaveTextContent(
      "No sales recorded yet in 2026",
    );
  });

  it("shows the icon tile in the success tones when the state reports a success", () => {
    const { container } = render(<EmptyState icon={Wallet} tone="success" title="Done" />);

    expect(container.querySelector('[data-slot="empty-icon"]')).toHaveClass(
      "bg-status-success-subtle",
      "text-status-success-text",
    );
  });

  it("puts a small note under the actions", () => {
    render(
      <EmptyState
        title="Set a target"
        actions={<Button>Set yearly target</Button>}
        note="Opens Settings. You can change it any time."
      />,
    );

    const note = screen.getByText("Opens Settings. You can change it any time.");
    expect(note).toHaveClass("text-small", "text-muted-foreground");
    const button = screen.getByRole("button", { name: "Set yearly target" });
    expect(button.compareDocumentPosition(note) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });
});
