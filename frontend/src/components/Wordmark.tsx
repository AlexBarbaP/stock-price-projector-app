import { cn } from "@/lib/utils";

/** The app mark: a slanted white "L" on a navy rounded square (also public/favicon.svg). */
function AppMark() {
  return (
    <svg viewBox="0 0 22 22" width="22" height="22" aria-hidden="true" className="shrink-0">
      <rect width="22" height="22" rx="4" fill="var(--sidebar-primary)" />
      <path
        d="M9.06 4 7.15 13H16.15"
        fill="none"
        stroke="var(--sidebar-primary-foreground)"
        strokeWidth="2"
      />
    </svg>
  );
}

/** D00 wordmark (bundle.css .ep-wordmark): the app mark and the name, 15px semibold. */
export function Wordmark({ className }: { className?: string }) {
  return (
    <div
      data-slot="wordmark"
      className={cn(
        "flex items-center gap-2 text-[15px] font-semibold tracking-[-0.01em] text-sidebar-primary",
        className,
      )}
    >
      <AppMark />
      Stock Price Projector
    </div>
  );
}
