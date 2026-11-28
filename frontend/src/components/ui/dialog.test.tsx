import { fireEvent, render, screen } from "@testing-library/react";
import { Button } from "./button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogTitle,
  DialogTrigger,
} from "./dialog";

function RenameDialog() {
  return (
    <Dialog>
      <DialogTrigger asChild>
        <Button>Rename</Button>
      </DialogTrigger>
      <DialogContent>
        <DialogTitle>Rename this symbol?</DialogTitle>
        <DialogDescription>The new name shows on every screen.</DialogDescription>
        <DialogFooter>
          <Button>Save</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

describe("Dialog", () => {
  it("opens a modal dialog named by its title and described by its description", () => {
    render(<RenameDialog />);

    fireEvent.click(screen.getByRole("button", { name: "Rename" }));

    const dialog = screen.getByRole("dialog", { name: "Rename this symbol?" });
    expect(dialog).toHaveAccessibleDescription("The new name shows on every screen.");
    expect(dialog).toHaveClass("rounded-xl", "shadow-lg");
  });

  it("closes on Escape", () => {
    render(<RenameDialog />);
    fireEvent.click(screen.getByRole("button", { name: "Rename" }));

    fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });

    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("closes with its close button", () => {
    render(<RenameDialog />);
    fireEvent.click(screen.getByRole("button", { name: "Rename" }));

    fireEvent.click(screen.getByRole("button", { name: "Close" }));

    expect(screen.queryByRole("dialog")).toBeNull();
  });
});
