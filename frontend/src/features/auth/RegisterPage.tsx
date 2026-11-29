import { useMutation, useQuery } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { Lock, RefreshCw } from "lucide-react";
import { useState, type FormEvent } from "react";
import {
  getRegistrationStatusOptions,
  registerAccountMutation,
} from "@/api/generated/@tanstack/react-query.gen";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/FormField";
import { problemMessages } from "@/lib/problem";
import { AuthLayout } from "./AuthLayout";

type Field = "identifier" | "password" | "confirm";

/** The client-side checks of the form, in the design's wording; the API stays authoritative. */
function validate(
  identifier: string,
  password: string,
  confirm: string,
  minLength: number | undefined,
): Partial<Record<Field, string>> {
  const errors: Partial<Record<Field, string>> = {};
  if (identifier.trim() === "") errors.identifier = "Enter an e-mail or username.";
  if (minLength !== undefined && password.length < minLength) {
    errors.password = `Use at least ${minLength} characters.`;
  } else if (password === "") {
    // The minimum did not load: an empty field is still an error (the API judges the rest).
    errors.password = "Enter a password.";
  }
  if (confirm === "") errors.confirm = "Confirm your password.";
  else if (password !== confirm) errors.confirm = "Passwords don't match.";
  return errors;
}

export function RegisterPage() {
  const navigate = useNavigate();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [errors, setErrors] = useState<Partial<Record<Field, string>>>({});
  const minLength = useQuery(getRegistrationStatusOptions()).data?.password_min_length;
  const register = useMutation({
    ...registerAccountMutation(),
    onSuccess: () => navigate({ to: "/" }),
  });
  const api = problemMessages(register.error);
  const pending = register.isPending;

  function submit(event: FormEvent) {
    event.preventDefault();
    if (pending) return;
    const found = validate(identifier, password, confirm, minLength);
    setErrors(found);
    if (Object.keys(found).length > 0) return;
    register.mutate({ body: { identifier, password } });
  }

  return (
    <AuthLayout onSubmit={submit} aria-busy={pending}>
      <div className="flex flex-col gap-2">
        <h1 className="text-section-title">Create your account</h1>
        <div className="flex items-start gap-2 rounded-md bg-muted px-3 py-2.5 text-small text-muted-foreground">
          <Lock aria-hidden="true" className="mt-px size-4 shrink-0" />
          <div>This app has a single account. Registration closes once you create it.</div>
        </div>
      </div>
      {api.form && <Alert tone="error">{api.form}</Alert>}
      <FormField
        label="E-mail or username"
        autoComplete="username"
        placeholder="owner@example.com"
        value={identifier}
        disabled={pending}
        onChange={(e) => setIdentifier(e.target.value)}
        error={errors.identifier ?? api.fields.identifier}
      />
      <FormField
        label="Password"
        type="password"
        autoComplete="new-password"
        hint={minLength === undefined ? undefined : `At least ${minLength} characters.`}
        value={password}
        disabled={pending}
        onChange={(e) => setPassword(e.target.value)}
        error={errors.password ?? api.fields.password}
      />
      <FormField
        label="Confirm password"
        type="password"
        autoComplete="new-password"
        value={confirm}
        disabled={pending}
        onChange={(e) => setConfirm(e.target.value)}
        error={errors.confirm}
      />
      <Button type="submit" className="w-full" disabled={pending}>
        {pending && <RefreshCw aria-hidden="true" />}
        {pending ? "Creating account…" : "Create account"}
      </Button>
    </AuthLayout>
  );
}
