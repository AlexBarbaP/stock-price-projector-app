import { AlertCircle } from "lucide-react";
import { useId, type ComponentProps, type ReactNode } from "react";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";

/** A field's error line (bundle.css .ep-error): the alert icon and the message in the error text colour. */
export function FieldError({
  id,
  className,
  children,
}: {
  id?: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <p id={id} className={cn("flex items-start gap-1.5 text-xs text-status-error-text", className)}>
      <AlertCircle aria-hidden="true" className="size-3.5 shrink-0" />
      {children}
    </p>
  );
}

/** What a control inside a Field takes so the label, help and error reach screen readers. */
export type FieldControlProps = {
  id: string;
  "aria-invalid": true | undefined;
  "aria-describedby": string | undefined;
};

type FieldProps = {
  label: ReactNode;
  hint?: ReactNode;
  error?: ReactNode;
  className?: string;
  /** The control: an Input, a SelectTrigger, a Switch. Spread the props onto it. */
  children: (control: FieldControlProps) => ReactNode;
};

/**
 * D00 Field (bundle.css .ep-field): a 13px label above any control, help or error below, wired for
 * screen readers. An error replaces the help line (Settings-error).
 */
export function Field({ label, hint: help, error, className, children }: FieldProps) {
  const id = useId();
  const hint = error ? undefined : help;
  const hintId = `${id}-hint`;
  const errorId = `${id}-error`;
  const describedBy = [hint && hintId, error && errorId].filter(Boolean).join(" ") || undefined;
  return (
    <div className={cn("flex flex-col gap-1.5", className)}>
      <label htmlFor={id} className="text-[13px] leading-[18px] font-medium">
        {label}
      </label>
      {children({
        id,
        "aria-invalid": error ? true : undefined,
        "aria-describedby": describedBy,
      })}
      {hint && (
        <p id={hintId} className="text-xs text-muted-foreground">
          {hint}
        </p>
      )}
      {error && <FieldError id={errorId}>{error}</FieldError>}
    </div>
  );
}

type FormFieldProps = Omit<ComponentProps<typeof Input>, "id"> & {
  label: string;
  hint?: ReactNode;
  error?: string;
};

/** D00 FormField: a Field around an Input. */
export function FormField({ label, hint, error, ...inputProps }: FormFieldProps) {
  return (
    <Field label={label} hint={hint} error={error}>
      {(control) => <Input {...inputProps} {...control} />}
    </Field>
  );
}
