import { useEffect, useRef, type KeyboardEvent, type RefObject } from "react";

const FOCUSABLE = "input:not(:disabled), select:not(:disabled), button:not(:disabled)";

/** Escape closes; Tab wraps at the ends so focus never leaves the container. */
function trapKeys(container: HTMLElement, event: KeyboardEvent, onClose: () => void) {
  if (event.key === "Escape") return onClose();
  if (event.key !== "Tab") return;
  const items = Array.from(container.querySelectorAll<HTMLElement>(FOCUSABLE));
  const [first, last] = [items[0], items[items.length - 1]];
  if (!first || !last) return;
  const edge = event.shiftKey ? first : last;
  if (document.activeElement === edge || !container.contains(document.activeElement)) {
    event.preventDefault();
    (event.shiftKey ? last : first).focus();
  }
}

/**
 * For a modal dialog or sheet: focus enters on open (the first enabled field), Tab wraps at the
 * ends, Escape calls `onClose`, and focus goes back to the opener when it unmounts. Put `ref` on
 * the dialog element and `onKeyDown` beside it.
 */
export function useFocusTrap(onClose: () => void): {
  ref: RefObject<HTMLDivElement | null>;
  onKeyDown: (event: KeyboardEvent) => void;
} {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const opener = document.activeElement;
    ref.current?.querySelector<HTMLElement>(FOCUSABLE)?.focus();
    return () => {
      if (opener instanceof HTMLElement && opener.isConnected) opener.focus();
    };
  }, []);
  return {
    ref,
    onKeyDown: (event) => ref.current && trapKeys(ref.current, event, onClose),
  };
}
