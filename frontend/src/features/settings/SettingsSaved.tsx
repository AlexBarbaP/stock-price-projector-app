import { X } from "lucide-react";

/** D02 "Settings saved" toast: announced politely, dismissed by the owner. */
export function SettingsSaved({ open, onClose }: { open: boolean; onClose: () => void }) {
  if (!open) return null;
  return (
    <div
      role="status"
      className="fixed right-6 bottom-6 flex items-center gap-3 rounded-lg border bg-card px-4 py-3 text-sm shadow-md"
    >
      <span>Settings saved</span>
      <button
        type="button"
        aria-label="Dismiss"
        onClick={onClose}
        className="rounded-sm outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        <X className="size-4" aria-hidden="true" />
      </button>
    </div>
  );
}
