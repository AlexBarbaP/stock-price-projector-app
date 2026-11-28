import { Check, X } from "lucide-react";
import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

export type StepState = "upcoming" | "current" | "done" | "blocked";

export type Step = {
  label: string;
  state: StepState;
  /** A blocked step's short reason with its count, from the API: "2 unreadable". */
  count?: ReactNode;
  /** Makes a done step a button that goes back to it. */
  onSelect?: () => void;
};

/** The number circle (bundle.css .ep-steps .n) per state. */
const CIRCLE: Record<StepState, string> = {
  upcoming: "border border-input bg-card",
  current: "border-2 border-primary bg-card text-primary",
  done: "border border-primary bg-primary text-primary-foreground",
  blocked: "border border-status-error bg-status-error-subtle text-status-error-text",
};

const STATE_WORDS: Partial<Record<StepState, string>> = { done: "done", blocked: "blocked" };

/**
 * D00 Stepper (bundle.css .ep-steps): an ordered list of steps, upcoming, current (2px primary
 * ring, semibold, aria-current="step"), done (filled with a check; clickable to go back) or blocked
 * (error tones with an x and a reason badge). The connector turns primary after a done step.
 */
export function Stepper({
  steps,
  className,
  ...aria
}: {
  steps: Step[];
  className?: string;
  "aria-label"?: string;
}) {
  return (
    <ol className={cn("flex", className)} {...aria}>
      {steps.map((step, index) => {
        const last = index === steps.length - 1;
        const words = STATE_WORDS[step.state];
        const icon = step.state === "done" || step.state === "blocked";
        const content = (
          <>
            <span
              aria-hidden={icon ? "true" : undefined}
              className={cn(
                "tnum grid size-6 shrink-0 place-items-center rounded-full text-xs",
                CIRCLE[step.state],
              )}
            >
              {step.state === "done" && <Check className="size-3.5" />}
              {step.state === "blocked" && <X className="size-3.5" />}
              {step.state !== "done" && step.state !== "blocked" && index + 1}
            </span>
            {icon && <span className="sr-only">{index + 1}</span>}
            <span>{step.label}</span>
            {words && <span className="sr-only">({words})</span>}
          </>
        );
        return (
          <li
            key={step.label}
            data-state={step.state}
            aria-current={step.state === "current" ? "step" : undefined}
            className={cn(
              "flex items-center gap-2 text-[13px] font-medium text-muted-foreground",
              !last && "flex-1",
              (step.state === "done" || step.state === "current") && "text-foreground",
              step.state === "current" && "font-semibold",
            )}
          >
            {step.state === "done" && step.onSelect ? (
              <button
                type="button"
                onClick={step.onSelect}
                className="flex items-center gap-2 rounded-sm hover:underline"
              >
                {content}
              </button>
            ) : (
              content
            )}
            {step.state === "blocked" && step.count && <Badge variant="error">{step.count}</Badge>}
            {!last && (
              <span
                aria-hidden="true"
                className={cn(
                  "mx-3 h-px flex-1",
                  step.state === "done" ? "bg-primary" : "bg-border",
                )}
              />
            )}
          </li>
        );
      })}
    </ol>
  );
}
