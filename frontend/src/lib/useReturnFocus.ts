import { useRef } from "react";

type AutoFocusHandler = (event: Event) => void;

/**
 * Focus goes back to whatever opened a Radix dialog, also when it was opened without a Radix
 * Trigger (a row's bin button, a page's Add button). The element focused when the content opens is
 * remembered and focused again when it closes; the caller's own handlers run first.
 */
export function useReturnFocus(own: {
  onOpenAutoFocus?: AutoFocusHandler;
  onCloseAutoFocus?: AutoFocusHandler;
}) {
  const opener = useRef<HTMLElement | null>(null);
  return {
    onOpenAutoFocus: (event: Event) => {
      const active = document.activeElement;
      opener.current = active instanceof HTMLElement && active !== document.body ? active : null;
      own.onOpenAutoFocus?.(event);
    },
    onCloseAutoFocus: (event: Event) => {
      own.onCloseAutoFocus?.(event);
      if (event.defaultPrevented || !opener.current?.isConnected) return;
      event.preventDefault();
      opener.current.focus();
    },
  };
}
