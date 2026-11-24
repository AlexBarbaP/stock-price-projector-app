import { useMutation } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { useState, type FormEvent } from "react";
import { logInMutation } from "@/api/generated/@tanstack/react-query.gen";
import { Button } from "@/components/ui/button";
import { AuthLayout } from "./AuthLayout";
import { FormField } from "@/components/FormField";
import { safeRedirect } from "./redirect";
import { isUnauthorized } from "./session";

const WRONG_CREDENTIALS = "Wrong username or password.";
const SOMETHING_WRONG = "Something went wrong. Try again.";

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
  const error = logIn.error
    ? isUnauthorized(logIn.error)
      ? WRONG_CREDENTIALS
      : SOMETHING_WRONG
    : undefined;

  function submit(event: FormEvent) {
    event.preventDefault();
    logIn.mutate({ body: { identifier, password } });
  }

  return (
    <AuthLayout>
      <h1 className="text-xl font-semibold">Log in</h1>
      {expired && (
        <p role="status" className="mt-3 rounded-md border bg-muted px-3 py-2 text-sm">
          Your session expired. Log in again to continue.
        </p>
      )}
      <form className="mt-6 flex flex-col gap-4" onSubmit={submit} noValidate>
        <FormField
          label="E-mail or username"
          autoComplete="username"
          value={identifier}
          onChange={(e) => setIdentifier(e.target.value)}
        />
        <FormField
          label="Password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}
        <Button type="submit" disabled={logIn.isPending}>
          {logIn.isPending ? "Logging in…" : "Log in"}
        </Button>
      </form>
    </AuthLayout>
  );
}
