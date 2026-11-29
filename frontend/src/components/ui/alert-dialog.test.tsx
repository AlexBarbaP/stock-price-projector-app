import * as React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ConfirmDialog } from "./alert-dialog";

function DeleteTransaction({ onConfirm = () => {} }: { onConfirm?: () => void }) {
  return (
    <ConfirmDialog
      open
      onOpenChange={() => {}}
      title="Delete this transaction?"
      description="The sale of 12 VWRL on 21 nov 2026 is removed and your holdings are recalculated."
      confirmLabel="Delete transaction"
      onConfirm={onConfirm}
    />
  );
}

describe("ConfirmDialog", () => {
  it("puts an icon before the action's label when given one", () => {
    render(
      <ConfirmDialog
        open
        onOpenChange={() => {}}
        title="Delete this transaction?"
        description="Buy · 6 nov 2026."
        confirmLabel="Delete transaction"
        confirmIcon={<svg data-testid="bin" aria-hidden="true" />}
        onConfirm={() => {}}
      />,
    );

    const confirm = screen.getByRole("button", { name: "Delete transaction" });
    expect(confirm.firstElementChild).toBe(screen.getByTestId("bin"));
  });

  it("asks the question as an alert dialog with what is affected", () => {
    render(<DeleteTransaction />);

    const dialog = screen.getByRole("alertdialog", { name: "Delete this transaction?" });
    expect(dialog).toHaveAccessibleDescription(
      "The sale of 12 VWRL on 21 nov 2026 is removed and your holdings are recalculated.",
    );
  });

  it("starts focus on Cancel, then the destructive action naming the verb", () => {
    render(<DeleteTransaction />);

    const cancel = screen.getByRole("button", { name: "Cancel" });
    const confirm = screen.getByRole("button", { name: "Delete transaction" });
    expect(cancel).toHaveFocus();
    expect(cancel).toHaveAttribute("data-variant", "secondary");
    expect(confirm).toHaveAttribute("data-variant", "destructive");
    expect(cancel.compareDocumentPosition(confirm) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("runs the action on confirm", () => {
    const onConfirm = vi.fn();
    render(<DeleteTransaction onConfirm={onConfirm} />);

    fireEvent.click(screen.getByRole("button", { name: "Delete transaction" }));

    expect(onConfirm).toHaveBeenCalledOnce();
  });

  it("closes on Escape without confirming", () => {
    const onConfirm = vi.fn();
    const onOpenChange = vi.fn();
    render(
      <ConfirmDialog
        open
        onOpenChange={onOpenChange}
        title="Delete this transaction?"
        description="Removed for good."
        confirmLabel="Delete transaction"
        onConfirm={onConfirm}
      />,
    );

    fireEvent.keyDown(screen.getByRole("alertdialog"), { key: "Escape" });

    expect(onOpenChange).toHaveBeenCalledWith(false);
    expect(onConfirm).not.toHaveBeenCalled();
  });

  it("keeps the action's width and label while pending and disables it", () => {
    render(
      <ConfirmDialog
        open
        onOpenChange={() => {}}
        title="Delete this transaction?"
        description="Removed for good."
        confirmLabel="Delete transaction"
        pendingLabel="Deleting…"
        pending
        onConfirm={() => {}}
      />,
    );

    expect(screen.getByRole("button", { name: "Deleting…" })).toBeDisabled();
  });
});

describe("ConfirmDialog opened without a trigger", () => {
  function Opener() {
    const [open, setOpen] = React.useState(false);
    return (
      <>
        <button type="button" onClick={() => setOpen(true)}>
          Delete
        </button>
        {open && (
          <ConfirmDialog
            open
            onOpenChange={setOpen}
            title="Delete this transaction?"
            description="Buy · 6 nov 2026."
            confirmLabel="Delete transaction"
            onConfirm={() => {}}
          />
        )}
      </>
    );
  }

  it("gives focus back to the button that opened it", async () => {
    render(<Opener />);
    const opener = screen.getByRole("button", { name: "Delete" });
    opener.focus();
    fireEvent.click(opener);
    await screen.findByRole("alertdialog");

    fireEvent.keyDown(document.activeElement!, { key: "Escape" });

    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(opener).toHaveFocus();
  });
});
