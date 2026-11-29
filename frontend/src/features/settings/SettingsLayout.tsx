import { AlertCircle } from "lucide-react";
import type { ReactNode } from "react";
import { Alert } from "@/components/ui/alert";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { showToast } from "@/components/ui/sonner";
import { cn } from "@/lib/utils";

/**
 * One Settings section (Settings-*.dc.html .ep-card span-9): one h2 with its description, the
 * section's own actions on the right, then the form. The card is the section's region.
 */
export function SectionCard({
  id,
  title,
  description,
  actions,
  busy = false,
  children,
}: {
  id: string;
  title: string;
  description: ReactNode;
  actions?: ReactNode;
  busy?: boolean;
  children: ReactNode;
}) {
  const titleId = `${id}-title`;
  return (
    <Card aria-labelledby={titleId} aria-busy={busy || undefined} className="col-span-9 gap-6 p-6">
      <div className="flex items-start justify-between gap-4">
        <div className="flex min-w-0 flex-col">
          <h2 id={titleId} className="text-section-title">
            {title}
          </h2>
          <p className="max-w-[560px] text-small text-muted-foreground">{description}</p>
        </div>
        {actions}
      </div>
      {children}
    </Card>
  );
}

/** A fieldset with the h3-style legend and its help line, 12px above the fields. */
export function Fieldset({
  legend,
  help,
  className,
  children,
}: {
  legend: string;
  help?: ReactNode;
  className?: string;
  children: ReactNode;
}) {
  return (
    <fieldset className="m-0 min-w-0 border-0 p-0">
      <legend className="mb-1 p-0 text-card-title">{legend}</legend>
      <div className={cn("flex flex-col gap-3", className)}>
        {help && <p className="text-xs text-muted-foreground">{help}</p>}
        {children}
      </div>
    </fieldset>
  );
}

/** The rule between fieldsets. */
export const Divider = () => <hr className="m-0 border-0 border-t border-border" />;

/** The action row at the bottom of a section: a top rule, the save button first. */
export const ActionRow = ({ children }: { children: ReactNode }) => (
  <div className="flex items-center gap-2 border-t border-border pt-4">{children}</div>
);

/**
 * Settings-error: a failed save names what to fix at the top of the card. With fields to fix it
 * counts them; otherwise it shows the API's message. When part of the save went through
 * (undrawn, W15), `saved` says what was stored and the title no longer claims nothing was.
 */
export function NothingSaved({
  fields,
  message,
  saved,
}: {
  fields: number;
  message?: string;
  saved?: string;
}) {
  if (fields === 0 && !message) return null;
  const body =
    fields > 0
      ? `Fix the ${fields === 1 ? "field" : `${fields} fields`} below and save again.`
      : message;
  return (
    <Alert tone="error" title={saved ? "Not everything was saved" : "Nothing was saved"}>
      {saved ? `${saved} ${body}` : body}
    </Alert>
  );
}

/** Settings-saved: "Settings saved" with "{Section} settings are in effect." */
export function showSettingsSaved(section: string) {
  showToast({
    tone: "success",
    title: "Settings saved",
    description: `${section} settings are in effect.`,
    closable: true,
  });
}

/** Undrawn (W15): the form's shape in skeleton rows while the settings load. */
export function SectionLoading() {
  return (
    <div className="flex flex-col gap-4">
      {[0, 1, 2].map((row) => (
        <div key={row} className="flex flex-col gap-2">
          <Skeleton className="h-4 w-40" />
          <Skeleton className="h-9 w-full max-w-md" />
        </div>
      ))}
    </div>
  );
}

/** Undrawn (W15): the section could not be read. */
export const SectionLoadError = ({ children }: { children: ReactNode }) => (
  <Alert tone="error">{children}</Alert>
);

/** The error message a number field shows (Settings-error). */
export const NUMBER_MESSAGE = "Enter a number, like 1,5.";

/** A field error inside a table cell (bundle.css .ep-error): the alert icon and the message. */
export const FieldError = ({ id, children }: { id: string; children: ReactNode }) => (
  <p id={id} className="mt-1 flex items-start justify-end gap-1.5 text-xs text-status-error-text">
    <AlertCircle aria-hidden="true" className="size-3.5 shrink-0" />
    {children}
  </p>
);
