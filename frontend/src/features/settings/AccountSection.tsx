import { useMutation } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { changePasswordMutation } from "@/api/generated/@tanstack/react-query.gen";
import { FormField } from "@/components/FormField";
import { Button } from "@/components/ui/button";
import { problemMessages } from "@/lib/problem";
import { SettingsSaved } from "./SettingsSaved";

/** Settings → Account: change the password. Other browsers are signed out by the server. */
export function AccountSection() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [mismatch, setMismatch] = useState(false);
  const [saved, setSaved] = useState(false);
  const change = useMutation({
    ...changePasswordMutation(),
    onSuccess: () => {
      setCurrent("");
      setNext("");
      setConfirm("");
      setSaved(true);
    },
  });
  const api = problemMessages(change.error);
  // A 400 means the current password is wrong; any other problem belongs to the form.
  const wrongCurrent = change.error?.status === 400 ? api.form : undefined;
  const formError = wrongCurrent ? undefined : api.form;

  function submit(event: FormEvent) {
    event.preventDefault();
    setSaved(false);
    if (next !== confirm) {
      change.reset();
      setMismatch(true);
      return;
    }
    setMismatch(false);
    change.mutate({ body: { current_password: current, new_password: next } });
  }

  return (
    <section aria-labelledby="change-password" className="max-w-md">
      <h3 id="change-password" className="text-base font-medium">
        Change password
      </h3>
      <p className="mt-1 text-sm text-muted-foreground">
        Changing it signs you out in every other browser.
      </p>
      <form className="mt-4 flex flex-col gap-4" onSubmit={submit} noValidate>
        <FormField
          label="Current password"
          type="password"
          autoComplete="current-password"
          value={current}
          onChange={(e) => setCurrent(e.target.value)}
          error={wrongCurrent}
        />
        <FormField
          label="New password"
          type="password"
          autoComplete="new-password"
          hint="At least 12 characters. No other rules."
          value={next}
          onChange={(e) => setNext(e.target.value)}
          error={api.fields.new_password}
        />
        <FormField
          label="Confirm new password"
          type="password"
          autoComplete="new-password"
          value={confirm}
          onChange={(e) => setConfirm(e.target.value)}
          error={mismatch ? "Passwords don't match." : undefined}
        />
        {formError && (
          <p role="alert" className="text-sm text-destructive">
            {formError}
          </p>
        )}
        <Button type="submit" className="self-start" disabled={change.isPending}>
          {change.isPending ? "Changing password…" : "Change password"}
        </Button>
      </form>
      <SettingsSaved open={saved} onClose={() => setSaved(false)} />
    </section>
  );
}
