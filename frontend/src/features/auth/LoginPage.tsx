import { useMutation } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { useState, type FormEvent } from "react";
import { logInMutation } from "@/api/generated/@tanstack/react-query.gen";
import { RefreshCw } from "lucide-react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { AuthLayout } from "./AuthLayout";
import { FormField } from "@/components/FormField";
import { safeRedirect } from "./redirect";
import { isUnauthorized } from "./session";

type LoginPageProps = {
  /** Where to go after login: a path inside the app, else the start page. */
  redirect?: string;
  /** Show the session-expired notice. */
  expired?: boolean;
};

export function LoginPage({ redirect, expired = false }: LoginPageProps) {
  const navigate = useNavigate();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const logIn = useMutation({
    ...logInMutation(),
    onSuccess: () => navigate({ href: safeRedirect(redirect), replace: true }),
  });
  const pending = logIn.isPending;

  function submit(event: FormEvent) {
    event.preventDefault();
    logIn.mutate({ body: { identifier, password } });
  }

  return (
    <AuthLayout onSubmit={submit} aria-busy={pending}>
      <h1 className="text-section-title">Log in</h1>
      {expired && <Alert tone="info">Your session expired. Log in again to continue.</Alert>}
      {logIn.error &&
        (isUnauthorized(logIn.error) ? (
          <Alert tone="error" title="Wrong username or password">
            Check both and try again.
          </Alert>
        ) : (
          <Alert tone="error">Something went wrong. Try again.</Alert>
        ))}
      <FormField
        label="E-mail or username"
        autoComplete="username"
        placeholder="owner@example.com"
        value={identifier}
        disabled={pending}
        onChange={(e) => setIdentifier(e.target.value)}
      />
      <FormField
        label="Password"
        type="password"
        autoComplete="current-password"
        value={password}
        disabled={pending}
        onChange={(e) => setPassword(e.target.value)}
      />
      <Button type="submit" className="w-full" disabled={pending}>
        {pending && <RefreshCw aria-hidden="true" />}
        {pending ? "Logging in…" : "Log in"}
      </Button>
    </AuthLayout>
  );
}
