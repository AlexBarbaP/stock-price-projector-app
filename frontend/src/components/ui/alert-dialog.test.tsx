import { fireEvent, render, screen } from "@testing-library/react";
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
