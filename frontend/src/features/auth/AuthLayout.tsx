import type { ComponentProps } from "react";
import { Wordmark } from "@/components/Wordmark";

/**
 * D01 auth layout (login source .ep-auth-card): the wordmark, one 400px card that is the form
 * itself, and the footer line, centred on the page background.
 */
export function AuthLayout({ children, ...form }: ComponentProps<"form">) {
  return (
    <main className="flex min-h-screen items-center justify-center bg-background p-12">
      <div className="flex flex-col items-center gap-5">
        <Wordmark />
        <form
          noValidate
          className="flex w-auth-panel-width max-w-full flex-col gap-5 rounded-xl border border-border bg-card p-8 shadow-sm"
          {...form}
        >
          {children}
        </form>
        <p className="text-small text-muted-foreground">
          Single-user app running on this computer.
        </p>
      </div>
    </main>
  );
}
