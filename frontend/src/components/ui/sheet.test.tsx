import * as React from "react";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { Button } from "./button";
import { Sheet, SheetContent, SheetTrigger } from "./sheet";

function RecordSale({ onOpenChange }: { onOpenChange?: (open: boolean) => void }) {
  return (
    <Sheet onOpenChange={onOpenChange}>
      <SheetTrigger asChild>
        <Button>Record sale</Button>
      </SheetTrigger>
      <SheetContent
        title="Record sale"
        subtitle="December 2026 · VWRL"
        footer={
          <>
            <Button variant="secondary">Cancel</Button>
            <Button>Save sale</Button>
          </>
        }
      >
        <label>
          Shares <input />
        </label>
      </SheetContent>
    </Sheet>
  );
}

describe("Sheet", () => {
  it("opens a side panel named by its title, with its subtitle as the description", () => {
    render(<RecordSale />);

    fireEvent.click(screen.getByRole("button", { name: "Record sale" }));

    const sheet = screen.getByRole("dialog", { name: "Record sale" });
    expect(sheet).toHaveAccessibleDescription("December 2026 · VWRL");
    expect(within(sheet).getByRole("textbox", { name: "Shares" })).toBeVisible();
    expect(sheet).toHaveClass("w-(--sheet-width)");
  });

  it("has a footer with the actions", () => {
    render(<RecordSale />);
    fireEvent.click(screen.getByRole("button", { name: "Record sale" }));

    const sheet = screen.getByRole("dialog", { name: "Record sale" });
    expect(within(sheet).getByRole("button", { name: "Cancel" })).toBeVisible();
    expect(within(sheet).getByRole("button", { name: "Save sale" })).toBeVisible();
  });

  it("closes with the close button in the header", () => {
    const onOpenChange = vi.fn();
    render(<RecordSale onOpenChange={onOpenChange} />);
    fireEvent.click(screen.getByRole("button", { name: "Record sale" }));

    fireEvent.click(screen.getByRole("button", { name: "Close" }));

    expect(screen.queryByRole("dialog")).toBeNull();
    expect(onOpenChange).toHaveBeenLastCalledWith(false);
  });

  it("closes on Escape", () => {
    render(<RecordSale />);
    fireEvent.click(screen.getByRole("button", { name: "Record sale" }));

    fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });

    expect(screen.queryByRole("dialog")).toBeNull();
  });
});

describe("Sheet opened without a trigger", () => {
  function Opener() {
    const [open, setOpen] = React.useState(false);
    return (
      <>
        <Button onClick={() => setOpen(true)}>Add transaction</Button>
        {open && (
          <Sheet open onOpenChange={setOpen}>
            <SheetContent title="Add transaction">
              <input aria-label="Date" />
            </SheetContent>
          </Sheet>
        )}
      </>
    );
  }

  it("gives focus back to the button that opened it", async () => {
    render(<Opener />);
    const opener = screen.getByRole("button", { name: "Add transaction" });
    opener.focus();
    fireEvent.click(opener);
    await screen.findByRole("dialog");

    fireEvent.keyDown(document.activeElement!, { key: "Escape" });

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(opener).toHaveFocus();
  });
});
