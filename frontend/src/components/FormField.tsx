import { AlertCircle } from "lucide-react";
import { useId, type ComponentProps } from "react";
import { Input } from "@/components/ui/input";

type FormFieldProps = Omit<ComponentProps<typeof Input>, "id"> & {
  label: string;
  hint?: string;
  error?: string;
};

/**
 * D00 FormField (bundle.css .ep-field): label above, help or error below, wired for screen
 * readers. An error replaces the help line (Settings-error).
 */
export function FormField({ label, hint: help, error, ...inputProps }: FormFieldProps) {
  const id = useId();
  const hint = error ? undefined : help;
  const hintId = `${id}-hint`;
  const errorId = `${id}-error`;
  const describedBy = [hint && hintId, error && errorId].filter(Boolean).join(" ") || undefined;
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-[13px] leading-[18px] font-medium">
        {label}
      </label>
      <Input
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy}
        {...inputProps}
      />
      {hint && (
        <p id={hintId} className="text-xs text-muted-foreground">
          {hint}
        </p>
      )}
      {error && (
        <p id={errorId} className="flex items-start gap-1.5 text-xs text-status-error-text">
          <AlertCircle aria-hidden="true" className="size-3.5 shrink-0" />
          {error}
        </p>
      )}
    </div>
  );
}
