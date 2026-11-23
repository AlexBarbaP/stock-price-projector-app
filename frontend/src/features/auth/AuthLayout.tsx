import type { ReactNode } from "react";

/** D00 centered auth layout: a small wordmark above one card. */
export function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-6 bg-muted p-8">
      <p className="text-sm font-semibold tracking-tight text-primary">Stock Price Projector</p>
      <div className="w-full max-w-sm rounded-xl border bg-card p-8 shadow-sm">{children}</div>
    </main>
  );
}
