import { useId, useRef, useState, type ReactNode } from "react";

/**
 * A small info tooltip a keyboard or touch user can open: focus or hover shows it, a click or
 * tap pins it open or closed again, Escape and leaving the button close it (D08, D00).
 */
export function InfoTip({
  text,
  label,
  className = "",
  children,
}: {
  text: string;
  /** Accessible name of the button; omit to name it by its content. */
  label?: string;
  className?: string;
  children: ReactNode;
}) {
  const id = useId();
  const [open, setOpen] = useState(false);
  const [hover, setHover] = useState(false);
  const pointer = useRef(false);
  return (
    <span className="relative inline-block">
      <button
        type="button"
        aria-label={label}
        aria-describedby={open || hover ? id : undefined}
        aria-expanded={open}
        className={`cursor-help rounded-sm focus-visible:outline focus-visible:outline-2 ${className}`}
        onPointerDown={() => {
          pointer.current = true;
        }}
        onFocus={() => {
          if (!pointer.current) setOpen(true);
        }}
        onBlur={() => {
          pointer.current = false;
          setOpen(false);
        }}
        onClick={() => {
          pointer.current = false;
          setOpen((was) => !was);
        }}
        onKeyDown={(e) => {
          if (e.key === "Escape") {
            setOpen(false);
            setHover(false);
          }
        }}
        onMouseEnter={() => setHover(true)}
        onMouseLeave={() => setHover(false)}
      >
        {children}
      </button>
      {open || hover ? (
        <span
          id={id}
          role="tooltip"
          className="absolute right-0 top-full z-10 mt-1 w-72 rounded-md border bg-background p-2 text-left text-xs font-normal text-foreground shadow-md"
        >
          {text}
        </span>
      ) : null}
    </span>
  );
}
